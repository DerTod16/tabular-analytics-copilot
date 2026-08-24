from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class DatasetUpload(BaseModel):
    file_name: str = Field(min_length=3, max_length=255)
    content_base64: str = Field(min_length=8, max_length=12_000_000)


class ColumnProfile(BaseModel):
    name: str
    type: Literal["number", "date", "text"]
    null_count: int
    unique_count: int
    pii_flag: bool


class DatasetProfile(BaseModel):
    id: str
    file_name: str
    row_count: int
    columns: list[ColumnProfile]
    warnings: list[str]


class AskRequest(BaseModel):
    dataset_id: str
    question: str = Field(min_length=3, max_length=1_000)


class AnalysisPlan(BaseModel):
    intent: Literal["trend", "ranking", "average"]
    metric: str
    dimension: str | None = None
    rationale: str


class ChartPoint(BaseModel):
    label: str
    value: float


class AskResponse(BaseModel):
    plan: AnalysisPlan
    sql: str
    rows: list[dict[str, object]]
    chart: list[ChartPoint]
    summary: str
    safety: list[str]
