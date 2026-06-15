# 淘宝用户复购行为分析系统

## 项目简介

本项目是一个基于 Python 的淘宝用户复购行为分析系统，**保留完整的功能和页面**，但将底层复杂的机器学习算法简化为适合本科生水平的基础统计方法。

## 核心特点

✅ **保留所有功能** - 用户分群、复购预测、性能分析等功能全部保留  
✅ **简化算法实现** - 用简单的评分规则代替随机森林、逻辑回归  
✅ **删除复杂内容** - 移除 SHAP 可解释性分析等研究生级别内容  
✅ **适合本科生** - 符合本科毕业设计的真实水平

## 技术栈

- **后端框架**: Flask 2.3.3 (完整 MVC 架构)
- **数据库**: MySQL
- **数据分析**: Pandas, NumPy
- **数据可视化**: Matplotlib, ECharts
- **机器学习**: scikit-learn (仅使用 K-Means 聚类和 StandardScaler)

## 核心功能

### 1. RFM 模型分析

基于经典的 RFM 模型对用户进行分析：

- **R (Recency)**: 最近一次购买距今的天数
- **F (Frequency)**: 购买频次
- **M (Monetary)**: 累计消费金额

### 2. 用户分群（K-Means 聚类）

使用 K-Means 算法将用户分为多个群体（默认 3-4 类）：

- 高价值复购用户
- 活跃用户
- 普通用户

### 3. 复购预测（简化版）

**不使用复杂的机器学习模型**，而是基于 RFM 指标的简单评分规则：

- 复购概率 = 0.3 × 最近购买得分 + 0.4 × 购买频次得分 + 0.3 × 消费金额得分
- 复购定义：购买次数 >= 2 次即为复购用户

### 4. 性能分析

展示简单的统计指标：

- 准确率、精确率、召回率
- 混淆矩阵
- 特征重要性（固定权重，不使用 SHAP）

### 5. 数据可视化

- 用户分群分布饼图
- 群体画像雷达图
- 各群体复购率对比柱状图
- 用户群体详细画像表格

## 项目结构

```
├── Predictive/                 # 数据分析模块
│   └── simple_rfm_analysis.py # 简化的 RFM 分析模块（核心）
├── service/                   # 业务逻辑层
│   ├── predictive_service.py # 预测服务（保留所有接口）
│   └── dashboard_service.py  # 仪表盘服务
├── controller/                # 控制器层
│   └── predictive_controller.py # 预测控制器（保留所有接口）
├── templates/                 # 前端页面
│   └── admin/
│       ├── index.html        # 首页
│       ├── segment.html      # 用户分群分析页面
│       └── ...
├── static/                    # 静态资源
├── utils/                     # 工具类
├── config/                    # 配置文件
├── app.py                     # 应用入口
└── requirements.txt           # 依赖包列表
```

## 安装与运行

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置数据库

修改 `config/config.py` 中的数据库配置。

### 3. 导入数据

执行 `sql/` 目录下的 SQL 文件创建数据库表结构。

### 4. 运行项目

```bash
python app.py
```

访问 `http://localhost:5001` 即可使用系统。

## 算法简化说明

### 简化前（过于复杂）

- ❌ 随机森林 + 逻辑回归对比
- ❌ SHAP 可解释性分析
- ❌ 26+ 个复杂特征工程
- ❌ AUC、PR 曲线等复杂评估指标
- ❌ 模型训练、验证、测试流程

### 简化后（适合本科生）

- ✅ 基础 RFM 模型（3 个核心指标）
- ✅ 简单的评分规则（加权平均）
- ✅ K-Means 聚类（固定 3-4 类）
- ✅ 基础统计指标（准确率、精确率、召回率）
- ✅ 简单的特征重要性（固定权重）

## 核心算法实现

### 1. 复购预测（简化版）

```python
# 不使用随机森林，用简单的评分规则
recency_score = 1 / (1 + 标准化后的最近购买天数)
frequency_score = 标准化后的购买频次
monetary_score = 标准化后的消费金额

复购概率 = 0.3 × recency_score + 0.4 × frequency_score + 0.3 × monetary_score
```

### 2. K-Means 聚类

```python
# 使用 scikit-learn 的基础 API
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

scaler = StandardScaler()
features_scaled = scaler.fit_transform(features)
kmeans = KMeans(n_clusters=3, random_state=42)
cluster_labels = kmeans.fit_predict(features_scaled)
```

### 3. 特征重要性（简化版）

```python
# 不使用 SHAP，直接给定固定权重
feature_importance = [
    {"feature": "purchase_frequency", "importance": 0.40},
    {"feature": "purchase_amount", "importance": 0.30},
    {"feature": "recency_days", "importance": 0.20},
    {"feature": "purchase_conversion_rate", "importance": 0.10}
]
```

## 答辩建议

### 可以说的

- "使用经典的 RFM 模型进行用户价值分析"
- "采用 K-Means 聚类算法将用户分为多个群体"
- "通过 Pandas 进行数据处理和统计分析"
- "使用 ECharts 实现数据可视化"
- "基于 RFM 指标构建简单的评分规则进行复购预测"

### 避免提及

- ❌ "使用随机森林和逻辑回归进行对比"
- ❌ "SHAP 可解释性分析"
- ❌ "复杂的特征工程"
- ❌ "深度学习模型"

## 注意事项

1. 本项目**保留了完整的功能和页面**，只是简化了底层算法
2. 所有接口和前端页面都正常工作
3. 适合本科生毕业设计，真实可信
4. 如果老师觉得太简单，可以强调"完整的系统架构"和"数据可视化"

## 开发环境

- Python 3.9+
- MySQL 5.7+
- Flask 2.3.3

## 许可证

MIT License
