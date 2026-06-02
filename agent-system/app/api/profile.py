"""
学生画像相关API
"""
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import StudentProfile, StudentProfileDimension
from app.agents.profile_agent import ProfileAgent

profile_bp = Blueprint('profile', __name__)
profile_agent = ProfileAgent()


@profile_bp.route('/', methods=['GET'])
@login_required
def get_profile():
    """获取学生画像"""
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    if not profile:
        return jsonify({'success': True, 'profile': None, 'message': '画像尚未构建'})

    return jsonify({'success': True, 'profile': profile.to_dict()})


@profile_bp.route('/update', methods=['POST'])
@login_required
def update_profile():
    """更新学生画像"""
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': '请提供画像数据'}), 400

    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    if not profile:
        profile = StudentProfile(user_id=current_user.id)
        db.session.add(profile)
        db.session.flush()

    # 更新基本信息
    for field in ('major', 'grade', 'learning_style', 'cognitive_level'):
        if field in data:
            setattr(profile, field, data[field])

    # 更新JSON字段
    json_fields = {
        'knowledge_base': 'knowledge_base',
        'interests': 'interests',
        'weak_points': 'weak_points',
        'strong_points': 'strong_points',
        'learning_goals': 'learning_goals',
    }
    import json
    for key, attr in json_fields.items():
        if key in data:
            setattr(profile, attr, json.dumps(data[key], ensure_ascii=False))

    # 更新维度
    if 'dimensions' in data:
        for dim_key, dim_data in data['dimensions'].items():
            dim = StudentProfileDimension.query.filter_by(
                profile_id=profile.id, dimension_key=dim_key
            ).first()
            if not dim:
                dim = StudentProfileDimension(
                    profile_id=profile.id,
                    dimension_key=dim_key,
                    dimension_name=ProfileAgent.DIMENSIONS.get(dim_key, {}).get('name', dim_key),
                )
                db.session.add(dim)
            dim.dimension_value = dim_data.get('value', '')
            dim.score = dim_data.get('score', 0)
            dim.description = dim_data.get('description', '')

    db.session.commit()
    return jsonify({'success': True, 'message': '画像更新成功', 'profile': profile.to_dict()})


@profile_bp.route('/chat', methods=['POST'])
@login_required
def profile_chat():
    """通过对话构建画像"""
    data = request.get_json()
    message = data.get('message', '')

    if not message:
        return jsonify({'success': False, 'message': '请输入消息'}), 400

    # 获取现有画像作为上下文
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    profile_context = profile.to_dict() if profile else None

    # 对话
    contextual_msg = message
    if profile_context:
        import json
        contextual_msg = f"[当前画像摘要: 专业={profile_context.get('major', '未知')}, 学习风格={profile_context.get('learning_style', '未知')}]\n{message}"

    response = profile_agent.chat(contextual_msg, use_rag=False)

    # 提取并保存画像信息到数据库（传入LLM响应以便解析 [SAVE_PROFILE] 标签）
    extracted = profile_agent.extract_profile_info(message, chat_response=response)
    for dim in extracted.get('dimensions', []):
        profile_agent.save_profile(
            user_id=current_user.id,
            dimension_key=dim['key'],
            value=dim['value'],
            score=dim.get('confidence', 0.5) * 100,
        )

    # 重新读取最新画像
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()

    return jsonify({
        'success': True,
        'response': response,
        'profile': profile.to_dict() if profile else None,
    })


@profile_bp.route('/dimensions', methods=['GET'])
@login_required
def get_dimensions():
    """获取画像维度定义"""
    return jsonify({
        'success': True,
        'dimensions': ProfileAgent.DIMENSIONS,
    })
