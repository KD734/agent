from app import db
from flask_login import UserMixin
from datetime import datetime
import json


class User(UserMixin, db.Model):
    """用户模型"""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=True)
    role = db.Column(db.String(20), nullable=False, default='student')  # student, teacher, admin
    avatar = db.Column(db.String(256), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

    # 关系
    profile = db.relationship('StudentProfile', backref='user', uselist=False)
    study_records = db.relationship('StudyRecord', backref='student', lazy='dynamic')
    learning_paths = db.relationship('LearningPath', backref='student', lazy='dynamic')

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role': self.role,
            'avatar': self.avatar,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class StudentProfile(db.Model):
    """学生画像模型"""
    __tablename__ = 'student_profiles'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, unique=True)
    major = db.Column(db.String(100), nullable=True)  # 专业
    grade = db.Column(db.String(20), nullable=True)   # 年级
    knowledge_base = db.Column(db.Text, nullable=True)  # 知识基础(JSON)
    learning_style = db.Column(db.String(50), nullable=True)  # 学习风格
    cognitive_level = db.Column(db.String(50), nullable=True)  # 认知水平
    interests = db.Column(db.Text, nullable=True)  # 兴趣偏好(JSON)
    weak_points = db.Column(db.Text, nullable=True)  # 薄弱知识点(JSON)
    strong_points = db.Column(db.Text, nullable=True)  # 优势知识点(JSON)
    learning_goals = db.Column(db.Text, nullable=True)  # 学习目标(JSON)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 动态维度数据
    dimensions = db.relationship('StudentProfileDimension', backref='profile', lazy='dynamic',
                                 cascade='all, delete-orphan')

    def get_dimensions_dict(self):
        """获取所有维度数据为字典"""
        dims = {}
        for d in self.dimensions:
            dims[d.dimension_key] = {
                'name': d.dimension_name,
                'value': d.dimension_value,
                'score': d.score,
                'description': d.description,
            }
        return dims

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'major': self.major,
            'grade': self.grade,
            'knowledge_base': json.loads(self.knowledge_base) if self.knowledge_base else {},
            'learning_style': self.learning_style,
            'cognitive_level': self.cognitive_level,
            'interests': json.loads(self.interests) if self.interests else [],
            'weak_points': json.loads(self.weak_points) if self.weak_points else [],
            'strong_points': json.loads(self.strong_points) if self.strong_points else [],
            'learning_goals': json.loads(self.learning_goals) if self.learning_goals else [],
            'dimensions': self.get_dimensions_dict(),
            'last_updated': self.last_updated.isoformat() if self.last_updated else None,
        }


class StudentProfileDimension(db.Model):
    """学生画像维度（动态维度，不少于6个）"""
    __tablename__ = 'profile_dimensions'

    id = db.Column(db.Integer, primary_key=True)
    profile_id = db.Column(db.Integer, db.ForeignKey('student_profiles.id'), nullable=False)
    dimension_key = db.Column(db.String(50), nullable=False)  # 维度键
    dimension_name = db.Column(db.String(100), nullable=False)  # 维度名称
    dimension_value = db.Column(db.String(500), nullable=True)  # 维度值
    score = db.Column(db.Float, default=0.0)  # 评分(0-100)
    description = db.Column(db.Text, nullable=True)  # 维度描述
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class LearningResource(db.Model):
    """学习资源模型"""
    __tablename__ = 'learning_resources'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    resource_type = db.Column(db.String(50), nullable=False)  # document, mindmap, exercise, video, code, reading
    content = db.Column(db.Text, nullable=True)  # 文本内容
    file_path = db.Column(db.String(500), nullable=True)  # 文件路径
    tags = db.Column(db.Text, nullable=True)  # 标签(JSON)
    subject = db.Column(db.String(100), nullable=True)  # 科目
    difficulty = db.Column(db.Integer, default=1)  # 难度 1-5
    generated_by = db.Column(db.String(50), nullable=True)  # 生成方式: agent, manual
    creator_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    metadata_json = db.Column(db.Text, nullable=True)  # 额外元数据(JSON)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    view_count = db.Column(db.Integer, default=0)

    creator = db.relationship('User', backref='created_resources', foreign_keys=[creator_id])

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'resource_type': self.resource_type,
            'content': self.content,
            'file_path': self.file_path,
            'tags': json.loads(self.tags) if self.tags else [],
            'subject': self.subject,
            'difficulty': self.difficulty,
            'generated_by': self.generated_by,
            'creator_id': self.creator_id,
            'metadata': json.loads(self.metadata_json) if self.metadata_json else {},
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'view_count': self.view_count,
        }


class LearningPath(db.Model):
    """学习路径模型"""
    __tablename__ = 'learning_paths'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    subject = db.Column(db.String(100), nullable=True)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='active')  # active, completed, paused
    progress = db.Column(db.Float, default=0.0)  # 0-100
    total_nodes = db.Column(db.Integer, default=0)
    completed_nodes = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    nodes = db.relationship('LearningPathNode', backref='path', lazy='dynamic',
                            cascade='all, delete-orphan', order_by='LearningPathNode.order_index')

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'title': self.title,
            'subject': self.subject,
            'description': self.description,
            'status': self.status,
            'progress': self.progress,
            'total_nodes': self.total_nodes,
            'completed_nodes': self.completed_nodes,
            'nodes': [n.to_dict() for n in self.nodes],
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class LearningPathNode(db.Model):
    """学习路径节点"""
    __tablename__ = 'learning_path_nodes'

    id = db.Column(db.Integer, primary_key=True)
    path_id = db.Column(db.Integer, db.ForeignKey('learning_paths.id'), nullable=False)
    resource_id = db.Column(db.Integer, db.ForeignKey('learning_resources.id'), nullable=True)
    order_index = db.Column(db.Integer, nullable=False)
    node_type = db.Column(db.String(50), nullable=False)  # learn, practice, review, quiz
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    estimated_minutes = db.Column(db.Integer, default=30)
    status = db.Column(db.String(20), default='pending')  # pending, in_progress, completed
    score = db.Column(db.Float, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)

    resource = db.relationship('LearningResource', backref='path_nodes')

    def to_dict(self):
        return {
            'id': self.id,
            'path_id': self.path_id,
            'resource_id': self.resource_id,
            'order_index': self.order_index,
            'node_type': self.node_type,
            'title': self.title,
            'description': self.description,
            'estimated_minutes': self.estimated_minutes,
            'status': self.status,
            'score': self.score,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
        }


class KnowledgeBase(db.Model):
    """知识库文档模型"""
    __tablename__ = 'knowledge_base'

    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(256), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_type = db.Column(db.String(20), nullable=False)  # docx, pdf, txt, md
    file_size = db.Column(db.Integer, default=0)
    subject = db.Column(db.String(100), nullable=True)
    description = db.Column(db.Text, nullable=True)
    chunk_count = db.Column(db.Integer, default=0)
    is_indexed = db.Column(db.Boolean, default=False)
    uploader_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    uploader = db.relationship('User', backref='uploaded_docs', foreign_keys=[uploader_id])

    def to_dict(self):
        return {
            'id': self.id,
            'filename': self.filename,
            'file_type': self.file_type,
            'file_size': self.file_size,
            'subject': self.subject,
            'description': self.description,
            'chunk_count': self.chunk_count,
            'is_indexed': self.is_indexed,
            'uploader_id': self.uploader_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class StudyRecord(db.Model):
    """学习记录模型"""
    __tablename__ = 'study_records'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    resource_id = db.Column(db.Integer, db.ForeignKey('learning_resources.id'), nullable=True)
    action_type = db.Column(db.String(50), nullable=False)  # view, complete, quiz, generate
    duration_seconds = db.Column(db.Integer, default=0)
    score = db.Column(db.Float, nullable=True)
    detail = db.Column(db.Text, nullable=True)  # JSON details
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    resource = db.relationship('LearningResource', backref='study_records')

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'resource_id': self.resource_id,
            'action_type': self.action_type,
            'duration_seconds': self.duration_seconds,
            'score': self.score,
            'detail': json.loads(self.detail) if self.detail else {},
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class AssessmentRecord(db.Model):
    """评估记录模型"""
    __tablename__ = 'assessment_records'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    assessment_type = db.Column(db.String(50), nullable=False)  # quiz, comprehensive, periodic
    score = db.Column(db.Float, nullable=True)
    max_score = db.Column(db.Float, default=100.0)
    dimension_scores = db.Column(db.Text, nullable=True)  # JSON
    analysis = db.Column(db.Text, nullable=True)  # 分析结果
    suggestions = db.Column(db.Text, nullable=True)  # 改进建议
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref='assessments', foreign_keys=[user_id])

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'assessment_type': self.assessment_type,
            'score': self.score,
            'max_score': self.max_score,
            'dimension_scores': json.loads(self.dimension_scores) if self.dimension_scores else {},
            'analysis': self.analysis,
            'suggestions': self.suggestions,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
