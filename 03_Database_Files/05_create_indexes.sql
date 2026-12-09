-- 05_create_indexes.sql
-- Primary/foreign keys already create indexes on most join columns (InnoDB).
-- These add composite indexes for the common OLAP access paths.
USE library_dw;

-- time-series and drill-down: filter/group by date first
CREATE INDEX ix_loans_checkout_dept   ON fact_book_loans (checkout_date_key, department_key);
CREATE INDEX ix_loans_resource        ON fact_book_loans (resource_key);          -- top-10 books
CREATE INDEX ix_dl_date_dept          ON fact_digital_downloads (date_key, department_key);
CREATE INDEX ix_dl_resource           ON fact_digital_downloads (resource_key);    -- top journals
CREATE INDEX ix_room_date_slot        ON fact_room_bookings (date_key, time_slot_key);  -- peak times
CREATE INDEX ix_room_room_date        ON fact_room_bookings (room_key, date_key);       -- room popularity
-- dimension lookups used by ETL and department-head views
CREATE INDEX ix_student_dept          ON dim_student (department_key, student_level);
CREATE INDEX ix_date_year_month       ON dim_date (year_num, month_num);
