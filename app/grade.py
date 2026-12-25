import pymysql
from flask import (Blueprint, flash, redirect, render_template,
                   request, url_for)

from .auth import login_required
from .db import get_db

bp = Blueprint('grade', __name__, url_prefix='/grades')


def _depts():
    db = get_db()
    with db.cursor() as cur:
        cur.execute("SELECT dept_no, dept_name FROM department ORDER BY dept_no")
        return cur.fetchall()


def _validate_score(raw, label, errors):
    raw = raw.strip()
    if not raw:
        return None, True
    try:
        val = float(raw)
    except ValueError:
        errors.append(f'{label}必须是数字')
        return None, False
    if not (0 <= val <= 100):
        errors.append(f'{label}要在 0~100 之间')
        return None, False
    return val, True


def _course_students(course_no):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("""
            SELECT sc.student_no, s.s_name, s.sex,
                   sc.regular_score, sc.exam_score, sc.total_score
            FROM sc JOIN student s ON sc.student_no = s.student_no
            WHERE sc.course_no = %s
            ORDER BY sc.student_no
        """, (course_no,))
        return cur.fetchall()


def _student_context(student_no):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("""
            SELECT s.student_no, s.s_name, s.sex, d.dept_name
            FROM student s JOIN department d ON s.dept_no = d.dept_no
            WHERE s.student_no = %s
        """, (student_no,))
        student = cur.fetchone()
        if student is None:
            return None, None
        cur.execute("""
            SELECT sc.course_no, c.course_name, c.credits, t.t_name,
                   sc.regular_score, sc.exam_score, sc.total_score
            FROM sc JOIN course c ON sc.course_no = c.course_no
            JOIN teacher t ON c.teacher_no = t.teacher_no
            WHERE sc.student_no = %s
            ORDER BY sc.course_no
        """, (student_no,))
        rows = cur.fetchall()
    return student, rows


@bp.route('/')
@login_required('admin')
def grade_list():
    sql = """
        SELECT c.course_no, c.course_name, t.t_name,
               (SELECT COUNT(*) FROM sc WHERE sc.course_no = c.course_no) AS total_cnt,
               (SELECT COUNT(*) FROM sc WHERE sc.course_no = c.course_no
                 AND sc.total_score IS NOT NULL) AS graded_cnt
        FROM course c JOIN teacher t ON c.teacher_no = t.teacher_no
        ORDER BY c.course_no
    """
    db = get_db()
    with db.cursor() as cur:
        cur.execute(sql)
        courses = cur.fetchall()
    return render_template('grade/index.html', courses=courses)


@bp.route('/course/<course_no>', methods=['GET', 'POST'])
@login_required('admin')
def grade_course(course_no):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("""
            SELECT c.course_no, c.course_name, c.credits, t.t_name
            FROM course c JOIN teacher t ON c.teacher_no = t.teacher_no
            WHERE c.course_no = %s
        """, (course_no,))
        course = cur.fetchone()
    if course is None:
        flash('课程不存在', 'warning')
        return redirect(url_for('grade.grade_list'))

    if request.method == 'POST':
        student_nos = request.form.getlist('student_no')
        regulars = request.form.getlist('regular_score')
        exams = request.form.getlist('exam_score')

        submitted = {}
        errors = []
        updates = []
        for i, sno in enumerate(student_nos):
            reg_raw = regulars[i] if i < len(regulars) else ''
            exam_raw = exams[i] if i < len(exams) else ''
            submitted[sno] = (reg_raw, exam_raw)
            reg_val, ok1 = _validate_score(reg_raw, f'{sno} 平时成绩', errors)
            exam_val, ok2 = _validate_score(exam_raw, f'{sno} 考试成绩', errors)
            if ok1 and ok2:
                updates.append((reg_val, exam_val, sno, course_no))

        if errors:
            for e in errors[:5]:
                flash(e, 'danger')
            if len(errors) > 5:
                flash(f'还有 {len(errors) - 5} 条错误未显示', 'danger')
            rows = _course_students(course_no)
            return render_template('grade/course.html', course=course,
                                   rows=rows, submitted=submitted)

        try:
            with db.cursor() as cur:
                cur.executemany(
                    "UPDATE sc SET regular_score=%s, exam_score=%s "
                    "WHERE student_no=%s AND course_no=%s",
                    updates)
            db.commit()
            flash(f'成绩已保存：{course_no} 共 {len(updates)} 名学生', 'success')
        except pymysql.err.DataError:
            db.rollback()
            flash('保存失败：成绩数据不合法', 'danger')
        except pymysql.err.OperationalError as e:
            db.rollback()
            msg = e.args[1] if len(e.args) > 1 else str(e)
            flash(f'保存失败：{msg}', 'danger')
        return redirect(url_for('grade.grade_course', course_no=course_no))

    rows = _course_students(course_no)
    return render_template('grade/course.html', course=course,
                           rows=rows, submitted={})


@bp.route('/student', methods=['GET', 'POST'])
@login_required('admin')
def grade_student():
    db = get_db()

    if request.method == 'POST':
        student_no = request.form.get('student_no', '').strip()
        if not student_no:
            flash('请先选择学生', 'warning')
            return redirect(url_for('grade.grade_student'))

        course_nos = request.form.getlist('course_no')
        regulars = request.form.getlist('regular_score')
        exams = request.form.getlist('exam_score')

        with db.cursor() as cur:
            cur.execute("SELECT course_no FROM sc WHERE student_no = %s",
                        (student_no,))
            enrolled = {r['course_no'] for r in cur.fetchall()}

        submitted = {}
        errors = []
        updates = []
        for i, cno in enumerate(course_nos):
            if cno not in enrolled:
                continue
            reg_raw = regulars[i] if i < len(regulars) else ''
            exam_raw = exams[i] if i < len(exams) else ''
            submitted[cno] = (reg_raw, exam_raw)
            reg_val, ok1 = _validate_score(reg_raw, f'{cno} 平时成绩', errors)
            exam_val, ok2 = _validate_score(exam_raw, f'{cno} 考试成绩', errors)
            if ok1 and ok2:
                updates.append((reg_val, exam_val, student_no, cno))

        if errors:
            for e in errors[:5]:
                flash(e, 'danger')
            if len(errors) > 5:
                flash(f'还有 {len(errors) - 5} 条错误未显示', 'danger')
            student, rows = _student_context(student_no)
            if student is None:
                flash('学生不存在', 'warning')
                return redirect(url_for('grade.grade_student'))
            return render_template('grade/student.html', student=student,
                                   rows=rows, submitted=submitted)

        if not enrolled:
            flash('该学生不存在或还没有选课', 'warning')
            return redirect(url_for('grade.grade_student'))

        try:
            with db.cursor() as cur:
                cur.executemany(
                    "UPDATE sc SET regular_score=%s, exam_score=%s "
                    "WHERE student_no=%s AND course_no=%s",
                    updates)
            db.commit()
            flash(f'成绩已保存：{student_no} 共 {len(updates)} 门课程', 'success')
        except pymysql.err.DataError:
            db.rollback()
            flash('保存失败：成绩数据不合法', 'danger')
        except pymysql.err.OperationalError as e:
            db.rollback()
            msg = e.args[1] if len(e.args) > 1 else str(e)
            flash(f'保存失败：{msg}', 'danger')
        return redirect(url_for('grade.grade_student', student_no=student_no))

    # GET
    student_no = request.args.get('student_no', '').strip()
    if student_no:
        student, rows = _student_context(student_no)
        if student is None:
            flash('学生不存在', 'warning')
            return redirect(url_for('grade.grade_student'))
        return render_template('grade/student.html', student=student,
                               rows=rows, submitted={})

    kw = request.args.get('kw', '').strip()
    dept_no = request.args.get('dept_no', '').strip()
    sql = """
        SELECT s.student_no, s.s_name, d.dept_name,
               (SELECT COUNT(*) FROM sc WHERE sc.student_no = s.student_no) AS course_count,
               (SELECT COUNT(*) FROM sc WHERE sc.student_no = s.student_no
                 AND sc.total_score IS NOT NULL) AS graded_count
        FROM student s JOIN department d ON s.dept_no = d.dept_no
        WHERE 1=1
    """
    params = []
    if kw:
        sql += " AND (s.student_no LIKE %s OR s.s_name LIKE %s)"
        params += [f'%{kw}%', f'%{kw}%']
    if dept_no:
        sql += " AND s.dept_no = %s"
        params.append(dept_no)
    sql += " ORDER BY s.student_no"

    with db.cursor() as cur:
        cur.execute(sql, params)
        students = cur.fetchall()
    return render_template('grade/students.html', students=students,
                           depts=_depts(), kw=kw, dept_no=dept_no)
