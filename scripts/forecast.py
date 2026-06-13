#!/usr/bin/env python3
"""
Chronos-2 Sales Forecasting Engine
Usage: python forecast.py --input data.csv --output results/ --prediction-length 30

接受时间序列 CSV，调用 Chronos-2 生成概率预测。
输出 forecast.csv（预测结果）和 forecast_data.json（供报告生成）。
"""

import argparse
import json
import os
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")


def install_dependencies():
    """检查并安装缺失的依赖"""
    deps = {
        "pandas": "pandas",
        "numpy": "numpy",
        "plotly": "plotly",
        "openpyxl": "openpyxl",
    }
    missing = []
    for module, pkg in deps.items():
        try:
            __import__(module)
        except ImportError:
            missing.append(pkg)

    # chronos 特殊检查
    try:
        __import__("chronos")
    except ImportError:
        missing.append("chronos-forecasting")

    if missing:
        print(f"[INFO] 安装依赖: {', '.join(missing)}")
        import subprocess

        # 优先使用 hf-mirror 加速
        env = os.environ.copy()
        if "HF_ENDPOINT" not in env:
            env["HF_ENDPOINT"] = "https://hf-mirror.com"

        for pkg in missing:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", pkg, "-q"],
                env=env,
            )
        print("[INFO] 依赖安装完成")


install_dependencies()

import numpy as np
import pandas as pd
from chronos import Chronos2Pipeline


def validate_and_load(input_path: str) -> pd.DataFrame:
    """加载并校验输入数据"""
    path = Path(input_path)
    if not path.exists():
        raise FileNotFoundError(f"文件不存在: {input_path}")

    suffix = path.suffix.lower()
    if suffix == ".csv":
        df = pd.read_csv(path, parse_dates=True)
    elif suffix in (".xlsx", ".xls"):
        df = pd.read_excel(path, parse_dates=True)
    elif suffix == ".json":
        df = pd.read_json(path)
    elif suffix == ".parquet":
        df = pd.read_parquet(path)
    else:
        raise ValueError(f"不支持的文件格式: {suffix}")

    # 自动检测列名
    cols = df.columns.tolist()
    print(f"[INFO] 检测到列: {cols}")

    # 找时间列
    time_col = None
    for c in cols:
        if c.lower() in ("timestamp", "date", "time", "日期", "时间", "ds"):
            time_col = c
            break
    # fallback: 第一列
    if time_col is None:
        for c in cols:
            try:
                pd.to_datetime(df[c])
                time_col = c
                break
            except (ValueError, TypeError):
                continue

    # 找数值列
    target_col = None
    for c in cols:
        if c != time_col and c.lower() in (
            "sales", "target", "value", "销量", "销售额", "数量", "amount", "y",
        ):
            target_col = c
            break
    # fallback: 第一个数值列
    if target_col is None:
        for c in cols:
            if c != time_col and pd.api.types.is_numeric_dtype(df[c]):
                target_col = c
                break

    if target_col is None:
        raise ValueError("无法找到数值目标列，请确保数据包含销量/销售额列")

    print(f"[INFO] 时间列: {time_col}, 目标列: {target_col}")

    # 重命名为标准列名
    df = df[[time_col, target_col]].copy()
    df.columns = ["timestamp", "target"]

    # 解析时间并排序
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)

    # 缺失值处理：前向填充
    if df["target"].isna().any():
        n_missing = df["target"].isna().sum()
        print(f"[WARN] 发现 {n_missing} 个缺失值，使用前向填充")
        df["target"] = df["target"].ffill().bfill()

    # 推断频率
    time_diffs = df["timestamp"].diff().dropna()
    freq_seconds = time_diffs.median().total_seconds()
    if freq_seconds < 3600:
        freq = f"{int(freq_seconds / 60)}min"
    elif freq_seconds < 86400:
        freq = "H"
    elif freq_seconds < 604800:
        freq = "D"
    elif freq_seconds < 2592000:
        freq = "W"
    else:
        freq = "M"

    df["freq"] = freq  # not a column, just metadata
    print(f"[INFO] 推断频率: {freq}, 数据长度: {len(df)}")

    if len(df) < 30:
        print("[WARN] 数据点数少于 30，预测结果可能不够可靠")

    return df


def run_forecast(
    df: pd.DataFrame,
    prediction_length: int = 30,
    quantile_levels: tuple = (0.1, 0.5, 0.9),
    context_length: int = 2048,
) -> pd.DataFrame:
    """运行 Chronos-2 预测"""
    print("[INFO] 加载 Chronos-2 模型...")
    pipeline = Chronos2Pipeline.from_pretrained(
        "amazon/chronos-2",
        device_map="cpu",
    )

    # 准备 Chronos-2 格式 DataFrame
    df_model = df[["timestamp", "target"]].copy()
    df_model["item_id"] = "sales_series_1"
    df_model.columns = ["timestamp", "target", "item_id"]
    df_model = df_model[["item_id", "timestamp", "target"]]

    # 限制 context length
    if len(df_model) > context_length:
        df_model = df_model.tail(context_length)
        print(f"[INFO] 使用最近 {context_length} 个数据点作为上下文")

    target = "target"
    id_column = "item_id"
    timestamp_column = "timestamp"

    print(f"[INFO] 开始预测: prediction_length={prediction_length}, quantiles={quantile_levels}")
    forecast_df = pipeline.predict_df(
        df_model,
        prediction_length=prediction_length,
        quantile_levels=list(quantile_levels),
        id_column=id_column,
        timestamp_column=timestamp_column,
        target=target,
    )
    print("[INFO] 预测完成")

    return forecast_df


def save_results(df: pd.DataFrame, forecast_df: pd.DataFrame, output_dir: str, quantile_levels: tuple):
    """保存预测结果"""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    # CSV 导出
    csv_path = out / "forecast.csv"
    forecast_df.to_csv(csv_path, index=False)
    print(f"[INFO] 预测结果已保存: {csv_path}")

    # JSON 数据（供报告生成）
    historical = df[["timestamp", "target"]].copy()
    historical["timestamp"] = historical["timestamp"].astype(str)
    historical_data = historical.to_dict(orient="records")

    forecast_records = forecast_df.to_dict(orient="records")
    forecast_columns = forecast_df.columns.tolist()

    json_data = {
        "historical": historical_data,
        "forecast": forecast_records,
        "forecast_columns": forecast_columns,
        "prediction_length": len(forecast_df),
        "quantile_levels": list(quantile_levels),
        "metadata": {
            "data_points": len(df),
            "model": "amazon/chronos-2",
        },
    }

    json_path = out / "forecast_data.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(json_data, f, ensure_ascii=False, indent=2)
    print(f"[INFO] JSON 数据已保存: {json_path}")


def main():
    parser = argparse.ArgumentParser(description="Chronos-2 销量预测引擎")
    parser.add_argument("--input", "-i", required=True, help="输入数据文件 (CSV/Excel/JSON)")
    parser.add_argument("--output", "-o", required=True, help="输出目录")
    parser.add_argument("--prediction-length", "-p", type=int, default=30, help="预测步数 (默认30)")
    parser.add_argument(
        "--quantiles", "-q", type=str, default="0.1,0.5,0.9", help="分位数，逗号分隔"
    )
    parser.add_argument("--context-length", "-c", type=int, default=2048, help="最大上下文长度")
    parser.add_argument("--hf-endpoint", type=str, default=None, help="HuggingFace 镜像地址")

    args = parser.parse_args()

    if args.hf_endpoint:
        os.environ["HF_ENDPOINT"] = args.hf_endpoint
    elif "HF_ENDPOINT" not in os.environ:
        os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"

    quantile_levels = tuple(float(q) for q in args.quantiles.split(","))

    # Step 1: 加载和校验
    df = validate_and_load(args.input)

    # Step 2: 运行预测
    forecast_df = run_forecast(
        df,
        prediction_length=args.prediction_length,
        quantile_levels=quantile_levels,
        context_length=args.context_length,
    )

    # Step 3: 保存结果
    save_results(df, forecast_df, args.output, quantile_levels)

    print(f"\n{'='*50}")
    print(f"✅ 预测完成！")
    print(f"   历史数据: {len(df)} 个时间点")
    print(f"   预测步数: {args.prediction_length}")
    print(f"   分位数:   {quantile_levels}")
    print(f"   输出目录: {args.output}")
    print(f"{'='*50}")


if __name__ == "__main__":
    main()
