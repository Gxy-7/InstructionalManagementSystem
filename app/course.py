from datetime import datetime

import pymysql
from flask import (Blueprint, flash, redirect, render_template,
                   request, url_for)

from .auth import login_required
from .db import get_db

bp = Blueprint('course', __name__, url_prefix='/courses')


def _teacher_options():
    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            "SELECT t.teacher_no, t.t_name, d.dept_name "
            "FROM teacher t JOIN department d ON t.dept_no = d.dept_no "
            "ORDER BY t.teacher_no"
        )
        return cur.fetchall()


def _parse_exam_time(raw):
    if not raw:
        return None
    v = raw.replace('T', ' ')
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'):
        try:
            return datetime.strptime(v, fmt).strftime('%Y-%m-%d %H:%M:%S')
        except ValueError:
            continue
    return 'INVALID'


@bp.route('/')
@login_required('admin')
def course_list():
    kw = request.args.get('kw', '').strip()

    sql = """
        SELECT c.course_no, c.course_name, c.teacher_no, t.t_name,
               c.hours, c.credits, c.class_time, c.classroom, c.exam_time,
               (SELECT COUNT(*) FROM sc WHERE sc.course_no = c.course_no) AS sc_count
        FROM course c
        JOIN teacher t ON c.teacher_no = t.teacher_no
        WHERE 1=1
    """
    params = []
    if kw:
        sql += " AND (c.course_no LIKE %s OR c.course_name LIKE %s OR t.t_name LIKE %s)"
        params += [f'%{kw}%', f'%{kw}%', f'%{kw}%']
    sql += " ORDER BY c.course_no"

    db = get_db()
    with db.cursor() as cur:
        cur.execute(sql, params)
        courses = cur.fetchall()
    return render_template('course/list.html', courses=courses, kw=kw)


@bp.route('/add', methods=['GET', 'POST'])
@login_required('admin')
def course_add():
    teachers = _teacher_options()

    if request.method == 'POST':
        course_no = request.form.get('course_no', '').strip()
        course_name = request.form.get('course_name', '').strip()
        teacher_no = request.form.get('teacher_no', '').strip()
        hours = request.form.get('hours', '').strip()
        credits = request.form.get('credits', '').strip()
        class_time = request.form.get('class_time', '').strip()
        classroom = request.form.get('classroom', '').strip()
        exam_time_raw = request.form.get('exam_time', '').strip()

        errors = []
        hours_val = credits_val = None
        if not course_no or not course_name or not teacher_no or not hours \
                or not credits or not class_time or not classroom:
            errors.append('课程号、课程名称、任课教师、学时、学分、上课时间、上课地点为必填项')
        if hours:
            try:
                hours_val = int(hours)
                if hours_val <= 0:
                    errors.append('学时必须大于 0')
            except ValueError:
                errors.append('学时必须为整数')
        if credits:
            try:
                credits_val = int(credits)
                if not (1 <= credits_val <= 6):
                    errors.append('学分必须在 1~6 之间')
            except ValueError:
                errors.append('学分必须为整数')
        exam_time = _parse_exam_time(exam_time_raw)
        if exam_time == 'INVALID':
            errors.append('考试时间格式不正确')
            exam_time = None

        if not errors:
            db = get_db()
            try:
                with db.cursor() as cur:
                    cur.execute(
                        "INSERT INTO course (course_no, course_name, teacher_no, hours, "
                        "credits, class_time, classroom, exam_time) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                        (course_no, course_name, teacher_no, hours_val, credits_val,
                         class_time, classroom, exam_time),
                    )
                db.commit()
                flash(f'课程 {course_no} {course_name} 新增成功', 'success')
                return redirect(url_for('course.course_list'))
            except pymysql.err.IntegrityError as e:
                db.rollback()
                if e.args[0] == 1062:
                    errors.append(f'课程号 {course_no} 已存在')
                else:
                    errors.append('数据不合法，请检查填写内容')

        for err in errors:
            flash(err, 'danger')
        form = dict(course_no=course_no, course_name=course_name,
                    teacher_no=teacher_no, hours=hours, credits=credits,
                    class_time=class_time, classroom=classroom,
                    exam_time=exam_time_raw or None)
        return render_template('course/form.html', teachers=teachers,
                               course=form, is_edit=False)

    return render_template('course/form.html', teachers=teachers,
                           course=None, is_edit=False)


@bp.route('/edit/<course_no>', methods=['GET', 'POST'])
@login_required('admin')
def course_edit(course_no):
    db = get_db()
    with db.cursor() as cur:
        cur.execute("SELECT * FROM course WHERE course_no = %s", (course_no,))
        course = cur.fetchone()
    if course is None:
        flash('课程不存在', 'warning')
        return redirect(url_for('course.course_list'))

    teachers = _teacher_options()

    if request.method == 'POST':
        course_name = request.form.get('course_name', '').strip()
        teacher_no = request.form.get('teacher_no', '').strip()
        hours = request.form.get('hours', '').strip()
        credits = request.form.get('credits', '').strip()
        class_time = request.form.get('class_time', '').strip()
        classroom = request.form.get('classroom', '').strip()
        exam_time_raw = request.form.get('exam_time', '').strip()

        errors = []
        hours_val = credits_val = None
        if not course_name or not teacher_no or not hours \
                or not credits or not class_time or not classroom:
            errors.append('课程名称、任课教师、学时、学分、上课时间、上课地点为必填项')
        if hours:
            try:
                hours_val = int(hours)
                if hours_val <= 0:
                    errors.append('学时必须大于 0')
            except ValueError:
                errors.append('学时必须为整数')
        if credits:
            try:
                credits_val = int(credits)
                if not (1 <= credits_val <= 6):
                    errors.append('学分必须在 1~6 之间')
            except ValueError:
                errors.append('学分必须为整数')
        exam_time = _parse_exam_time(exam_time_raw)
        if exam_time == 'INVALID':
            errors.append('考试时间格式不正确')
            exam_time = None

        if not errors:
            try:
                with db.cursor() as cur:
                    cur.execute(
                        "UPDATE course SET course_name=%s, teacher_no=%s, hours=%s, "
                        "credits=%s, class_time=%s, classroom=%s, exam_time=%s "
                        "WHERE course_no=%s",
                        (course_name, teacher_no, hours_val, credits_val,
                         class_time, classroom, exam_time, course_no),
                    )
                db.commit()
                flash('修改成功', 'success')
                return redirect(url_for('course.course_list'))
            except pymysql.err.IntegrityError:
                db.rollback()
                errors.append('数据不合法，请检查填写内容')

        for err in errors:
            flash(err, 'danger')
        course = dict(course_no=course_no, course_name=course_name,
                      teacher_no=teacher_no, hours=hours, credits=credits,
                      class_time=class_time, classroom=classroom,
                      exam_time=exam_time_raw or None)

    return render_template('course/form.html', teachers=teachers,
                           course=course, is_edit=True)


@bp.route('/delete/<course_no>', methods=['POST'])
@login_required('admin')
def course_delete(course_no):
    db = get_db()
    try:
        with db.cursor() as cur:
            cur.execute("DELETE FROM course WHERE course_no = %s", (course_no,))
            affected = cur.rowcount
        db.commit()
        if affected:
            flash(f'已删除课程 {course_no}', 'success')
        else:
            flash('课程不存在', 'warning')
    except pymysql.err.IntegrityError:
        db.rollback()
        flash('该课程已有选课记录，不能删除', 'danger')
    return redirect(url_for('course.course_list'))
