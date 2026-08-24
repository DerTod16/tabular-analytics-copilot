import pytest

from app.dataset import demo_dataset, parse_csv
from app.service import analyze, validate_readonly_sql


def test_monthly_trend_is_aggregated_and_ordered():
    result = analyze(demo_dataset(), "按月查看 revenue 的趋势")
    assert result.plan.intent == "trend"
    assert [row["label"] for row in result.rows] == ["2026-01", "2026-02", "2026-03", "2026-04"]
    assert result.rows[0]["value"] == 29200.0


def test_channel_ranking_uses_readonly_sql():
    result = analyze(demo_dataset(), "哪个 channel 的 revenue 最高？")
    assert result.plan.intent == "ranking"
    assert result.rows[0]["label"] == "Search"
    assert result.sql.lower().startswith("select")


def test_trend_orders_by_time_dimension_not_metric_value():
    dataset = parse_csv("order.csv", b"month,revenue\n2026-01,80\n2026-02,20\n2026-03,50\n")
    result = analyze(dataset, "show revenue trend by month")
    assert [row["label"] for row in result.rows] == ["2026-01", "2026-02", "2026-03"]


def test_validator_rejects_mutation():
    with pytest.raises(ValueError):
        validate_readonly_sql("SELECT * FROM data; DROP TABLE data", ["revenue"])
