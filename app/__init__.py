from flask import Flask, render_template

from .db import close_db


def create_app():
    app = Flask(__name__)
    app.config.from_object('config')
    app.teardown_appcontext(close_db)

    from .auth import bp as auth_bp, login_required
    app.register_blueprint(auth_bp)
    from .student import bp as student_bp
    app.register_blueprint(student_bp)
    from .dept import bp as dept_bp
    app.register_blueprint(dept_bp)
    from .teacher import bp as teacher_bp
    app.register_blueprint(teacher_bp)
    from .course import bp as course_bp
    app.register_blueprint(course_bp)
    from .enroll import bp as enroll_bp
    app.register_blueprint(enroll_bp)
    from .grade import bp as grade_bp
    app.register_blueprint(grade_bp)
    from .query import bp as query_bp
    app.register_blueprint(query_bp)
    from .report import bp as report_bp
    app.register_blueprint(report_bp)
    from .portal import bp as portal_bp
    app.register_blueprint(portal_bp)

    @app.route('/')
    @login_required()
    def index():
        return render_template('index.html')

    return app