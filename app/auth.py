from functools import wraps

from flask import (Blueprint, abort, flash, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash

from .db import get_db

bp = Blueprint('auth', __name__)


def login_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if 'uid' not in session:
                return redirect(url_for('auth.login'))
            if roles and session.get('role') not in roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return deco


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        db = get_db()
        with db.cursor() as cur:
            cur.execute(
                'SELECT user_id, username, password_hash, role, ref_no '
                'FROM sys_user WHERE username = %s',
                (username,),
            )
            user = cur.fetchone()
        if user and check_password_hash(user['password_hash'], password):
            session.clear()
            session['uid'] = user['user_id']
            session['username'] = user['username']
            session['role'] = user['role']
            session['ref_no'] = user['ref_no']
            flash('登录成功', 'success')
            return redirect(url_for('index'))
        flash('用户名或密码错误', 'danger')
    return render_template('login.html')


@bp.route('/logout')
def logout():
    session.clear()
    flash('已退出登录', 'info')
    return redirect(url_for('auth.login'))