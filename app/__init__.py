from flask import Flask

def create_app():
    app = Flask(__name__)
    app.config.from_object('config')

    @app.route('/')
    def index():
        return 'Hello 教学管理系统'

    return app