"""
生成用户行为模拟数据脚本
支持：浏览、收藏、购买、评分
数据来源：现有 py_product_clean、py_user

Usage:
  python Spider/generate_user_behavior_data.py --count 500 --types browse,favorite,purchase,rating --clear
Params:
  --count/-n   每种行为生成的记录数（默认500）
  --types/-t   逗号分隔行为类型 browse|favorite|purchase|rating（默认全生成）
  --clear      生成前清空四张行为表
"""

import argparse
import os
import sys
import random
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Tuple

import mysql.connector
import pandas as pd

# 让脚本可引用项目根目录下的 utils
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from utils.hdfs_utils import upload_to_hdfs

# 数据库配置与项目保持一致
DB_CONFIG: Dict[str, Any] = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": "123456",
    "database": "0_71216taobaoshujukeshihuafenxi",
    "charset": "utf8mb4",
    "auth_plugin": "mysql_native_password",
}

TABLES = {
    "browse": "py_user_browse",
    "favorite": "py_user_favorite",
    "purchase": "py_user_purchase",
    "rating": "py_user_rating",
}


def get_conn():
    return mysql.connector.connect(**DB_CONFIG)


def fetch_ids(conn, table: str, col: str) -> List[int]:
    with conn.cursor() as cur:
        cur.execute(f"SELECT {col} FROM {table}")
        return [row[0] for row in cur.fetchall()]


def fetch_products(conn) -> List[Tuple[int, Decimal, int]]:
    with conn.cursor() as cur:
        cur.execute("SELECT id, price, IFNULL(sales,0) FROM py_product_clean")
        return [(row[0], row[1], row[2]) for row in cur.fetchall()]


def clear_tables(conn, types: List[str]):
    with conn.cursor() as cur:
        for t in types:
            cur.execute(f"TRUNCATE TABLE {TABLES[t]}")
    conn.commit()


def random_time_within(days: int = 60) -> datetime:
    now = datetime.now()
    delta = timedelta(days=random.randint(0, days), seconds=random.randint(0, 24 * 3600))
    return now - delta


def _product_picker(products: List[Tuple[int, Decimal, int]]):
    # 权重按销量+1，避免 0 权重
    weights = [max(p[2], 0) + 1 for p in products]
    population = list(range(len(products)))
    def pick_one():
        idx = random.choices(population, weights=weights, k=1)[0]
        return products[idx]
    return pick_one


def gen_browse(rows: int, users: List[int], products: List[Tuple[int, Decimal, int]]):
    devices = ["iOS", "Android", "PC", "MiniProgram"]
    referers = ["direct", "search", "ad", "social", "push"]
    pick_product = _product_picker(products)
    data = []
    for _ in range(rows):
        uid = random.choice(users)
        pid, _, _ = pick_product()
        data.append(
            (
                uid,
                pid,
                random_time_within(),
                random.randint(3, 600),
                random.choice(devices),
                random.choice(referers),
            )
        )
    return data


def gen_favorite(rows: int, users: List[int], products: List[Tuple[int, Decimal, int]]):
    pick_product = _product_picker(products)
    data = []
    for _ in range(rows):
        uid = random.choice(users)
        pid, _, _ = pick_product()
        data.append((uid, pid, random_time_within(), 1))
    return data


def gen_purchase(rows: int, users: List[int], products: List[Tuple[int, Decimal, int]]):
    pay_methods = ["支付宝", "微信支付", "银行卡", "余额"]
    statuses = ["paid", "shipped", "finished"]
    pick_product = _product_picker(products)
    data = []
    for _ in range(rows):
        uid = random.choice(users)
        pid, price, _ = pick_product()
        quantity = random.randint(1, 3)
        base_price = price if price is not None else Decimal(random.randint(50, 400))
        # 价格上下浮动 90%~110% 以模拟真实
        unit_price = float(base_price) * random.uniform(0.9, 1.1)
        amount = unit_price * quantity
        data.append(
            (
                uid,
                pid,
                random_time_within(),
                quantity,
                float(unit_price),
                float(amount),
                random.choice(pay_methods),
                random.choice(statuses),
            )
        )
    return data


def gen_rating(rows: int, users: List[int], products: List[Tuple[int, Decimal, int]]):
    comments = [
        "性价比高，物流快",
        "质量不错，体验良好",
        "一般般，可以接受",
        "有点小问题，客服响应快",
        "非常满意，会回购",
    ]
    pick_product = _product_picker(products)
    data = []
    for _ in range(rows):
        uid = random.choice(users)
        pid, _, _ = pick_product()
        rating = random.randint(3, 5)
        data.append(
            (
                uid,
                pid,
                random_time_within(),
                rating,
                random.choice(comments),
                random.randint(0, 20),
            )
        )
    return data


def export_behavior_csv(path: str, browse, favorite, purchase, rating):
    """将生成的行为数据导出为 CSV 供 HDFS 归档"""
    records = []
    for r in browse:
        records.append({"type": "browse", "user_id": r[0], "product_id": r[1], "action_time": r[2],
                        "duration_sec": r[3], "device": r[4], "referer": r[5]})
    for r in favorite:
        records.append({"type": "favorite", "user_id": r[0], "product_id": r[1], "action_time": r[2], "status": r[3]})
    for r in purchase:
        records.append({
            "type": "purchase", "user_id": r[0], "product_id": r[1], "action_time": r[2],
            "quantity": r[3], "unit_price": r[4], "amount": r[5],
            "pay_method": r[6], "status": r[7]
        })
    for r in rating:
        records.append({
            "type": "rating", "user_id": r[0], "product_id": r[1], "action_time": r[2],
            "rating": r[3], "comment": r[4], "useful_count": r[5]
        })
    if not records:
        return None
    df = pd.DataFrame(records)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def insert_batch(conn, sql: str, rows: List[Tuple]):
    if not rows:
        return
    with conn.cursor() as cur:
        cur.executemany(sql, rows)
    conn.commit()


def main():
    parser = argparse.ArgumentParser(description="生成用户行为模拟数据")
    parser.add_argument("--count", "-n", type=int, default=500, help="每种行为生成的条数")
    parser.add_argument("--types", "-t", default="browse,favorite,purchase,rating", help="行为类型，逗号分隔")
    parser.add_argument("--clear", action="store_true", help="生成前清空数据")
    parser.add_argument("--archive", action="store_true", help="生成后导出CSV并上传到HDFS（若开启）")
    parser.add_argument("--archive-path", default=os.path.join(CURRENT_DIR, "behavior_generated.csv"),
                        help="行为数据导出本地路径")
    args = parser.parse_args()

    types = [t.strip() for t in args.types.split(",") if t.strip() in TABLES]
    if not types:
        print("无有效行为类型，退出")
        return

    conn = get_conn()
    try:
        users = fetch_ids(conn, "py_user", "id")
        products = fetch_products(conn)
        if not users:
            print("py_user 无用户数据，无法生成行为")
            return
        if not products:
            print("py_product_clean 无商品数据，无法生成行为")
            return

        if args.clear:
            clear_tables(conn, types)
            print("已清空行为表:", ",".join(types))

        browse_rows = gen_browse(args.count, users, products) if "browse" in types else []
        favorite_rows = gen_favorite(args.count, users, products) if "favorite" in types else []
        purchase_rows = gen_purchase(args.count, users, products) if "purchase" in types else []
        rating_rows = gen_rating(args.count, users, products) if "rating" in types else []

        if browse_rows:
            insert_batch(
                conn,
                "INSERT INTO py_user_browse (user_id, product_id, action_time, duration_sec, device, referer) VALUES (%s,%s,%s,%s,%s,%s)",
                browse_rows,
            )
            print(f"生成浏览数据 {len(browse_rows)} 条")

        if favorite_rows:
            insert_batch(
                conn,
                "INSERT INTO py_user_favorite (user_id, product_id, action_time, status) VALUES (%s,%s,%s,%s)"
                " ON DUPLICATE KEY UPDATE status=VALUES(status), action_time=VALUES(action_time)",
                favorite_rows,
            )
            print(f"生成收藏数据 {len(favorite_rows)} 条")

        if purchase_rows:
            insert_batch(
                conn,
                "INSERT INTO py_user_purchase (user_id, product_id, action_time, quantity, unit_price, amount, pay_method, status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                purchase_rows,
            )
            print(f"生成购买数据 {len(purchase_rows)} 条")

        if rating_rows:
            insert_batch(
                conn,
                "INSERT INTO py_user_rating (user_id, product_id, action_time, rating, comment, useful_count) VALUES (%s,%s,%s,%s,%s,%s)",
                rating_rows,
            )
            print(f"生成评分数据 {len(rating_rows)} 条")

        # 导出并上传HDFS
        if args.archive:
            export_path = args.archive_path
            csv_path = export_behavior_csv(export_path, browse_rows, favorite_rows, purchase_rows, rating_rows)
            if csv_path:
                print(f"行为数据已导出: {csv_path}")
                upload_to_hdfs(csv_path, f"behavior/{os.path.basename(csv_path)}")

    finally:
        conn.close()


if __name__ == "__main__":
    main()

