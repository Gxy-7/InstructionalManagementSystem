from flask import Blueprint, render_template, request

from .auth import login_required
from .db import get_db

bp = Blueprint('query', __name__, url_prefix='/query')


def _depts():
    db = get_db()
    with db.cursor() as cur:
        cur.execute("SELECT dept_no, dept_name FROM department ORDER BY dept_no")
        return cur.fetchall()


@bp.route('/grades')
@login_required('admin')
def grade_query():
    student_no = request.args.get('student_no', '').strip()
    s_name = request.args.get('s_name', '').strip()
    course_no = request.args.get('course_no', '').strip()
    course_name = request.args.get('course_name', '').strip()
    t_name = request.args.get('t_name', '').strip()
    dept_no = request.args.get('dept_no', '').strip()

    sql = """
        SELECT student_no, s_name, sex, student_dept_no, student_dept_name,
               course_no, course_name, teacher_no, t_name, credits,
               regular_score, exam_score, total_score
        FROM v_sc_detail
        WHERE 1=1
    """
    params = []
    if student_no:
        sql += " AND student_no LIKE %s"
        params.append(f'%{student_no}%')
    if s_name:
        sql += " AND s_name LIKE %s"
        params.append(f'%{s_name}%')
    if course_no:
        sql += " AND course_no LIKE %s"
        params.append(f'%{course_no}%')
    if course_name:
        sql += " AND course_name LIKE %s"
        params.append(f'%{course_name}%')
    if t_name:
        sql += " AND t_name LIKE %s"
        params.append(f'%{t_name}%')
    if dept_no:
        sql += " AND student_dept_no = %s"
        params.append(dept_no)
    sql += " ORDER BY course_no, total_score DESC"

    db = get_db()
    with db.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    return render_template('query/grades.html', rows=rows, depts=_depts(),
                           student_no=student_no, s_name=s_name,
                           course_no=course_no, course_name=course_name,
                           t_name=t_name, dept_no=dept_no)
