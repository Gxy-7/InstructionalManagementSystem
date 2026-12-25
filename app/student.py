import pymysql
from flask import (Blueprint, flash, redirect, render_template,
                   request, url_for)

from .auth import login_required
from .db import get_db

bp = Blueprint('student', __name__, url_prefix='/students')


@bp.route('/')
@login_required('admin')
def student_list():
    kw = request.args.get('kw', '').strip()
    dept_no = request.args.get('dept_no', '').strip()

    sql = """
        SELECT s.student_no, s.s_name, s.sex, s.birth_date,
               s.entrance_score, s.dept_no, d.dept_name
        FROM student s
        JOIN department d ON s.dept_no = d.dept_no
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

    db = get_db()
    with db.cursor() as cur:
        cur.execute(sql, params)
        students = cur.fetchall()
        cur.execute("SELECT dept_no, dept_name FROM department ORDER BY dept_no")
        depts = cur.fetchall()
    return render_template('student/list.html', students=students,
                           depts=depts, kw=kw, dept_no=dept_no)


@bp.route('/add', methods=['GET', 'POST'])
@login_required('admin')
def student_add():
    db = get_db()
    with db.cursor() as cur:
        cur.execute("SELECT dept_no, dept_name FROM department ORDER BY dept_no")
        depts = cur.fetchall()

    if request.method == 'POST':
        student_no = request.form.get('student_no', '').strip()
        s_name = request.form.get('s_name', '').strip()
        sex = request.form.get('sex', '').strip()
        birth_date = request.form.get('birth_date', '').strip() or None
        entrance_score = request.form.get('entrance_score', '').strip()
        dept_no = request.form.get('dept_no', '').strip()

        errors = []
        score_val = None
        if not student_no or not s_name or not sex or not dept_no:
            errors.append('学号、姓名、性别、所在系为必填项')
        if entrance_score:
            try:
                score_val = float(entrance_score)
                if not (0 <= score_val <= 750):
                    errors.append('入学成绩应在 0~750 之间')
            except ValueError:
                errors.append('入学成绩必须是数字')

        if not errors:
            try:
                with db.cursor() as cur:
                    cur.execute(
                        "INSERT INTO student (student_no, s_name, sex, "
                        "birth_date, entrance_score, dept_no) "
                        "VALUES (%s, %s, %s, %s, %s, %s)",
                        (student_no, s_name, sex, birth_date, score_val, dept_no),
                    )
                db.commit()
                flash(f'学生 {student_no} {s_name} 录入成功', 'success')
                return redirect(url_for('student.student_list'))
            except pymysql.err.IntegrityError as e:
                db.rollback()
                if e.args[0] == 1062:
                    errors.append(f'学号 {student_no} 已存在')
                else:
                    errors.append('数据不合法，请检查填写内容')

        for err in errors:
            flash(err, 'danger')
        form = dict(student_no=student_no, s_name=s_name, sex=sex,
                    birth_date=birth_date, entrance_score=entrance_score,
                    dept_no=dept_no)
        return render_template('student/form.html', depts=depts,
                               student=form, is_edit=False)

    return render_template('student/form.html', depts=depts,
                           student=None, is_edit=False)


@bp.route('/edit/<student_no>', methods=['GET', 'POST'])
@login_required('admin')
def student_edit(student_no):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("SELECT dept_no, dept_name FROM department ORDER BY dept_no")
        depts = cur.fetchall()
        cur.execute("SELECT * FROM student WHERE student_no = %s", (student_no,))
        student = cur.fetchone()
    if student is None:
        flash('学生不存在', 'warning')
        return redirect(url_for('student.student_list'))

    if request.method == 'POST':
        s_name = request.form.get('s_name', '').strip()
        sex = request.form.get('sex', '').strip()
        birth_date = request.form.get('birth_date', '').strip() or None
        entrance_score = request.form.get('entrance_score', '').strip()
        dept_no = request.form.get('dept_no', '').strip()

        errors = []
        score_val = None
        if not s_name or not sex or not dept_no:
            errors.append('姓名、性别、所在系为必填项')
        if entrance_score:
            try:
                score_val = float(entrance_score)
                if not (0 <= score_val <= 750):
                    errors.append('入学成绩应在 0~750 之间')
            except ValueError:
                errors.append('入学成绩必须是数字')

        if not errors:
            with db.cursor() as cur:
                cur.execute(
                    "UPDATE student SET s_name=%s, sex=%s, birth_date=%s, "
                    "entrance_score=%s, dept_no=%s WHERE student_no=%s",
                    (s_name, sex, birth_date, score_val, dept_no, student_no),
                )
            db.commit()
            flash('修改成功', 'success')
            return redirect(url_for('student.student_list'))

        for err in errors:
            flash(err, 'danger')
        student = dict(student_no=student_no, s_name=s_name, sex=sex,
                       birth_date=birth_date, entrance_score=entrance_score,
                       dept_no=dept_no)

    return render_template('student/form.html', depts=depts,
                           student=student, is_edit=True)


@bp.route('/leave/<student_no>', methods=['POST'])
@login_required('admin')
def student_leave(student_no):
    leave_type = request.form.get('leave_type', '').strip()
    if leave_type not in ('转出', '毕业'):
        flash('异动类型不合法', 'danger')
        return redirect(url_for('student.student_list'))

    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("CALL sp_student_leave(%s, %s)", (student_no, leave_type))
        db.commit()
        flash(f'学生 {student_no} 已办理{leave_type}，档案已转入历史库', 'success')
    except pymysql.err.OperationalError as e:
        db.rollback()
        msg = e.args[1] if len(e.args) > 1 else str(e)
        flash(f'办理失败：{msg}', 'danger')
    except pymysql.err.IntegrityError:
        db.rollback()
        flash('办理失败：数据约束冲突', 'danger')
    return redirect(url_for('student.student_list'))


@bp.route('/history')
@login_required('admin')
def student_history():
    kw = request.args.get('kw', '').strip()
    leave_type = request.args.get('leave_type', '').strip()

    sql = """
        SELECT h.history_id, h.student_no, h.s_name, h.sex, h.birth_date,
               h.entrance_score, h.dept_no, d.dept_name,
               h.leave_type, h.leave_date, h.archive_time,
               (SELECT COUNT(*) FROM sc_history sh
                 WHERE sh.student_no = h.student_no) AS grade_count
        FROM student_history h
        LEFT JOIN department d ON h.dept_no = d.dept_no
        WHERE 1=1
    """
    params = []
    if kw:
        sql += " AND (h.student_no LIKE %s OR h.s_name LIKE %s)"
        params += [f'%{kw}%', f'%{kw}%']
    if leave_type:
        sql += " AND h.leave_type = %s"
        params.append(leave_type)
    sql += " ORDER BY h.archive_time DESC, h.history_id DESC"

    db = get_db()
    with db.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    return render_template('student/history.html', rows=rows,
                           kw=kw, leave_type=leave_type)


@bp.route('/history/<student_no>')
@login_required('admin')
def student_history_detail(student_no):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("""
            SELECT sh.course_no, c.course_name, c.credits,
                   sh.regular_score, sh.exam_score, sh.total_score, sh.archive_time
            FROM sc_history sh
            LEFT JOIN course c ON sh.course_no = c.course_no
            WHERE sh.student_no = %s
            ORDER BY sh.course_no
        """, (student_no,))
        grades = cur.fetchall()
        cur.execute("""
            SELECT * FROM student_history
            WHERE student_no = %s
            ORDER BY archive_time DESC, history_id DESC
            LIMIT 1
        """, (student_no,))
        info = cur.fetchone()
    return render_template('student/history_detail.html', grades=grades,
                           info=info, student_no=student_no)


@bp.route('/delete/<student_no>', methods=['POST'])
@login_required('admin')
def student_delete(student_no):
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("DELETE FROM student WHERE student_no = %s", (student_no,))
            affected = cur.rowcount
        db.commit()
        if affected:
            flash(f'已删除学生 {student_no}', 'success')
        else:
            flash('学生不存在', 'warning')
    except pymysql.err.IntegrityError:
        db.rollback()
        flash('该学生已有选课/成绩记录，不能直接删除，请走转学或毕业流程', 'danger')
    return redirect(url_for('student.student_list'))