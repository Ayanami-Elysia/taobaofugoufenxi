"""
Import cleaned Taobao data into current MySQL schema (table: py_product_clean).

Usage:
  python import_taobao_cleaned.py

Prereqs:
  pip install mysql-connector-python pandas
  Ensure DB_CONFIG matches your MySQL settings.
"""

from __future__ import annotations

import os
import sys
from decimal import Decimal
from typing import Any, Dict, Iterable, Tuple

import mysql.connector
import pandas as pd

# 让脚本可引用项目根目录下的 utils
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from utils.hdfs_utils import upload_to_hdfs

#
# 数据库配置：与项目当前库一致
#
DB_CONFIG: Dict[str, Any] = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": "123456",
    "database": "0_71216taobaoshujukeshihuafenxi",
    "charset": "utf8mb4",
    "auth_plugin": "mysql_native_password",
}

TABLE_NAME = "py_product_clean"
CSV_PATH = os.path.join(os.path.dirname(__file__), "Taobao_cleaned.csv")

# CSV => 数据表字段映射
# 注意：clean_name 来自清洗后的列（如果存在）
COLUMN_MAP = {
    "商品名": "raw_name",
    "商品名_清洗后": "clean_name",
    "链接地址": "url",
    "价格": "price",
    "销量": "sales",
    "地址": "location",
    "店名": "shop_name",
    "店铺标识": "shop_flag",
    "类别": "category",
}

# 表结构与 sql/db.sql 中 py_product_clean 保持一致
CREATE_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
  `id` int(11) NOT NULL AUTO_INCREMENT COMMENT '主键',
  `raw_name` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL COMMENT '原始商品名',
  `clean_name` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL COMMENT '清洗后商品名',
  `url` varchar(500) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci DEFAULT NULL COMMENT '链接地址',
  `price` decimal(10,2) DEFAULT NULL COMMENT '价格',
  `sales` int(11) DEFAULT NULL COMMENT '销量',
  `location` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci DEFAULT NULL COMMENT '地址',
  `shop_name` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci DEFAULT NULL COMMENT '店名',
  `shop_flag` varchar(150) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci DEFAULT NULL COMMENT '店铺标识',
  `category` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci DEFAULT NULL COMMENT '类别',
  `create_time` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `update_time` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE KEY `uk_shop_raw` (`shop_flag`,`raw_name`) USING BTREE,
  KEY `idx_category` (`category`) USING BTREE,
  KEY `idx_shop_flag` (`shop_flag`) USING BTREE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
"""

INSERT_SQL = f"""
INSERT INTO {TABLE_NAME}
  (raw_name, clean_name, url, price, sales, location, shop_name, shop_flag, category)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
  url = VALUES(url),
  price = VALUES(price),
  sales = VALUES(sales),
  location = VALUES(location),
  shop_name = VALUES(shop_name),
  category = VALUES(category),
  update_time = CURRENT_TIMESTAMP;
"""


def ensure_table(conn: mysql.connector.connection.MySQLConnection) -> None:
    """确保 py_product_clean 表存在（与现有结构兼容）"""
    with conn.cursor() as cur:
        cur.execute(CREATE_TABLE_SQL)
    conn.commit()


def load_dataframe(csv_path: str) -> pd.DataFrame:
    """加载并预处理清洗后的 CSV 数据，字段与 py_product_clean 对齐"""
    df = pd.read_csv(csv_path)

    # 原始 CSV 列 => 统一英文列名
    rename_map = {k: v for k, v in COLUMN_MAP.items() if k in df.columns}
    df = df.rename(columns=rename_map)

    # 至少要有 raw_name 和 url
    required = ["raw_name", "url"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    # 如果没有 clean_name，退化为使用 raw_name 作为清洗名
    if "clean_name" not in df.columns:
        df["clean_name"] = df["raw_name"]

    # 只保留我们关心的列
    ordered_cols = [
        "raw_name",
        "clean_name",
        "url",
        "price",
        "sales",
        "location",
        "shop_name",
        "shop_flag",
        "category",
    ]
    for col in ordered_cols:
        if col not in df.columns:
            df[col] = None
    df = df[ordered_cols]

    # 类型转换
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["sales"] = pd.to_numeric(df["sales"], errors="coerce").astype("Int64")

    # 字符串清洗
    for col in ["raw_name", "clean_name", "url", "location", "shop_name", "shop_flag", "category"]:
        df[col] = df[col].fillna("").astype(str).str.strip()

    # 先按 (shop_flag, raw_name) 去重，减少无效写入（同店铺同商品名视为重复）
    df = df.drop_duplicates(subset=["shop_flag", "raw_name"])

    return df


def rows_from_df(df: pd.DataFrame) -> Iterable[Tuple[Any, ...]]:
    for row in df.itertuples(index=False):
        price = None if pd.isna(row.price) else Decimal(str(row.price))
        # 销量为空记 0，确保写入数据库
        sales = 0
        if not pd.isna(row.sales):
            try:
                sales = int(row.sales)
            except Exception:
                sales = 0
        yield (
            row.raw_name,
            row.clean_name,
            row.url,
            price,
            sales,
            row.location or None,
            row.shop_name or None,
            row.shop_flag or None,
            row.category or None,
        )


def insert_rows(conn: mysql.connector.connection.MySQLConnection, rows: Iterable[Tuple[Any, ...]]) -> int:
    """批量插入/更新行，利用 py_product_clean 的唯一键去重"""
    rows_list = list(rows)
    if not rows_list:
        return 0

    with conn.cursor() as cur:
        cur.executemany(INSERT_SQL, rows_list)
    conn.commit()
    return cur.rowcount


def main() -> None:
    if not os.path.exists(CSV_PATH):
        raise FileNotFoundError(f"CSV not found at {CSV_PATH}")

    df = load_dataframe(CSV_PATH)
    print(f"Loaded {len(df)} rows from CSV")

    # 尝试将原始和清洗后的数据上传 HDFS（若启用）
    try:
        raw_path = os.path.join(os.path.dirname(__file__), "Taobao.csv")
        upload_to_hdfs(raw_path, "raw/Taobao.csv")
        upload_to_hdfs(CSV_PATH, "raw/Taobao_cleaned.csv")
    except Exception as e:
        print(f"HDFS 上传已跳过: {e}")

    conn = mysql.connector.connect(**DB_CONFIG)
    try:
        ensure_table(conn)
        affected = insert_rows(conn, rows_from_df(df))
        print(f"Finished import into {TABLE_NAME}. Rows inserted/updated: {affected}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()

