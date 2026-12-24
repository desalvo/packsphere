"""Loopback-only interconnect, QMP over private pipes, disposable QEMU processes."""

import sys
import socket
import subprocess
import threading
import json
import time
import select
import re
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def wait(check, why, timeout=60):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        result = check()
        if result:
            return result
        time.sleep(0.15)
    raise RuntimeError(why)


def port(kind):
    with socket.socket(type=kind) as tmp:
        tmp.bind(("127.0.0.1", 0))
        return tmp.getsockname()[1]


class Interconnect:
    def __init__(self):
        self.channels = [socket.socket(type=socket.SOCK_DGRAM) for _ in range(2)]
        for sock in self.channels:
            sock.bind(("127.0.0.1", 0))
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 2097152)
        self.endpoints = [port(socket.SOCK_DGRAM) for _ in range(2)]
        require(len(set(self.endpoints)) == 2, "Port collision")
        self.forwarded = [0, 0]
        self.dropped = [0, 0]
        self.lock = threading.Lock()
        self.blocked = False
        self.stop = threading.Event()
        self.worker = threading.Thread(target=self.relay, daemon=True)
        self.worker.start()

    def relay(self):
        while not self.stop.is_set():
            for sock in select.select(self.channels, [], [], 0.1)[0]:
                data, origin = sock.recvfrom(65536)
                i = self.channels.index(sock)
                if origin != ("127.0.0.1", self.endpoints[i]):
                    continue
                with self.lock:
                    if self.blocked:
                        self.dropped[i] += 1
                    else:
                        self.channels[1 - i].sendto(data, ("127.0.0.1", self.endpoints[1 - i]))
                        self.forwarded[i] += 1

    def change(self, blocked):
        require(self.worker.is_alive(), "Switch stopped")
        with self.lock:
            self.blocked = blocked
            return list(self.dropped), list(self.forwarded)

    def close(self):
        self.stop.set()
        self.worker.join(2)
        for s in self.channels:
            s.close()


class Node:
    def __init__(self, path, key, bus, secret, qemu, kernel):
        self.key = key
        self.disk = path / "test.raw"
        self.console = path / (key + ".console")
        self.errors = path / (key + ".err")
        target = port(socket.SOCK_STREAM)
        idx = 0 if key == "A" else 1
        upstream = bus.channels[idx].getsockname()[1]
        args = [
            str(qemu),
            "-machine",
            "pc,accel=tcg",
            "-cpu",
            "max",
            "-m",
            "768",
            "-smp",
            "1",
            "-no-reboot",
            "-nodefaults",
            "-display",
            "none",
            "-qmp",
            "stdio",
            "-serial",
            "file:" + str(self.console),
            "-kernel",
            str(kernel),
            "-initrd",
            str(path / "root.cpio"),
            "-append",
            "console=ttyS0,115200 panic=1 quiet loglevel=4 random.trust_cpu=on psnode=" + key,
            "-netdev",
            f"user,id=admin,restrict=on,hostfwd=tcp:127.0.0.1:{target}-10.0.2.15:5432",
            "-device",
            f"virtio-net-pci,netdev=admin,mac=52:54:00:11:00:0{idx + 1},romfile=",
            "-netdev",
            f"socket,id=wal,udp=127.0.0.1:{upstream},localaddr=127.0.0.1:{bus.endpoints[idx]}",
            "-device",
            f"virtio-net-pci,netdev=wal,mac=52:54:00:22:00:0{idx + 1},romfile=",
        ]
        if key == "A":
            args.extend(
                [
                    "-blockdev",
                    json.dumps(self.block()),
                    "-device",
                    "virtio-blk-pci,drive=lab,serial=PS-LAB-V1,id=labdisk",
                ]
            )
        self.engine = create_engine(
            URL.create(
                "postgresql+psycopg",
                username="lab",
                password=secret,
                host="127.0.0.1",
                port=target,
                database="packsphere_lab",
            ),
            connect_args={"connect_timeout": 25, "sslmode": "disable"},
        )
        with self.errors.open("wb") as err:
            self.proc = subprocess.Popen(  # noqa: S603 - fixed QEMU wrapper with private guest paths
                args, cwd=path, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, bufsize=0
            )
        try:
            self.receive("QMP")
            self.command("qmp_capabilities")
            require(self.command("query-status")["running"], "Guest not running")
        except Exception:
            self.close()
            raise

    def block(self):
        return {
            "node-name": "lab",
            "driver": "raw",
            "file": {"driver": "file", "filename": str(self.disk), "locking": "on"},
        }

    def receive(self, key="return"):
        p = self.proc
        while select.select([p.stdout], [], [], 12)[0]:
            line = p.stdout.readline()
            if not line:
                break
            msg = json.loads(line)
            if "error" in msg:
                raise RuntimeError("QMP: " + msg["error"]["desc"])
            if key in msg:
                return msg[key]
        raise RuntimeError("QMP unavailable " + self.errors.read_text()[-400:])

    def command(self, name, **args):
        self.proc.stdin.write((json.dumps({"execute": name, "arguments": args}) + "\n").encode())
        return self.receive()

    def attach(self):
        self.command("blockdev-add", **self.block())
        self.command("device_add", driver="virtio-blk-pci", drive="lab", id="labdisk", serial="PS-LAB-V1")

    def check(self):
        require(self.proc.poll() is None, self.key + " exited")
        log = self.console.read_text(errors="replace")
        require("STOPPED" not in log and "POSTGRES_FAILED" not in log, self.key + " stopped")
        return "POSTGRES_READY " + self.key in log

    def ready(self):
        wait(self.check, "Guest startup timeout " + self.key, 600)
        boot = re.search(r"BOOT " + self.key + r" ([0-9a-f-]{36})", self.console.read_text(errors="replace"))
        require(boot, "Missing kernel boot identity")
        self.boot = boot[1]
        print("online", self.key, self.boot, self.sql("SELECT pg_is_in_recovery()"), flush=True, file=sys.stderr)

    def sql(self, stmt):
        with self.engine.connect() as c:
            return c.scalar(text(stmt))

    def poweroff(self, mode):
        require(self.proc.poll() is None, "Guest already dead")
        if mode == "crash":
            self.proc.kill()
            expected = -9
        else:
            self.proc.stdin.write(b'{"execute":"quit"}\n')
            expected = 0
        code = self.proc.wait(15)
        require(code == expected, "Unexpected hypervisor exit")
        return code

    def close(self):
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(10)
        self.proc.stdin.close()
        self.proc.stdout.close()
        self.engine.dispose()


def heartbeat(disk):
    with disk.open("rb") as f:
        line = f.read(512).split(b"\n")[0]
    if not re.fullmatch(rb"[AB] [0-9]+", line):
        return ("-", 0)
    node, number = line.decode().split()
    return node, int(number)
