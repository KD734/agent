"""
管理员API - 用户管理、数据分析大屏
"""
import json
from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import User, LearningResource, StudyRecord, AssessmentRecord, LearningPath, KnowledgeBase

admin_bp = Blueprint('admin', __name__)


def admin_required(f):
    """管理员权限装饰器"""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if current_user.role != 'admin':
            return jsonify({'success': False, 'message': '需要管理员权限'}), 403
        return f(*args, **kwargs)
    return decorated


@admin_bp.route('/users', methods=['GET'])
@login_required
@admin_required
def get_users():
    """获取用户列表"""
    role = request.args.get('role')
    query = User.query
    if role:
        query = query.filter_by(role=role)
    users = query.order_by(User.created_at.desc()).all()
    return jsonify({'success': True, 'users': [u.to_dict() for u in users]})


@admin_bp.route('/users/<int:user_id>', methods=['PUT'])
@login_required
@admin_required
def update_user(user_id):
    """更新用户信息"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404

    data = request.get_json()
    if 'role' in data and data['role'] in ('student', 'teacher', 'admin'):
        user.role = data['role']
    if 'is_active' in data:
        user.is_active = data['is_active']

    db.session.commit()
    return jsonify({'success': True, 'message': '更新成功', 'user': user.to_dict()})


@admin_bp.route('/users/<int:user_id>', methods=['DELETE'])
@login_required
@admin_required
def delete_user(user_id):
    """删除用户"""
    user = User.query.get(user_id)
    if not user:
        return jsonify({'success': False, 'message': '用户不存在'}), 404
    if user.id == current_user.id:
        return jsonify({'success': False, 'message': '不能删除自己'}), 400

    db.session.delete(user)
    db.session.commit()
    return jsonify({'success': True, 'message': '删除成功'})


@admin_bp.route('/dashboard', methods=['GET'])
@login_required
@admin_required
def get_dashboard():
    """管理大屏数据"""
    now = datetime.utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=today_start.weekday())

    # 基础统计
    total_users = User.query.count()
    total_students = User.query.filter_by(role='student').count()
    total_resources = LearningResource.count()
    total_paths = LearningPath.query.count()

    # 今日活跃
    today_records = StudyRecord.query.filter(StudyRecord.created_at >= today_start).count()
    today_active_users = db.session.query(StudyRecord.user_id).filter(
        StudyRecord.created_at >= today_start
    ).distinct().count()

    # 本周活跃
    week_records = StudyRecord.query.filter(StudyRecord.created_at >= week_start).count()
    week_active_users = db.session.query(StudyRecord.user_id).filter(
        StudyRecord.created_at >= week_start
    ).distinct().count()

    # 资源类型分布
    resource_types = db.session.query(
        LearningResource.resource_type,
        db.func.count(LearningResource.id)
    ).group_by(LearningResource.resource_type).all()

    # 近期学习记录
    recent_records = StudyRecord.query.order_by(
        StudyRecord.created_at.desc()
    ).limit(20).all()

    # 知识点掌握情况（从评估记录中汇总）
    assessments = AssessmentRecord.query.order_by(
        AssessmentRecord.created_at.desc()
    ).limit(50).all()

    avg_score = db.session.query(db.func.avg(AssessmentRecord.score)).scalar() or 0

    return jsonify({
        'success': True,
        'data': {
            'users': {
                'total': total_users,
                'students': total_students,
                'today_active': today_active_users,
                'week_active': week_active_users,
            },
            'resources': {
                'total': total_resources,
                'type_distribution': {rt: count for rt, count in resource_types},
            },
            'activity': {
                'today_records': today_records,
                'week_records': week_records,
            },
            'learning': {
                'total_paths': total_paths,
                'avg_assessment_score': round(avg_score, 1),
                'total_assessments': len(assessments),
            },
            'recent_activity': [r.to_dict() for r in recent_records[:10]],
        }
    })


@admin_bp.route('/stats/teacher', methods=['GET'])
@login_required
def teacher_stats():
    """教师端统计（教师和管理员可用）"""
    if current_user.role not in ('teacher', 'admin'):
        return jsonify({'success': False, 'message': '权限不足'}), 403

    now = datetime.utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # 教学效率指标
    today_generations = LearningResource.query.filter(
        LearningResource.created_at >= today_start,
        LearningResource.generated_by == 'agent',
    ).count()

    # 高频错误知识点
    weak_areas = {}
    assessments = AssessmentRecord.query.order_by(AssessmentRecord.created_at.desc()).limit(100).all()
    for a in assessments:
        if a.suggestions:
            try:
                suggestions = json.loads(a.suggestions) if isinstance(a.suggestions, str) else {}
            except:
                suggestions = {}

    return jsonify({
        'success': True,
        'data': {
            'today_generations': today_generations,
            'total_students': User.query.filter_by(role='student').count(),
            'total_resources': LearningResource.count(),
        }
    })
