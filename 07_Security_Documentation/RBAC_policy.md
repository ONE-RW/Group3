# Access control policy

## Roles

| Role | Intended access | Implementation approach |
|---|---|---|
| Warehouse administrator | Schema, user and maintenance privileges | Restricted DBA account; never used by the dashboard |
| ETL account | Read source warehouse dimensions and write staging, facts and run logs | Dedicated account granted only the privileges needed by `etl_script.py` |
| Analyst | Read aggregate warehouse data | `SELECT` on reporting views; no write privileges |
| Department head | Read aggregate records for their department | Department-scoped views/API with authenticated department mapping |

## Implemented project state

`03_create_reporting_roles.sql` has been applied to the local MariaDB database. It creates the `library_analyst` and `library_department_head` roles, aggregate reporting views, a pseudonymous student view, a department mapping table, and department-scoped views. A unique local `library_dashboard` account now has the analyst role, and the Streamlit launcher reads its password from the ignored `.env.local` file. Its access to aggregate views and denial of direct fact-table access were verified. Department-scoped views were checked with a temporary test account, which was removed after verification. Named department-head accounts and persistent mappings still need to be provisioned before shared use.

## Setup guidance

Create separate accounts for administration, ETL, analyst, and department-head reporting. Do not reuse root credentials in application configuration. Store secrets in environment variables or an approved secrets manager, rotate them, and remove access when no longer needed. Limit database network access to the application host. Test each role with positive and negative permission checks before production use. For department heads, map the exact database username to one department in `sec_department_access`; use localhost-only accounts unless the mapping is expanded to include the database host as part of the identity.

## Student privacy

Student IDs are sensitive identifiers. Restrict direct access to `dim_student.student_id`; use surrogate keys or masked values for routine reporting. Aggregate reports should suppress small groups where re-identification is possible. Transport and disk encryption depend on the MySQL host configuration and are not enabled by these SQL scripts.

## Audit

`etl_run_log` and `etl_error_log` record ETL status and data-quality events. They are not a database access audit trail. Enable MySQL audit/general logging or a managed database audit facility, define retention, and review access events regularly.
