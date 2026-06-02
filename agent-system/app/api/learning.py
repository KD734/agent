"""
学习相关API - 学习路径、辅导、评估
"""
import json
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import (LearningPath, LearningPathNode, LearningResource,
                         StudyRecord, AssessmentRecord, StudentProfile)
from app.agents import orchestrator
from app.agents.path_agent import LearningPathAgent
from app.agents.tutor_agent import TutorAgent
from app.agents.assessment_agent import AssessmentAgent

learning_bp = Blueprint('learning', __name__)
path_agent = LearningPathAgent()
tutor_agent = TutorAgent()
assessment_agent = AssessmentAgent()


@learning_bp.route('/chat', methods=['POST'])
@login_required
def chat():
    """与智能体对话 - 统一入口"""
    data = request.get_json()
    message = data.get('message', '')
    context = data.get('context', {})

    if not message:
        return jsonify({'success': False, 'message': '请输入消息'}), 400

    # 获取画像上下文
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    if profile:
        context['profile'] = profile.to_dict()

    # 处理消息
    result = orchestrator.process_message(current_user.id, message, context)

    # 记录学习行为
    record = StudyRecord(
        user_id=current_user.id,
        action_type='chat',
        detail=json.dumps({'agent_used': result.get('agent_used'), 'message': message[:200]},
                          ensure_ascii=False),
    )
    db.session.add(record)
    db.session.commit()

    return jsonify({
        'success': True,
        **result,
    })


@learning_bp.route('/paths', methods=['GET'])
@login_required
def get_paths():
    """获取学习路径列表"""
    paths = LearningPath.query.filter_by(user_id=current_user.id).order_by(
        LearningPath.updated_at.desc()
    ).all()
    return jsonify({'success': True, 'paths': [p.to_dict() for p in paths]})


@learning_bp.route('/paths', methods=['POST'])
@login_required
def create_path():
    """创建学习路径"""
    data = request.get_json()
    subject = data.get('subject', '')
    if not subject:
        return jsonify({'success': False, 'message': '请指定学习主题'}), 400

    # 获取画像
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()

    # 规划路径
    path_data = path_agent.plan_learning_path(
        subject=subject,
        profile=profile.to_dict() if profile else None,
        total_hours=data.get('total_hours', 40),
    )

    # 保存到数据库
    learning_path = LearningPath(
        user_id=current_user.id,
        title=path_data.get('title', f'{subject}学习路径'),
        subject=subject,
        description=path_data.get('description', ''),
        total_nodes=len(path_data.get('nodes', [])),
    )
    db.session.add(learning_path)
    db.session.flush()

    for i, node_data in enumerate(path_data.get('nodes', [])):
        node = LearningPathNode(
            path_id=learning_path.id,
            order_index=i,
            node_type=node_data.get('type', 'learn'),
            title=node_data.get('title', f'第{i+1}步'),
            description=node_data.get('description', ''),
            estimated_minutes=node_data.get('estimated_hours', 1) * 60,
        )
        db.session.add(node)

    db.session.commit()

    return jsonify({
        'success': True,
        'message': '学习路径创建成功',
        'path': learning_path.to_dict(),
    })


@learning_bp.route('/paths/<int:path_id>', methods=['GET'])
@login_required
def get_path(path_id):
    """获取学习路径详情"""
    path = LearningPath.query.filter_by(id=path_id, user_id=current_user.id).first()
    if not path:
        return jsonify({'success': False, 'message': '学习路径不存在'}), 404
    return jsonify({'success': True, 'path': path.to_dict()})


@learning_bp.route('/paths/<int:path_id>/nodes/<int:node_id>/complete', methods=['POST'])
@login_required
def complete_node(path_id, node_id):
    """完成学习节点"""
    path = LearningPath.query.filter_by(id=path_id, user_id=current_user.id).first()
    if not path:
        return jsonify({'success': False, 'message': '学习路径不存在'}), 404

    node = LearningPathNode.query.filter_by(id=node_id, path_id=path_id).first()
    if not node:
        return jsonify({'success': False, 'message': '节点不存在'}), 404

    from datetime import datetime
    node.status = 'completed'
    node.completed_at = datetime.utcnow()

    # 更新进度
    path.completed_nodes = LearningPathNode.query.filter_by(
        path_id=path_id, status='completed'
    ).count()
    path.progress = (path.completed_nodes / path.total_nodes * 100) if path.total_nodes > 0 else 0

    if path.progress >= 100:
        path.status = 'completed'

    db.session.commit()

    return jsonify({
        'success': True,
        'message': '节点已完成',
        'path': path.to_dict(),
    })


@learning_bp.route('/tutor', methods=['POST'])
@login_required
def tutor():
    """智能辅导"""
    data = request.get_json()
    question = data.get('question', '')

    if not question:
        return jsonify({'success': False, 'message': '请输入问题'}), 400

    response = tutor_agent.chat(question, use_rag=True)

    # 记录
    record = StudyRecord(
        user_id=current_user.id,
        action_type='tutor',
        detail=json.dumps({'question': question[:200]}, ensure_ascii=False),
    )
    db.session.add(record)
    db.session.commit()

    return jsonify({'success': True, 'response': response})


@learning_bp.route('/assessment/quiz', methods=['POST'])
@login_required
def generate_quiz():
    """生成测验"""
    data = request.get_json()
    subject = data.get('subject', '软件工程')
    num = data.get('num_questions', 10)
    difficulty = data.get('difficulty', 'medium')

    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    quiz = assessment_agent.generate_quiz(
        subject=subject,
        num_questions=num,
        difficulty=difficulty,
        profile=profile.to_dict() if profile else None,
    )

    return jsonify({'success': True, 'quiz': quiz})


@learning_bp.route('/assessment/submit', methods=['POST'])
@login_required
def submit_assessment():
    """提交评估答案"""
    data = request.get_json()
    answers = data.get('answers', [])
    quiz = data.get('quiz', {})

    if not answers:
        return jsonify({'success': False, 'message': '请提供答案'}), 400

    result = assessment_agent.evaluate_answers(answers, quiz)

    # 保存评估记录
    record = AssessmentRecord(
        user_id=current_user.id,
        assessment_type='quiz',
        score=result.get('total_score'),
        max_score=100,
        dimension_scores=json.dumps(result.get('dimension_scores', {}), ensure_ascii=False),
        analysis=result.get('analysis', ''),
        suggestions=result.get('suggestions', ''),
    )
    db.session.add(record)
    db.session.commit()

    return jsonify({'success': True, 'result': {**result, 'record_id': record.id}})


@learning_bp.route('/records', methods=['GET'])
@login_required
def get_records():
    """获取学习记录"""
    records = StudyRecord.query.filter_by(user_id=current_user.id).order_by(
        StudyRecord.created_at.desc()
    ).limit(50).all()

    return jsonify({'success': True, 'records': [r.to_dict() for r in records]})


@learning_bp.route('/assessments', methods=['GET'])
@login_required
def get_assessments():
    """获取评估记录"""
    assessments = AssessmentRecord.query.filter_by(user_id=current_user.id).order_by(
        AssessmentRecord.created_at.desc()
    ).all()

    return jsonify({'success': True, 'assessments': [a.to_dict() for a in assessments]})
