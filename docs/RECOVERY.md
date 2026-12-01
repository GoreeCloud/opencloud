# Recovery drill (synthetic data first)

1. Confirm authorization, backup scope and retention policy. Keep credentials and manifests private and store a known-good baseline separately from the backup.
2. Use a quiesced synthetic source directory and independently generate its SHA-256 manifest using the local inventory tool.
3. Restore the backup with the existing approved backup system to a new isolated private directory, never over the source.
4. Independently generate the restored manifest, then compare with opencloud_recovery.py. A nonzero exit blocks promotion. Investigate missing, extra, conflicting and modified paths; do not automatically delete or overwrite.
5. Check permissions, ownership, timestamps, empty directories, application/database consistency and restore usability separately; the file digest manifest does not cover those properties.
6. Record restore duration, recovery point, errors, backup version and sanitized evidence in the authorized private documentation system. Retain the original and backup until review.
7. Remove synthetic test data only when authorized. No production restoration until the drill passes and rollback is reviewed.

The tools do not create backups, take atomic snapshots, or execute restores. A manifest match is evidence of file-content equivalence only, subject to the completeness and trustworthiness of both manifests.
