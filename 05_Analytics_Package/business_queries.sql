-- business_queries.sql  |  University Library Analytics warehouse (MySQL 8 / MariaDB 10.5+)
-- Each query is labelled with the brief's business-question number.
USE library_dw;

-- ======================================================================
-- LEVEL 1: BASIC REPORTING
-- ======================================================================

-- Q1. Monthly usage trends: physical loans vs digital downloads vs room bookings (MoM change)
WITH monthly AS (
  SELECT d.yyyy_mm,
         SUM(x.loans) loans, SUM(x.downloads) downloads, SUM(x.bookings) bookings
  FROM (
    SELECT checkout_date_key date_key, loan_count loans, 0 downloads, 0 bookings FROM fact_book_loans
    UNION ALL SELECT date_key, 0, download_count, 0 FROM fact_digital_downloads
    UNION ALL SELECT date_key, 0, 0, booking_count FROM fact_room_bookings
  ) x JOIN dim_date d ON d.date_key = x.date_key
  GROUP BY d.yyyy_mm
)
SELECT yyyy_mm, loans, downloads, bookings,
       ROUND(100*(loans     - LAG(loans)     OVER w) / NULLIF(LAG(loans)     OVER w,0),1) AS loans_mom_pct,
       ROUND(100*(downloads - LAG(downloads) OVER w) / NULLIF(LAG(downloads) OVER w,0),1) AS downloads_mom_pct,
       ROUND(100*(bookings  - LAG(bookings)  OVER w) / NULLIF(LAG(bookings)  OVER w,0),1) AS bookings_mom_pct
FROM monthly WINDOW w AS (ORDER BY yyyy_mm)
ORDER BY yyyy_mm;

-- Q2. Departments ranked by total library usage (loans + downloads + room bookings)
--     'Unknown' (walk-ins) is shown but excluded from the ranking.
SELECT RANK() OVER (ORDER BY total_usage DESC) AS usage_rank, department_name,
       loans, downloads, bookings, total_usage
FROM (
  SELECT dp.department_name,
         COALESCE(l.n,0) loans, COALESCE(g.n,0) downloads, COALESCE(r.n,0) bookings,
         COALESCE(l.n,0)+COALESCE(g.n,0)+COALESCE(r.n,0) total_usage
  FROM dim_department dp
  LEFT JOIN (SELECT department_key, SUM(loan_count) n FROM fact_book_loans GROUP BY 1) l ON l.department_key=dp.department_key
  LEFT JOIN (SELECT department_key, SUM(download_count) n FROM fact_digital_downloads GROUP BY 1) g ON g.department_key=dp.department_key
  LEFT JOIN (SELECT department_key, SUM(booking_count) n FROM fact_room_bookings GROUP BY 1) r ON r.department_key=dp.department_key
  WHERE dp.department_name <> 'Unknown'
) t ORDER BY usage_rank;

-- Q3a. Peak times for study rooms: bookings by weekday and day period
SELECT d.day_of_week, d.day_name, t.day_period, COUNT(*) bookings, SUM(f.duration_hours) booked_hours
FROM fact_room_bookings f
JOIN dim_date d ON d.date_key=f.date_key
JOIN dim_time_slot t ON t.time_slot_key=f.time_slot_key
GROUP BY d.day_of_week, d.day_name, t.day_period
ORDER BY bookings DESC;

-- Q3b. Peak hours: only bookings with an exact 2-hour slot
SELECT t.slot_label, COUNT(*) bookings, ROUND(100*COUNT(*)/SUM(COUNT(*)) OVER (),1) pct
FROM fact_room_bookings f JOIN dim_time_slot t ON t.time_slot_key=f.time_slot_key
WHERE t.is_exact=1 GROUP BY t.slot_label ORDER BY bookings DESC;

-- Q4a. Top 10 borrowed books
SELECT r.title, r.book_category, SUM(f.loan_count) times_borrowed
FROM fact_book_loans f JOIN dim_resource r ON r.resource_key=f.resource_key
GROUP BY r.resource_key, r.title, r.book_category ORDER BY times_borrowed DESC LIMIT 10;

-- Q4b. Top 10 downloaded journals
SELECT r.title, SUM(f.download_count) downloads
FROM fact_digital_downloads f JOIN dim_resource r ON r.resource_key=f.resource_key
WHERE r.resource_type='Journal'
GROUP BY r.resource_key, r.title ORDER BY downloads DESC LIMIT 10;

-- Q5. Efficiency: average loan duration by department and book category (returned loans only)
SELECT dp.department_name, r.book_category,
       COUNT(*) returned_loans, ROUND(AVG(f.loan_duration_days),1) avg_days,
       MIN(f.loan_duration_days) min_days, MAX(f.loan_duration_days) max_days
FROM fact_book_loans f
JOIN dim_department dp ON dp.department_key=f.department_key
JOIN dim_resource r ON r.resource_key=f.resource_key
WHERE f.is_returned=1
GROUP BY dp.department_name, r.book_category
ORDER BY dp.department_name, r.book_category;

-- ======================================================================
-- LEVEL 2: OLAP OPERATIONS
-- ======================================================================

-- Q6. DRILL-DOWN (Year -> Quarter -> Month -> Day) on total usage events.
-- (The brief says "revenue"; a library has no revenue, so usage is the measure.)
-- 6a. Year
SELECT d.year_num, COUNT(*) loans FROM fact_book_loans f
JOIN dim_date d ON d.date_key=f.checkout_date_key GROUP BY d.year_num ORDER BY 1;
-- 6b. Quarter within 2024
SELECT d.year_quarter, COUNT(*) loans FROM fact_book_loans f
JOIN dim_date d ON d.date_key=f.checkout_date_key WHERE d.year_num=2024 GROUP BY d.year_quarter ORDER BY 1;
-- 6c. Month within 2024-Q1
SELECT d.yyyy_mm, COUNT(*) loans FROM fact_book_loans f
JOIN dim_date d ON d.date_key=f.checkout_date_key WHERE d.year_quarter='2024-Q1' GROUP BY d.yyyy_mm ORDER BY 1;
-- 6d. Day within 2024-03
SELECT d.full_date, d.day_name, COUNT(*) loans FROM fact_book_loans f
JOIN dim_date d ON d.date_key=f.checkout_date_key WHERE d.yyyy_mm='2024-03' GROUP BY d.full_date, d.day_name ORDER BY 1;
-- 6e. All levels in ONE query with subtotals (WITH ROLLUP)
SELECT d.year_num, d.year_quarter, d.yyyy_mm, COUNT(*) loans
FROM fact_book_loans f JOIN dim_date d ON d.date_key=f.checkout_date_key
WHERE d.year_num=2024 GROUP BY d.year_num, d.year_quarter, d.yyyy_mm WITH ROLLUP;

-- Q7. ROLL-UP: daily room bookings -> weekly -> monthly
-- daily
SELECT d.full_date, COUNT(*) bookings FROM fact_room_bookings f
JOIN dim_date d ON d.date_key=f.date_key WHERE d.yyyy_mm='2024-03' GROUP BY d.full_date ORDER BY 1;
-- weekly
SELECT d.iso_year_week, MIN(d.full_date) week_start, COUNT(*) bookings, SUM(f.duration_hours) hours
FROM fact_room_bookings f JOIN dim_date d ON d.date_key=f.date_key
WHERE d.year_num=2024 GROUP BY d.iso_year_week ORDER BY 1;
-- monthly
SELECT d.yyyy_mm, COUNT(*) bookings, SUM(f.duration_hours) hours
FROM fact_room_bookings f JOIN dim_date d ON d.date_key=f.date_key GROUP BY d.yyyy_mm ORDER BY 1;

-- Q8. SLICE: fix one dimension value (time = 2024-Q1), show usage by service
SELECT 'Book loans' service, COUNT(*) volume FROM fact_book_loans f JOIN dim_date d ON d.date_key=f.checkout_date_key WHERE d.year_quarter='2024-Q1'
UNION ALL SELECT 'Digital downloads', SUM(download_count) FROM fact_digital_downloads f JOIN dim_date d ON d.date_key=f.date_key WHERE d.year_quarter='2024-Q1'
UNION ALL SELECT 'Room bookings', COUNT(*) FROM fact_room_bookings f JOIN dim_date d ON d.date_key=f.date_key WHERE d.year_quarter='2024-Q1';

-- Q9. DICE: Engineering AND March 2024 AND (E-book, Journal) by resource type and user type
SELECT r.resource_type, u.user_type, SUM(f.download_count) downloads
FROM fact_digital_downloads f
JOIN dim_date d ON d.date_key=f.date_key
JOIN dim_department dp ON dp.department_key=f.department_key
JOIN dim_resource r ON r.resource_key=f.resource_key
JOIN dim_user_type u ON u.user_type_key=f.user_type_key
WHERE dp.department_name='Engineering' AND d.yyyy_mm='2024-03' AND r.resource_type IN ('E-book','Journal')
GROUP BY r.resource_type, u.user_type ORDER BY r.resource_type, downloads DESC;

-- Q10. PIVOT: resource type (columns) x department (rows). Book = loans; digital types = downloads.
SELECT dp.department_name,
  SUM(CASE WHEN x.rt='Book'    THEN x.v END) AS books_loaned,
  SUM(CASE WHEN x.rt='E-book'  THEN x.v END) AS ebook_downloads,
  SUM(CASE WHEN x.rt='Journal' THEN x.v END) AS journal_downloads,
  SUM(CASE WHEN x.rt='Article' THEN x.v END) AS article_downloads,
  SUM(x.v) AS total
FROM (
  SELECT f.department_key, 'Book' rt, f.loan_count v FROM fact_book_loans f
  UNION ALL
  SELECT g.department_key, r.resource_type, g.download_count FROM fact_digital_downloads g
    JOIN dim_resource r ON r.resource_key=g.resource_key
) x JOIN dim_department dp ON dp.department_key=x.department_key
WHERE dp.department_name<>'Unknown'
GROUP BY dp.department_name ORDER BY total DESC;

-- ======================================================================
-- ADDITIONAL REPORTING (supports the committee questions)
-- ======================================================================

-- Q11. Are digital resources replacing physical books? Quarterly digital share of (loans + downloads)
SELECT q.year_quarter, q.loans, q.downloads,
       ROUND(100*q.downloads/(q.loans+q.downloads),1) AS digital_share_pct
FROM (
  SELECT d.year_quarter,
    (SELECT COUNT(*) FROM fact_book_loans f JOIN dim_date x ON x.date_key=f.checkout_date_key WHERE x.year_quarter=d.year_quarter) loans,
    (SELECT SUM(download_count) FROM fact_digital_downloads f JOIN dim_date x ON x.date_key=f.date_key WHERE x.year_quarter=d.year_quarter) downloads
  FROM (SELECT DISTINCT year_quarter, year_num FROM dim_date WHERE year_num IN (2023,2024)) d
) q ORDER BY q.year_quarter;

-- Q12. Undergraduate vs Graduate usage patterns
SELECT s.student_level, COUNT(DISTINCT s.student_key) students, COUNT(*) loans,
       ROUND(COUNT(*)/COUNT(DISTINCT s.student_key),1) loans_per_student,
       ROUND(AVG(f.loan_duration_days),1) avg_loan_days
FROM fact_book_loans f JOIN dim_student s ON s.student_key=f.student_key
WHERE s.student_level<>'Unknown' GROUP BY s.student_level;
SELECT u.user_group, r.resource_type, SUM(f.download_count) downloads, ROUND(AVG(f.duration_minutes),0) avg_minutes
FROM fact_digital_downloads f JOIN dim_user_type u ON u.user_type_key=f.user_type_key
JOIN dim_resource r ON r.resource_key=f.resource_key
GROUP BY u.user_group, r.resource_type ORDER BY u.user_group, downloads DESC;
SELECT s.student_level, f.purpose, COUNT(*) bookings, ROUND(AVG(f.duration_hours),2) avg_hours
FROM fact_room_bookings f JOIN dim_student s ON s.student_key=f.student_key
WHERE s.student_level<>'Unknown' GROUP BY s.student_level, f.purpose ORDER BY s.student_level, bookings DESC;

-- Q13. Which study rooms are most popular and why? (bookings vs. room features)
SELECT rm.room_number, rm.capacity, rm.has_projector, rm.has_whiteboard,
       COUNT(*) bookings, SUM(f.duration_hours) booked_hours,
       ROUND(100*COUNT(*)/SUM(COUNT(*)) OVER (),1) pct_of_all,
       SUM(f.purpose='Group Project') group_projects
FROM fact_room_bookings f JOIN dim_room rm ON rm.room_key=f.room_key
GROUP BY rm.room_key, rm.room_number, rm.capacity, rm.has_projector, rm.has_whiteboard
ORDER BY bookings DESC;

-- ======================================================================
-- LEVEL 3: ADVANCED ANALYTICS (BONUS)
-- ======================================================================

-- Q14. Correlation: department-month loans vs department-month downloads (Pearson r)
-- (Digital data has no StudentID, so the finest link available is department + month.)
WITH dm AS (
  SELECT l.department_key, l.yyyy_mm, l.loans, g.downloads FROM
   (SELECT f.department_key, d.yyyy_mm, COUNT(*) loans FROM fact_book_loans f JOIN dim_date d ON d.date_key=f.checkout_date_key GROUP BY 1,2) l
   JOIN (SELECT f.department_key, d.yyyy_mm, SUM(download_count) downloads FROM fact_digital_downloads f JOIN dim_date d ON d.date_key=f.date_key GROUP BY 1,2) g
     ON g.department_key=l.department_key AND g.yyyy_mm=l.yyyy_mm
)
SELECT COUNT(*) n,
  ROUND( (COUNT(*)*SUM(loans*downloads) - SUM(loans)*SUM(downloads)) /
         SQRT( (COUNT(*)*SUM(loans*loans) - POW(SUM(loans),2)) * (COUNT(*)*SUM(downloads*downloads) - POW(SUM(downloads),2)) ), 3) AS pearson_r
FROM dm;

-- Q15. Anomaly detection: weeks where downloads fall below 50% of the trailing 4-week average
WITH wk AS (
  SELECT d.iso_year_week, MIN(d.full_date) week_start, SUM(f.download_count) downloads
  FROM fact_digital_downloads f JOIN dim_date d ON d.date_key=f.date_key GROUP BY d.iso_year_week
), x AS (
  SELECT *, AVG(downloads) OVER (ORDER BY iso_year_week ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING) trailing_avg FROM wk
)
SELECT iso_year_week, week_start, downloads, ROUND(trailing_avg,0) trailing_avg,
       ROUND(100*downloads/trailing_avg,0) pct_of_trailing
FROM x WHERE trailing_avg IS NOT NULL AND downloads < 0.5*trailing_avg ORDER BY week_start;

-- Q15b. Same idea for room bookings (weeks with zero/near-zero bookings during term)
WITH wk AS (
  SELECT d.iso_year_week, MIN(d.full_date) week_start, COUNT(f.booking_key) bookings
  FROM dim_date d LEFT JOIN fact_room_bookings f ON f.date_key=d.date_key
  WHERE d.full_date BETWEEN '2023-01-02' AND '2024-12-29' GROUP BY d.iso_year_week
), x AS (
  SELECT *, AVG(bookings) OVER (ORDER BY week_start ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING) trailing_avg FROM wk
)
SELECT iso_year_week, week_start, bookings, ROUND(trailing_avg,0) trailing_avg
FROM x WHERE trailing_avg IS NOT NULL AND bookings < 0.4*trailing_avg ORDER BY week_start;

-- Q16. Predictive insight (simple): least-squares linear trend of monthly loans, forecast next 3 months
--      slope = (n*Σty - Σt*Σy) / (n*Σt² - (Σt)²)
WITH m AS (
  SELECT ROW_NUMBER() OVER (ORDER BY d.yyyy_mm) t, d.yyyy_mm, COUNT(*) loans
  FROM fact_book_loans f JOIN dim_date d ON d.date_key=f.checkout_date_key GROUP BY d.yyyy_mm
), s AS (
  SELECT COUNT(*) n, SUM(t) st, SUM(loans) sy, SUM(t*loans) sty, SUM(t*t) stt FROM m
), r AS (
  SELECT n, (n*sty - st*sy) / (n*stt - st*st) AS slope,
         (sy - ((n*sty - st*sy) / (n*stt - st*st))*st) / n AS intercept FROM s
)
SELECT h.horizon, ROUND(r.intercept + r.slope*(r.n + h.k)) AS forecast_loans, ROUND(r.slope,1) AS trend_loans_per_month
FROM r JOIN (SELECT 'month +1' horizon, 1 k UNION ALL SELECT 'month +2', 2 UNION ALL SELECT 'month +3', 3) h;
