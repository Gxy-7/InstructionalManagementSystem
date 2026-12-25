from flask import Flask, render_template

from .db import close_db


def create_app():
    app = Flask(__name__)
    app.config.from_object('config')
    app.teardown_appcontext(close_db)

    from .auth import bp as auth_bp, login_required
    app.register_blueprint(auth_bp)

    @app.route('/')
    @login_required()
    def index():
        return render_template('index.html')

    return app