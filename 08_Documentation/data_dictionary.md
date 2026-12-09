# Data dictionary summary

The SQL DDL in `03_Database_Files` defines all columns, constraints, and indexes. This summary describes the warehouse table roles and grain.

## Fact tables

| Table | Grain | Main measures |
|---|---|---|
| `fact_book_loans` | One accepted book checkout transaction | `loan_count`, `loan_duration_days`, return status |
| `fact_digital_downloads` | One source row per date/resource/user type/department | `download_count`, optional `duration_minutes` |
| `fact_room_bookings` | One accepted room reservation | `booking_count`, `duration_hours`, walk-in status |

## Dimensions

| Table | Description |
|---|---|
| `dim_date` | Calendar attributes: day, week, month, quarter, year, academic term |
| `dim_department` | Standard department labels shared by services |
| `dim_department_alias` | Raw department/faculty spellings mapped to standard department keys |
| `dim_student` | Student surrogate key, sensitive natural ID, department, level, enrollment year |
| `dim_resource` | Physical/digital resource type, title, ISBN, category |
| `dim_user_type` | Digital audience type and group |
| `dim_room` | Standard room number, floor, capacity, equipment flags |
| `dim_time_slot` | Standard slot label, period, optional start/end times, exactness flag |

## ETL and operations

`stg_book_transactions`, `stg_digital_usage`, `stg_room_bookings`, `stg_student_master`, and `stg_books_catalog` hold raw input fields before transformation. `etl_run_log` records ETL run status and totals; `etl_error_log` stores rejected, fixed, and flagged source rows. `sec_department_access` maps a database username to its permitted department for the department-head reporting views.

## Key rules

- Dimension surrogate keys (`*_key`) are warehouse joins; source transaction and booking IDs preserve lineage.
- `dim_date.date_key` is YYYYMMDD and links to event date roles.
- A NULL return date/duration is meaningful and is not replaced with an invented value.
- `UNKNOWN` department/student members preserve records whose source identity is missing or unmatched.
- `download_count`, `loan_count`, and `booking_count` have different business meanings and should be reported separately.
