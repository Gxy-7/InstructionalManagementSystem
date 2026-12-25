-- ============================================
-- 教学管理系统数据库脚本 02_views.sql
-- 内容：用户子模式（视图）
-- ============================================
USE teaching_ms;

-- 1. 学生明细视图（学生 + 系名）
CREATE OR REPLACE VIEW v_student_detail AS
SELECT s.student_no, s.s_name, s.sex, s.birth_date,
       s.entrance_score, s.dept_no, d.dept_name
FROM student s
JOIN department d ON s.dept_no = d.dept_no;

-- 2. 教职工明细视图（教职工 + 系名）
CREATE OR REPLACE VIEW v_teacher_detail AS
SELECT t.teacher_no, t.t_name, t.sex, t.birth_date,
       t.dept_no, d.dept_name, t.title, t.major
FROM teacher t
JOIN department d ON t.dept_no = d.dept_no;

-- 3. 课程明细视图（课程 + 任课教师 + 教师所在系）
CREATE OR REPLACE VIEW v_course_detail AS
SELECT c.course_no, c.course_name, c.teacher_no, t.t_name,
       t.dept_no, d.dept_name, c.hours, c.credits,
       c.class_time, c.classroom, c.exam_time
FROM course c
JOIN teacher t ON c.teacher_no = t.teacher_no
JOIN department d ON t.dept_no = d.dept_no;

-- 4. 成绩明细视图（学生 + 课程 + 教师 + 三项成绩）
-- 同时保留学生所在系和教师所在系，分别服务于“按系号查学生成绩”
-- 和“按系号输出成绩报表（本系教师课程）”
CREATE OR REPLACE VIEW v_sc_detail AS
SELECT sc.student_no, s.s_name, s.sex,
       s.dept_no AS student_dept_no, sd.dept_name AS student_dept_name,
       sc.course_no, c.course_name, c.teacher_no, t.t_name,
       t.dept_no AS teacher_dept_no, td.dept_name AS teacher_dept_name,
       c.hours, c.credits, c.class_time, c.classroom, c.exam_time,
       sc.regular_score, sc.exam_score, sc.total_score
FROM sc
JOIN student s ON sc.student_no = s.student_no
JOIN department sd ON s.dept_no = sd.dept_no
JOIN course c ON sc.course_no = c.course_no
JOIN teacher t ON c.teacher_no = t.teacher_no
JOIN department td ON t.dept_no = td.dept_no;

-- 5. 成绩统计视图（按课程统计分数段人数与比例）
-- 比例分母为“已录总评人数”，未录成绩的不参与统计
CREATE OR REPLACE VIEW v_score_stat AS
SELECT c.course_no, c.course_name,
       COUNT(sc.total_score) AS graded_count,
       SUM(CASE WHEN sc.total_score >= 90 THEN 1 ELSE 0 END) AS cnt_90,
       SUM(CASE WHEN sc.total_score >= 80 AND sc.total_score < 90 THEN 1 ELSE 0 END) AS cnt_80,
       SUM(CASE WHEN sc.total_score >= 70 AND sc.total_score < 80 THEN 1 ELSE 0 END) AS cnt_70,
       SUM(CASE WHEN sc.total_score >= 60 AND sc.total_score < 70 THEN 1 ELSE 0 END) AS cnt_60,
       SUM(CASE WHEN sc.total_score < 60 THEN 1 ELSE 0 END) AS cnt_fail,
       IFNULL(ROUND(SUM(CASE WHEN sc.total_score >= 90 THEN 1 ELSE 0 END)
               / NULLIF(COUNT(sc.total_score), 0) * 100, 1), 0) AS pct_90,
       IFNULL(ROUND(SUM(CASE WHEN sc.total_score >= 80 AND sc.total_score < 90 THEN 1 ELSE 0 END)
               / NULLIF(COUNT(sc.total_score), 0) * 100, 1), 0) AS pct_80,
       IFNULL(ROUND(SUM(CASE WHEN sc.total_score >= 70 AND sc.total_score < 80 THEN 1 ELSE 0 END)
               / NULLIF(COUNT(sc.total_score), 0) * 100, 1), 0) AS pct_70,
       IFNULL(ROUND(SUM(CASE WHEN sc.total_score >= 60 AND sc.total_score < 70 THEN 1 ELSE 0 END)
               / NULLIF(COUNT(sc.total_score), 0) * 100, 1), 0) AS pct_60,
       IFNULL(ROUND(SUM(CASE WHEN sc.total_score < 60 THEN 1 ELSE 0 END)
               / NULLIF(COUNT(sc.total_score), 0) * 100, 1), 0) AS pct_fail
FROM course c
LEFT JOIN sc ON sc.course_no = c.course_no
GROUP BY c.course_no, c.course_name;
