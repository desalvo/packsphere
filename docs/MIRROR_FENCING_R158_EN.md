# Mirror worker fencing / Controllo dei worker

r158 cooperative distributed locking: mirror workers validate PostgreSQL backend PID and advisory-lock ownership before and after execution and at the pre-publication phase. Heartbeat loss prevents normal success. This does not fence a disconnected writer from CephFS/NFS or guarantee a safe multinode failover.

Mirror lock acquisition cleanup (r192)

If backend identification fails after advisory lock acquisition, PackSphere rolls back and releases the lock. If unlock fails, it invalidates the SQLAlchemy connection, preventing a lock-bearing connection from returning to the pool. This is logical exclusion only, not physical fencing for CephFS/NFS.


## Revision r193
PostgreSQL advisory lock failures during unlock or commit invalidate the connection. This prevents recycling a session with unknown lock state. It is not physical storage fencing.
