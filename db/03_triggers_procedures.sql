-- ============================================
-- 教学管理系统数据库脚本 03_triggers_procedures.sql
-- 内容：用户自定义完整性（触发器、存储过程）
-- ============================================
USE teaching_ms;

DROP TRIGGER IF EXISTS trg_sc_credit;
DROP TRIGGER IF EXISTS trg_sc_total_bi;
DROP TRIGGER IF EXISTS trg_sc_total_bu;
DROP PROCEDURE IF EXISTS sp_student_leave;

DELIMITER $$

-- --------------------------------------------
-- 1. 选课学分上限：每人总学分不超过 15
--    规则：选课记录只允许修改成绩，不允许改学号/课程号；
--    如需改选，先退课再重新选课，因此只需 BEFORE INSERT 触发器
-- --------------------------------------------
CREATE TRIGGER trg_sc_credit
BEFORE INSERT ON sc
FOR EACH ROW
BEGIN
  DECLARE v_new_credits INT DEFAULT 0;
  DECLARE v_have DECIMAL(6,1) DEFAULT 0;

  SELECT credits INTO v_new_credits
  FROM course WHERE course_no = NEW.course_no;

  SELECT COALESCE(SUM(c.credits), 0) INTO v_have
  FROM sc s
  JOIN course c ON s.course_no = c.course_no
  WHERE s.student_no = NEW.student_no;

  IF v_have + v_new_credits > 15 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = '选课总学分不能超过15分';
  END IF;
END$$

-- --------------------------------------------
-- 2. 总评成绩自动计算：平时30% + 考试70%
--    两项都录入后才计算，否则保持 NULL（未录入）
-- --------------------------------------------
CREATE TRIGGER trg_sc_total_bi
BEFORE INSERT ON sc
FOR EACH ROW
BEGIN
  IF NEW.regular_score IS NOT NULL AND NEW.exam_score IS NOT NULL THEN
    SET NEW.total_score = ROUND(NEW.regular_score * 0.3 + NEW.exam_score * 0.7, 1);
  ELSE
    SET NEW.total_score = NULL;
  END IF;
END$$

CREATE TRIGGER trg_sc_total_bu
BEFORE UPDATE ON sc
FOR EACH ROW
BEGIN
  IF NEW.regular_score IS NOT NULL AND NEW.exam_score IS NOT NULL THEN
    SET NEW.total_score = ROUND(NEW.regular_score * 0.3 + NEW.exam_score * 0.7, 1);
  ELSE
    SET NEW.total_score = NULL;
  END IF;
END$$

-- --------------------------------------------
-- 3. 转学/毕业归档存储过程
--    事务内完成：学生信息归档 → 成绩归档 → 删除选课 → 删除学籍
--    （外键为 RESTRICT，必须先删选课再删学生）
-- --------------------------------------------
CREATE PROCEDURE sp_student_leave(
  IN p_no CHAR(10),
  IN p_type VARCHAR(10)
)
BEGIN
  DECLARE v_cnt INT DEFAULT 0;

  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    RESIGNAL;
  END;

  IF p_type NOT IN ('转出', '毕业') THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = '异动类型只能是 转出 或 毕业';
  END IF;

  START TRANSACTION;

  INSERT INTO student_history
    (student_no, s_name, sex, birth_date, entrance_score, dept_no,
     leave_type, leave_date, archive_time)
  SELECT student_no, s_name, sex, birth_date, entrance_score, dept_no,
         p_type, CURDATE(), NOW()
  FROM student
  WHERE student_no = p_no;

  SET v_cnt = ROW_COUNT();
  IF v_cnt = 0 THEN
    SIGNAL SQLSTATE '45000'
      SET MESSAGE_TEXT = '该学号不存在';
  END IF;

  INSERT INTO sc_history
    (student_no, course_no, regular_score, exam_score, total_score, archive_time)
  SELECT student_no, course_no, regular_score, exam_score, total_score, NOW()
  FROM sc
  WHERE student_no = p_no;

  DELETE FROM sc WHERE student_no = p_no;
  DELETE FROM student WHERE student_no = p_no;

  COMMIT;
END$$

DELIMITER ;
