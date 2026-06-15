"""
简化版复购分析模块
仅保留 RFM、用户分群、可视化所需内容
"""
import os
import sys
from datetime import datetime, timedelta
from typing import Dict

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from utils.db_utils import execute_query

RFM_COLUMNS = ["recency_days", "purchase_frequency", "purchase_amount"]
CLUSTER_FEATURES = ["recency_days", "purchase_frequency", "purchase_amount", "browse_count"]


def load_behavior_frames(history_days: int = 180) -> Dict[str, pd.DataFrame]:
    cutoff = (datetime.now() - timedelta(days=history_days)).strftime("%Y-%m-%d 00:00:00")

    users = pd.DataFrame(
        execute_query(
            """
            SELECT
                u.user_id,
                COALESCE(CASE WHEN pu.role = 'user' THEN pu.username END, CONCAT('user_', u.user_id)) AS username,
                COALESCE(NULLIF(CASE WHEN pu.role = 'user' THEN pu.nickname END, ''), CONCAT('用户', u.user_id)) AS nickname
            FROM (
                SELECT user_id FROM py_user_browse
                UNION
                SELECT user_id FROM py_user_purchase
                UNION
                SELECT user_id FROM py_user_favorite
            ) u
            LEFT JOIN py_user pu ON pu.id = u.user_id
            ORDER BY u.user_id
            """
        ),
        columns=["user_id", "username", "nickname"],
    )

    purchase = pd.DataFrame(
        execute_query(
            """
            SELECT user_id, product_id, action_time, quantity, amount, status
            FROM py_user_purchase
            WHERE action_time >= %s
            """,
            [cutoff],
        ),
        columns=["user_id", "product_id", "action_time", "quantity", "amount", "status"],
    )

    browse = pd.DataFrame(
        execute_query(
            """
            SELECT user_id, product_id, action_time
            FROM py_user_browse
            WHERE action_time >= %s
            """,
            [cutoff],
        ),
        columns=["user_id", "product_id", "action_time"],
    )

    favorite = pd.DataFrame(
        execute_query(
            """
            SELECT user_id, product_id, action_time
            FROM py_user_favorite
            WHERE action_time >= %s
            """,
            [cutoff],
        ),
        columns=["user_id", "product_id", "action_time"],
    )

    return {"users": users, "purchase": purchase, "browse": browse, "favorite": favorite}


def build_feature_dataset(history_days: int = 180) -> pd.DataFrame:
    data = load_behavior_frames(history_days)
    users = data["users"]
    purchase = data["purchase"]
    browse = data["browse"]
    favorite = data["favorite"]

    if purchase.empty:
        return pd.DataFrame()

    purchase = purchase.copy()
    purchase["action_time"] = pd.to_datetime(purchase["action_time"])
    now = datetime.now()

    rfm = purchase.groupby("user_id").agg(
        recency_days=("action_time", lambda x: (now - x.max()).days),
        purchase_frequency=("product_id", "count"),
        purchase_amount=("amount", "sum"),
    ).reset_index()
    rfm["avg_order_value"] = np.where(
        rfm["purchase_frequency"] > 0,
        rfm["purchase_amount"] / rfm["purchase_frequency"],
        0,
    )

    result = users.merge(rfm, on="user_id", how="left")
    result = result.fillna(
        {
            "recency_days": 999,
            "purchase_frequency": 0,
            "purchase_amount": 0,
            "avg_order_value": 0,
        }
    )

    if not browse.empty:
        browse_count = browse.groupby("user_id").size().reset_index(name="browse_count")
        result = result.merge(browse_count, on="user_id", how="left")
    if "browse_count" not in result.columns:
        result["browse_count"] = 0
    result["browse_count"] = result["browse_count"].fillna(0)

    if not favorite.empty:
        favorite_count = favorite.groupby("user_id").size().reset_index(name="favorite_count")
        result = result.merge(favorite_count, on="user_id", how="left")
    if "favorite_count" not in result.columns:
        result["favorite_count"] = 0
    result["favorite_count"] = result["favorite_count"].fillna(0)

    result["repurchase_label"] = (result["purchase_frequency"] >= 2).astype(int)
    result["user_name"] = result["nickname"].fillna("").replace("", np.nan).fillna(result["username"])
    return result


def perform_kmeans_clustering(dataset: pd.DataFrame, n_clusters: int = 3) -> pd.DataFrame:
    dataset = dataset.copy()
    if dataset.empty:
        dataset["cluster_id"] = []
        dataset["cluster_name"] = []
        return dataset

    cluster_total = max(2, min(n_clusters, len(dataset))) if len(dataset) > 1 else 1
    if cluster_total == 1:
        dataset["cluster_id"] = 0
        dataset["cluster_name"] = "普通用户"
        return dataset

    scaler = StandardScaler()
    features_scaled = scaler.fit_transform(dataset[CLUSTER_FEATURES])
    kmeans = KMeans(n_clusters=cluster_total, random_state=42, n_init=10)
    dataset["cluster_id"] = kmeans.fit_predict(features_scaled)

    cluster_names = {}
    for cluster_id, group in dataset.groupby("cluster_id"):
        avg_freq = group["purchase_frequency"].mean()
        avg_amount = group["purchase_amount"].mean()
        avg_recency = group["recency_days"].mean()
        if avg_freq >= 3 and avg_amount >= 500:
            cluster_names[int(cluster_id)] = "高价值用户"
        elif avg_recency <= 45 and avg_freq >= 2:
            cluster_names[int(cluster_id)] = "活跃用户"
        else:
            cluster_names[int(cluster_id)] = "普通用户"

    dataset["cluster_name"] = dataset["cluster_id"].map(cluster_names)
    return dataset


def get_rfm_analysis_summary(history_days: int = 180, cluster_count: int = 3) -> Dict:
    dataset = build_feature_dataset(history_days=history_days)
    if dataset.empty:
        return {
            "summary": {
                "total_users": 0,
                "repurchase_users": 0,
                "repurchase_rate": 0.0,
                "avg_frequency": 0.0,
                "avg_monetary": 0.0,
                "avg_recency": 0.0,
            },
            "cluster_distribution": [],
            "cluster_profiles": [],
            "top_users": [],
            "repurchase_by_frequency": [],
        }

    dataset = perform_kmeans_clustering(dataset, n_clusters=cluster_count)

    summary = {
        "total_users": int(len(dataset)),
        "repurchase_users": int(dataset["repurchase_label"].sum()),
        "repurchase_rate": float(dataset["repurchase_label"].mean()) if len(dataset) else 0.0,
        "avg_frequency": float(dataset["purchase_frequency"].mean()) if len(dataset) else 0.0,
        "avg_monetary": float(dataset["purchase_amount"].mean()) if len(dataset) else 0.0,
        "avg_recency": float(dataset["recency_days"].mean()) if len(dataset) else 0.0,
    }

    cluster_distribution = [
        {"name": name, "value": int(count)}
        for name, count in dataset["cluster_name"].value_counts().items()
    ]

    cluster_profiles = []
    for cluster_id, group in dataset.groupby("cluster_id"):
        cluster_profiles.append(
            {
                "cluster_id": int(cluster_id),
                "cluster_name": group["cluster_name"].iloc[0],
                "user_count": int(len(group)),
                "avg_recency": float(group["recency_days"].mean()),
                "avg_frequency": float(group["purchase_frequency"].mean()),
                "avg_monetary": float(group["purchase_amount"].mean()),
                "repurchase_rate": float(group["repurchase_label"].mean()),
            }
        )
    cluster_profiles.sort(key=lambda item: item["user_count"], reverse=True)

    top_users = []
    for _, row in dataset.sort_values(["purchase_amount", "purchase_frequency"], ascending=[False, False]).head(10).iterrows():
        top_users.append(
            {
                "user_id": int(row["user_id"]),
                "user_name": row["user_name"],
                "cluster_name": row["cluster_name"],
                "recency_days": float(row["recency_days"]),
                "frequency": int(row["purchase_frequency"]),
                "monetary": float(row["purchase_amount"]),
                "is_repurchase": int(row["repurchase_label"]),
            }
        )

    frequency_dist = dataset["purchase_frequency"].value_counts().sort_index()
    repurchase_by_frequency = [
        {"frequency": int(freq), "user_count": int(count)}
        for freq, count in frequency_dist.items()
    ]

    return {
        "summary": summary,
        "cluster_distribution": cluster_distribution,
        "cluster_profiles": cluster_profiles,
        "top_users": top_users,
        "repurchase_by_frequency": repurchase_by_frequency,
    }
