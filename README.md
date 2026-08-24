# Tabular Analytics Copilot

> 一个面向 CSV/XLSX 的可审计数据分析 Copilot：自然语言问题会被转成结构化计划，再编译并验证为只读 SQL。

![License](https://img.shields.io/badge/license-MIT-5d3dc6) ![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB)

## 展示什么

很多“数据分析 Agent”让模型直接生成并执行任意 Python 或 SQL。本项目将职责切开：规划层只能选择受支持的分析意图、指标和维度；执行层重新编译 SQL，并检查列白名单与只读约束后才会运行。

```text
CSV/XLSX -> profile & PII hints -> analysis plan -> compiled SELECT
         -> server-side validation -> SQLite -> chart + table + summary
```

## 功能

- 浏览器上传 UTF-8 CSV 或 XLSX（演示限制：10,000 行、40 列）
- 自动数据画像：类型、空值、唯一值与疑似 PII 列提示
- 支持趋势、排行榜和平均值三类分析
- 在每份结果中暴露计划、实际 SQL、结果表和图表
- 所有查询都在内存 SQLite 中执行，且只允许已知列上的单条 `SELECT`
- 内置收入样例数据，零配置即可演示

## 运行

```bash
python -m pip install -e ".[dev]"
uvicorn app.main:app --app-dir apps/api --reload --port 8001
```

打开 `http://127.0.0.1:8001`，或者执行 `docker compose up --build`。

## 测试

```bash
pytest -q
```

测试覆盖月度汇总、渠道排序和 SQL 变更语句拦截。

## 为什么仍需要评测

上线前应以已标注数据集验证：意图识别、列选择、SQL 可执行率、数值正确率、图表合理性、拒绝越权请求的成功率。当前的回归测试只保证演示的安全边界与关键算例不会意外退化。

## 安全边界

- 演示数据只保存在内存；服务重启即清除。
- 不提交用户上传文件、API Key 或生产数据。
- PII 检测是提示而非数据脱敏保证；生产环境仍需接入身份、权限、加密、审计和保留策略。
- 该项目的意图不是允许模型获取数据库管理权限。

## 目录

```text
apps/api/app/  上传解析、数据画像、计划与受限 SQL 执行
apps/web/      无构建步骤的交互式演示页面
tests/         数值与安全回归测试
.github/       GitHub Actions
```

MIT License.
