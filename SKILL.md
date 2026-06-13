---
name: sales-forecast
description: AI销量预测助手。基于 Amazon Chronos-2 零样本时序大模型，输入历史销量数据（CSV/Excel/粘贴），自动生成概率预测、置信区间和交互式HTML可视化报告。Triggers: 销量预测, 销售预测, 预测销量, 趋势预测, sales forecast, 用Chronos预测, 时序预测.
location: user
allowed-tools: Read, Write, Bash, WebFetch, WebSearch
---

# 销量预测技能 (Chronos-2)

基于 Amazon Chronos-2 (120M参数) 零样本时序大模型，对历史销量数据进行概率预测。无需训练，直接推理。

## 功能概述

1. **数据接收**：CSV/Excel/JSON文件，或用户提供的文本数据
2. **自动校验**：时间序列完整性、频率推断、缺失值处理
3. **模型推理**：加载 Chronos-2，支持 CPU/GPU，可配置预测步数
4. **报告生成**：交互式 HTML（Plotly）+ 导出 CSV

## 输入数据格式

至少包含两列：日期(timestamp) 和 销量(target)。可选 product_id 用于多条序列。

```
timestamp,sales
2024-01-01,120
2024-01-02,135
2024-01-03,142
...
```

## 工作流

### Step 1: 接收并校验数据

如果用户提供了文件路径，直接读取。如果用户描述了数据情况（如手头有 Excel），引导提供路径。如果用户粘贴了数据，保存为临时 CSV。

数据要求：
- 最少 30 个时间点（Chronos-2 需要足够上下文）
- 如果多产品，用 `item_id` 列区分
- 时间频率需一致（日/周/月）

### Step 2: 确认预测参数

向用户确认（或使用默认值）：
- `prediction_length`: 预测未来多少期（默认 30）
- `quantile_levels`: 置信区间分位数（默认 [0.1, 0.5, 0.9]）
- `context_length`: 使用多少历史数据（默认 2048，如果数据不足自动调整）

### Step 3: 运行预测

调用核心脚本 `scripts/forecast.py`，参数：
```bash
python scripts/forecast.py --input <data.csv> --output <results_dir> \
  --prediction-length 30 --quantiles 0.1,0.5,0.9
```

脚本会：
1. 创建 Python 虚拟环境并安装依赖（chronos-forecasting, pandas, plotly 等）
2. 加载 Chronos-2 模型（首次需从 HuggingFace 下载 ~500MB）
3. 执行推理
4. 输出 `forecast.csv` 和 `forecast_data.json`

### Step 4: 生成 HTML 报告

调用 `scripts/report_gen.py`：
```bash
python scripts/report_gen.py --data <forecast_data.json> --output <report.html>
```

### Step 5: 展示结果

用 `preview_url` 打开 HTML 报告，用 `deliver_attachments` 交付 CSV 结果。

接着，梳理关键结论：
- 趋势方向（上升/下降/平稳）
- 置信区间宽度反映的不确定性
- 峰值/谷值预测位置

## 依赖管理

首次运行时会自动安装：
- chronos-forecasting >= 0.1.0
- pandas >= 2.0
- plotly >= 5.0
- openpyxl >= 3.0 (读取 Excel)

## 注意事项

- Chronos-2 模型约 500MB，首次下载需要时间
- CPU 推理一个序列约 10-30 秒（取决于长度），GPU 更快
- 不要在外部执行预测（如发邮件/发公众号），这是内部工具
- 用户本地没有 GPU（Intel i5-8400H），默认用 CPU 模式
- 如果 HuggingFace 下载慢，可添加 `HF_ENDPOINT=https://hf-mirror.com` 环境变量
