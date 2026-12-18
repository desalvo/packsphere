# Source verification for S3 disaster recovery

With all source writers stopped, export tenant blobs, then run `packsphere-s3-recovery verify-source SOURCE_BUCKET EXPORT_DIRECTORY --endpoint-url URL` before restore. The command rereads all source bytes and compares the exact key set, length and SHA-256 hashes with the offline export. Use it while writers remain stopped. This is not a point-in-time snapshot or a replacement for coordinated database backups.
