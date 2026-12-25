-- ============================================
-- 教学管理系统数据库 01_schema.sql
-- 内容：创建数据库、基本表、完整性约束、索引
-- ============================================

DROP DATABASE IF EXISTS teaching_ms;
CREATE DATABASE teaching_ms
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;
USE teaching_ms;

-- 1. 系
CREATE TABLE department (
  dept_no   CHAR(2)      PRIMARY KEY COMMENT '系号',
  dept_name VARCHAR(50)  NOT NULL UNIQUE COMMENT '系名称',
  dept_desc VARCHAR(200) NULL COMMENT '系简介'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='系基本信息表';

-- 2. 教职工
CREATE TABLE teacher (
  teacher_no CHAR(8)     PRIMARY KEY COMMENT '职工号',
  t_name     VARCHAR(20) NOT NULL COMMENT '姓名',
  sex        ENUM('男','女') NOT NULL COMMENT '性别',
  birth_date DATE        NULL COMMENT '出生年月',
  dept_no    CHAR(2)     NOT NULL COMMENT '所在系号',
  title      VARCHAR(20) NULL COMMENT '职称',
  major      VARCHAR(50) NULL COMMENT '专业及教学方向',
  CONSTRAINT fk_teacher_dept FOREIGN KEY (dept_no)
    REFERENCES department(dept_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教职工信息表';

-- 3. 学生
CREATE TABLE student (
  student_no     CHAR(10)     PRIMARY KEY COMMENT '学号',
  s_name         VARCHAR(20)  NOT NULL COMMENT '姓名',
  sex            ENUM('男','女') NOT NULL COMMENT '性别',
  birth_date     DATE         NULL COMMENT '出生日期',
  entrance_score DECIMAL(6,2) NULL COMMENT '入学成绩',
  dept_no        CHAR(2)      NOT NULL COMMENT '所在系号',
  CONSTRAINT fk_student_dept FOREIGN KEY (dept_no)
    REFERENCES department(dept_no),
  CONSTRAINT ck_student_score CHECK (entrance_score BETWEEN 0 AND 750)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学生基本信息表';

-- 4. 课程
CREATE TABLE course (
  course_no   CHAR(8)     PRIMARY KEY COMMENT '课程号',
  course_name VARCHAR(50) NOT NULL COMMENT '课程名称',
  teacher_no  CHAR(8)     NOT NULL COMMENT '任课教师号',
  hours       SMALLINT    NOT NULL COMMENT '学时',
  credits     TINYINT     NOT NULL COMMENT '学分',
  class_time  VARCHAR(50) NOT NULL COMMENT '上课时间',
  classroom   VARCHAR(50) NOT NULL COMMENT '上课地点',
  exam_time   DATETIME    NULL COMMENT '考试时间',
  CONSTRAINT fk_course_teacher FOREIGN KEY (teacher_no)
    REFERENCES teacher(teacher_no),
  CONSTRAINT ck_course_hours CHECK (hours > 0),
  CONSTRAINT ck_course_credits CHECK (credits BETWEEN 1 AND 6)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='课程信息表';

-- 5. 选课成绩
CREATE TABLE sc (
  student_no    CHAR(10)     NOT NULL COMMENT '学号',
  course_no     CHAR(8)      NOT NULL COMMENT '课程号',
  regular_score DECIMAL(5,1) NULL COMMENT '平时成绩',
  exam_score    DECIMAL(5,1) NULL COMMENT '考试成绩',
  total_score   DECIMAL(5,1) NULL COMMENT '总评成绩',
  PRIMARY KEY (student_no, course_no),
  CONSTRAINT fk_sc_student FOREIGN KEY (student_no)
    REFERENCES student(student_no),
  CONSTRAINT fk_sc_course FOREIGN KEY (course_no)
    REFERENCES course(course_no),
  CONSTRAINT ck_sc_regular CHECK (regular_score BETWEEN 0 AND 100),
  CONSTRAINT ck_sc_exam CHECK (exam_score BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='选课与成绩表';

-- 6. 学生历史（转学/毕业归档，保持独立，不设外键）
CREATE TABLE student_history (
  history_id     INT AUTO_INCREMENT PRIMARY KEY COMMENT '归档编号',
  student_no     CHAR(10)     NOT NULL COMMENT '学号',
  s_name         VARCHAR(20)  NOT NULL COMMENT '姓名',
  sex            ENUM('男','女') NOT NULL COMMENT '性别',
  birth_date     DATE         NULL COMMENT '出生日期',
  entrance_score DECIMAL(6,2) NULL COMMENT '入学成绩',
  dept_no        CHAR(2)      NOT NULL COMMENT '原所在系号',
  leave_type     VARCHAR(10)  NOT NULL COMMENT '异动类型：转出/毕业',
  leave_date     DATE         NOT NULL COMMENT '异动日期',
  archive_time   DATETIME     NOT NULL COMMENT '归档时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学生历史信息表';

-- 7. 历史成绩（学生异动时随档案一并保存）
CREATE TABLE sc_history (
  student_no    CHAR(10)     NOT NULL COMMENT '学号',
  course_no     CHAR(8)      NOT NULL COMMENT '课程号',
  regular_score DECIMAL(5,1) NULL COMMENT '平时成绩',
  exam_score    DECIMAL(5,1) NULL COMMENT '考试成绩',
  total_score   DECIMAL(5,1) NULL COMMENT '总评成绩',
  archive_time  DATETIME     NOT NULL COMMENT '归档时间',
  PRIMARY KEY (student_no, course_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='历史成绩表';

-- 8. 系统用户
CREATE TABLE sys_user (
  user_id       INT AUTO_INCREMENT PRIMARY KEY COMMENT '用户ID',
  username      VARCHAR(50)  NOT NULL UNIQUE COMMENT '登录名',
  password_hash VARCHAR(255) NOT NULL COMMENT '密码哈希',
  role          ENUM('admin','teacher','student') NOT NULL COMMENT '角色',
  ref_no        VARCHAR(20)  NULL COMMENT '关联学号/职工号'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='系统用户表';

-- ============================================
-- 索引
-- ============================================
CREATE INDEX idx_student_name    ON student(s_name);
CREATE INDEX idx_student_dept    ON student(dept_no);
CREATE INDEX idx_teacher_name    ON teacher(t_name);
CREATE INDEX idx_teacher_dept    ON teacher(dept_no);
CREATE INDEX idx_course_name     ON course(course_name);
CREATE INDEX idx_course_teacher  ON course(teacher_no);
CREATE INDEX idx_sc_course_score ON sc(course_no, total_score);
CREATE INDEX idx_history_no      ON student_history(student_no);
