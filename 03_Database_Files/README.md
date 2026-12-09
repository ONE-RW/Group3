# Run the Library Analytics warehouse

Requirements: MySQL 8+ or MariaDB 10.5+, Python 3.10+, and PowerShell on Windows. `setup_windows.ps1` installs the Python packages in a local virtual environment; it does not install MySQL.

## 1. Create schema

Open PowerShell in the project root and run each command in order. The first script **drops and recreates** `library_dw`; this removes any existing database with that name.

```powershell
Push-Location .\03_Database_Files
Get-Content .\01_create_database.sql | mysql -u root -p
Get-Content .\02_create_staging_tables.sql | mysql -u root -p
Get-Content .\03_create_dimension_tables.sql | mysql -u root -p
Get-Content .\04_create_fact_tables.sql | mysql -u root -p
Get-Content .\05_create_indexes.sql | mysql -u root -p
Get-Content .\06_seed_reference_data.sql | mysql -u root -p
Pop-Location
```

For bash/Git Bash, use `mysql -u root -p < 01_create_database.sql` in this directory instead.
`sample_data.sql` is optional and demonstrates raw staging rows. Do not load it before the ETL, because ETL refreshes staging from the CSV/XLSX inputs.

## 2. Create a dedicated ETL account

Log in as a database administrator (`mysql -u root -p`) and execute:

```sql
CREATE USER 'etl_user'@'localhost' IDENTIFIED BY 'choose-a-strong-password';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, DROP ON library_dw.* TO 'etl_user'@'localhost';
```

Use the same password below. If `etl_user` already exists, use `ALTER USER` rather than `CREATE USER`.

## 3. Install and run ETL (PowerShell, project root)

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\setup_windows.ps1
.\.venv\Scripts\Activate.ps1
$env:DB_USER = 'etl_user'
$env:DB_PASS = 'choose-a-strong-password'
$env:DB_HOST = '127.0.0.1'
$env:DB_PORT = '3306'
python .\04_ETL_Files\etl_script.py --mode full
```

Use `--mode full` for the initial load; it truncates facts and error details. Later, use `python .\04_ETL_Files\etl_script.py --mode incremental` to add new source events. Incremental digital events use a row fingerprint; fully identical source rows are inherently indistinguishable and are treated as duplicates.

The script writes `etl_metrics.json` and `error_log_sample.txt` in `04_ETL_Files`. Staging tables are refreshed on every run.

## 4. Run reports

```powershell
Get-Content .\05_Analytics_Package\business_queries.sql | & 'C:\xampp\mysql\bin\mysql.exe' -u root --table library_dw
```

Or use any SQL client connected to `library_dw` and execute the query file. It contains 16 labeled analysis sections for reporting, OLAP and bonus analyses.

## 5. Run dashboards

With XAMPP MySQL started, launch the local app from the project root:

```powershell
.\start_dashboard.ps1
```

Open `http://localhost:8501`. The dashboard reads warehouse tables using the `DB_*` environment variables above and provides Executive, Departments, and Operations views.

## Verify the load

In MySQL, run:

```sql
SELECT 'loans' service, COUNT(*) rows_loaded FROM fact_book_loans
UNION ALL SELECT 'downloads', COUNT(*) FROM fact_digital_downloads
UNION ALL SELECT 'bookings', COUNT(*) FROM fact_room_bookings;
SELECT * FROM etl_run_log ORDER BY run_id DESC LIMIT 5;
```
