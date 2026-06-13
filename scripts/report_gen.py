#!/usr/bin/env python3
"""
Chronos-2 预测报告生成器
Usage: python report_gen.py --data forecast_data.json --output report.html

从 forecast.py 输出的 JSON 数据生成交互式 HTML 可视化报告。
"""

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path


def install_plotly():
    try:
        import plotly  # noqa
    except ImportError:
        import subprocess

        print("[INFO] 安装 plotly...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "plotly", "-q"])


install_plotly()

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def load_data(data_path: str) -> dict:
    with open(data_path, "r", encoding="utf-8") as f:
        return json.load(f)


def compute_stats(historical: list, forecast: list) -> dict:
    """计算统计摘要"""
    hist_values = [d["target"] for d in historical]

    total_sales = sum(hist_values)
    avg_sales = sum(hist_values) / len(hist_values)
    max_sales = max(hist_values)
    min_sales = min(hist_values)
    recent_avg = sum(hist_values[-12:]) / min(12, len(hist_values)) if len(hist_values) >= 12 else avg_sales
    trend = "上升" if hist_values[-5:] > hist_values[:5] else "平稳" if abs(sum(hist_values[-5:]) - sum(hist_values[:5])) < 0.05 * sum(hist_values[:5]) else "下降"

    # 预测摘要
    pred_values = [d["predictions"] if "predictions" in d else d.get("0.5", 0) for d in forecast]
    pred_avg = sum(pred_values) / len(pred_values) if pred_values else 0
    pred_total = sum(pred_values)

    return {
        "total_sales": total_sales,
        "avg_sales": avg_sales,
        "max_sales": max_sales,
        "min_sales": min_sales,
        "recent_avg": recent_avg,
        "trend": trend,
        "pred_avg": pred_avg,
        "pred_total": pred_total,
        "hist_count": len(historical),
        "pred_count": len(forecast),
        "change_vs_recent": (
            (pred_avg - recent_avg) / recent_avg * 100 if recent_avg > 0 else 0
        ),
    }


def generate_html(data: dict, output_path: str):
    """生成交互式 HTML 报告"""
    historical = data["historical"]
    forecast = data["forecast"]
    quantile_levels = data["quantile_levels"]
    metadata = data.get("metadata", {})

    stats = compute_stats(historical, forecast)

    # 准备数据
    hist_df = pd.DataFrame(historical)
    hist_df["timestamp"] = pd.to_datetime(hist_df["timestamp"])
    hist_df = hist_df.sort_values("timestamp")

    fc_df = pd.DataFrame(forecast)

    # 找时间戳列和预测列
    ts_cols = [c for c in fc_df.columns if "timestamp" in c.lower() or "time" in c.lower()]
    ts_col = ts_cols[0] if ts_cols else fc_df.columns[0]
    fc_df[ts_col] = pd.to_datetime(fc_df[ts_col])

    # 点预测列
    pred_col = "predictions" if "predictions" in fc_df.columns else "0.5"

    # --- 图表1: 历史 + 预测 ---
    fig1 = go.Figure()

    # 历史数据
    fig1.add_trace(
        go.Scatter(
            x=hist_df["timestamp"],
            y=hist_df["target"],
            mode="lines",
            name="历史销量",
            line=dict(color="#2C3E50", width=2),
            hovertemplate="%{x|%Y-%m-%d}<br>销量: %{y:,.0f}<extra></extra>",
        )
    )

    # 预测中位数
    fig1.add_trace(
        go.Scatter(
            x=fc_df[ts_col],
            y=fc_df[pred_col],
            mode="lines",
            name="预测中位数",
            line=dict(color="#3498DB", width=2, dash="dash"),
            hovertemplate="%{x|%Y-%m-%d}<br>预测: %{y:,.0f}<extra></extra>",
        )
    )

    # 置信区间
    qi_low = str(quantile_levels[0])
    qi_high = str(quantile_levels[-1])
    if qi_low in fc_df.columns and qi_high in fc_df.columns:
        fig1.add_trace(
            go.Scatter(
                x=pd.concat([fc_df[ts_col], fc_df[ts_col][::-1]]),
                y=pd.concat([fc_df[qi_high], fc_df[qi_low][::-1]]),
                fill="toself",
                fillcolor="rgba(52, 152, 219, 0.2)",
                line=dict(color="rgba(255,255,255,0)"),
                name=f"{int(float(qi_low)*100)}%-{int(float(qi_high)*100)}% 置信区间",
                hovertemplate="%{x|%Y-%m-%d}<br>区间: %{y:,.0f}<extra></extra>",
            )
        )

    # 分界线
    boundary_x = hist_df["timestamp"].iloc[-1]
    fig1.add_vline(
        x=boundary_x,
        line_dash="dot",
        line_color="#E74C3C",
        line_width=1,
        annotation_text="预测起点",
        annotation_position="top left",
    )

    fig1.update_layout(
        title=dict(
            text="📈 销量预测概览",
            font=dict(size=22, color="#2C3E50", family="Microsoft YaHei, sans-serif"),
        ),
        xaxis_title="日期",
        yaxis_title="销量",
        hovermode="x unified",
        template="plotly_white",
        font=dict(family="Microsoft YaHei, sans-serif", size=13),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=60, r=30, t=80, b=60),
    )

    # --- 图表2: 预测区间柱状图 ---
    fig2 = go.Figure()

    fig2.add_trace(
        go.Bar(
            x=fc_df[ts_col],
            y=fc_df[pred_col],
            name="预测值",
            marker=dict(
                color="#3498DB",
                line=dict(color="#2980B9", width=1),
            ),
            hovertemplate="%{x|%Y-%m-%d}<br>预测: %{y:,.0f}<extra></extra>",
        )
    )

    fig2.update_layout(
        title=dict(
            text="📊 逐期预测明细",
            font=dict(size=18, color="#2C3E50", family="Microsoft YaHei, sans-serif"),
        ),
        xaxis_title="日期",
        yaxis_title="预测销量",
        template="plotly_white",
        font=dict(family="Microsoft YaHei, sans-serif", size=13),
        margin=dict(l=60, r=30, t=70, b=60),
    )

    # --- 组装 HTML ---
    change_pct = stats["change_vs_recent"]
    change_color = "#27AE60" if change_pct >= 0 else "#E74C3C"
    change_arrow = "↑" if change_pct >= 0 else "↓"

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>销量预测报告 - Chronos-2</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Microsoft YaHei", "PingFang SC", sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 30px 20px;
        }}
        .container {{
            max-width: 1100px;
            margin: 0 auto;
        }}
        .header {{
            text-align: center;
            color: white;
            padding: 40px 0 30px;
        }}
        .header h1 {{
            font-size: 2.5em;
            font-weight: 700;
            margin-bottom: 8px;
            text-shadow: 0 2px 4px rgba(0,0,0,0.2);
        }}
        .header .subtitle {{
            font-size: 1.1em;
            opacity: 0.85;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 16px;
            margin-bottom: 24px;
        }}
        .stat-card {{
            background: white;
            border-radius: 16px;
            padding: 20px 24px;
            box-shadow: 0 4px 15px rgba(0,0,0,0.1);
            transition: transform 0.2s;
        }}
        .stat-card:hover {{ transform: translateY(-3px); }}
        .stat-card .label {{
            font-size: 0.85em;
            color: #7F8C8D;
            margin-bottom: 6px;
        }}
        .stat-card .value {{
            font-size: 1.6em;
            font-weight: 700;
            color: #2C3E50;
        }}
        .stat-card .value.trend-up {{ color: #27AE60; }}
        .stat-card .value.trend-down {{ color: #E74C3C; }}
        .chart-container {{
            background: white;
            border-radius: 16px;
            padding: 24px;
            margin-bottom: 24px;
            box-shadow: 0 4px 15px rgba(0,0,0,0.1);
        }}
        .footer {{
            text-align: center;
            color: rgba(255,255,255,0.7);
            padding: 20px;
            font-size: 0.85em;
        }}
        .model-badge {{
            display: inline-block;
            background: rgba(255,255,255,0.2);
            color: white;
            padding: 4px 14px;
            border-radius: 20px;
            font-size: 0.85em;
            margin-top: 8px;
        }}
        @media (max-width: 768px) {{
            .header h1 {{ font-size: 1.8em; }}
            .stats-grid {{ grid-template-columns: repeat(2, 1fr); }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📈 销量预测报告</h1>
            <p class="subtitle">基于 Amazon Chronos-2 零样本时序大模型</p>
            <span class="model-badge">模型: {metadata.get("model", "amazon/chronos-2")} | 数据: {metadata.get("data_points", stats["hist_count"])} 个时间点</span>
        </div>

        <div class="stats-grid">
            <div class="stat-card">
                <div class="label">📜 历史数据</div>
                <div class="value">{stats["hist_count"]} 期</div>
            </div>
            <div class="stat-card">
                <div class="label">📊 历史总销量</div>
                <div class="value">{stats["total_sales"]:,.0f}</div>
            </div>
            <div class="stat-card">
                <div class="label">📐 历史均值</div>
                <div class="value">{stats["avg_sales"]:,.1f}</div>
            </div>
            <div class="stat-card">
                <div class="label">🎯 预测均值</div>
                <div class="value">{stats["pred_avg"]:,.1f}</div>
            </div>
            <div class="stat-card">
                <div class="label">📈 趋势判断</div>
                <div class="value {'trend-up' if stats['trend'] == '上升' else 'trend-down' if stats['trend'] == '下降' else ''}">{stats["trend"]}</div>
            </div>
            <div class="stat-card">
                <div class="label">🔄 预测 vs 近期</div>
                <div class="value" style="color: {change_color}">{change_arrow} {abs(change_pct):.1f}%</div>
            </div>
        </div>

        <div class="chart-container">
            {fig1.to_html(full_html=False, include_plotlyjs='cdn')}
        </div>

        <div class="chart-container">
            {fig2.to_html(full_html=False, include_plotlyjs=False)}
        </div>

        <div class="footer">
            <p>Generated by Chronos-2 Sales Forecast Engine | {datetime.now().strftime("%Y-%m-%d %H:%M")}</p>
            <p>Chronos-2: Amazon's zero-shot time series foundation model (120M params)</p>
        </div>
    </div>
</body>
</html>"""

    output = Path(output_path)
    output.write_text(html, encoding="utf-8")
    print(f"[INFO] HTML 报告已生成: {output}")
    return str(output)


def main():
    parser = argparse.ArgumentParser(description="Chronos-2 预测报告生成器")
    parser.add_argument("--data", "-d", required=True, help="forecast_data.json 路径")
    parser.add_argument("--output", "-o", required=True, help="输出 HTML 文件路径")
    args = parser.parse_args()

    data = load_data(args.data)
    report_path = generate_html(data, args.output)
    print(f"\n✅ 报告已生成: {report_path}")


if __name__ == "__main__":
    main()
