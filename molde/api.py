"""Local API for generating and exporting synthetic projects."""
from __future__ import annotations

import time
import uuid
from collections import OrderedDict

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from .core import Project, csv_zip, fingerprint, generate, json_bytes

app = FastAPI(title="Molde API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"], allow_methods=["GET", "POST"], allow_headers=["*"])
_runs: OrderedDict[str, tuple[float, Project, dict]] = OrderedDict()
TTL = 3600


def _run(key: str):
    item = _runs.get(key)
    if item is None or time.time() - item[0] > TTL:
        _runs.pop(key, None)
        raise HTTPException(404, "Resultado expirado. Gere novamente.")
    _runs.move_to_end(key)
    return item[1], item[2]


@app.get("/api/health")
def health():
    return {"status": "ok", "version": "0.1.0"}


@app.post("/api/generate")
def run(project: Project):
    try:
        data = generate(project)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    key = uuid.uuid4().hex
    _runs[key] = (time.time(), project, data)
    while len(_runs) > 5: _runs.popitem(last=False)
    return {"id": key, "name": project.name, "seed": project.seed, "schema_sha256": fingerprint(project), "tables": [{"name": table.name, "rows": table.rows, "columns": ["id", *[field.name for field in table.fields]], "preview": data[table.name][:10]} for table in project.tables], "total_rows": sum(table.rows for table in project.tables)}


@app.get("/api/exports/{key}/json")
def export_json(key: str):
    project, data = _run(key)
    return Response(json_bytes(project, data), media_type="application/json; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="molde-dados.json"', "Cache-Control": "no-store"})


@app.get("/api/exports/{key}/csv")
def export_csv(key: str):
    project, data = _run(key)
    return Response(csv_zip(project, data), media_type="application/zip", headers={"Content-Disposition": 'attachment; filename="molde-tabelas.zip"', "Cache-Control": "no-store"})
