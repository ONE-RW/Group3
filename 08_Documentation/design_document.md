# University Library Analytics: design document

## Purpose and architecture

The warehouse consolidates library loans, digital-resource activity, and study-room bookings for analysis. It follows a bottom-up dimensional approach: source extracts are staged as text; Python/pandas validates and standardizes them; dimensions and facts support reports. The logical deployment has source systems, a staging/ETL tier, a MySQL warehouse, and a reporting/dashboard tier.

## Dimensional model

The model is a fact constellation (galaxy) with three facts at distinct grains:

- `fact_book_loans`: one row per accepted checkout transaction.
- `fact_digital_downloads`: one source row per resource, user type, faculty, and date.
- `fact_room_bookings`: one row per accepted booking.

Shared dimensions include date and department; student, resource, and service-specific dimensions provide context. Integer surrogate keys link facts to dimensions; source transaction/booking identifiers retain lineage. The separate facts avoid mixing incompatible measures and grains. `dim_date` supports year, quarter, month, week, and day grouping.

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_BOOK_LOANS : checkout_date
    DIM_DATE ||--o{ FACT_DIGITAL_DOWNLOADS : activity_date
    DIM_DATE ||--o{ FACT_ROOM_BOOKINGS : booking_date
    DIM_DEPARTMENT ||--o{ FACT_BOOK_LOANS : department
    DIM_DEPARTMENT ||--o{ FACT_DIGITAL_DOWNLOADS : department
    DIM_DEPARTMENT ||--o{ FACT_ROOM_BOOKINGS : department
    DIM_STUDENT ||--o{ FACT_BOOK_LOANS : borrower
    DIM_STUDENT ||--o{ FACT_ROOM_BOOKINGS : requester
    DIM_RESOURCE ||--o{ FACT_BOOK_LOANS : resource
    DIM_RESOURCE ||--o{ FACT_DIGITAL_DOWNLOADS : resource
    DIM_USER_TYPE ||--o{ FACT_DIGITAL_DOWNLOADS : category
    DIM_ROOM ||--o{ FACT_ROOM_BOOKINGS : room
    DIM_TIME_SLOT ||--o{ FACT_ROOM_BOOKINGS : slot
```

## ETL flow

CSV/XLSX files → raw staging tables → date/name/type validation and deduplication in pandas → dimensions → facts → run/error logs and metrics. Full mode reloads facts; incremental mode identifies new source events. Failed runs are marked in `etl_run_log`; inspect staging and error details before retrying.

## Data quality and controls

See `04_ETL_Files/transformation_rules.md` and `data_quality_report.md`. Invalid keys, dates, counts, resource types, room references, and durations are rejected or flagged according to those rules. Missing returns remain NULL; missing booking students map to the `UNKNOWN` member. The report contains example metrics and should be regenerated after running the current ETL.

## Scalability and recovery

Indexes cover date/dept, resource, room/date, and student/dept access paths. Larger deployments can add date-based partitioning, scheduled incremental ingestion, monitored orchestration, and replicas after workload testing. Backup and restore steps are documented in `07_Security_Documentation/backup_recovery_plan.md`; they have not been exercised here.

## Model diagrams

See `schema_diagram.mmd` and `etl_flow.mmd` alongside this document. SQL DDL is in `03_Database_Files`.
