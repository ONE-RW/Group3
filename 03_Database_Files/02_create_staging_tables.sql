-- 02_create_staging_tables.sql
-- Staging area: raw copies of the sources. Everything is TEXT on purpose so that
-- no row is rejected at load time; typing and validation happen in the ETL.
USE library_dw;

DROP TABLE IF EXISTS stg_book_transactions, stg_digital_usage, stg_room_bookings,
                     stg_student_master, stg_books_catalog, etl_error_log, etl_run_log;

CREATE TABLE stg_book_transactions (
  TransactionID VARCHAR(20), StudentID VARCHAR(30), BookISBN VARCHAR(30),
  CheckoutDate VARCHAR(30), ReturnDate VARCHAR(30), Department VARCHAR(60),
  BookCategory VARCHAR(60),
  _loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE stg_digital_usage (
  SourceSheet VARCHAR(20), `Date` VARCHAR(30), UserType VARCHAR(30), ResourceType VARCHAR(30),
  ResourceTitle VARCHAR(200), Faculty VARCHAR(60), DownloadCount VARCHAR(20),
  Duration_Minutes VARCHAR(20),
  _loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE stg_room_bookings (
  BookingID VARCHAR(20), RoomNumber VARCHAR(20), BookingDate VARCHAR(30), TimeSlot VARCHAR(30),
  StudentID VARCHAR(30), DurationHours VARCHAR(20), Purpose VARCHAR(60),
  _loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE stg_student_master (
  StudentID VARCHAR(30), Department VARCHAR(60), StudentLevel VARCHAR(30), EnrollmentYear VARCHAR(10)
);
CREATE TABLE stg_books_catalog (
  BookISBN VARCHAR(30), Title VARCHAR(200), BookCategory VARCHAR(60)
);

-- Rejected / flagged rows land here with the reason (error handling requirement)
CREATE TABLE etl_error_log (
  error_id INT AUTO_INCREMENT PRIMARY KEY,
  run_id INT NULL,
  source_name VARCHAR(40) NOT NULL,
  source_key VARCHAR(40) NULL,
  rule_name VARCHAR(60) NOT NULL,
  severity ENUM('REJECTED','FIXED','FLAGGED') NOT NULL,
  detail VARCHAR(500) NULL,
  logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE etl_run_log (
  run_id INT AUTO_INCREMENT PRIMARY KEY,
  started_at DATETIME, finished_at DATETIME,
  load_type ENUM('FULL','INCREMENTAL') NOT NULL,
  rows_extracted INT, rows_loaded INT, rows_rejected INT,
  status ENUM('RUNNING','SUCCESS','FAILED') NOT NULL DEFAULT 'RUNNING'
);
