# Sales Forecast - Chronos-2 销量预测

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://www.python.org/)
[![Chronos-2](https://img.shields.io/badge/Model-Chronos--2%20(120M)-orange)](https://huggingface.co/amazon/chronos-2)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

基于 **Amazon Chronos-2** 零样本时序大模型的销量预测工具。输入历史销量数据（CSV/Excel），自动生成概率预测、置信区间和交互式 HTML 可视化报告。**无需训练，开箱即用**。

## 快速开始

```bash
# 1. 安装依赖
pip install chronos-forecasting pandas plotly openpyxl

# 2. 准备数据 (CSV 格式，至少包含 timestamp 和 sales 两列)
# timestamp,sales
# 2024-01-01,120
# 2024-01-02,135
# ...

# 3. 运行预测
python scripts/forecast.py -i sales.csv -o results/ -p 30

# 4. 生成报告
python scripts/report_gen.py -d results/forecast_data.json -o report.html
```

## 功能特性

- **零样本预测**：基于 Chronos-2 预训练模型，无需任何训练数据
- **概率预测**：多分位数输出（默认 10%/50%/90%），自带置信区间
- **智能数据校验**：自动检测列名、推断时间频率、处理缺失值
- **交互式报告**：Plotly 生成 HTML 可视化，含趋势/明细双图表
- **多格式输入**：支持 CSV、Excel (.xlsx/.xls)、JSON、Parquet
- **CPU/GPU 兼容**：自动适配硬件，无 GPU 也能运行

## 输入数据格式

最少两列：日期 + 销量。多产品场景加 `item_id` 列区分序列。

```csv
timestamp,sales
2024-01-01,245
2024-01-02,238
2024-01-03,252
...
```

建议最少 30 个历史数据点，时间频率保持一致（日/周/月）。

## 命令行参数

### forecast.py

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `-i, --input` | 输入数据文件路径 | 必填 |
| `-o, --output` | 输出目录 | 必填 |
| `-p, --prediction-length` | 预测步数 | 30 |
| `-q, --quantiles` | 分位数（逗号分隔） | 0.1,0.5,0.9 |
| `-c, --context-length` | 最大上下文长度 | 2048 |
| `--hf-endpoint` | HuggingFace 镜像地址 | hf-mirror.com |

### report_gen.py

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `-d, --data` | forecast_data.json 路径 | 必填 |
| `-o, --output` | 输出 HTML 文件路径 | 必填 |

## 在 WorkBuddy 中使用

此技能已适配 WorkBuddy AI 助手。直接对话触发：

```
帮我预测销量 sales.csv 未来 60 天
预测销量
用 Chronos 预测下季度趋势
```

## 模型信息

- **模型**: [amazon/chronos-2](https://huggingface.co/amazon/chronos-2)
- **参数量**: 120M
- **架构**: Encoder-only Transformer + Group Attention
- **上下文长度**: 默认 2048（可配置）
- **输出**: 多步多分位数概率预测
- **论文**: [Chronos-2: From Univariate to Universal Forecasting](https://arxiv.org/abs/2510.15821)

## 注意事项

- 首次运行会下载模型（~500MB），建议设置 `HF_ENDPOINT=https://hf-mirror.com` 加速
- CPU 推理约 10-30 秒/序列（取决于数据长度），GPU 更快
- 数据不足 30 个时间点时预测可靠性下降

## License

MIT
