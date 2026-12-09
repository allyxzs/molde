import io
import json
import zipfile

from fastapi.testclient import TestClient

from molde.api import app
from molde.core import Project, csv_zip, generate, json_bytes

SAMPLE = {
    "name": "catalogo",
    "seed": 702,
    "tables": [
        {"name": "produtos", "rows": 12, "fields": [
            {"name": "sku", "kind": "text", "prefix": "SKU-", "unique": True},
            {"name": "categoria", "kind": "enum", "choices": ["Papelaria", "Casa", "Tecnologia"]},
            {"name": "preco", "kind": "decimal", "min_value": 10, "max_value": 200},
        ]},
        {"name": "pedidos", "rows": 30, "fields": [
            {"name": "produto_id", "kind": "reference", "reference_table": "produtos"},
            {"name": "quantidade", "kind": "integer", "min_value": 1, "max_value": 5},
            {"name": "estado", "kind": "enum", "choices": ["novo", "enviado", "entregue"]},
        ]},
    ],
}


def test_reproducible_and_relational():
    project = Project.model_validate(SAMPLE)
    a = generate(project)
    b = generate(project)
    assert a == b
    assert len({row["sku"] for row in a["produtos"]}) == 12
    assert all(1 <= row["produto_id"] <= 12 for row in a["pedidos"])
    assert generate(project.model_copy(update={"seed": 703})) != a
    parsed = json.loads(json_bytes(project, a))
    assert parsed["tables"] == a


def test_api_exports_and_validation():
    client = TestClient(app)
    response = client.post("/api/generate", json=SAMPLE)
    assert response.status_code == 200, response.text
    key = response.json()["id"]
    assert response.json()["total_rows"] == 42
    with zipfile.ZipFile(io.BytesIO(client.get(f"/api/exports/{key}/csv").content)) as archive:
        assert sorted(archive.namelist()) == ["pedidos.csv", "produtos.csv"]
        assert len(archive.read("produtos.csv").decode("utf-8-sig").splitlines()) == 13
    assert client.get(f"/api/exports/{key}/json").json()["seed"] == 702
    bad = {"name": "x", "seed": 1, "tables": [{"name": "pedidos", "rows": 2, "fields": [{"name": "produto_id", "kind": "reference", "reference_table": "produtos"}]}]}
    assert client.post("/api/generate", json=bad).status_code == 422
    assert client.get("/api/exports/missing/json").status_code == 404


def test_unique_capacity_and_csv_formula_neutralization():
    limited = {"name": "x", "tables": [{"name": "tabela", "rows": 3, "fields": [{"name": "ativo", "kind": "boolean", "unique": True}]}]}
    assert TestClient(app).post("/api/generate", json=limited).status_code == 422
    project = Project.model_validate({"name": "teste", "tables": [{"name": "dados", "rows": 1, "fields": [{"name": "rotulo", "kind": "enum", "choices": ["=1+1"]}]}]})
    with zipfile.ZipFile(io.BytesIO(csv_zip(project, generate(project)))) as archive:
        assert "'=1+1" in archive.read("dados.csv").decode("utf-8-sig")
