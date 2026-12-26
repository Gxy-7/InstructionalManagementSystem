from flask import Blueprint, render_template, request

from .auth import login_required
from .db import get_db

bp = Blueprint('report', __name__, url_prefix='/reports')


def _depts():
    db = get_db()
    with db.cursor() as cur:
        cur.execute("SELECT dept_no, dept_name FROM department ORDER BY dept_no")
        return cur.fetchall()


def _filter_courses(course_kw, t_name, dept_no):
    sql = """
        SELECT c.course_no, c.course_name, c.teacher_no, t.t_name, t.dept_no,
               d.dept_name, c.hours, c.credits, c.class_time, c.classroom, c.exam_time
        FROM course c
        JOIN teacher t ON c.teacher_no = t.teacher_no
        JOIN department d ON t.dept_no = d.dept_no
        WHERE 1=1
    """
    params = []
    if course_kw:
        sql += " AND (c.course_no LIKE %s OR c.course_name LIKE %s)"
        params += [f'%{course_kw}%', f'%{course_kw}%']
    if t_name:
        sql += " AND t.t_name LIKE %s"
        params.append(f'%{t_name}%')
    if dept_no:
        sql += " AND t.dept_no = %s"
        params.append(dept_no)
    sql += " ORDER BY c.course_no"

    db = get_db()
    with db.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def _course_students(course_no):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("""
            SELECT sc.student_no, s.s_name, s.sex,
                   sc.regular_score, sc.exam_score, sc.total_score
            FROM sc JOIN student s ON sc.student_no = s.student_no
            WHERE sc.course_no = %s
            ORDER BY s.student_no
        """, (course_no,))
        return cur.fetchall()


@bp.route('/grade-sheet')
@login_required('admin')
def grade_sheet():
    course_kw = request.args.get('course_kw', '').strip()
    t_name = request.args.get('t_name', '').strip()
    dept_no = request.args.get('dept_no', '').strip()

    courses = _filter_courses(course_kw, t_name, dept_no)
    blocks = [dict(course=c, students=_course_students(c['course_no']))
              for c in courses]
    return render_template('report/grade_sheet.html', blocks=blocks,
                           depts=_depts(), course_kw=course_kw,
                           t_name=t_name, dept_no=dept_no)


@bp.route('/grade-report')
@login_required('admin')
def grade_report():
    course_kw = request.args.get('course_kw', '').strip()
    t_name = request.args.get('t_name', '').strip()
    dept_no = request.args.get('dept_no', '').strip()

    courses = _filter_courses(course_kw, t_name, dept_no)

    db = get_db()
    stats = {}
    if courses:
        placeholders = ','.join(['%s'] * len(courses))
        with db.cursor() as cur:
            cur.execute(
                f"SELECT * FROM v_score_stat WHERE course_no IN ({placeholders})",
                [c['course_no'] for c in courses])
            stats = {r['course_no']: r for r in cur.fetchall()}

    blocks = [dict(course=c, students=_course_students(c['course_no']),
                   stat=stats.get(c['course_no'])) for c in courses]
    return render_template('report/grade_report.html', blocks=blocks,
                           depts=_depts(), course_kw=course_kw,
                           t_name=t_name, dept_no=dept_no)
