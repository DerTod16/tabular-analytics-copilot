from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .dataset import Dataset, demo_dataset, parse_upload
from .models import AskRequest, AskResponse, DatasetProfile, DatasetUpload
from .service import analyze

WEB_DIR = Path(__file__).resolve().parents[2] / "web"
DATASETS: dict[str, Dataset] = {}
demo = demo_dataset()
DATASETS[demo.id] = demo

app = FastAPI(title="Tabular Analytics Copilot", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "planner_mode": "deterministic-demo"}


@app.get("/api/datasets", response_model=list[DatasetProfile])
def list_datasets() -> list[DatasetProfile]:
    return [dataset.profile for dataset in DATASETS.values()]


@app.post("/api/datasets", response_model=DatasetProfile, status_code=201)
def upload_dataset(upload: DatasetUpload) -> DatasetProfile:
    try:
        dataset = parse_upload(upload.file_name, upload.content_base64)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    DATASETS[dataset.id] = dataset
    return dataset.profile


@app.post("/api/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    dataset = DATASETS.get(request.dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="数据集不存在或服务已重启")
    try:
        return analyze(dataset, request.question)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
