import os
import pandas as pd
from typing import List, Tuple, Optional
from utils.db_utils import get_db_connection, execute_query, execute_update, execute_delete, execute_insert
from utils.response import page_response, success, error


class ProductService:
    """商品管理服务（清洗后数据，带去重导入）"""

    @staticmethod
    def get_product_list(page: int = 1, limit: int = 10, keyword: str = "", category: str = "", shop_flag: str = "") -> Tuple[List[dict], int]:
        """分页查询商品列表"""
        try:
            where_conditions = []
            params: List = []

            if keyword:
                where_conditions.append("(raw_name LIKE %s OR clean_name LIKE %s OR shop_name LIKE %s)")
                fuzzy = f"%{keyword}%"
                params.extend([fuzzy, fuzzy, fuzzy])

            if category:
                where_conditions.append("category = %s")
                params.append(category)

            if shop_flag:
                where_conditions.append("shop_flag = %s")
                params.append(shop_flag)

            where_clause = f"WHERE {' AND '.join(where_conditions)}" if where_conditions else ""

            count_sql = f"SELECT COUNT(*) AS total FROM py_product_clean {where_clause}"
            count_result = execute_query(count_sql, params)
            total = count_result[0]["total"] if count_result else 0

            offset = (page - 1) * limit
            list_sql = f"""
                SELECT id, raw_name, clean_name, url, price, sales, location,
                       shop_name, shop_flag, category, create_time, update_time
                FROM py_product_clean
                {where_clause}
                ORDER BY update_time DESC, create_time DESC
                LIMIT %s OFFSET %s
            """
            list_params = params + [limit, offset]
            rows = execute_query(list_sql, list_params)
            return rows, total
        except Exception as e:
            print(f"获取商品列表失败: {e}")
            return [], 0

    @staticmethod
    def get_product_detail(product_id: int) -> Optional[dict]:
        """获取商品详情"""
        try:
            sql = """
                SELECT id, raw_name, clean_name, url, price, sales, location,
                       shop_name, shop_flag, category, create_time, update_time
                FROM py_product_clean
                WHERE id = %s
            """
            result = execute_query(sql, (product_id,))
            return result[0] if result else None
        except Exception as e:
            print(f"获取商品详情失败: {e}")
            return None

    @staticmethod
    def create_product(data: dict) -> bool:
        """新增商品"""
        try:
            insert_sql = """
                INSERT INTO py_product_clean
                (raw_name, clean_name, url, price, sales, location, shop_name, shop_flag, category, create_time, update_time)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
                ON DUPLICATE KEY UPDATE
                    url = VALUES(url),
                    price = VALUES(price),
                    sales = VALUES(sales),
                    location = VALUES(location),
                    shop_name = VALUES(shop_name),
                    category = VALUES(category),
                    update_time = NOW()
            """
            execute_insert(
                insert_sql,
                (
                    data.get("raw_name"),
                    data.get("clean_name"),
                    data.get("url"),
                    data.get("price"),
                    data.get("sales"),
                    data.get("location"),
                    data.get("shop_name"),
                    data.get("shop_flag"),
                    data.get("category"),
                ),
            )
            return True
        except Exception as e:
            print(f"新增商品失败: {e}")
            return False

    @staticmethod
    def update_product(product_id: int, data: dict) -> bool:
        """更新商品"""
        try:
            fields = []
            params: List = []
            editable_fields = ["raw_name", "clean_name", "url", "price", "sales", "location", "shop_name", "shop_flag", "category"]
            for field in editable_fields:
                if field in data and data[field] is not None:
                    fields.append(f"{field} = %s")
                    params.append(data[field])

            if not fields:
                return False

            fields.append("update_time = NOW()")
            params.append(product_id)
            sql = f"UPDATE py_product_clean SET {', '.join(fields)} WHERE id = %s"
            result = execute_update(sql, params)
            return result > 0
        except Exception as e:
            print(f"更新商品失败: {e}")
            return False

    @staticmethod
    def delete_product(product_id: int) -> bool:
        """删除商品"""
        try:
            sql = "DELETE FROM py_product_clean WHERE id = %s"
            result = execute_delete(sql, (product_id,))
            return result > 0
        except Exception as e:
            print(f"删除商品失败: {e}")
            return False

    @staticmethod
    def import_cleaned_csv(csv_path: str = "Spider/Taobao_cleaned.csv") -> dict:
        """
        从清洗后的 CSV 导入并去重
        - 以 (clean_name, shop_flag) 唯一键去重
        - 已存在则更新价格/销量/链接等字段
        """
        if not os.path.exists(csv_path):
            return error(f"文件不存在: {csv_path}")

        try:
            df = pd.read_csv(csv_path, encoding="utf-8-sig")
        except Exception as e:
            return error(f"读取 CSV 失败: {e}")

        # 规范列名
        required_cols = ["商品名", "链接地址", "价格", "销量", "地址", "店名", "店铺标识", "类别"]
        if not all(col in df.columns for col in required_cols):
            return error("CSV 缺少必要列: " + ", ".join(required_cols))

        # 去重（内存层面），防止重复行
        df = df.drop_duplicates(subset=["商品名_清洗后"] if "商品名_清洗后" in df.columns else ["商品名", "店铺标识"])

        inserted = 0
        updated = 0
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                sql = """
                    INSERT INTO py_product_clean
                    (raw_name, clean_name, url, price, sales, location, shop_name, shop_flag, category, create_time, update_time)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
                    ON DUPLICATE KEY UPDATE
                        url = VALUES(url),
                        price = VALUES(price),
                        sales = VALUES(sales),
                        location = VALUES(location),
                        shop_name = VALUES(shop_name),
                        category = VALUES(category),
                        update_time = NOW()
                """

                for _, row in df.iterrows():
                    clean_name = row.get("商品名_清洗后") or row.get("商品名")
                    params = (
                        row.get("商品名"),
                        clean_name,
                        row.get("链接地址"),
                        ProductService._safe_decimal(row.get("价格")),
                        ProductService._safe_int(row.get("销量")),
                        row.get("地址"),
                        row.get("店名"),
                        row.get("店铺标识"),
                        row.get("类别"),
                    )
                    cursor.execute(sql, params)
                    if cursor.rowcount == 1:
                        inserted += 1
                    else:
                        updated += 1

                conn.commit()

        return success(
            {"inserted": inserted, "updated": updated},
            "导入完成"
        )

    @staticmethod
    def _safe_decimal(value):
        try:
            return float(value) if value is not None and value != "" else None
        except Exception:
            return None

    @staticmethod
    def _safe_int(value):
        try:
            return int(value) if value not in (None, "", "nan") else None
        except Exception:
            return None

