"""
预测控制器 - 仅保留 RFM 用户分群分析接口
"""
from flask import Blueprint, jsonify, request

from service.predictive_service import PredictiveService
from utils.response import error, success

predictive_bp = Blueprint("predictive", __name__)


@predictive_bp.route("/analytics", methods=["GET"])
def analytics():
    """获取 RFM 分析和用户分群数据"""
    history_days = request.args.get("history_days", default=180, type=int)
    try:
        data = PredictiveService.get_analytics(history_days=history_days)
        return jsonify(success(data))
    except Exception as exc:
        return jsonify(error(f"获取复购分析数据失败: {exc}"))
