# Concurrent restores: local exclusion (r119)

`packsphere.recovery_run.stage` serializes attempts against the same staging directory via a nonblocking `flock` lock stored in adjacent `.NAME.recovery.lock` with mode `0600`. A concurrent attempt fails rather than initiating a second PostgreSQL import or S3 write from the same destination. The lock file is deliberately kept to avoid locks on different inodes.

Symlinks, special files, hard links, and group/world-accessible lock files are rejected. This guard works only when processes share a filesystem with reliable file locking. It is NOT distributed writer fencing, online consistency across PostgreSQL/POSIX/S3, or remote bucket fencing. After a crash, inspect staging and use explicit recovery resume as documented; do not manually delete the lock to bypass an active restore.
