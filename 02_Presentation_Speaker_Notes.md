# Presentation speaker notes (30-minute target)

Timings total approximately 30 minutes. Add genuine screenshots from the group machine and replace member-name placeholders.

## Slide 1: University Library Analytics (1 min)

FA1 Data Mining & Data Warehousing | Group00 — replace names before presenting

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 2: The reporting problem (1.5 min)

Three independent services create manual reconciliation, inconsistent figures, slow reporting, and limited historical analysis.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 3: Project mission (1.5 min)

Integrate sources; clean data; build dimensional analytics; demonstrate dashboards, quality controls, security, and recovery.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 4: Solution overview (1.5 min)

Source extracts → staging → pandas ETL → MariaDB dimensional warehouse → SQL and Streamlit reporting.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 5: Sources and lineage (1.5 min)

Transactions CSV plus catalog/student master; digital Excel workbook; room booking CSV. The records are generated synthetic examples.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 6: Architecture (1.5 min)

Bottom-up Kimball-style model with four logical tiers; MariaDB on XAMPP; batch load preserves historical facts.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 7: Fact constellation (2 min)

Three grains: checkout event, digital source row, room reservation. Shared date and department; separate service dimensions.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 8: ETL lifecycle (2 min)

Extract and stage; parse source dates; standardize labels; validate types/ranges; load dimensions then facts; record run/errors.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 9: Data quality (2 min)

Resolve label variants; remove duplicates; validate IDs/counts/durations; preserve valid NULLs; map walk-ins to UNKNOWN.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 10: Latest warehouse state (1.5 min)

Current facts: 8979 loans, 5908 digital rows, 7811 bookings. The latest metrics file records 0 new rows loaded; check etl_run_log for full versus incremental history.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 11: Analytics and OLAP (2 min)

16 labeled SQL sections cover ranking, trends, drill-down, roll-up, slice, dice, pivot, correlation, anomaly checks, and trend extrapolation.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 12: Executive view (1.5 min)

Monthly KPIs and multiyear trends. Emphasize that loans, downloads, and bookings measure different types of activity.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 13: Department view (1.5 min)

Compare departments for one month and inspect the digital resource-type pivot.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 14: Operations view (1.5 min)

Inspect time-slot, weekday, room, purpose, capacity, features, and booked hours.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 15: Sample findings (1.5 min)

Generated data ranks Computer Science first at 16,444 combined uses; R101 has 1,306 bookings. Descriptive results do not prove causation.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 16: Privacy and access (2 min)

Reporting roles, aggregate views, department mapping, and pseudonymous references are provided. Protect natural student IDs and use least privilege.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 17: Recovery and scale (1.5 min)

Timestamped backups, isolated restore verification, retention, and future scheduling/monitoring options. A restore test still needs evidence.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.

## Slide 18: Live demo and close (2 min)

Open localhost:8501, demonstrate the month filter and three views, then show ETL logs. Finish with limitations and team decisions.

Presenter cue: connect this point to the live artifact; do not claim production controls or real institutional findings.
