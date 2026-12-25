import pymysql
from flask import (Blueprint, flash, redirect, render_template,
                   request, url_for)

from .auth import login_required
from .db import get_db

bp = Blueprint('enroll', __name__, url_prefix='/enrollments')

MAX_CREDITS = 15


def _depts():
    db = get_db()
    with db.cursor() as cur:
        cur.execute("SELECT dept_no, dept_name FROM department ORDER BY dept_no")
        return cur.fetchall()


@bp.route('/')
@login_required('admin')
def enroll_list():
    kw = request.args.get('kw', '').strip()
    course_kw = request.args.get('course_kw', '').strip()
    dept_no = request.args.get('dept_no', '').strip()

    sql = """
        SELECT student_no, s_name, student_dept_no, student_dept_name,
               course_no, course_name, credits, t_name,
               regular_score, exam_score, total_score
        FROM v_sc_detail
        WHERE 1=1
    """
    params = []
    if kw:
        sql += " AND (student_no LIKE %s OR s_name LIKE %s)"
        params += [f'%{kw}%', f'%{kw}%']
    if course_kw:
        sql += " AND (course_no LIKE %s OR course_name LIKE %s)"
        params += [f'%{course_kw}%', f'%{course_kw}%']
    if dept_no:
        sql += " AND student_dept_no = %s"
        params.append(dept_no)
    sql += " ORDER BY student_no, course_no"

    db = get_db()
    with db.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    return render_template('enroll/index.html', rows=rows, depts=_depts(),
                           kw=kw, course_kw=course_kw, dept_no=dept_no)


@bp.route('/student', methods=['GET', 'POST'])
@login_required('admin')
def enroll_student():
    db = get_db()

    if request.method == 'POST':
        student_no = request.form.get('student_no', '').strip()
        if not student_no:
            flash('请先选择学生', 'warning')
            return redirect(url_for('enroll.enroll_student'))

        submitted = set(request.form.getlist('course_no'))
        with db.cursor() as cur:
            cur.execute("SELECT course_no, credits FROM course")
            credit_of = {r['course_no']: int(r['credits']) for r in cur.fetchall()}
            cur.execute("SELECT course_no FROM sc WHERE student_no = %s", (student_no,))
            current = {r['course_no'] for r in cur.fetchall()}

        valid = {c for c in submitted if c in credit_of}
        adds = valid - current
        drops = current - valid
        new_total = sum(credit_of[c] for c in valid)

        if new_total > MAX_CREDITS:
            flash(f'保存失败：调整后总学分为 {new_total} 分，'
                  f'超过 {MAX_CREDITS} 分上限，未做任何修改', 'danger')
            return redirect(url_for('enroll.enroll_student', student_no=student_no))

        try:
            with db.cursor() as cur:
                for cno in drops:
                    cur.execute(
                        "DELETE FROM sc WHERE student_no=%s AND course_no=%s",
                        (student_no, cno))
                for cno in adds:
                    cur.execute(
                        "INSERT INTO sc (student_no, course_no) VALUES (%s, %s)",
                        (student_no, cno))
            db.commit()
            flash(f'选课已保存：新增 {len(adds)} 门，退选 {len(drops)} 门，'
                  f'当前总学分 {new_total} 分', 'success')
        except pymysql.err.OperationalError as e:
            db.rollback()
            msg = e.args[1] if len(e.args) > 1 else str(e)
            flash(f'保存失败：{msg}', 'danger')
        except pymysql.err.IntegrityError:
            db.rollback()
            flash('保存失败：数据约束冲突', 'danger')
        return redirect(url_for('enroll.enroll_student', student_no=student_no))

    # GET
    student_no = request.args.get('student_no', '').strip()
    if student_no:
        with db.cursor() as cur:
            cur.execute("""
                SELECT s.student_no, s.s_name, s.sex, d.dept_name,
                       (SELECT COUNT(*) FROM sc WHERE sc.student_no = s.student_no) AS course_count,
                       (SELECT COALESCE(SUM(c.credits), 0)
                        FROM sc JOIN course c ON sc.course_no = c.course_no
                        WHERE sc.student_no = s.student_no) AS credit_sum
                FROM student s JOIN department d ON s.dept_no = d.dept_no
                WHERE s.student_no = %s
            """, (student_no,))
            student = cur.fetchone()
            if student is None:
                flash('学生不存在', 'warning')
                return redirect(url_for('enroll.enroll_student'))
            cur.execute("SELECT course_no FROM sc WHERE student_no = %s", (student_no,))
            selected = {r['course_no'] for r in cur.fetchall()}
            cur.execute("""
                SELECT c.course_no, c.course_name, c.credits, c.class_time,
                       c.exam_time, t.t_name
                FROM course c JOIN teacher t ON c.teacher_no = t.teacher_no
                ORDER BY c.course_no
            """)
            courses = cur.fetchall()
        return render_template('enroll/student.html', student=student,
                               courses=courses, selected=selected)

    kw = request.args.get('kw', '').strip()
    dept_no = request.args.get('dept_no', '').strip()
    sql = """
        SELECT s.student_no, s.s_name, d.dept_name,
               (SELECT COUNT(*) FROM sc WHERE sc.student_no = s.student_no) AS course_count,
               (SELECT COALESCE(SUM(c.credits), 0)
                FROM sc JOIN course c ON sc.course_no = c.course_no
                WHERE sc.student_no = s.student_no) AS credit_sum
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
    return render_template('enroll/students.html', students=students,
                           depts=_depts(), kw=kw, dept_no=dept_no)


@bp.route('/batch', methods=['GET', 'POST'])
@login_required('admin')
def enroll_batch():
    db = get_db()

    if request.method == 'POST':
        student_nos = list(dict.fromkeys(request.form.getlist('student_no')))
        course_nos = list(dict.fromkeys(request.form.getlist('course_no')))
        if not student_nos or not course_nos:
            flash('请至少勾选一名学生和一门课程', 'warning')
            return redirect(url_for('enroll.enroll_batch'))

        with db.cursor() as cur:
            cur.execute("SELECT course_no, course_name, credits FROM course")
            courses = {r['course_no']: r for r in cur.fetchall()}
            cur.execute("SELECT student_no, s_name FROM student")
            students = {r['student_no']: r for r in cur.fetchall()}

        rows = []
        ok_cnt = skip_cnt = 0
        try:
            with db.cursor() as cur:
                for sno in student_nos:
                    sname = students[sno]['s_name'] if sno in students else ''
                    if sno not in students:
                        for cno in course_nos:
                            rows.append(dict(student_no=sno, s_name='',
                                             course_no=cno,
                                             course_name=courses[cno]['course_name'] if cno in courses else '',
                                             ok=False, reason='学生不存在'))
                            skip_cnt += 1
                        continue

                    cur.execute(
                        "SELECT sc.course_no, c.credits FROM sc "
                        "JOIN course c ON sc.course_no = c.course_no "
                        "WHERE sc.student_no = %s", (sno,))
                    have = {r['course_no']: int(r['credits']) for r in cur.fetchall()}
                    total = sum(have.values())

                    for cno in course_nos:
                        if cno not in courses:
                            rows.append(dict(student_no=sno, s_name=sname,
                                             course_no=cno, course_name='',
                                             ok=False, reason='课程不存在'))
                            skip_cnt += 1
                            continue
                        cname = courses[cno]['course_name']
                        credits = int(courses[cno]['credits'])
                        if cno in have:
                            rows.append(dict(student_no=sno, s_name=sname,
                                             course_no=cno, course_name=cname,
                                             ok=False, reason='已选过该课程'))
                            skip_cnt += 1
                        elif total + credits > MAX_CREDITS:
                            rows.append(dict(student_no=sno, s_name=sname,
                                             course_no=cno, course_name=cname,
                                             ok=False,
                                             reason=f'超过{MAX_CREDITS}学分上限（当前 {total} + {credits}）'))
                            skip_cnt += 1
                        else:
                            cur.execute(
                                "INSERT INTO sc (student_no, course_no) VALUES (%s, %s)",
                                (sno, cno))
                            total += credits
                            have[cno] = credits
                            rows.append(dict(student_no=sno, s_name=sname,
                                             course_no=cno, course_name=cname,
                                             ok=True, reason=''))
                            ok_cnt += 1
            db.commit()
        except pymysql.err.OperationalError as e:
            db.rollback()
            msg = e.args[1] if len(e.args) > 1 else str(e)
            flash(f'批量选课中断并已回滚：{msg}', 'danger')
            return redirect(url_for('enroll.enroll_batch'))
        except pymysql.err.IntegrityError:
            db.rollback()
            flash('批量选课中断并已回滚：数据约束冲突', 'danger')
            return redirect(url_for('enroll.enroll_batch'))

        summary = dict(total=len(rows), ok=ok_cnt, skip=skip_cnt)
        return render_template('enroll/result.html', rows=rows, summary=summary)

    # GET
    kw = request.args.get('kw', '').strip()
    dept_no = request.args.get('dept_no', '').strip()
    sql = """
        SELECT s.student_no, s.s_name, d.dept_name,
               (SELECT COALESCE(SUM(c.credits), 0)
                FROM sc JOIN course c ON sc.course_no = c.course_no
                WHERE sc.student_no = s.student_no) AS credit_sum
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
        cur.execute("""
            SELECT c.course_no, c.course_name, c.credits, t.t_name
            FROM course c JOIN teacher t ON c.teacher_no = t.teacher_no
            ORDER BY c.course_no
        """)
        courses = cur.fetchall()
    return render_template('enroll/batch.html', students=students,
                           courses=courses, depts=_depts(),
                           kw=kw, dept_no=dept_no)


@bp.route('/drop/<student_no>/<course_no>', methods=['POST'])
@login_required('admin')
def enroll_drop(student_no, course_no):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("DELETE FROM sc WHERE student_no=%s AND course_no=%s",
                    (student_no, course_no))
        affected = cur.rowcount
    db.commit()
    if affected:
        flash(f'已退选 {student_no} 的课程 {course_no}', 'success')
    else:
        flash('选课记录不存在', 'warning')
    return redirect(url_for('enroll.enroll_list'))
