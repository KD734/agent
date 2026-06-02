"""
智能体管理API - 供前端调用各智能体的专用接口
"""
import json
from flask import Blueprint, request, jsonify, Response, stream_with_context
from flask_login import login_required, current_user
from app import db
from app.models import StudentProfile
from app.agents import orchestrator
from app.agents.profile_agent import ProfileAgent
from app.agents.content_agent import ContentAgent
from app.agents.path_agent import LearningPathAgent
from app.agents.tutor_agent import TutorAgent
from app.agents.assessment_agent import AssessmentAgent

agents_bp = Blueprint('agents', __name__)

# 智能体注册表
AGENTS = {
    'orchestrator': orchestrator,
    'profile': ProfileAgent(),
    'content': ContentAgent(),
    'path': LearningPathAgent(),
    'tutor': TutorAgent(),
    'assessment': AssessmentAgent(),
}


@agents_bp.route('/list', methods=['GET'])
def list_agents():
    """列出所有可用智能体"""
    agents_info = [
        {'id': 'orchestrator', 'name': '智能协调员', 'description': '总控智能体，协调各个智能体协同工作',
         'icon': '🎯', 'capabilities': ['任务分发', '多智能体协同', '结果汇总']},
        {'id': 'profile', 'name': '画像构建师', 'description': '通过对话了解你，构建专属学习画像',
         'icon': '👤', 'capabilities': ['画像构建', '动态更新', '学习诊断']},
        {'id': 'content', 'name': '资源创作师', 'description': '生成文档、思维导图、练习题等学习资源',
         'icon': '📝', 'capabilities': ['文档生成', '思维导图', '题目生成', '视频脚本', '代码案例']},
        {'id': 'path', 'name': '路径规划师', 'description': '规划个性化学习路径，动态调整学习计划',
         'icon': '🗺️', 'capabilities': ['路径规划', '进度跟踪', '动态调整']},
        {'id': 'tutor', 'name': '智能辅导员', 'description': '随时答疑解惑，苏格拉底式引导学习',
         'icon': '💡', 'capabilities': ['答疑解惑', '概念讲解', '解题辅导']},
        {'id': 'assessment', 'name': '评估分析师', 'description': '多维度评估学习效果，生成改进建议',
         'icon': '📊', 'capabilities': ['测验生成', '答案评估', '综合分析']},
    ]
    return jsonify({'success': True, 'agents': agents_info})


@agents_bp.route('/chat', methods=['POST'])
@login_required
def agent_chat():
    """与指定智能体对话"""
    data = request.get_json()
    agent_id = data.get('agent_id', 'orchestrator')
    message = data.get('message', '')
    use_rag = data.get('use_rag', True)
    stream = data.get('stream', False)

    if not message:
        return jsonify({'success': False, 'message': '请输入消息'}), 400

    agent = AGENTS.get(agent_id)
    if not agent:
        return jsonify({'success': False, 'message': f'智能体"{agent_id}"不存在'}), 404

    # 获取画像上下文
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()

    # 画像上下文注入
    contextual_msg = message
    if profile and agent_id != 'profile':
        import json as j
        profile_data = profile.to_dict()
        dims = profile_data.get('dimensions', {})
        profile_summary = f"[学习画像: 专业={profile_data.get('major', '未知')}, 学习风格={dims.get('learning_style', {}).get('value', '未知')}, 认知水平={dims.get('cognitive_level', {}).get('value', '未知')}]"
        contextual_msg = f"{profile_summary}\n{message}"

    try:
        response = agent.chat(contextual_msg, use_rag=use_rag)

        # 如果使用的是画像智能体，自动提取并保存画像信息
        if agent_id == 'profile' and hasattr(agent, 'extract_profile_info'):
            extracted = agent.extract_profile_info(message, chat_response=response)
            for dim in extracted.get('dimensions', []):
                agent.save_profile(
                    user_id=current_user.id,
                    dimension_key=dim['key'],
                    value=dim['value'],
                    score=dim.get('confidence', 0.5) * 100,
                )

        return jsonify({'success': True, 'response': response, 'agent_id': agent_id})
    except Exception as e:
        return jsonify({'success': False, 'message': f'处理出错: {str(e)}'}), 500


@agents_bp.route('/generate', methods=['POST'])
@login_required
def agent_generate():
    """使用内容智能体生成资源"""
    data = request.get_json()
    resource_type = data.get('resource_type', 'document')
    topic = data.get('topic', '')
    difficulty = data.get('difficulty', 3)

    if not topic:
        return jsonify({'success': False, 'message': '请提供主题'}), 400

    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    content_agent = AGENTS['content']
    result = content_agent.generate_resource(
        resource_type=resource_type,
        topic=topic,
        student_profile=profile.to_dict() if profile else None,
        difficulty=difficulty,
    )

    if 'error' in result:
        return jsonify({'success': False, 'message': result['error']}), 500

    # 保存到数据库
    from app.models import LearningResource
    resource = LearningResource(
        title=result.get('title', topic),
        resource_type=resource_type,
        content=result.get('content', ''),
        tags=json.dumps([topic, resource_type, f'难度{difficulty}'], ensure_ascii=False),
        subject=topic,
        difficulty=difficulty,
        generated_by='agent',
        creator_id=current_user.id,
        metadata_json=json.dumps({
            'generation_params': data,
            'resource_info': ContentAgent.RESOURCE_TYPES.get(resource_type),
        }, ensure_ascii=False),
    )
    db.session.add(resource)
    db.session.commit()

    return jsonify({'success': True, 'resource': resource.to_dict()})


@agents_bp.route('/plan-path', methods=['POST'])
@login_required
def agent_plan_path():
    """使用路径智能体规划学习路径"""
    data = request.get_json()
    subject = data.get('subject', '')
    hours = data.get('total_hours', 40)

    if not subject:
        return jsonify({'success': False, 'message': '请提供学习主题'}), 400

    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    path_agent = AGENTS['path']
    plan = path_agent.plan_learning_path(
        subject=subject,
        profile=profile.to_dict() if profile else None,
        total_hours=hours,
    )

    return jsonify({'success': True, 'plan': plan})


@agents_bp.route('/generate-quiz', methods=['POST'])
@login_required
def agent_generate_quiz():
    """生成测验"""
    data = request.get_json()
    subject = data.get('subject', '软件工程')
    num = data.get('num_questions', 10)
    diff = data.get('difficulty', 'medium')

    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    assessment_agent = AGENTS['assessment']
    quiz = assessment_agent.generate_quiz(
        subject=subject,
        num_questions=num,
        difficulty=diff,
        profile=profile.to_dict() if profile else None,
    )

    return jsonify({'success': True, 'quiz': quiz})
