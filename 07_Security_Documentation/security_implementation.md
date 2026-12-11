# Security implementation notes

The local MariaDB database has reporting roles, aggregate views, and department-scoped views installed by `03_create_reporting_roles.sql`. The Streamlit app authenticates users with their individual MariaDB credentials and reads `v_dashboard_identity` to determine their assigned role. The read-only `library_admin` login can see aggregate data across all departments. Eight department logins are mapped individually in `sec_department_access`; each can read only the matching department views and is denied analyst-wide views. Initial credentials are in ignored file `.dashboard_users.local`; keep it private and rotate credentials before sharing them. The dashboard admin is not a database DBA. The prior shared `library_dashboard` account has had its analyst role revoked, and its obsolete credentials were removed from `.env.local`. ETL run/error logs do not audit user queries. Transport encryption, host-level encryption, and a MariaDB access-audit facility remain deployment requirements and are not verified here.

## Minimum deployment controls

1. Keep the MySQL service bound to a trusted interface and firewall it to approved clients.
2. Use TLS for remote MySQL connections and encrypted storage/backups at the host or volume layer.
3. Use separate DBA, ETL, and read-only reporting accounts; grant only required privileges.
4. Restrict direct access to `dim_student.student_id`; use the aggregate and masked views created by the reporting-role script.
5. Apply row filtering in a trusted service for department-head access. Do not rely on a user-selected department filter in a public dashboard.
6. Store credentials outside source control; rotate them and avoid sharing screenshots/logs containing secrets.
7. Enable database audit logging with controlled retention. ETL logs alone do not show who read data.

The current synthetic source data is suitable for demonstration. Reassess privacy, retention, and access rules before loading real student data.
