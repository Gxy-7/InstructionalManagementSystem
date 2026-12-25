import pymysql
from flask import (Blueprint, flash, redirect, render_template,
                   request, url_for)

from .auth import login_required
from .db import get_db

bp = Blueprint('dept', __name__, url_prefix='/departments')


@bp.route('/')
@login_required('admin')
def dept_list():
    kw = request.args.get('kw', '').strip()
    sql = """
        SELECT d.dept_no, d.dept_name, d.dept_desc,
               (SELECT COUNT(*) FROM student s WHERE s.dept_no = d.dept_no) AS student_count,
               (SELECT COUNT(*) FROM teacher t WHERE t.dept_no = d.dept_no) AS teacher_count
        FROM department d
        WHERE 1=1
    """
    params = []
    if kw:
        sql += " AND (d.dept_no LIKE %s OR d.dept_name LIKE %s)"
        params += [f'%{kw}%', f'%{kw}%']
    sql += " ORDER BY d.dept_no"

    db = get_db()
    with db.cursor() as cur:
        cur.execute(sql, params)
        depts = cur.fetchall()
    return render_template('dept/list.html', depts=depts, kw=kw)


@bp.route('/add', methods=['GET', 'POST'])
@login_required('admin')
def dept_add():
    if request.method == 'POST':
        dept_no = request.form.get('dept_no', '').strip()
        dept_name = request.form.get('dept_name', '').strip()
        dept_desc = request.form.get('dept_desc', '').strip() or None

        errors = []
        if not dept_no or not dept_name:
            errors.append('系号和系名称为必填项')
        elif len(dept_no) != 2:
            errors.append('系号必须是 2 位字符，如 07')

        if not errors:
            db = get_db()
            try:
                with db.cursor() as cur:
                    cur.execute(
                        "INSERT INTO department (dept_no, dept_name, dept_desc) "
                        "VALUES (%s, %s, %s)",
                        (dept_no, dept_name, dept_desc),
                    )
                db.commit()
                flash(f'系 {dept_no} {dept_name} 新增成功', 'success')
                return redirect(url_for('dept.dept_list'))
            except pymysql.err.IntegrityError as e:
                db.rollback()
                if e.args[0] == 1062:
                    errors.append('系号或系名称已存在')
                else:
                    errors.append('数据不合法，请检查填写内容')

        for err in errors:
            flash(err, 'danger')
        form = dict(dept_no=dept_no, dept_name=dept_name, dept_desc=dept_desc or '')
        return render_template('dept/form.html', dept=form, is_edit=False)

    return render_template('dept/form.html', dept=None, is_edit=False)


@bp.route('/edit/<dept_no>', methods=['GET', 'POST'])
@login_required('admin')
def dept_edit(dept_no):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("SELECT * FROM department WHERE dept_no = %s", (dept_no,))
        dept = cur.fetchone()
    if dept is None:
        flash('系不存在', 'warning')
        return redirect(url_for('dept.dept_list'))

    if request.method == 'POST':
        dept_name = request.form.get('dept_name', '').strip()
        dept_desc = request.form.get('dept_desc', '').strip() or None

        errors = []
        if not dept_name:
            errors.append('系名称为必填项')
        if not errors:
            try:
                with db.cursor() as cur:
                    cur.execute(
                        "UPDATE department SET dept_name=%s, dept_desc=%s "
                        "WHERE dept_no=%s",
                        (dept_name, dept_desc, dept_no),
                    )
                db.commit()
                flash('修改成功', 'success')
                return redirect(url_for('dept.dept_list'))
            except pymysql.err.IntegrityError as e:
                db.rollback()
                if e.args[0] == 1062:
                    errors.append('系名称已存在')
                else:
                    errors.append('数据不合法，请检查填写内容')

        for err in errors:
            flash(err, 'danger')
        dept = dict(dept_no=dept_no, dept_name=dept_name, dept_desc=dept_desc or '')

    return render_template('dept/form.html', dept=dept, is_edit=True)


@bp.route('/delete/<dept_no>', methods=['POST'])
@login_required('admin')
def dept_delete(dept_no):
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("DELETE FROM department WHERE dept_no = %s", (dept_no,))
            affected = cur.rowcount
        db.commit()
        if affected:
            flash(f'已删除系 {dept_no}', 'success')
        else:
            flash('系不存在', 'warning')
    except pymysql.err.IntegrityError:
        db.rollback()
        flash('该系下还有学生或教师，不能删除', 'danger')
    return redirect(url_for('dept.dept_list'))
