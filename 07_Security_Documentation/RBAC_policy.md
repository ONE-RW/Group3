# Access control policy

## Roles

| Role | Intended access | Implementation approach |
|---|---|---|
| Dashboard administrator | All department aggregate reports | `library_analyst` read-only role; does not grant schema or user-management privileges |
| ETL account | Read source warehouse dimensions and write staging, facts and run logs | Dedicated account granted only the privileges needed by `etl_script.py` |
| Analyst | Read aggregate warehouse data | `SELECT` on reporting views; no write privileges |
| Department user | Read aggregate reports for one assigned department | Separate MariaDB login, department-scoped views, and authenticated username-to-department mapping |

## Implemented project state

`03_create_reporting_roles.sql` is applied to the local MariaDB database. It creates aggregate and department-scoped reporting views, the `library_analyst` and `library_department_head` roles, and mappings for authenticated dashboard identities. The dashboard authenticates each user directly with MariaDB. A read-only `library_admin` account can see all departments; eight department accounts can read only their assigned department. The initial usernames and passwords are in ignored file `.dashboard_users.local`. Account checks confirmed each department login reads its own views and cannot query the analyst-wide view. The old shared `library_dashboard` account has had its analyst role revoked and is no longer used by the app. The administrator can see all nine department buckets, including `Unknown`. The admin is a reporting administrator, not a database DBA.

## Setup guidance

Keep the database root account for setup and maintenance only. The dashboard admin and department accounts are read-only report users. Store initial credentials privately, rotate them before sharing, and remove both the account mapping and MariaDB login when access is no longer needed. Limit database network access to the application host. Repeat positive and negative permission checks before any shared or remote deployment. Department scope is keyed to the exact MariaDB username in `sec_department_access`; current accounts are localhost-only.

## Student privacy

Student IDs are sensitive identifiers. Restrict direct access to `dim_student.student_id`; use surrogate keys or masked values for routine reporting. Aggregate reports should suppress small groups where re-identification is possible. Transport and disk encryption depend on the MySQL host configuration and are not enabled by these SQL scripts.

## Audit

`etl_run_log` and `etl_error_log` record ETL status and data-quality events. They are not a database access audit trail. Enable MySQL audit/general logging or a managed database audit facility, define retention, and review access events regularly.
