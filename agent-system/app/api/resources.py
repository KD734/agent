"""
学习资源相关API
"""
import os
import json
from flask import Blueprint, request, jsonify, send_from_directory, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app import db
from app.models import LearningResource, KnowledgeBase, StudentProfile
from app.agents.content_agent import ContentAgent
from app.services.rag_service import rag_service

resources_bp = Blueprint('resources', __name__)
content_agent = ContentAgent()


@resources_bp.route('/', methods=['GET'])
@login_required
def get_resources():
    """获取资源列表"""
    resource_type = request.args.get('type')
    subject = request.args.get('subject')

    query = LearningResource.query
    if resource_type:
        query = query.filter_by(resource_type=resource_type)
    if subject:
        query = query.filter_by(subject=subject)

    resources = query.order_by(LearningResource.created_at.desc()).limit(50).all()
    return jsonify({'success': True, 'resources': [r.to_dict() for r in resources]})


@resources_bp.route('/generate', methods=['POST'])
@login_required
def generate_resource():
    """生成学习资源"""
    data = request.get_json()
    resource_type = data.get('resource_type', 'document')
    topic = data.get('topic', '')
    difficulty = data.get('difficulty', 3)

    if not topic:
        return jsonify({'success': False, 'message': '请提供主题'}), 400
    if resource_type not in ContentAgent.RESOURCE_TYPES:
        return jsonify({
            'success': False,
            'message': f'不支持的资源类型。支持: {", ".join(ContentAgent.RESOURCE_TYPES.keys())}'
        }), 400

    # 获取学生画像
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    profile_dict = profile.to_dict() if profile else None

    # 生成资源
    result = content_agent.generate_resource(
        resource_type=resource_type,
        topic=topic,
        student_profile=profile_dict,
        difficulty=difficulty,
    )

    if 'error' in result:
        return jsonify({'success': False, 'message': result['error']}), 500

    # 保存到数据库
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

    return jsonify({
        'success': True,
        'message': '资源生成成功',
        'resource': resource.to_dict(),
    })


@resources_bp.route('/<int:resource_id>', methods=['GET'])
@login_required
def get_resource(resource_id):
    """获取资源详情"""
    resource = LearningResource.query.get(resource_id)
    if not resource:
        return jsonify({'success': False, 'message': '资源不存在'}), 404

    resource.view_count += 1
    db.session.commit()

    return jsonify({'success': True, 'resource': resource.to_dict()})


@resources_bp.route('/types', methods=['GET'])
def get_resource_types():
    """获取资源类型列表"""
    return jsonify({
        'success': True,
        'types': ContentAgent.RESOURCE_TYPES,
    })


# ---- 知识库管理 ----

@resources_bp.route('/knowledge-base', methods=['GET'])
@login_required
def get_knowledge_base():
    """获取知识库文档列表"""
    docs = KnowledgeBase.query.order_by(KnowledgeBase.created_at.desc()).all()
    return jsonify({'success': True, 'documents': [d.to_dict() for d in docs]})


@resources_bp.route('/knowledge-base/upload', methods=['POST'])
@login_required
def upload_knowledge():
    """上传知识库文档"""
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': '请选择文件'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'message': '文件名不能为空'}), 400

    # 验证文件类型
    allowed_ext = {'.txt', '.md', '.docx', '.pdf'}
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed_ext:
        return jsonify({
            'success': False,
            'message': f'不支持的文件类型。支持: {", ".join(allowed_ext)}'
        }), 400

    # 保存文件
    filename = secure_filename(file.filename)
    kb_dir = os.path.join(current_app.config['KNOWLEDGE_BASE_DIR'], 'uploads')
    os.makedirs(kb_dir, exist_ok=True)
    file_path = os.path.join(kb_dir, filename)
    file.save(file_path)

    # 创建知识库记录
    kb = KnowledgeBase(
        filename=filename,
        file_path=file_path,
        file_type=ext[1:],
        file_size=os.path.getsize(file_path),
        subject=request.form.get('subject', ''),
        description=request.form.get('description', ''),
        uploader_id=current_user.id,
    )
    db.session.add(kb)

    # 索引到向量库
    try:
        chunk_count = rag_service.index_document(file_path)
        kb.chunk_count = chunk_count
        kb.is_indexed = True
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"知识库索引失败: {e}")
        kb.is_indexed = False

    db.session.commit()

    return jsonify({
        'success': True,
        'message': '上传成功',
        'document': kb.to_dict(),
    })


@resources_bp.route('/knowledge-base/index', methods=['POST'])
@login_required
def index_knowledge_base():
    """索引所有知识库文档"""
    kb_dir = current_app.config['KNOWLEDGE_BASE_DIR']
    results = rag_service.index_knowledge_base(kb_dir)

    # 更新数据库记录
    for filename, chunk_count in results.items():
        kb = KnowledgeBase.query.filter_by(filename=filename).first()
        if kb:
            kb.chunk_count = chunk_count
            kb.is_indexed = chunk_count > 0
        else:
            # 如果库中没有记录，创建一条
            import os
            file_path = os.path.join(kb_dir, 'uploads', filename)
            ext = os.path.splitext(filename)[1].lower()
            if os.path.exists(file_path):
                kb = KnowledgeBase(
                    filename=filename,
                    file_path=file_path,
                    file_type=ext[1:],
                    file_size=os.path.getsize(file_path),
                    chunk_count=chunk_count,
                    is_indexed=chunk_count > 0,
                    uploader_id=current_user.id,
                )
                db.session.add(kb)

    db.session.commit()
    return jsonify({'success': True, 'message': '索引完成', 'results': results})
