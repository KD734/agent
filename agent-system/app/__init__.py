from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_cors import CORS
from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # 确保目录存在
    import os
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(app.config['VECTOR_DB_PATH'], exist_ok=True)

    # 初始化扩展
    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    CORS(app)

    login_manager.login_view = 'auth.login'
    login_manager.login_message = '请先登录'

    # 注册蓝图
    from app.api.auth import auth_bp
    from app.api.profile import profile_bp
    from app.api.learning import learning_bp
    from app.api.resources import resources_bp
    from app.api.admin import admin_bp
    from app.api.agents_api import agents_bp

    # 预先初始化LLM服务
    from app.services.llm_service import llm_service
    llm_service.init_app(app)

    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(profile_bp, url_prefix='/api/profile')
    app.register_blueprint(learning_bp, url_prefix='/api/learning')
    app.register_blueprint(resources_bp, url_prefix='/api/resources')
    app.register_blueprint(admin_bp, url_prefix='/api/admin')
    app.register_blueprint(agents_bp, url_prefix='/api/agents')

    # 首页路由
    @app.route('/')
    def index():
        return app.send_static_file('index.html')

    # 创建数据库表
    with app.app_context():
        from app.models import (User, StudentProfile, StudentProfileDimension,
                                LearningResource, LearningPath, LearningPathNode,
                                KnowledgeBase, AssessmentRecord, StudyRecord)
        db.create_all()

    return app
