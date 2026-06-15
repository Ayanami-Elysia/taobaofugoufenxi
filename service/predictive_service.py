"""
简化版预测服务 - 仅保留 RFM、用户分群与可视化所需数据
"""
from typing import Any, Dict

from Predictive.simple_rfm_analysis import get_rfm_analysis_summary


class PredictiveService:
    """复购行为分析服务（简化版）"""

    @staticmethod
    def get_analytics(history_days: int = 180) -> Dict[str, Any]:
        """获取 RFM 分析和用户分群数据"""
        rfm_summary = get_rfm_analysis_summary(history_days=history_days)

        return {
            "definition": {
                "label_rule": "购买次数 >= 2 次即为复购用户",
                "feature_framework": "基础 RFM 模型（最近购买时间、购买频次、消费金额）",
                "cluster_method": "K-Means 简单聚类（3类）",
            },
            "summary": {
                "total_users": rfm_summary["summary"]["total_users"],
                "repurchase_users": rfm_summary["summary"]["repurchase_users"],
                "repurchase_rate": rfm_summary["summary"]["repurchase_rate"],
                "avg_purchase_amount": rfm_summary["summary"]["avg_monetary"],
                "avg_purchase_frequency": rfm_summary["summary"]["avg_frequency"],
                "avg_recency_days": rfm_summary["summary"]["avg_recency"],
                "avg_repurchase_gap_days": 0.0,
            },
            "segment_distribution": rfm_summary["cluster_distribution"],
            "segment_profiles": rfm_summary["cluster_profiles"],
            "top_users": rfm_summary["top_users"],
            "repurchase_by_frequency": rfm_summary["repurchase_by_frequency"],
        }
