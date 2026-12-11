-- MariaDB/MySQL reporting roles and privacy-preserving views.
-- Run as a DBA against the existing library_dw schema. Does not create users
-- or set passwords; create named accounts and assign departments per README.
USE library_dw;

CREATE TABLE IF NOT EXISTS sec_department_access (
  db_username VARCHAR(80) NOT NULL PRIMARY KEY,
  department_key INT NOT NULL,
  granted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_sec_department_access_department
    FOREIGN KEY (department_key) REFERENCES dim_department(department_key)
);

-- Application identity map. Each MariaDB login is authenticated by MariaDB;
-- this table only assigns its dashboard role and optional department.
CREATE TABLE IF NOT EXISTS sec_dashboard_access (
  db_username VARCHAR(80) NOT NULL PRIMARY KEY,
  account_type ENUM('admin','department') NOT NULL,
  department_key INT NULL,
  CONSTRAINT fk_sec_dashboard_access_department
    FOREIGN KEY (department_key) REFERENCES dim_department(department_key)
);

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_dashboard_identity AS
SELECT a.db_username,a.account_type,a.department_key,dp.department_name
FROM sec_dashboard_access a
LEFT JOIN dim_department dp ON dp.department_key=a.department_key
WHERE a.db_username=SUBSTRING_INDEX(USER(),'@',1);

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_analyst_monthly_department_usage AS
SELECT dp.department_key, dp.department_name, d.yyyy_mm,
       COALESCE(l.loans,0) loans, COALESCE(g.downloads,0) downloads,
       COALESCE(r.bookings,0) bookings
FROM dim_department dp
CROSS JOIN (SELECT DISTINCT yyyy_mm FROM dim_date) d
LEFT JOIN (
  SELECT f.department_key, dd.yyyy_mm, SUM(f.loan_count) loans
  FROM fact_book_loans f JOIN dim_date dd ON dd.date_key=f.checkout_date_key
  GROUP BY f.department_key,dd.yyyy_mm
) l ON l.department_key=dp.department_key AND l.yyyy_mm=d.yyyy_mm
LEFT JOIN (
  SELECT f.department_key, dd.yyyy_mm, SUM(f.download_count) downloads
  FROM fact_digital_downloads f JOIN dim_date dd ON dd.date_key=f.date_key
  GROUP BY f.department_key,dd.yyyy_mm
) g ON g.department_key=dp.department_key AND g.yyyy_mm=d.yyyy_mm
LEFT JOIN (
  SELECT f.department_key, dd.yyyy_mm, SUM(f.booking_count) bookings
  FROM fact_room_bookings f JOIN dim_date dd ON dd.date_key=f.date_key
  GROUP BY f.department_key,dd.yyyy_mm
) r ON r.department_key=dp.department_key AND r.yyyy_mm=d.yyyy_mm;

-- Daily grain supports date-range filtering and day/week/month/quarter/year
-- drill-down without exposing student or source-row identifiers.
CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_analyst_daily_department_usage AS
SELECT dp.department_key,dp.department_name,d.full_date,
       SUM(x.loans) loans,SUM(x.downloads) downloads,SUM(x.bookings) bookings
FROM (
  SELECT checkout_date_key date_key,department_key,SUM(loan_count) loans,0 downloads,0 bookings
  FROM fact_book_loans GROUP BY checkout_date_key,department_key
  UNION ALL
  SELECT date_key,department_key,0,SUM(download_count),0
  FROM fact_digital_downloads GROUP BY date_key,department_key
  UNION ALL
  SELECT date_key,department_key,0,0,SUM(booking_count)
  FROM fact_room_bookings GROUP BY date_key,department_key
) x
JOIN dim_date d ON d.date_key=x.date_key
JOIN dim_department dp ON dp.department_key=x.department_key
GROUP BY dp.department_key,dp.department_name,d.full_date;

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_analyst_digital_resource_usage AS
SELECT dp.department_key,dp.department_name,d.yyyy_mm,r.resource_type,
       SUM(f.download_count) downloads
FROM fact_digital_downloads f
JOIN dim_date d ON d.date_key=f.date_key
JOIN dim_department dp ON dp.department_key=f.department_key
JOIN dim_resource r ON r.resource_key=f.resource_key
GROUP BY dp.department_key,dp.department_name,d.yyyy_mm,r.resource_type;

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_analyst_resource_activity_daily AS
SELECT dp.department_key,dp.department_name,d.full_date,r.resource_type,r.title,
       r.book_category,SUM(x.loans) loans,SUM(x.downloads) downloads
FROM (
  SELECT checkout_date_key date_key,department_key,resource_key,SUM(loan_count) loans,0 downloads
  FROM fact_book_loans GROUP BY checkout_date_key,department_key,resource_key
  UNION ALL
  SELECT date_key,department_key,resource_key,0,SUM(download_count)
  FROM fact_digital_downloads GROUP BY date_key,department_key,resource_key
) x
JOIN dim_date d ON d.date_key=x.date_key
JOIN dim_department dp ON dp.department_key=x.department_key
JOIN dim_resource r ON r.resource_key=x.resource_key
GROUP BY dp.department_key,dp.department_name,d.full_date,r.resource_type,r.title,r.book_category;

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_analyst_loan_efficiency_daily AS
SELECT dp.department_key,dp.department_name,d.full_date,r.book_category,
       SUM(f.loan_duration_days) duration_days_total,COUNT(f.loan_duration_days) returned_loans
FROM fact_book_loans f
JOIN dim_date d ON d.date_key=f.checkout_date_key
JOIN dim_department dp ON dp.department_key=f.department_key
JOIN dim_resource r ON r.resource_key=f.resource_key
WHERE f.loan_duration_days IS NOT NULL
GROUP BY dp.department_key,dp.department_name,d.full_date,r.book_category;

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_analyst_student_level_daily AS
SELECT dp.department_key,dp.department_name,d.full_date,x.student_group,
       SUM(x.loans) loans,SUM(x.downloads) downloads,SUM(x.bookings) bookings
FROM (
  SELECT f.checkout_date_key date_key,f.department_key,s.student_level student_group,
         SUM(f.loan_count) loans,0 downloads,0 bookings
  FROM fact_book_loans f JOIN dim_student s ON s.student_key=f.student_key
  WHERE s.student_level IN ('Undergraduate','Graduate')
  GROUP BY f.checkout_date_key,f.department_key,s.student_level
  UNION ALL
  SELECT f.date_key,f.department_key,u.user_group,0,SUM(f.download_count),0
  FROM fact_digital_downloads f JOIN dim_user_type u ON u.user_type_key=f.user_type_key
  WHERE u.user_group IN ('Undergraduate','Graduate')
  GROUP BY f.date_key,f.department_key,u.user_group
  UNION ALL
  SELECT f.date_key,f.department_key,s.student_level,0,0,SUM(f.booking_count)
  FROM fact_room_bookings f JOIN dim_student s ON s.student_key=f.student_key
  WHERE s.student_level IN ('Undergraduate','Graduate')
  GROUP BY f.date_key,f.department_key,s.student_level
) x
JOIN dim_date d ON d.date_key=x.date_key
JOIN dim_department dp ON dp.department_key=x.department_key
GROUP BY dp.department_key,dp.department_name,d.full_date,x.student_group;

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_analyst_room_operations AS
SELECT dp.department_key,dp.department_name,d.full_date,d.yyyy_mm,d.day_name,t.slot_label,rm.room_number,
       rm.capacity,rm.has_projector,rm.has_whiteboard,f.purpose,
       SUM(f.booking_count) bookings,SUM(f.duration_hours) booked_hours
FROM fact_room_bookings f
JOIN dim_date d ON d.date_key=f.date_key
JOIN dim_time_slot t ON t.time_slot_key=f.time_slot_key
JOIN dim_room rm ON rm.room_key=f.room_key
JOIN dim_department dp ON dp.department_key=f.department_key
GROUP BY dp.department_key,dp.department_name,d.full_date,d.yyyy_mm,d.day_name,t.slot_label,rm.room_number,
         rm.capacity,rm.has_projector,rm.has_whiteboard,f.purpose;

-- Student identifiers are omitted. This is pseudonymous, not a guarantee
-- against re-identification when combined with external information.
CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_masked_students AS
SELECT s.student_key,CONCAT('STUDENT-',LPAD(s.student_key,6,'0')) masked_student_ref,
       dp.department_name,s.student_level,s.enrollment_year
FROM dim_student s JOIN dim_department dp ON dp.department_key=s.department_key;

-- The caller's authenticated database username selects its department map.
CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_department_monthly_usage AS
SELECT u.department_name,u.yyyy_mm,u.loans,u.downloads,u.bookings
FROM v_analyst_monthly_department_usage u
JOIN sec_department_access a ON a.department_key=u.department_key
WHERE a.db_username=SUBSTRING_INDEX(USER(),'@',1);

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_department_daily_usage AS
SELECT u.department_name,u.full_date,u.loans,u.downloads,u.bookings
FROM v_analyst_daily_department_usage u
JOIN sec_department_access a ON a.department_key=u.department_key
WHERE a.db_username=SUBSTRING_INDEX(USER(),'@',1);

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_department_digital_usage AS
SELECT u.department_name,u.yyyy_mm,u.resource_type,u.downloads
FROM v_analyst_digital_resource_usage u
JOIN sec_department_access a ON a.department_key=u.department_key
WHERE a.db_username=SUBSTRING_INDEX(USER(),'@',1);

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_department_resource_activity_daily AS
SELECT u.department_name,u.full_date,u.resource_type,u.title,u.book_category,u.loans,u.downloads
FROM v_analyst_resource_activity_daily u
JOIN sec_department_access a ON a.department_key=u.department_key
WHERE a.db_username=SUBSTRING_INDEX(USER(),'@',1);

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_department_loan_efficiency_daily AS
SELECT u.department_name,u.full_date,u.book_category,u.duration_days_total,u.returned_loans
FROM v_analyst_loan_efficiency_daily u
JOIN sec_department_access a ON a.department_key=u.department_key
WHERE a.db_username=SUBSTRING_INDEX(USER(),'@',1);

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_department_student_level_daily AS
SELECT u.department_name,u.full_date,u.student_group,u.loans,u.downloads,u.bookings
FROM v_analyst_student_level_daily u
JOIN sec_department_access a ON a.department_key=u.department_key
WHERE a.db_username=SUBSTRING_INDEX(USER(),'@',1);

CREATE OR REPLACE SQL SECURITY DEFINER VIEW v_department_room_operations AS
SELECT o.department_key,o.department_name,o.full_date,o.yyyy_mm,o.day_name,o.slot_label,o.room_number,o.capacity,
       o.has_projector,o.has_whiteboard,o.purpose,o.bookings,o.booked_hours
FROM v_analyst_room_operations o
JOIN sec_department_access a ON a.department_key=o.department_key
WHERE a.db_username=SUBSTRING_INDEX(USER(),'@',1);

CREATE ROLE IF NOT EXISTS library_analyst;
CREATE ROLE IF NOT EXISTS library_department_head;
GRANT SELECT ON library_dw.v_analyst_monthly_department_usage TO library_analyst;
GRANT SELECT ON library_dw.v_analyst_daily_department_usage TO library_analyst;
GRANT SELECT ON library_dw.v_analyst_digital_resource_usage TO library_analyst;
GRANT SELECT ON library_dw.v_analyst_resource_activity_daily TO library_analyst;
GRANT SELECT ON library_dw.v_analyst_loan_efficiency_daily TO library_analyst;
GRANT SELECT ON library_dw.v_analyst_student_level_daily TO library_analyst;
GRANT SELECT ON library_dw.v_analyst_room_operations TO library_analyst;
GRANT SELECT ON library_dw.v_masked_students TO library_analyst;
GRANT SELECT ON library_dw.v_dashboard_identity TO library_analyst;
GRANT SELECT ON library_dw.v_department_monthly_usage TO library_department_head;
GRANT SELECT ON library_dw.v_department_daily_usage TO library_department_head;
GRANT SELECT ON library_dw.v_department_digital_usage TO library_department_head;
GRANT SELECT ON library_dw.v_department_resource_activity_daily TO library_department_head;
GRANT SELECT ON library_dw.v_department_loan_efficiency_daily TO library_department_head;
GRANT SELECT ON library_dw.v_department_student_level_daily TO library_department_head;
GRANT SELECT ON library_dw.v_department_room_operations TO library_department_head;
GRANT SELECT ON library_dw.v_dashboard_identity TO library_department_head;

-- Example account provisioning (run manually and replace secure passwords):
-- CREATE USER 'analyst1'@'localhost' IDENTIFIED BY '<strong-secret>';
-- GRANT library_analyst TO 'analyst1'@'localhost';
-- SET DEFAULT ROLE library_analyst FOR 'analyst1'@'localhost';
-- CREATE USER 'head_cs'@'localhost' IDENTIFIED BY '<strong-secret>';
-- GRANT library_department_head TO 'head_cs'@'localhost';
-- SET DEFAULT ROLE library_department_head FOR 'head_cs'@'localhost';
-- INSERT INTO sec_department_access(db_username,department_key)
-- SELECT 'head_cs',department_key FROM dim_department
-- WHERE department_name='Computer Science';
