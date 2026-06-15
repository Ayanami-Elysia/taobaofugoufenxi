"""
商品管理控制器
"""
from flask import request
from utils.response import success, error, page_response
from utils.auth_utils import admin_required
from service.product_service import ProductService


class ProductController:
    """商品管理控制器"""

    @staticmethod
    def get_product_list():
        try:
            page = int(request.args.get("pageNum", 1))
            limit = int(request.args.get("pageSize", 10))
            keyword = request.args.get("keyword", "").strip()
            category = request.args.get("category", "").strip()
            shop_flag = request.args.get("shopFlag", "").strip()

            products, total = ProductService.get_product_list(page, limit, keyword, category, shop_flag)
            return page_response(products, total, page, limit)
        except Exception as e:
            print(f"获取商品列表失败: {e}")
            return error("获取商品列表失败")

    @staticmethod
    def get_product_detail():
        try:
            product_id = request.args.get("id")
            if not product_id:
                return error("缺少商品ID参数")
            detail = ProductService.get_product_detail(int(product_id))
            if not detail:
                return error("商品不存在")
            return success(detail)
        except Exception as e:
            print(f"获取商品详情失败: {e}")
            return error("获取商品详情失败")

    @staticmethod
    def create_product():
        try:
            data = request.get_json()
            if not data:
                return error("缺少请求数据")
            if not data.get("raw_name") or not data.get("clean_name"):
                return error("原始名称与清洗后名称不能为空")
            ok = ProductService.create_product(data)
            return success(None, "新增成功") if ok else error("新增失败")
        except Exception as e:
            print(f"创建商品失败: {e}")
            return error("创建商品失败")

    @staticmethod
    def update_product():
        try:
            data = request.get_json()
            if not data or not data.get("id"):
                return error("缺少商品ID")
            ok = ProductService.update_product(int(data.get("id")), data)
            return success(None, "更新成功") if ok else error("更新失败")
        except Exception as e:
            print(f"更新商品失败: {e}")
            return error("更新商品失败")

    @staticmethod
    def delete_product():
        try:
            product_id = request.args.get("id")
            if not product_id:
                return error("缺少商品ID参数")
            ok = ProductService.delete_product(int(product_id))
            return success(None, "删除成功") if ok else error("删除失败")
        except Exception as e:
            print(f"删除商品失败: {e}")
            return error("删除商品失败")

    @staticmethod
    def import_products():
        """导入清洗后的 CSV 数据并去重"""
        csv_path = request.json.get("path") if request.is_json else None
        return ProductService.import_cleaned_csv(csv_path or "Spider/Taobao_cleaned.csv")

