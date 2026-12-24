"""One real WAL path, two independent guest kernels, a third control process."""

import fcntl
import socket
import sys
import threading
import time
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from host import heartbeat, require, wait
from verify_queue import initialize, verify_replication, verify_takeover


def progress(*args):
    print(*args, flush=True, file=sys.stderr)


def taken(path):
    with path.open("r+b") as handle:
        try:
            fcntl.lockf(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False


def safe_to_promote(a):
    # Fail closed on an unreachable primary. A stopped process and an unlocked
    # device must BOTH be verified independently by the lab supervisor.
    if a.proc.poll() is None or taken(a.disk):
        return False
    try:
        with socket.create_connection(("127.0.0.1", a.engine.url.port), 1):
            return False
    except ConnectionRefusedError:
        return True


def mark_present(node, n):
    with node.engine.connect() as c:
        return c.scalar(text("SELECT EXISTS(SELECT 1 FROM lab_probe WHERE n=:n)"), dict(n=n))


def isolate(a, b, bus, n):
    result = []
    c = a.engine.connect()
    pid = c.scalar(text("SELECT pg_backend_pid()"))
    c.commit()

    def writer():
        try:
            with c:
                c.execute(text("INSERT INTO lab_probe VALUES (:n)"), {"n": n})
                c.commit()
            result.append("ack")
        except DBAPIError as err:
            result.append("disconnected" if err.connection_invalidated else "sql_error")

    start = heartbeat(a.disk)
    require(start[0] == "A", "Primary writer missing")
    initial, sent = bus.change(True)
    begin = time.monotonic()
    t = threading.Thread(target=writer, daemon=True)
    t.start()

    def pending():
        with a.engine.connect() as observer:
            return (
                observer.scalar(text("SELECT wait_event FROM pg_stat_activity WHERE pid=:pid"), dict(pid=pid))
                == "SyncRep"
            )

    wait(pending, "Commit never entered SyncRep", 25)
    require(a.command("query-status")["running"] and b.command("query-status")["running"], "Guest unavailable")
    require(a.sql("SELECT NOT pg_is_in_recovery()") and b.sql("SELECT pg_is_in_recovery()"), "Unexpected promotion")
    require(not mark_present(b, n), "Isolated standby received marker")
    wait(lambda: all(i > j for i, j in zip(bus.dropped, initial)), "No packets in both directions", 15)
    time.sleep(2)
    require(not result and t.is_alive() and pending(), "Client received premature acknowledgement")
    require(not safe_to_promote(a) and taken(a.disk), "Unsafe early promotion")
    last = heartbeat(a.disk)
    require(last[0] == "A" and last[1] > start[1], "Uncoordinated writer did not stay alive")
    drops, after = bus.change(True)
    require(after == sent, "Frame forwarded during partition")
    log = {
        "seconds_observed": round(time.monotonic() - begin, 3),
        "dropped_frames": [i - j for i, j in zip(drops, initial)],
        "forwarded_frames": [0, 0],
        "both_kernels_and_databases_live": True,
        "wait_event": "SyncRep",
        "old_writer_progress": [start[1], last[1]],
        "standby_read_only": True,
        "no_premature_ack": True,
        "lab_promotion_guard_denied": True,
    }
    progress("isolated", n, log)
    return t, result, log


def run(a, b, bus, mode):
    version = a.sql("SHOW server_version")
    wait(
        lambda: (
            a.sql("SELECT count(*) FROM pg_stat_replication WHERE state='streaming' AND client_addr='192.168.77.2'")
            == 1
        ),
        "Missing direct guest replication",
    )
    with a.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as c:
        c.exec_driver_sql("ALTER SYSTEM SET synchronous_standby_names TO '*'")
        require(c.scalar(text("SELECT pg_reload_conf()")), "reload failed")
    wait(
        lambda: a.sql("SELECT count(*) FROM pg_stat_replication WHERE state='streaming' AND sync_state='sync'") == 1,
        "No synchronous standby",
    )
    require(a.sql("SHOW synchronous_commit") == "remote_apply", "Synchronous replay required")
    with a.engine.begin() as c:
        c.exec_driver_sql("CREATE TABLE lab_probe(n integer PRIMARY KEY)")
    progress("synchronous guest pair ready", version)
    jobs = initialize(a.engine)
    lab = {
        "mode": mode,
        "physical_hosts": 1,
        "guest_boot_ids": [a.boot, b.boot],
        "postgres": version,
        "physical_fencing_tested": False,
        "pgdata": "ephemeral guest memory",
        "before": verify_replication(b.engine, *jobs),
    }
    require(taken(a.disk) and heartbeat(a.disk)[0] == "A", "Exclusive writer ownership absent")
    progress("queue replicated", lab["before"])
    if mode == "fence":
        t, result, recovered = isolate(a, b, bus, 1)
        bus.change(False)
        t.join(40)
        require(result == ["ack"] and mark_present(b, 1), "Lost or blocked commit after reconnect")
        require(b.sql("SELECT count(*) FROM lab_probe") == 1, "Replay duplicated marker")
        lab["transient_partition"] = {**recovered, "visible_after_repair": True, "acks": 1}
        progress("repaired link, replay acknowledged")
        t, result, isolated = isolate(a, b, bus, 2)
    else:
        require(not safe_to_promote(a), "Promotion before loss permitted")
    stamp = time.monotonic()
    code = a.poweroff(mode)
    wait(lambda: safe_to_promote(a), "Missing independent confirmation of guest shutdown", 10)
    held = heartbeat(a.disk)
    time.sleep(1.2)
    require(heartbeat(a.disk) == held and held[0] == "A", "Old writer still active")
    if mode == "fence":
        t.join(10)
        require(result == ["disconnected"], "Pending client unexpectedly acknowledged or timed out")
        lab["sustained_partition"] = {**isolated, "client_outcome": result[0]}
    lab["writer_exclusion"] = {
        "mode": "QMP quit" if mode == "fence" else "SIGKILL owned guest",
        "process_return_code": code,
        "guest_control_port_closed": True,
        "exclusive_lock_held_before": True,
        "exclusive_lock_released_after": True,
        "last_A_counter": held[1],
        "quiet_seconds": 1.2,
    }
    progress("old guest stopped, disk available", code, held)
    require(safe_to_promote(a), "Fence confirmation lost")
    with b.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as c:
        require(c.scalar(text("SELECT pg_promote(false)")), "Promotion rejected")
    wait(lambda: not b.sql("SELECT pg_is_in_recovery()"), "Promotion incomplete", 60)
    lab["loss_to_manual_promotion_seconds"] = round(time.monotonic() - stamp, 3)
    require(b.sql("SHOW synchronous_standby_names") == "", "Replacement blocked waiting on fenced guest")
    if mode == "fence":
        require(mark_present(b, 1) and not mark_present(b, 2), "Wrong replay prefix at promotion")
        lab["sustained_partition"]["unconfirmed_marker_absent"] = True
    progress("promoted standby")
    b.attach()
    wait(lambda: heartbeat(b.disk)[0] == "B", "Hotplug or B writer unavailable", 50)
    first = heartbeat(b.disk)[1]
    wait(lambda: heartbeat(b.disk)[1] > first, "New writer blocked", 10)
    require(taken(b.disk), "B does not have exclusive disk ownership")
    lab["queue"] = verify_takeover(b.engine, *jobs)
    last = heartbeat(b.disk)
    require(last[0] == "B" and last[1] > first, "Replacement writer stopped")
    lab["writer_exclusion"]["B_counter_range"] = [first, last[1]]
    lab.update(
        result="pass",
        replication="remote_apply",
        data_link="private virtual Ethernet, separate per-guest management adapters",
        switch_forwarded_frames=list(bus.forwarded),
    )
    return lab
