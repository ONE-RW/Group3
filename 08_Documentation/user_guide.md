# University Library Analytics user guide

## Open the dashboard

1. Start MySQL in the XAMPP Control Panel.
2. Open PowerShell in `Group00_LibraryDW` and run `.\start_dashboard.ps1`.
3. Visit [http://localhost:8501](http://localhost:8501). Keep the PowerShell window open; Ctrl+C stops the app.
4. Sign in with the account assigned to you. Use the year, quarter, time detail, date range, and department filters shown for your role.
5. Department accounts are limited to their assigned department. The dashboard administrator can view all departments.

## Read the measures

- Loans count accepted physical checkouts.
- Downloads sum the source download count; one source record may represent several downloads.
- Bookings count accepted room reservations; booked hours sum their durations.
- Unknown assignments identify missing or unmatched source details.

These counts measure different activity and cannot be added as a count of unique users. The digital input contains no student IDs, so individual cross-service joins are not possible.

## Use each view

- **Executive:** monthly service KPIs and historical trends.
- **Departments:** month-specific service comparison and digital resource-type pivot.
- **Operations:** bookings by time slot, room, weekday, and purpose; room capacity/features and booked hours.

## Refresh data

Back up files before changing `09_Source_Data`. Run `.\run_etl.ps1 -Mode incremental` to ingest new records. `full` clears and reloads fact tables; use it only for a deliberate rebuild. Review the latest ETL run, metrics, and error log after every load.

## Data caveats and privacy

The bundled data is synthetic and findings are for demonstration only. Loan duration is computed only for returned books. Missing digital reading duration stays NULL. Dashboard views do not display natural student IDs. This is a local demonstration, not a production service.

The 10-page PDF version is `08_User_Guide.pdf` in this folder.
