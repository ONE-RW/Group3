-- 04_create_fact_tables.sql
-- Three fact tables at different grains sharing conformed dimensions.
-- A single combined fact table would mix incompatible grains (loan vs download batch vs booking).
USE library_dw;
DROP TABLE IF EXISTS fact_book_loans, fact_digital_downloads, fact_room_bookings;

-- Grain: one row per book checkout transaction
CREATE TABLE fact_book_loans (
  loan_key           BIGINT AUTO_INCREMENT PRIMARY KEY,
  transaction_id     INT NOT NULL UNIQUE,                -- degenerate dimension / lineage
  checkout_date_key  INT NOT NULL,
  return_date_key    INT NULL,                           -- NULL = not returned yet
  student_key        INT NOT NULL,
  department_key     INT NOT NULL,
  resource_key       INT NOT NULL,
  loan_count         TINYINT NOT NULL DEFAULT 1,         -- additive measure
  loan_duration_days SMALLINT NULL,                      -- NULL while not returned
  is_returned        BOOLEAN NOT NULL,
  FOREIGN KEY (checkout_date_key) REFERENCES dim_date(date_key),
  FOREIGN KEY (return_date_key)   REFERENCES dim_date(date_key),
  FOREIGN KEY (student_key)       REFERENCES dim_student(student_key),
  FOREIGN KEY (department_key)    REFERENCES dim_department(department_key),
  FOREIGN KEY (resource_key)      REFERENCES dim_resource(resource_key)
);

-- Grain: one source row = downloads of one resource, by one user type and faculty, on one day
CREATE TABLE fact_digital_downloads (
  download_key     BIGINT AUTO_INCREMENT PRIMARY KEY,
  date_key         INT NOT NULL,
  user_type_key    INT NOT NULL,
  department_key   INT NOT NULL,
  resource_key     INT NOT NULL,
  download_count   INT NOT NULL,                          -- additive
  duration_minutes SMALLINT NULL,                         -- NULL for legacy rows (flagged, not imputed)
  duration_missing BOOLEAN NOT NULL,
  FOREIGN KEY (date_key)       REFERENCES dim_date(date_key),
  FOREIGN KEY (user_type_key)  REFERENCES dim_user_type(user_type_key),
  FOREIGN KEY (department_key) REFERENCES dim_department(department_key),
  FOREIGN KEY (resource_key)   REFERENCES dim_resource(resource_key)
);

-- Grain: one row per room booking
CREATE TABLE fact_room_bookings (
  booking_key    BIGINT AUTO_INCREMENT PRIMARY KEY,
  booking_id     INT NOT NULL UNIQUE,
  date_key       INT NOT NULL,
  time_slot_key  INT NOT NULL,
  room_key       INT NOT NULL,
  student_key    INT NOT NULL,                            -- 'UNKNOWN' student for walk-ins
  department_key INT NOT NULL,
  purpose        ENUM('Study','Group Project','Meeting') NOT NULL,
  booking_count  TINYINT NOT NULL DEFAULT 1,
  duration_hours DECIMAL(3,1) NOT NULL,
  is_walk_in     BOOLEAN NOT NULL,
  FOREIGN KEY (date_key)       REFERENCES dim_date(date_key),
  FOREIGN KEY (time_slot_key)  REFERENCES dim_time_slot(time_slot_key),
  FOREIGN KEY (room_key)       REFERENCES dim_room(room_key),
  FOREIGN KEY (student_key)    REFERENCES dim_student(student_key),
  FOREIGN KEY (department_key) REFERENCES dim_department(department_key)
);
