import pymysql
from flask import (Blueprint, flash, redirect, render_template,
                   request, url_for)

from .auth import login_required
from .db import get_db

bp = Blueprint('teacher', __name__, url_prefix='/teachers')


@bp.route('/')
@login_required('admin')
def teacher_list():
    kw = request.args.get('kw', '').strip()
    dept_no = request.args.get('dept_no', '').strip()

    sql = """
        SELECT t.teacher_no, t.t_name, t.sex, t.birth_date,
               t.dept_no, d.dept_name, t.title, t.major,
               (SELECT COUNT(*) FROM course c WHERE c.teacher_no = t.teacher_no) AS course_count
        FROM teacher t
        JOIN department d ON t.dept_no = d.dept_no
        WHERE 1=1
    """
    params = []
    if kw:
        sql += " AND (t.teacher_no LIKE %s OR t.t_name LIKE %s)"
        params += [f'%{kw}%', f'%{kw}%']
    if dept_no:
        sql += " AND t.dept_no = %s"
        params.append(dept_no)
    sql += " ORDER BY t.teacher_no"

    db = get_db()
    with db.cursor() as cur:
        cur.execute(sql, params)
        teachers = cur.fetchall()
        cur.execute("SELECT dept_no, dept_name FROM department ORDER BY dept_no")
        depts = cur.fetchall()
    return render_template('teacher/list.html', teachers=teachers,
                           depts=depts, kw=kw, dept_no=dept_no)


@bp.route('/add', methods=['GET', 'POST'])
@login_required('admin')
def teacher_add():
    db = get_db()
    with db.cursor() as cur:
        cur.execute("SELECT dept_no, dept_name FROM department ORDER BY dept_no")
        depts = cur.fetchall()

    if request.method == 'POST':
        teacher_no = request.form.get('teacher_no', '').strip()
        t_name = request.form.get('t_name', '').strip()
        sex = request.form.get('sex', '').strip()
        birth_date = request.form.get('birth_date', '').strip() or None
        dept_no = request.form.get('dept_no', '').strip()
        title = request.form.get('title', '').strip() or None
        major = request.form.get('major', '').strip() or None

        errors = []
        if not teacher_no or not t_name or not sex or not dept_no:
            errors.append('职工号、姓名、性别、所在系为必填项')

        if not errors:
            try:
                with db.cursor() as cur:
                    cur.execute(
                        "INSERT INTO teacher (teacher_no, t_name, sex, birth_date, "
                        "dept_no, title, major) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                        (teacher_no, t_name, sex, birth_date, dept_no, title, major),
                    )
                db.commit()
                flash(f'教职工 {teacher_no} {t_name} 新增成功', 'success')
                return redirect(url_for('teacher.teacher_list'))
            except pymysql.err.IntegrityError as e:
                db.rollback()
                if e.args[0] == 1062:
                    errors.append(f'职工号 {teacher_no} 已存在')
                else:
                    errors.append('数据不合法，请检查填写内容')

        for err in errors:
            flash(err, 'danger')
        form = dict(teacher_no=teacher_no, t_name=t_name, sex=sex,
                    birth_date=birth_date, dept_no=dept_no,
                    title=title or '', major=major or '')
        return render_template('teacher/form.html', depts=depts,
                               teacher=form, is_edit=False)

    return render_template('teacher/form.html', depts=depts,
                           teacher=None, is_edit=False)


@bp.route('/edit/<teacher_no>', methods=['GET', 'POST'])
@login_required('admin')
def teacher_edit(teacher_no):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("SELECT dept_no, dept_name FROM department ORDER BY dept_no")
        depts = cur.fetchall()
        cur.execute("SELECT * FROM teacher WHERE teacher_no = %s", (teacher_no,))
        teacher = cur.fetchone()
    if teacher is None:
        flash('教职工不存在', 'warning')
        return redirect(url_for('teacher.teacher_list'))

    if request.method == 'POST':
        t_name = request.form.get('t_name', '').strip()
        sex = request.form.get('sex', '').strip()
        birth_date = request.form.get('birth_date', '').strip() or None
        dept_no = request.form.get('dept_no', '').strip()
        title = request.form.get('title', '').strip() or None
        major = request.form.get('major', '').strip() or None

        errors = []
        if not t_name or not sex or not dept_no:
            errors.append('姓名、性别、所在系为必填项')

        if not errors:
            try:
                with db.cursor() as cur:
                    cur.execute(
                        "UPDATE teacher SET t_name=%s, sex=%s, birth_date=%s, "
                        "dept_no=%s, title=%s, major=%s WHERE teacher_no=%s",
                        (t_name, sex, birth_date, dept_no, title, major, teacher_no),
                    )
                db.commit()
                flash('修改成功', 'success')
                return redirect(url_for('teacher.teacher_list'))
            except pymysql.err.IntegrityError:
                db.rollback()
                errors.append('数据不合法，请检查填写内容')

        for err in errors:
            flash(err, 'danger')
        teacher = dict(teacher_no=teacher_no, t_name=t_name, sex=sex,
                       birth_date=birth_date, dept_no=dept_no,
                       title=title or '', major=major or '')

    return render_template('teacher/form.html', depts=depts,
                           teacher=teacher, is_edit=True)


@bp.route('/delete/<teacher_no>', methods=['POST'])
@login_required('admin')
def teacher_delete(teacher_no):
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("DELETE FROM teacher WHERE teacher_no = %s", (teacher_no,))
            affected = cur.rowcount
        db.commit()
        if affected:
            flash(f'已删除教职工 {teacher_no}', 'success')
        else:
            flash('教职工不存在', 'warning')
    except pymysql.err.IntegrityError:
        db.rollback()
        flash('该教师还有任课课程，不能删除', 'danger')
    return redirect(url_for('teacher.teacher_list'))
