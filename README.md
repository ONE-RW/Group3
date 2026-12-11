# Group00 Library Data Warehouse

Local FA1 project for University Library Analytics. The warehouse uses XAMPP MariaDB, Python/pandas ETL, SQL analytics, and a Streamlit dashboard.

## Start locally

1. Start **MySQL** from the XAMPP Control Panel.
2. Open PowerShell in this folder.
3. Run `.\start_dashboard.ps1` and open [http://localhost:8501](http://localhost:8501).

The project-local virtual environment is `.venv`. Run `.\setup_windows.ps1` if it needs to be recreated. The dashboard authenticates each MariaDB account directly. Initial admin and department credentials are in the ignored `.dashboard_users.local` file; keep it private and never commit it. The admin sees all departments; each department account is restricted by MariaDB views. Never use root credentials for dashboard access.

## Refresh the warehouse

`.\run_etl.ps1 -Mode incremental` loads new source events. `.\run_etl.ps1 -Mode full` rebuilds the fact tables from all current inputs; it clears existing fact rows and error detail. Do not run full mode if existing facts must be preserved.

## Assignment deliverables

- `01_Design_Document.pdf` — 15-page design draft
- `02_Final_Presentation.pptx` and `02_Presentation_Speaker_Notes.md` — 30-minute presentation draft
- `10_Team_Contribution_Report.pdf` — fill-in template; actual names and work are required
- `SUBMISSION_CHECKLIST.md` — final group-owned items
- `generate_submission.py` regenerates the PDFs, deck, and data quality summary from the current ETL metrics

All bundled source records are synthetic. The scenario describes the book lending source as MySQL, while this project currently reads a generated CSV export. Confirm that this is acceptable for your instructor or add an approved connector to the real source. Security SQL provides role/view scaffolding; DBA account provisioning and verification remain deployment steps.

See `03_Database_Files/README.md` for schema setup and `08_Documentation/user_guide.md` for business-user guidance.
