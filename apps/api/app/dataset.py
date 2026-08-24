from __future__ import annotations

import base64
import csv
import io
import re
import uuid
from dataclasses import dataclass

from openpyxl import load_workbook

from .models import ColumnProfile, DatasetProfile
from .sample import SAMPLE_CSV


def safe_column_name(value: str, used: set[str]) -> str:
    candidate = re.sub(r"[^a-z0-9_]+", "_", value.lower().strip()).strip("_") or "column"
    if candidate[0].isdigit():
        candidate = "col_" + candidate
    base, suffix = candidate, 2
    while candidate in used:
        candidate = f"{base}_{suffix}"
        suffix += 1
    used.add(candidate)
    return candidate


def _is_number(value: str) -> bool:
    if value == "":
        return False
    try:
        float(value.replace(",", ""))
        return True
    except ValueError:
        return False


def _is_date(value: str) -> bool:
    return bool(re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", value))


def _pii_like(column: str) -> bool:
    return bool(re.search(r"email|phone|mobile|address|身份证|姓名|姓名|mail", column, re.I))


@dataclass
class Dataset:
    id: str
    file_name: str
    columns: list[str]
    rows: list[dict[str, str]]
    profile: DatasetProfile


def _make_dataset(file_name: str, raw_headers: list[str], raw_rows: list[list[str]]) -> Dataset:
    if not raw_headers:
        raise ValueError("文件缺少表头")
    if len(raw_headers) > 40:
        raise ValueError("演示版最多支持 40 列")
    if len(raw_rows) > 10_000:
        raise ValueError("演示版最多支持 10,000 行")
    used: set[str] = set()
    columns = [safe_column_name(header, used) for header in raw_headers]
    rows = [{columns[index]: str(row[index]).strip() if index < len(row) and row[index] is not None else "" for index in range(len(columns))} for row in raw_rows]
    profiles: list[ColumnProfile] = []
    warnings: list[str] = []
    for column in columns:
        values = [row[column] for row in rows if row[column] != ""]
        kind = "number" if values and all(_is_number(value) for value in values) else "date" if values and all(_is_date(value) for value in values) else "text"
        pii = _pii_like(column)
        profiles.append(ColumnProfile(name=column, type=kind, null_count=len(rows) - len(values), unique_count=len(set(values)), pii_flag=pii))
        if pii:
            warnings.append(f"{column} 可能包含个人信息；演示版不会把数据发到远程模型。")
    if not rows:
        warnings.append("文件没有可分析的数据行。")
    dataset_id = uuid.uuid4().hex[:12]
    profile = DatasetProfile(id=dataset_id, file_name=file_name, row_count=len(rows), columns=profiles, warnings=warnings)
    return Dataset(id=dataset_id, file_name=file_name, columns=columns, rows=rows, profile=profile)


def parse_csv(file_name: str, content: bytes) -> Dataset:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError("CSV 必须使用 UTF-8 编码") from error
    reader = csv.reader(io.StringIO(text))
    values = list(reader)
    return _make_dataset(file_name, values[0] if values else [], values[1:])


def parse_xlsx(file_name: str, content: bytes) -> Dataset:
    workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    sheet = workbook.active
    values = list(sheet.iter_rows(values_only=True, max_row=10_001))
    return _make_dataset(file_name, [str(value or "") for value in values[0]] if values else [], [["" if value is None else str(value) for value in row] for row in values[1:]])


def parse_upload(file_name: str, content_base64: str) -> Dataset:
    try:
        content = base64.b64decode(content_base64, validate=True)
    except ValueError as error:
        raise ValueError("文件内容不是有效 base64") from error
    suffix = file_name.lower().rsplit(".", 1)[-1]
    if suffix == "csv":
        return parse_csv(file_name, content)
    if suffix == "xlsx":
        return parse_xlsx(file_name, content)
    raise ValueError("仅支持 .csv 和 .xlsx 文件")


def demo_dataset() -> Dataset:
    return parse_csv("demo-revenue.csv", SAMPLE_CSV.encode())
