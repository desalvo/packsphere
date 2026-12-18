# Crash-safe capture finalization (r154)

Coordinated offline capture now persists `.capture-incomplete` inside its output directory **before** exporting DB/POSIX or S3. The marker is fsynced, and the directory is fsynced too. After recording the recovery set, the independent verifier must return `verified: true`, the external write-freeze must still hold for the same generation, and all directory entries must be durable. Only then is the marker removed and its removal fsynced.

When a capture fails or is interrupted, treat a remaining `.capture-incomplete` file as a **hard rejection** for recovery acceptance. Never manually delete it to bypass verification; create a new capture and independently verify its sources. These checks do not make an online backup coherent: a trusted external cross-system write barrier is still mandatory. Real multi-node / Ceph RGW validation remains outstanding.
