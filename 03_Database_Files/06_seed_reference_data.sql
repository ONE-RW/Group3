-- 06_seed_reference_data.sql
-- Static reference data: departments + aliases, user types, rooms, time slots,
-- the 'UNKNOWN' student, and the date dimension (2023-01-01 .. 2026-12-31).
USE library_dw;

INSERT INTO dim_department (department_name) VALUES
 ('Computer Science'),('Engineering'),('Business'),('Medicine'),('Education'),
 ('Law'),('Arts and Humanities'),('Natural Sciences'),('Unknown');

-- aliases are matched in lower case after TRIM
INSERT INTO dim_department_alias (alias, department_key)
SELECT a.alias, d.department_key FROM (
 SELECT 'cs' alias,'Computer Science' dept UNION ALL SELECT 'computer science','Computer Science'
 UNION ALL SELECT 'compsci','Computer Science'
 UNION ALL SELECT 'eng','Engineering' UNION ALL SELECT 'engineering','Engineering' UNION ALL SELECT 'engr','Engineering'
 UNION ALL SELECT 'bus','Business' UNION ALL SELECT 'business','Business' UNION ALL SELECT 'business admin','Business'
 UNION ALL SELECT 'med','Medicine' UNION ALL SELECT 'medicine','Medicine' UNION ALL SELECT 'medical sciences','Medicine'
 UNION ALL SELECT 'edu','Education' UNION ALL SELECT 'education','Education' UNION ALL SELECT 'educ','Education'
 UNION ALL SELECT 'law','Law' UNION ALL SELECT 'legal studies','Law'
 UNION ALL SELECT 'arts','Arts and Humanities' UNION ALL SELECT 'arts & humanities','Arts and Humanities'
 UNION ALL SELECT 'arts and humanities','Arts and Humanities'
 UNION ALL SELECT 'sci','Natural Sciences' UNION ALL SELECT 'natural sciences','Natural Sciences'
 UNION ALL SELECT 'nat sci','Natural Sciences'
) a JOIN dim_department d ON d.department_name = a.dept;

INSERT INTO dim_user_type (user_type, user_group) VALUES
 ('Student','Undergraduate'),('Grad Student','Graduate'),('Faculty','Staff'),('Staff','Staff');

INSERT INTO dim_room (room_number, floor_no, capacity, has_projector, has_whiteboard) VALUES
 ('R101',1,8,1,1),('R102',1,6,1,1),('R103',1,6,0,1),('R104',1,4,0,1),('R105',1,4,0,0),
 ('R106',1,4,0,1),('R107',1,10,1,1),('R108',1,6,0,0),('R109',1,4,0,0),('R110',1,2,0,0);

INSERT INTO dim_time_slot (slot_label, day_period, start_hour, end_hour, is_exact) VALUES
 ('08:00-10:00','Morning',8,10,1),('10:00-12:00','Morning',10,12,1),
 ('12:00-14:00','Afternoon',12,14,1),('14:00-16:00','Afternoon',14,16,1),
 ('16:00-18:00','Evening',16,18,1),('18:00-20:00','Evening',18,20,1),
 ('Morning (unspecified)','Morning',NULL,NULL,0),
 ('Afternoon (unspecified)','Afternoon',NULL,NULL,0),
 ('Evening (unspecified)','Evening',NULL,NULL,0);

-- Placeholder student for walk-ins / unmatched IDs
INSERT INTO dim_student (student_id, department_key, student_level, enrollment_year)
SELECT 'UNKNOWN', department_key, 'Unknown', NULL FROM dim_department WHERE department_name='Unknown';

-- Date dimension 2023-01-01 .. 2026-12-31 (1461 days).
-- Built from a digits cross-join so it runs on MySQL 8 and MariaDB without
-- touching the recursive-CTE depth limit (default 1000).
INSERT INTO dim_date
SELECT CAST(DATE_FORMAT(dt,'%Y%m%d') AS UNSIGNED), dt, DAY(dt), DAYNAME(dt), WEEKDAY(dt)+1,
       WEEKDAY(dt) >= 5, WEEK(dt,3), CONCAT(YEAR(dt),'-W',LPAD(WEEK(dt,3),2,'0')),
       MONTH(dt), MONTHNAME(dt), DATE_FORMAT(dt,'%Y-%m'), QUARTER(dt),
       CONCAT(YEAR(dt),'-Q',QUARTER(dt)), YEAR(dt),
       CASE WHEN MONTH(dt) IN (2,3,4,5) THEN 'Semester 1'
            WHEN MONTH(dt) IN (9,10,11)  THEN 'Semester 2'
            ELSE 'Break' END
FROM (
  SELECT DATE('2023-01-01') + INTERVAL (a.n + 10*b.n + 100*c.n + 1000*d.n) DAY AS dt
  FROM (SELECT 0 n UNION SELECT 1 UNION SELECT 2 UNION SELECT 3 UNION SELECT 4
        UNION SELECT 5 UNION SELECT 6 UNION SELECT 7 UNION SELECT 8 UNION SELECT 9) a,
       (SELECT 0 n UNION SELECT 1 UNION SELECT 2 UNION SELECT 3 UNION SELECT 4
        UNION SELECT 5 UNION SELECT 6 UNION SELECT 7 UNION SELECT 8 UNION SELECT 9) b,
       (SELECT 0 n UNION SELECT 1 UNION SELECT 2 UNION SELECT 3 UNION SELECT 4
        UNION SELECT 5 UNION SELECT 6 UNION SELECT 7 UNION SELECT 8 UNION SELECT 9) c,
       (SELECT 0 n UNION SELECT 1) d
) x
WHERE dt <= '2026-12-31';
