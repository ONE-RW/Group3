# Backup and recovery plan

## Scope and objectives

Protect the `library_dw` schema, data, and source files. For this student demonstration, target a daily backup and a recovery point no more than 24 hours old; production objectives must be agreed with the library.

## Backup schedule

- **Full database backup:** nightly, encrypted, with a copy stored separately from the database host.
- **Binary logs / point-in-time recovery:** enable and retain MySQL binary logs if recovery to a point between full backups is needed.
- **Project inputs and code:** version the scripts and back up original source files with access controls.
- **Retention:** example policy: 7 daily, 4 weekly, and 3 monthly copies, subject to institutional policy.

Local XAMPP helper: `backup_library_dw.ps1`. It writes a timestamped dump under `07_Security_Documentation/backups` by default. The local demonstration uses root with XAMPP's default blank password; shared environments must configure a dedicated backup account and encrypted storage. The script does not encrypt the output.

Equivalent command (run where `mysqldump` is installed):

```powershell
mysqldump -u backup_user -p --single-transaction --routines --triggers library_dw > library_dw.sql
```

Protect the resulting file with encrypted storage and access controls. Never commit credentials or real student data backups to a public repository.

## Restore procedure

1. Provision a MySQL version compatible with the backup and restrict access.
2. Create an empty target database and restore: `mysql -u root -p library_dw < library_dw.sql`.
3. Verify table counts, latest `etl_run_log` status, foreign-key consistency, and representative analytics results.
4. Reconfigure application credentials and confirm dashboard connectivity.
5. Record restore time, backup identifier, verification results, and any data loss window.

Perform a restore exercise at least once per term and after material schema changes. A restore test has not been performed for this project; record its evidence before describing recovery as tested. Schedule and off-host encrypted retention are operating tasks, not configured by the helper script.
