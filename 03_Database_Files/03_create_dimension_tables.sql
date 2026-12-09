-- 03_create_dimension_tables.sql
-- Conformed dimensions shared by the three fact tables (galaxy / fact-constellation schema).
-- Surrogate keys (*_key) are used everywhere; natural keys are kept for lineage.
USE library_dw;
SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS dim_department_alias, dim_date, dim_department, dim_student, dim_resource, dim_room,
                     dim_time_slot, dim_user_type;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE dim_date (
  date_key       INT PRIMARY KEY,            -- YYYYMMDD
  full_date      DATE NOT NULL UNIQUE,
  day_of_month   TINYINT NOT NULL,
  day_name       VARCHAR(10) NOT NULL,
  day_of_week    TINYINT NOT NULL,           -- 1=Mon .. 7=Sun
  is_weekend     BOOLEAN NOT NULL,
  week_of_year   TINYINT NOT NULL,           -- ISO week
  iso_year_week  CHAR(8) NOT NULL,           -- e.g. 2024-W11
  month_num      TINYINT NOT NULL,
  month_name     VARCHAR(10) NOT NULL,
  yyyy_mm        CHAR(7) NOT NULL,           -- 2024-03
  quarter_num    TINYINT NOT NULL,
  year_quarter   CHAR(7) NOT NULL,           -- 2024-Q1
  year_num       SMALLINT NOT NULL,
  academic_term  VARCHAR(20) NOT NULL        -- Semester 1 / Semester 2 / Break
);

CREATE TABLE dim_department (
  department_key  INT AUTO_INCREMENT PRIMARY KEY,
  department_name VARCHAR(50) NOT NULL UNIQUE      -- standardized name
);
-- Maps every dirty spelling seen in the sources to the standard department
CREATE TABLE dim_department_alias (
  alias       VARCHAR(60) PRIMARY KEY,             -- stored lower-case
  department_key INT NOT NULL,
  FOREIGN KEY (department_key) REFERENCES dim_department(department_key)
);

CREATE TABLE dim_student (
  student_key     INT AUTO_INCREMENT PRIMARY KEY,
  student_id      VARCHAR(20) NOT NULL UNIQUE,     -- natural key (sensitive: masked in views)
  department_key  INT NOT NULL,
  student_level   ENUM('Undergraduate','Graduate','Unknown') NOT NULL,
  enrollment_year SMALLINT NULL,
  FOREIGN KEY (department_key) REFERENCES dim_department(department_key)
);

-- One row per user category from the digital system (supports undergrad vs grad analysis)
CREATE TABLE dim_user_type (
  user_type_key   INT AUTO_INCREMENT PRIMARY KEY,
  user_type       VARCHAR(20) NOT NULL UNIQUE,     -- Student / Grad Student / Faculty / Staff
  user_group      VARCHAR(20) NOT NULL             -- Undergraduate / Graduate / Staff
);

-- Unified resource dimension: physical books, e-books, journals, articles
CREATE TABLE dim_resource (
  resource_key    INT AUTO_INCREMENT PRIMARY KEY,
  resource_type   ENUM('Book','E-book','Journal','Article') NOT NULL,
  format          ENUM('Physical','Digital') NOT NULL,
  title           VARCHAR(200) NOT NULL,
  isbn            VARCHAR(20) NULL,
  book_category   VARCHAR(50) NULL,                -- Textbook/Reference/Fiction/Non-Fiction
  UNIQUE KEY uq_resource (resource_type, title)
);

CREATE TABLE dim_room (
  room_key    INT AUTO_INCREMENT PRIMARY KEY,
  room_number VARCHAR(10) NOT NULL UNIQUE,         -- standardized R101
  floor_no    TINYINT NOT NULL,
  capacity    TINYINT NOT NULL,
  has_projector BOOLEAN NOT NULL,
  has_whiteboard BOOLEAN NOT NULL
);

CREATE TABLE dim_time_slot (
  time_slot_key INT AUTO_INCREMENT PRIMARY KEY,
  slot_label    VARCHAR(30) NOT NULL UNIQUE,       -- '08:00-10:00' or 'Morning (unspecified)'
  day_period    ENUM('Morning','Afternoon','Evening') NOT NULL,
  start_hour    TINYINT NULL,
  end_hour      TINYINT NULL,
  is_exact      BOOLEAN NOT NULL                   -- 0 when the source only said Morning/AM etc.
);
