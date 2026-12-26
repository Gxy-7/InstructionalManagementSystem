import pymysql
from flask import (Blueprint, abort, flash, redirect, render_template,
                   request, session, url_for)

from .auth import login_required
from .db import get_db

bp = Blueprint('portal', __name__, url_prefix='/portal')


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


def _teacher_course_rows(teacher_no):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("""
            SELECT c.course_no, c.course_name, c.hours, c.credits,
                   c.class_time, c.classroom, c.exam_time,
                   (SELECT COUNT(*) FROM sc WHERE sc.course_no = c.course_no) AS total_cnt,
                   (SELECT COUNT(*) FROM sc WHERE sc.course_no = c.course_no
                     AND sc.total_score IS NOT NULL) AS graded_cnt
            FROM course c
            WHERE c.teacher_no = %s
            ORDER BY c.course_no
        """, (teacher_no,))
        return cur.fetchall()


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


@bp.route('/teacher/courses')
@login_required('teacher')
def teacher_courses():
    rows = _teacher_course_rows(session['ref_no'])
    return render_template('portal/teacher_courses.html', rows=rows,
                           page_title='我的课程')


@bp.route('/teacher/grades')
@login_required('teacher')
def teacher_grades_index():
    rows = _teacher_course_rows(session['ref_no'])
    return render_template('portal/teacher_courses.html', rows=rows,
                           page_title='成绩录入')


@bp.route('/teacher/grades/<course_no>', methods=['GET', 'POST'])
@login_required('teacher')
def teacher_grades(course_no):
    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            "SELECT course_no, course_name, credits, teacher_no "
            "FROM course WHERE course_no = %s", (course_no,))
        course = cur.fetchone()
    if course is None:
        abort(404)
    if course['teacher_no'] != session['ref_no']:
        abort(403)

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
            return render_template('portal/teacher_grades.html', course=course,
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
        return redirect(url_for('portal.teacher_grades', course_no=course_no))

    rows = _course_students(course_no)
    return render_template('portal/teacher_grades.html', course=course,
                           rows=rows, submitted={})


@bp.route('/teacher/report')
@login_required('teacher')
def teacher_report():
    db = get_db()
    with db.cursor() as cur:
        cur.execute("""
            SELECT c.course_no, c.course_name,
                   (SELECT COUNT(*) FROM sc WHERE sc.course_no = c.course_no) AS total_cnt,
                   s.graded_count, s.cnt_90, s.pct_90, s.cnt_80, s.pct_80,
                   s.cnt_70, s.pct_70, s.cnt_60, s.pct_60, s.cnt_fail, s.pct_fail
            FROM course c
            LEFT JOIN v_score_stat s ON s.course_no = c.course_no
            WHERE c.teacher_no = %s
            ORDER BY c.course_no
        """, (session['ref_no'],))
        rows = cur.fetchall()
    return render_template('portal/teacher_report.html', rows=rows)


@bp.route('/student/enrollments')
@login_required('student')
def student_enrollments():
    db = get_db()
    student_no = session['ref_no']

    with db.cursor() as cur:
        cur.execute("SELECT student_no FROM student WHERE student_no = %s",
                    (student_no,))
        exists = cur.fetchone() is not None
        if not exists:
            flash('您的学籍不存在或已归档，无法选课', 'warning')
            return render_template('portal/student_enrollments.html', rows=[],
                                   credit_sum=0, no_student=True)
        cur.execute("""
            SELECT course_no, course_name, credits, t_name,
                   class_time, classroom, exam_time
            FROM v_sc_detail
            WHERE student_no = %s
            ORDER BY course_no
        """, (student_no,))
        rows = cur.fetchall()

    credit_sum = sum(int(r['credits']) for r in rows)
    return render_template('portal/student_enrollments.html', rows=rows,
                           credit_sum=credit_sum, no_student=False)


@bp.route('/student/drop/<course_no>', methods=['POST'])
@login_required('student')
def student_drop(course_no):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("DELETE FROM sc WHERE student_no=%s AND course_no=%s",
                    (session['ref_no'], course_no))
        affected = cur.rowcount
    db.commit()
    if affected:
        flash(f'已退选课程 {course_no}', 'success')
    else:
        flash('选课记录不存在', 'warning')
    return redirect(url_for('portal.student_enrollments'))


@bp.route('/student/enroll', methods=['GET', 'POST'])
@login_required('student')
def student_enroll():
    db = get_db()
    student_no = session['ref_no']

    with db.cursor() as cur:
        cur.execute("SELECT student_no FROM student WHERE student_no = %s",
                    (student_no,))
        exists = cur.fetchone() is not None
    if not exists:
        flash('您的学籍不存在或已归档，无法选课', 'warning')
        return redirect(url_for('portal.student_enrollments'))

    if request.method == 'POST':
        submitted = list(dict.fromkeys(request.form.getlist('course_no')))
        with db.cursor() as cur:
            cur.execute("SELECT course_no, credits FROM course")
            credit_of = {r['course_no']: int(r['credits']) for r in cur.fetchall()}
            cur.execute(
                "SELECT sc.course_no, c.credits FROM sc "
                "JOIN course c ON sc.course_no = c.course_no "
                "WHERE sc.student_no = %s", (student_no,))
            have = {r['course_no']: int(r['credits']) for r in cur.fetchall()}

        current_total = sum(have.values())
        adds = [c for c in submitted if c in credit_of and c not in have]
        if not adds:
            flash('没有可选的课程，请勾选尚未修读的课程', 'warning')
            return redirect(url_for('portal.student_enroll'))

        new_total = current_total + sum(credit_of[c] for c in adds)
        if new_total > 15:
            flash(f'选课失败：选上这些课后总学分将为 {new_total} 分，'
                  f'超过 15 分上限，未做任何修改', 'danger')
            return redirect(url_for('portal.student_enroll'))

        try:
            with db.cursor() as cur:
                for cno in adds:
                    cur.execute(
                        "INSERT INTO sc (student_no, course_no) VALUES (%s, %s)",
                        (student_no, cno))
            db.commit()
            flash(f'选课成功：新增 {len(adds)} 门，当前总学分 {new_total} 分', 'success')
        except pymysql.err.OperationalError as e:
            db.rollback()
            msg = e.args[1] if len(e.args) > 1 else str(e)
            flash(f'选课失败：{msg}', 'danger')
        except pymysql.err.IntegrityError:
            db.rollback()
            flash('选课失败：数据约束冲突', 'danger')
        return redirect(url_for('portal.student_enrollments'))

    with db.cursor() as cur:
        cur.execute("""
            SELECT c.course_no, c.course_name, c.credits, c.class_time,
                   c.classroom, c.exam_time, t.t_name
            FROM course c JOIN teacher t ON c.teacher_no = t.teacher_no
            WHERE c.course_no NOT IN
                  (SELECT course_no FROM sc WHERE student_no = %s)
            ORDER BY c.course_no
        """, (student_no,))
        rows = cur.fetchall()
        cur.execute(
            "SELECT sc.course_no, c.credits FROM sc "
            "JOIN course c ON sc.course_no = c.course_no "
            "WHERE sc.student_no = %s", (student_no,))
        have = {r['course_no']: int(r['credits']) for r in cur.fetchall()}

    return render_template('portal/student_enroll.html', rows=rows,
                           credit_sum=sum(have.values()),
                           enrolled_count=len(have))


@bp.route('/student/grades')
@login_required('student')
def student_grades():
    db = get_db()
    with db.cursor() as cur:
        cur.execute("""
            SELECT course_no, course_name, credits, t_name,
                   regular_score, exam_score, total_score
            FROM v_sc_detail
            WHERE student_no = %s
            ORDER BY course_no
        """, (session['ref_no'],))
        rows = cur.fetchall()
    total_credits = sum(float(r['credits']) for r in rows)
    earned = sum(float(r['credits']) for r in rows
                 if r['total_score'] is not None and r['total_score'] >= 60)
    return render_template('portal/student_grades.html', rows=rows,
                           total_credits=total_credits, earned=earned)
