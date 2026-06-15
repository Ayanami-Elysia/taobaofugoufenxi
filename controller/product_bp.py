"""
商品管理蓝图
"""
from flask import Blueprint, jsonify
from controller.product_controller import ProductController
from utils.auth_utils import admin_required

product_bp = Blueprint('product', __name__)


@product_bp.route('/admin/list', methods=['GET'])
@admin_required
def admin_product_list():
    return jsonify(ProductController.get_product_list())


@product_bp.route('/admin/detail', methods=['GET'])
@admin_required
def admin_product_detail():
    return jsonify(ProductController.get_product_detail())


@product_bp.route('/admin/create', methods=['POST'])
@admin_required
def admin_product_create():
    return jsonify(ProductController.create_product())


@product_bp.route('/admin/update', methods=['POST'])
@admin_required
def admin_product_update():
    return jsonify(ProductController.update_product())


@product_bp.route('/admin/delete', methods=['GET'])
@admin_required
def admin_product_delete():
    return jsonify(ProductController.delete_product())


@product_bp.route('/admin/import', methods=['POST'])
@admin_required
def admin_product_import():
    return jsonify(ProductController.import_products())

