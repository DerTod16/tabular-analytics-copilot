from __future__ import annotations

import re
import sqlite3

from .dataset import Dataset
from .models import AnalysisPlan, AskResponse, ChartPoint


def quote_identifier(name: str) -> str:
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", name):
        raise ValueError("不安全的列名")
    return f'"{name}"'


def select_metric(dataset: Dataset, question: str) -> str:
    numeric = [column.name for column in dataset.profile.columns if column.type == "number"]
    requested = re.findall(r"[a-z_]+", question.lower())
    for token in requested:
        if token in numeric:
            return token
    for preferred in ("revenue", "sales", "amount", "orders"):
        if preferred in numeric:
            return preferred
    if numeric:
        return numeric[0]
    raise ValueError("数据集中没有可聚合的数值列")


def select_dimension(dataset: Dataset, question: str, intent: str) -> str | None:
    available = {column.name: column.type for column in dataset.profile.columns}
    text = question.lower()
    if intent == "trend":
        for candidate in ("month", "date", "week", "day"):
            if candidate in available:
                return candidate
    for candidate in ("channel", "product", "category", "region", "month"):
        if candidate in available and (candidate in text or (intent == "ranking" and candidate in {"channel", "product", "category"})):
            return candidate
    return None


def create_plan(dataset: Dataset, question: str) -> AnalysisPlan:
    text = question.lower()
    if any(token in text for token in ("trend", "趋势", "变化", "monthly", "month", "按月")):
        intent = "trend"
    elif any(token in text for token in ("average", "平均", "均值")):
        intent = "average"
    else:
        intent = "ranking"
    metric = select_metric(dataset, question)
    dimension = select_dimension(dataset, question, intent)
    if intent != "average" and not dimension:
        raise ValueError("无法从问题和数据结构中确定分组列，请在问题中指定如 channel、product 或 month。")
    rationale = f"以 {metric} 为指标" + (f"，按 {dimension} 聚合" if dimension else "，计算整体平均值")
    return AnalysisPlan(intent=intent, metric=metric, dimension=dimension, rationale=rationale)


def compile_sql(plan: AnalysisPlan) -> str:
    metric = quote_identifier(plan.metric)
    if plan.intent == "average":
        return f"SELECT ROUND(AVG(CAST({metric} AS REAL)), 2) AS value FROM data WHERE {metric} <> ''"
    dimension = quote_identifier(plan.dimension or "")
    order_by = dimension if plan.intent == "trend" else "value"
    order = "ASC" if plan.intent == "trend" else "DESC"
    limit = "" if plan.intent == "trend" else " LIMIT 10"
    return (
        f"SELECT {dimension} AS label, ROUND(SUM(CAST({metric} AS REAL)), 2) AS value "
        f"FROM data WHERE {dimension} <> '' AND {metric} <> '' GROUP BY {dimension} ORDER BY {order_by} {order}{limit}"
    )


def validate_readonly_sql(sql: str, allowed_columns: list[str]) -> None:
    normalized = " ".join(sql.lower().split())
    if not normalized.startswith("select ") or ";" in normalized:
        raise ValueError("只允许单条 SELECT 查询")
    if any(token in normalized for token in (" insert ", " update ", " delete ", " drop ", " alter ", " attach ", " pragma ")):
        raise ValueError("检测到禁止的 SQL 操作")
    for column in re.findall(r'"([a-z_][a-z0-9_]*)"', sql):
        if column not in allowed_columns:
            raise ValueError("SQL 引用了未授权列")


def _connection(dataset: Dataset) -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    definitions = ", ".join(f"{quote_identifier(column)} TEXT" for column in dataset.columns)
    connection.execute(f"CREATE TABLE data ({definitions})")
    placeholders = ", ".join("?" for _ in dataset.columns)
    connection.executemany(f"INSERT INTO data VALUES ({placeholders})", [[row[column] for column in dataset.columns] for row in dataset.rows])
    return connection


def analyze(dataset: Dataset, question: str) -> AskResponse:
    plan = create_plan(dataset, question)
    sql = compile_sql(plan)
    validate_readonly_sql(sql, dataset.columns)
    connection = _connection(dataset)
    try:
        cursor = connection.execute(sql)
        keys = [column[0] for column in cursor.description]
        rows = [dict(zip(keys, item)) for item in cursor.fetchall()]
    finally:
        connection.close()
    chart = [ChartPoint(label=str(row.get("label", "平均值")), value=float(row["value"])) for row in rows]
    if plan.intent == "average":
        summary = f"{plan.metric} 的整体平均值为 {rows[0]['value'] if rows else 0:.2f}。"
    elif rows:
        strongest = rows[0]
        summary = f"按 {plan.dimension} 聚合后，{strongest['label']} 的 {plan.metric} 为 {strongest['value']:.2f}" + ("，为当前最高值。" if plan.intent == "ranking" else "。")
    else:
        summary = "查询未返回结果，请检查数据的空值和列名。"
    safety = [
        "模型/规则层只能形成分析计划，不直接执行任意代码。",
        "服务端只执行经过列白名单验证的单条 SELECT 查询。",
        "每个结论都显示实际 SQL 和结果表，便于复核。",
    ]
    return AskResponse(plan=plan, sql=sql, rows=rows, chart=chart, summary=summary, safety=safety)
