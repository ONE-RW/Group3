# Data quality report — current ETL metrics

The JSON metrics file reflects the latest ETL invocation. The database run log distinguishes FULL from INCREMENTAL runs. In the current workspace the latest invocation was incremental and loaded zero new rows; the existing fact tables remain populated.

## Latest invocation and warehouse totals

| Measure | Count |
|---|---:|
| Rows extracted on latest invocation | 23,046 |
| New fact rows loaded on latest invocation | 0 |
| Rejected rows reported on latest invocation | 348 |
| Current loan fact rows | 8,979 |
| Current digital fact rows | 5,908 |
| Current room booking fact rows | 7,811 |
| Duplicate transaction IDs in warehouse | 0 |
| Duplicate booking IDs in warehouse | 0 |
| Orphan loan-to-student references | 0 |

## Raw-source observations

| Source | Rows | Duplicate IDs/rows | Distinct dirty labels | Non-ISO dates |
|---|---:|---:|---:|---:|
| Books | 9,135 | 90 IDs | 24 departments | 5,207 |
| Digital | 5,944 | 30 rows | 10 resource types | 4,086 |
| Bookings | 7,967 | 78 IDs | 30 room labels | 3,953 |

## Error summary from latest invocation

| Source | Rule | Severity | Rows |
|---|---|---|---:|
| book_transactions | exact_duplicate_transaction_id | REJECTED | 90 |
| book_transactions | logical_duplicate | REJECTED | 66 |
| book_transactions | missing_department_filled_from_master | FIXED | 283 |
| book_transactions | return_before_checkout_or_implausible | FLAGGED | 32 |
| digital_usage | exact_duplicate_row | REJECTED | 30 |
| digital_usage | invalid_download_count | REJECTED | 6 |
| room_bookings | exact_duplicate_booking_id | REJECTED | 78 |
| room_bookings | invalid_duration_hours | REJECTED | 8 |
| room_bookings | near_duplicate_booking | REJECTED | 70 |
| room_bookings | possible_double_booking | FLAGGED | 8 |

Dates, labels, duplicates, numeric ranges, null returns/durations, and walk-in bookings are handled by the rules in `transformation_rules.md`. Rejected counts are per invocation: incremental runs re-read the same source files and can report the same rejected rows again. Inputs are synthetic. See `etl_metrics.json`, `error_log_sample.txt`, and `etl_run_log` for the detailed record.
