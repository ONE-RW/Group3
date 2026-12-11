# University Library Analytics dashboard guide

## Start the dashboard

1. Start **MySQL** in the XAMPP Control Panel.
2. Open PowerShell in `Group00_LibraryDW` and run `powershell -ExecutionPolicy Bypass -File .\start_dashboard.ps1` if script execution is restricted.
3. Open [http://localhost:8501](http://localhost:8501).
4. Keep the terminal open while using the dashboard. Press Ctrl+C there to stop it.
5. Sign in with the username and initial password listed in the private `.dashboard_users.local` file. Share each department account only with its department. The app checks credentials with MariaDB.
6. Refresh the dashboard after an ETL run.

The `library_admin` account can view all departments. Each `dept_<department>` account is restricted to one department by MariaDB reporting views. The `Unknown` department bucket is visible only to the administrator.

## Filters

Use the sidebar to choose a year, quarter, time detail, department, and date range. Time detail controls the trend and summary grain: daily, weekly, monthly, quarterly, or yearly. Year, quarter, department, and date range apply across the dashboard. Quarter can be selected across all years or within a chosen year.

## Dashboard views

- **Executive:** KPIs, selectable line, area, or bar activity trends, a doughnut service mix, and an exportable period summary.
- **Departments:** department comparison, digital resource mix and pivot, top ten borrowed books, top ten downloaded journals, average completed-loan duration by category and department, and undergraduate versus graduate activity.
- **Operations:** room booking heatmap by weekday and time slot, room ranking, capacity-versus-demand scatter plot, bookings by purpose, and weekday comparison across loans, downloads, and bookings.

## Chart types included

Line, area, grouped and ranked bar, doughnut/pie, heatmap, and scatter charts. Use the chart legend and hover tooltips to inspect values. The line, area, and bar trend views share the same filtered time series.

## Interpretation

Loans are accepted physical checkout transactions. Downloads sum source download counts; a row can represent more than one download. Bookings count accepted room reservations. These are different measures and their total is not a count of unique people. Average loan duration uses completed loans with a recorded duration. Student charts show aggregate undergraduate and graduate groups only. The sample source data is synthetic.

## Troubleshooting

- **Sign-in failed:** check the username and password in `.dashboard_users.local`; ask the administrator to confirm the account is provisioned.
- **Could not read the warehouse:** confirm XAMPP MySQL is running and the `library_dw` schema and reporting roles have been installed.
- **No activity matches the filters:** widen the date range or choose another department, year, or quarter.
- **Port 8501 is occupied:** close the existing dashboard process before restarting it.
- **New warehouse data is missing:** rerun the ETL as appropriate, then refresh the page.

Keep the dashboard bound to localhost for this demonstration. See the security documentation before configuring access for other users.
