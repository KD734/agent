import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """应用配置"""
    SECRET_KEY = os.getenv('SECRET_KEY', 'default-secret-key-change-in-production')

    # 讯飞星火API
    SPARK_APP_ID = os.getenv('SPARK_APP_ID', '')
    SPARK_API_KEY = os.getenv('SPARK_API_KEY', '')
    SPARK_API_SECRET = os.getenv('SPARK_API_SECRET', '')
    SPARK_API_URL = os.getenv('SPARK_API_URL', '')
    SPARK_DOMAIN = os.getenv('SPARK_DOMAIN', '')

    # 数据库
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', 'sqlite:///agent_system.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # 文件上传
    UPLOAD_FOLDER = os.getenv('UPLOAD_FOLDER', 'uploads')
    MAX_CONTENT_LENGTH = int(os.getenv('MAX_CONTENT_LENGTH', 104857600))

    # 知识库
    KNOWLEDGE_BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'knowledge_base')

    # 向量数据库
    VECTOR_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vector_db')
