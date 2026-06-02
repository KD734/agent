"""
认证相关API
"""
import hashlib
from flask import Blueprint, request, jsonify, session
from flask_login import login_user, logout_user, login_required, current_user
from app import db, login_manager
from app.models import User

auth_bp = Blueprint('auth', __name__)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@auth_bp.route('/login', methods=['POST'])
def login():
    """用户登录"""
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': '请提供登录信息'}), 400

    username = data.get('username', '').strip()
    password = data.get('password', '')

    if not username or not password:
        return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400

    user = User.query.filter_by(username=username).first()
    if not user:
        return jsonify({'success': False, 'message': '用户名或密码错误'}), 401

    # 简单密码验证（生产环境应使用bcrypt等）
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    if user.password_hash != password_hash:
        return jsonify({'success': False, 'message': '用户名或密码错误'}), 401

    if not user.is_active:
        return jsonify({'success': False, 'message': '账户已被禁用'}), 403

    login_user(user, remember=data.get('remember', False))
    return jsonify({
        'success': True,
        'message': '登录成功',
        'user': user.to_dict(),
    })


@auth_bp.route('/register', methods=['POST'])
def register():
    """用户注册"""
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': '请提供注册信息'}), 400

    username = data.get('username', '').strip()
    password = data.get('password', '')
    email = data.get('email', '').strip() or None
    role = data.get('role', 'student')

    if not username or len(username) < 2:
        return jsonify({'success': False, 'message': '用户名至少2个字符'}), 400
    if not password or len(password) < 6:
        return jsonify({'success': False, 'message': '密码至少6个字符'}), 400
    if role not in ('student', 'teacher', 'admin'):
        return jsonify({'success': False, 'message': '无效的角色'}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({'success': False, 'message': '用户名已存在'}), 400

    user = User(
        username=username,
        password_hash=hashlib.sha256(password.encode()).hexdigest(),
        email=email,
        role=role,
    )
    db.session.add(user)
    db.session.commit()

    login_user(user)
    return jsonify({
        'success': True,
        'message': '注册成功',
        'user': user.to_dict(),
    }), 201


@auth_bp.route('/logout', methods=['POST'])
@login_required
def logout():
    """退出登录"""
    logout_user()
    return jsonify({'success': True, 'message': '已退出登录'})


@auth_bp.route('/me', methods=['GET'])
@login_required
def get_current_user():
    """获取当前用户信息"""
    return jsonify({
        'success': True,
        'user': current_user.to_dict(),
    })


@auth_bp.route('/check', methods=['GET'])
def check_login():
    """检查登录状态"""
    if current_user.is_authenticated:
        return jsonify({'success': True, 'authenticated': True, 'user': current_user.to_dict()})
    return jsonify({'success': True, 'authenticated': False, 'user': None})
