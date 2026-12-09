# OLAP operations walkthrough

The examples run against `library_dw` after ETL. The project reports library activity rather than revenue because its inputs contain no revenue measure.

| Operation | Example in `business_queries.sql` | Demonstration |
|---|---|---|
| Drill-down | Q6: year, quarter, month, day | Start at annual loan volume, then run each finer time grain to inspect detail. |
| Roll-up | Q7: daily, ISO week, month bookings | Aggregate reservations into weeks and months; compare with daily detail. |
| Slice | Q8: 2024-Q1 | Fix the time dimension to the first quarter of 2024 and compare service measures. |
| Dice | Q9: Engineering, March 2024, e-book/journal | Apply department, month, and resource-type filters together. |
| Pivot | Q10: resource type by department | Compare download measures in a department-by-type matrix. |

The sample dataset contains activity from 2023–2024. In Q9, use the Engineering department and March 2024 predicates; the result isolates digital use for one unit and period. The dashboard provides interactive month filtering, a department/resource pivot, and weekday/room operations comparisons. It is not a free-form OLAP cube.

For the live presentation, run each section in a SQL client and capture screenshots of the query and results. Keep the query label visible and identify the sample data as synthetic. This explanation document does not claim to contain live SQL-client screenshots.
