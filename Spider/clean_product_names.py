#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
淘宝商品名称清洗脚本
支持配置化的数据清洗，去除营销话术、促销信息、重复关键词等噪声
"""

import pandas as pd
import re
import json
import os
from typing import Dict, List, Any, Optional


class ProductNameCleaner:
    """商品名称清洗器"""
    
    def __init__(self, config_path: str = "clean_config.json"):
        """
        初始化清洗器
        
        Args:
            config_path: 配置文件路径
        """
        self.config = self._load_config(config_path)
        self._compile_patterns()
    
    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """加载配置文件"""
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"配置文件不存在: {config_path}")
        
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def _compile_patterns(self):
        """编译正则表达式模式"""
        # 合并所有需要移除的模式
        self.remove_patterns = []
        
        # 营销标签
        if "marketing_tags" in self.config.get("remove_patterns", {}):
            self.remove_patterns.extend(
                [re.escape(p) for p in self.config["remove_patterns"]["marketing_tags"]]
            )
        
        # 促销关键词（需要作为完整词匹配）
        if "promotion_keywords" in self.config.get("remove_patterns", {}):
            promo_keywords = self.config["remove_patterns"]["promotion_keywords"]
            # 创建词边界匹配模式
            promo_pattern = r'\b(?:' + '|'.join([re.escape(k) for k in promo_keywords]) + r')\b'
            self.remove_patterns.append(promo_pattern)
        
        # 日期代码
        if "date_codes" in self.config.get("remove_patterns", {}):
            date_pattern = r'\b(?:' + '|'.join(self.config["remove_patterns"]["date_codes"]) + r')\b'
            self.remove_patterns.append(date_pattern)
        
        # 店铺标识
        if "shop_identifiers" in self.config.get("remove_patterns", {}):
            shop_pattern = r'\b(?:' + '|'.join([re.escape(s) for s in self.config["remove_patterns"]["shop_identifiers"]]) + r')\b'
            self.remove_patterns.append(shop_pattern)
    
    def clean(self, product_name: str) -> str:
        """
        清洗单个商品名称，重点提取标准华为手机型号：
        1) 营销词/促销词过滤
        2) 只保留中英文、数字、空格并归一大小写
        3) 特殊型号预处理 + 自动补空格
        4) 系列优先级匹配 + 后缀标准化
        """
        if pd.isna(product_name) or not product_name:
            return ""

        text = str(product_name)
        text = self._strip_marketing(text)
        text = self._preprocess_title(text)

        model = self._detect_huawei_model(text)
        if model:
            return model
        return text

    @staticmethod
    def clean_sales(sales_value: Any) -> int:
        """
        清洗销量字段:
        - 空值/无销量 -> 0
        - "200+人付款" -> 200
        - "1万+人付款" / "1.2万" -> 12000 / 12000
        - 其他数字文本提取首个数值
        """
        if pd.isna(sales_value):
            return 0

        text = str(sales_value).strip()
        if not text or text.lower() in {"nan", "none", "无销量", "无"}:
            return 0

        # 处理“万”单位
        match_wan = re.search(r"([\d\.]+)\s*万", text)
        if match_wan:
            try:
                return int(float(match_wan.group(1)) * 10000)
            except Exception:
                return 0

        # 提取数字（含小数），仅取第一个
        numbers = re.findall(r"[\d\.]+", text)
        if numbers:
            try:
                return int(float(numbers[0]))
            except Exception:
                return 0

        return 0

    def _strip_marketing(self, text: str) -> str:
        """移除营销标签/促销词/店铺标识等噪声。"""
        if not self.config.get("cleanup_rules", {}).get("remove_shop_info", True):
            return text

        for pattern in self.remove_patterns:
            text = re.sub(pattern, " ", text, flags=re.IGNORECASE)
        # 去掉重复品牌
        if self.config.get("cleanup_rules", {}).get("normalize_brand_name", True):
            brand_map = self.config.get("brand_normalization", {})
            for old_brand, new_brand in brand_map.items():
                text = re.sub(re.escape(old_brand), new_brand, text, flags=re.IGNORECASE)
            if self.config.get("cleanup_rules", {}).get("remove_duplicate_brand", True):
                brands = list(self.config.get("brand_normalization", {}).values())
                for brand in set(brands):
                    text = re.sub(rf"({re.escape(brand)})\s*\1+", r"\1", text, flags=re.IGNORECASE)
        # 移除冗余关键词（末尾）
        if "redundant_keywords" in self.config.get("remove_patterns", {}):
            for keyword in self.config["remove_patterns"]["redundant_keywords"]:
                text = re.sub(rf"\s*{re.escape(keyword)}\s*$", "", text, flags=re.IGNORECASE)
        return text

    @staticmethod
    def _preprocess_title(title: str) -> str:
        """
        归一化标题：
        - 仅保留中文/英文/数字/空格并转小写
        - 特殊型号预处理
        - 自动补空格 (mate70 -> mate 70)
        """
        title = re.sub(r"[^\w\s\u4e00-\u9fa5]", " ", title.lower())
        title = re.sub(r"\s+", " ", title).strip()

        # 特殊型号预处理
        title = re.sub(r"mate\s*xt\b", "mate xt", title)
        title = re.sub(r"pura\s*x\d*", "pura x", title)  # Pura X1610 → Pura X
        title = re.sub(r"hi\s*畅享", "hi畅享", title)

        # 补空格：mate70 → mate 70, pura70pro → pura 70 pro
        title = re.sub(r"(mate|pura|nova)(\d)", r"\1 \2", title)
        title = re.sub(r"(畅享|hi畅享)(\d)", r"\1 \2", title)

        # 再压缩空格
        title = re.sub(r"\s+", " ", title).strip()
        return title

    def _detect_huawei_model(self, title: str) -> Optional[str]:
        """按优先级列表提取型号，并标准化后缀/系列大小写。"""
        series_list = [
            r"mate\s*xt",
            r"mate\s*x\d+",
            r"pura\s*x",
            r"nova\s*flip\s*s",
            r"nova\s*flip",
            r"mate\s*\d+\s*[a-z]*",
            r"pura\s*\d+\s*[a-z]*",
            r"nova\s*\d+\s*[a-z]*",
            r"畅享\s*\d+\s*[a-z]*",
            r"hi畅享\s*\d+\s*[a-z]*",
        ]

        model: Optional[str] = None
        for pattern in series_list:
            match = re.search(pattern, title)
            if match:
                model = match.group(0)
                break

        if not model:
            return None

        # 处理后缀大小写
        model = re.sub(r"\bpro\+\b", "Pro+", model)
        model = re.sub(r"\bpro max\b", "Pro Max", model)
        model = re.sub(r"\bpro\b", "Pro", model)
        model = re.sub(r"\bultra\b", "Ultra", model)
        model = re.sub(r"\bair\b", "Air", model)
        model = re.sub(r"\bplus\b", "Plus", model)
        model = re.sub(r"\brs\b", "RS", model)
        model = re.sub(r"\bmax\b", "Max", model)

        # 移除 “版” 及之后内容
        model = re.split(r"版", model)[0].strip()

        # 标准化系列名大小写
        parts = model.split()
        if not parts:
            return None

        if parts[0] == "mate":
            parts[0] = "Mate"
        elif parts[0] == "pura":
            parts[0] = "Pura"
        elif parts[0] == "nova":
            parts[0] = "nova"  # 官方写法
        # 畅享 / hi畅享 保持原样

        normalized = " ".join(parts)
        normalized = re.sub(r"\s+", " ", normalized).strip()
        return normalized
    
    def clean_dataframe(self, df: pd.DataFrame, column_name: str = "商品名",
                       output_column: str = "商品名_清洗后",
                       sales_column: str = "销量") -> pd.DataFrame:
        """
        清洗DataFrame中的商品名称列
        
        Args:
            df: 输入DataFrame
            column_name: 要清洗的列名
            output_column: 输出列名
            sales_column: 销量列名（若存在则清洗覆盖原列）
            
        Returns:
            清洗后的DataFrame
        """
        df = df.copy()
        df[output_column] = df[column_name].apply(self.clean)

        # 清洗销量列（如果存在）
        if sales_column in df.columns:
            df[sales_column] = df[sales_column].apply(self.clean_sales)

        return df


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='清洗淘宝商品名称')
    parser.add_argument('--input', '-i', default='Taobao.csv', 
                       help='输入CSV文件路径 (默认: Taobao.csv)')
    parser.add_argument('--output', '-o', default='Taobao_cleaned.csv',
                       help='输出CSV文件路径 (默认: Taobao_cleaned.csv)')
    parser.add_argument('--config', '-c', default='clean_config.json',
                       help='配置文件路径 (默认: clean_config.json)')
    parser.add_argument('--column', default='商品名',
                       help='要清洗的列名 (默认: 商品名)')
    parser.add_argument('--keep-original', action='store_true',
                       help='保留原始列')
    
    args = parser.parse_args()
    
    # 检查输入文件
    if not os.path.exists(args.input):
        print(f"错误: 输入文件不存在: {args.input}")
        return
    
    # 初始化清洗器
    try:
        cleaner = ProductNameCleaner(args.config)
    except FileNotFoundError as e:
        print(f"错误: {e}")
        return
    
    # 读取数据
    print(f"正在读取数据: {args.input}")
    try:
        df = pd.read_csv(args.input, encoding='utf_8_sig')
    except Exception as e:
        print(f"错误: 无法读取CSV文件: {e}")
        return
    
    # 检查列是否存在
    if args.column not in df.columns:
        print(f"错误: 列 '{args.column}' 不存在于数据中")
        print(f"可用列: {', '.join(df.columns)}")
        return
    
    # 清洗数据
    print(f"正在清洗商品名称...")
    df_cleaned = cleaner.clean_dataframe(df, column_name=args.column, 
                                         output_column='商品名_清洗后')
    
    # 如果不保留原始列，替换原列
    if not args.keep_original:
        df_cleaned['商品名'] = df_cleaned['商品名_清洗后']
        df_cleaned = df_cleaned.drop(columns=['商品名_清洗后'])
    
    # 保存结果
    print(f"正在保存清洗后的数据: {args.output}")
    df_cleaned.to_csv(args.output, index=False, encoding='utf_8_sig')
    
    # 显示统计信息
    print("\n清洗完成！")
    print(f"原始数据行数: {len(df)}")
    print(f"清洗后数据行数: {len(df_cleaned)}")
    
    # 显示示例
    print("\n清洗示例（前5条）:")
    print("-" * 80)
    for idx in range(min(5, len(df))):
        original = df.iloc[idx][args.column]
        cleaned = df_cleaned.iloc[idx]['商品名_清洗后' if args.keep_original else '商品名']
        print(f"原始: {original}")
        print(f"清洗: {cleaned}")
        print("-" * 80)


if __name__ == "__main__":
    main()

