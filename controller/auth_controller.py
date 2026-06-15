from flask import Blueprint, request, jsonify, session
from service.auth_service import AuthService
from utils.response import success, error
from utils.auth_utils import set_user_session, clear_user_session, get_current_user
import logging

logger = logging.getLogger(__name__)

# 创建认证蓝图
auth_bp = Blueprint('auth', __name__)

# 初始化认证服务
auth_service = AuthService()

@auth_bp.route('/login', methods=['POST'])
def login():
    """用户登录"""
    try:
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        
        if not username or not password:
            return jsonify(error("用户名和密码不能为空"))
        
        # 验证用户登录
        user = auth_service.login(username, password)
        if user:
            # 设置用户会话
            set_user_session(user)
            
            # 根据角色确定跳转页面
            if user['role'] == 'user':
                redirect_url = '/admin/index.html'
            else:
                redirect_url = '/admin/index.html'
            
            logger.info(f"用户 {username} 登录成功，角色: {user['role']}")
            return jsonify(success({
                'user': user,
                'redirect_url': redirect_url
            }, "登录成功"))
        else:
            return jsonify(error("用户名或密码错误"))
            
    except Exception as e:
        logger.error(f"登录异常: {e}")
        return jsonify(error("登录失败，请稍后重试"))

@auth_bp.route('/register', methods=['POST'])
def register():
    """用户注册"""
    try:
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        nickname = data.get('nickname')
        email = data.get('email')
        phone = data.get('phone')
        
        if not username or not password:
            return jsonify(error("用户名和密码不能为空"))
        
        # 注册用户
        result = auth_service.register(username, password, nickname, email, phone)
        if result:
            logger.info(f"用户 {username} 注册成功")
            return jsonify(success(None, "注册成功"))
        else:
            return jsonify(error("注册失败，用户名可能已存在"))
            
    except Exception as e:
        logger.error(f"注册异常: {e}")
        return jsonify(error("注册失败，请稍后重试"))

@auth_bp.route('/logout', methods=['POST'])
def logout():
    """用户登出"""
    try:
        # 清除用户会话
        clear_user_session()
        logger.info("用户登出成功")
        return jsonify(success(None, "登出成功"))
        
    except Exception as e:
        logger.error(f"登出异常: {e}")
        return jsonify(error("登出失败"))

@auth_bp.route('/userinfo', methods=['GET'])
def get_user_info():
    """获取当前用户信息"""
    try:
        user = get_current_user()
        if user:
            return jsonify(success(user, "获取用户信息成功"))
        else:
            return jsonify(error("用户未登录", 401))
            
    except Exception as e:
        logger.error(f"获取用户信息异常: {e}")
        return jsonify(error("获取用户信息失败"))

@auth_bp.route('/check-auth', methods=['GET'])
def check_auth():
    """检查用户认证状态"""
    try:
        user = get_current_user()
        if user:
            # 根据角色确定可访问的页面
            if user['role'] == 'user':
                available_pages = ['/front/index.html', '/front/about.html', '/front/profile.html']
            else:
                available_pages = ['/admin/index.html', '/admin/users.html', '/admin/profile.html']
            
            return jsonify(success({
                'authenticated': True,
                'user': user,
                'available_pages': available_pages
            }, "用户已认证"))
        else:
            return jsonify(success({
                'authenticated': False,
                'user': None,
                'available_pages': ['/login', '/register']
            }, "用户未认证"))
            
    except Exception as e:
        logger.error(f"检查认证状态异常: {e}")
        return jsonify(error("检查认证状态失败"))
