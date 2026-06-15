"""
仪表盘服务层
处理仪表盘相关的数据查询和统计逻辑
"""
from utils.db_utils import get_db_connection
from datetime import datetime, timedelta
import json

class DashboardService:
    """仪表盘服务类"""
    
    @staticmethod
    def get_user_statistics():
        """获取用户统计数据"""
        try:
            with get_db_connection() as conn:
                with conn.cursor() as cursor:
                    # 总用户数
                    cursor.execute("SELECT COUNT(*) as total FROM py_user WHERE status = 'active'")
                    total_users = cursor.fetchone()['total']
                    
                    # 管理员数量
                    cursor.execute("SELECT COUNT(*) as admin_count FROM py_user WHERE role = 'admin' AND status = 'active'")
                    admin_users = cursor.fetchone()['admin_count']
                    
                    # 普通用户数量
                    cursor.execute("SELECT COUNT(*) as user_count FROM py_user WHERE role = 'user' AND status = 'active'")
                    normal_users = cursor.fetchone()['user_count']
                    
                    # 今日新增用户
                    today = datetime.now().strftime('%Y-%m-%d')
                    cursor.execute("SELECT COUNT(*) as today_count FROM py_user WHERE DATE(createtime) = %s", (today,))
                    today_users = cursor.fetchone()['today_count']
                    
                    return {
                        'total_users': total_users,
                        'admin_users': admin_users,
                        'normal_users': normal_users,
                        'today_users': today_users
                    }
        except Exception as e:
            print(f"获取用户统计失败: {e}")
            return {
                'total_users': 0,
                'admin_users': 0,
                'normal_users': 0,
                'today_users': 0
            }

    @staticmethod
    def get_user_trend_data(days=30):
        """获取用户注册趋势数据"""
        try:
            with get_db_connection() as conn:
                with conn.cursor() as cursor:
                    # 获取最近30天的用户注册数据
                    end_date = datetime.now()
                    start_date = end_date - timedelta(days=days-1)
                    
                    # 生成日期范围
                    date_list = []
                    current_date = start_date
                    while current_date <= end_date:
                        date_list.append(current_date.strftime('%Y-%m-%d'))
                        current_date += timedelta(days=1)
                    
                    # 查询每天的注册用户数
                    trend_data = []
                    for date_str in date_list:
                        cursor.execute("""
                            SELECT COUNT(*) as count 
                            FROM py_user 
                            WHERE DATE(createtime) = %s AND status = 'active'
                        """, (date_str,))
                        count = cursor.fetchone()['count']
                        trend_data.append(count)
                    
                    return {
                        'dates': date_list,
                        'data': trend_data
                    }
        except Exception as e:
            print(f"获取用户趋势数据失败: {e}")
            return {
                'dates': [],
                'data': []
            }
    
    @staticmethod
    def get_role_distribution():
        """获取用户角色分布数据"""
        try:
            with get_db_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("""
                        SELECT role, COUNT(*) as count 
                        FROM py_user 
                        WHERE status = 'active' 
                        GROUP BY role
                    """)
                    results = cursor.fetchall()
                    
                    distribution = []
                    for result in results:
                        role_name = '管理员' if result['role'] == 'admin' else '普通用户'
                        distribution.append({
                            'name': role_name,
                            'value': result['count']
                        })
                    
                    return distribution
        except Exception as e:
            print(f"获取角色分布数据失败: {e}")
            return []
     
    @staticmethod
    def get_dashboard_overview():
        """获取仪表盘总览数据"""
        try:
            user_stats = DashboardService.get_user_statistics()
            user_trend = DashboardService.get_user_trend_data(7)  # 最近7天
            role_distribution = DashboardService.get_role_distribution()
            
            return {
                'user_stats': user_stats,
                'announcement_stats': 0,
                'user_trend': user_trend,
                'role_distribution': role_distribution,
                'recent_activities': 0
            }
        except Exception as e:
            print(f"获取仪表盘总览数据失败: {e}")
            return {
                'user_stats': {'total_users': 0, 'admin_users': 0, 'normal_users': 0, 'today_users': 0},
                'announcement_stats': {'total_announcements': 0, 'today_announcements': 0, 'top_announcements': 0},
                'user_trend': {'dates': [], 'data': []},
                'role_distribution': [],
                'recent_activities': []
            }

    @staticmethod
    def get_behavior_analytics(start_date: str = None, end_date: str = None, model: str = None, shop_flag: str = None):
        """
        用户行为分析：浏览/收藏/购买/评分汇总 + 趋势 + TOP 商品
        Filters:
          start_date, end_date: 日期范围，作用于 action_time
          model: 模糊匹配 clean_name
          shop_flag: 精确匹配店铺标识
        """
        def build_where():
            where = []
            params = []
            if start_date:
                where.append("b.action_time >= %s")
                params.append(start_date + " 00:00:00")
            if end_date:
                where.append("b.action_time <= %s")
                params.append(end_date + " 23:59:59")
            if model:
                where.append("p.clean_name LIKE %s")
                params.append(f"%{model}%")
            if shop_flag:
                where.append("p.shop_flag = %s")
                params.append(shop_flag)
            clause = " AND ".join(where)
            return ("WHERE " + clause) if clause else "", params

        try:
            with get_db_connection() as conn:
                with conn.cursor() as cursor:
                    # 汇总
                    where, params = build_where()
                    cursor.execute(f"""
                        SELECT
                          (SELECT COUNT(1) FROM py_user_browse b JOIN py_product_clean p ON p.id=b.product_id {where}) AS browse_count,
                          (SELECT COUNT(1) FROM py_user_favorite b JOIN py_product_clean p ON p.id=b.product_id {where}) AS favorite_count,
                          (SELECT COUNT(1) FROM py_user_purchase b JOIN py_product_clean p ON p.id=b.product_id {where}) AS purchase_count,
                          (SELECT IFNULL(SUM(b.amount),0) FROM py_user_purchase b JOIN py_product_clean p ON p.id=b.product_id {where}) AS purchase_amount,
                          (SELECT COUNT(1) FROM py_user_rating b JOIN py_product_clean p ON p.id=b.product_id {where}) AS rating_count,
                          (SELECT IFNULL(AVG(b.rating),0) FROM py_user_rating b JOIN py_product_clean p ON p.id=b.product_id {where}) AS avg_rating
                    """, params * 6)
                    summary = cursor.fetchone()

                    # 趋势（按天）
                    where, params = build_where()
                    cursor.execute(f"""
                        SELECT DATE(b.action_time) d, COUNT(*) c
                        FROM py_user_browse b
                        JOIN py_product_clean p ON p.id=b.product_id
                        {where}
                        GROUP BY DATE(b.action_time)
                        ORDER BY d
                    """, params)
                    browse_trend = cursor.fetchall()

                    cursor.execute(f"""
                        SELECT DATE(b.action_time) d, IFNULL(SUM(b.amount),0) amt
                        FROM py_user_purchase b
                        JOIN py_product_clean p ON p.id=b.product_id
                        {where}
                        GROUP BY DATE(b.action_time)
                        ORDER BY d
                    """, params)
                    purchase_trend = cursor.fetchall()

                    # TOP 商品（综合浏览+购买）
                    where, params = build_where()
                    cursor.execute(f"""
                        SELECT 
                          p.id,
                          p.clean_name,
                          p.shop_flag,
                          COUNT(DISTINCT br.id) AS browse_cnt,
                          COUNT(DISTINCT pu.id) AS purchase_cnt,
                          IFNULL(SUM(pu.amount),0) AS purchase_amt
                        FROM py_product_clean p
                        LEFT JOIN py_user_browse br ON br.product_id = p.id
                        LEFT JOIN py_user_purchase pu ON pu.product_id = p.id
                        {where.replace('b.', 'p.')}
                        GROUP BY p.id, p.clean_name, p.shop_flag
                        ORDER BY purchase_amt DESC, browse_cnt DESC
                        LIMIT 10
                    """, params)
                    top_products = cursor.fetchall()

                    # 店铺 TOP（金額+浏览）
                    cursor.execute(f"""
                        SELECT 
                          IFNULL(NULLIF(p.shop_name, ''), IFNULL(p.shop_flag, '未知店铺')) AS shop_name,
                          IFNULL(SUM(pu.amount),0) AS purchase_amt,
                          COUNT(DISTINCT br.id) AS browse_cnt
                        FROM py_product_clean p
                        LEFT JOIN py_user_purchase pu ON pu.product_id = p.id
                        LEFT JOIN py_user_browse br ON br.product_id = p.id
                        {where.replace('b.', 'p.')}
                        GROUP BY IFNULL(NULLIF(p.shop_name, ''), IFNULL(p.shop_flag, '未知店铺'))
                        ORDER BY purchase_amt DESC, browse_cnt DESC
                        LIMIT 8
                    """, params)
                    top_shops = cursor.fetchall()

                    # 评分分布
                    where, params = build_where()
                    cursor.execute(f"""
                        SELECT b.rating, COUNT(*) cnt
                        FROM py_user_rating b
                        JOIN py_product_clean p ON p.id=b.product_id
                        {where}
                        GROUP BY b.rating
                        ORDER BY b.rating
                    """, params)
                    rating_dist = cursor.fetchall()

                    # 类别分布（按商品类别权重浏览+购买金额）
                    where, params = build_where()
                    # 型号占比（按订单数量/件数）
                    where, params = build_where()
                    cursor.execute(f"""
                        SELECT 
                          p.clean_name AS model,
                          IFNULL(SUM(pu.quantity),0) AS order_qty
                        FROM py_product_clean p
                        JOIN py_user_purchase pu ON pu.product_id = p.id
                        {where.replace('b.', 'pu.')}
                        GROUP BY p.clean_name
                        HAVING model IS NOT NULL AND model != ''
                        ORDER BY order_qty DESC
                        LIMIT 10
                    """, params)
                    category_dist = cursor.fetchall()

            # 构造趋势序列
            trend_dates = sorted({*(item['d'] for item in browse_trend), *(item['d'] for item in purchase_trend)})
            trend = {
                'dates': [d.strftime('%Y-%m-%d') for d in trend_dates],
                'browse': [],
                'purchase_amount': []
            }
            browse_map = {item['d']: item['c'] for item in browse_trend}
            purchase_map = {item['d']: item['amt'] for item in purchase_trend}
            for d in trend_dates:
                trend['browse'].append(browse_map.get(d, 0))
                trend['purchase_amount'].append(float(purchase_map.get(d, 0)))

            return {
                'summary': {
                    'browse_count': summary['browse_count'],
                    'favorite_count': summary['favorite_count'],
                    'purchase_count': summary['purchase_count'],
                    'purchase_amount': float(summary['purchase_amount']),
                    'rating_count': summary['rating_count'],
                    'avg_rating': float(summary['avg_rating']),
                },
                'trend': trend,
                'top_products': top_products,
                'top_shops': top_shops,
                'rating_distribution': rating_dist,
                'category_distribution': category_dist
            }
        except Exception as e:
            print(f"获取行为分析失败: {e}")
            return None