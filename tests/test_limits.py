"""Limites e validações do núcleo do Molde.

Complementa test_core.py: aqui o foco é o que deve ser recusado
e as garantias de domínio dos valores gerados.
"""
import pytest
from pydantic import ValidationError

from molde.core import Project, fingerprint, generate


def project(tables, **extra):
    return Project.model_validate({"name": "teste", "tables": tables, **extra})


def test_total_row_limit_is_enforced():
    tables = [
        {"name": f"t{i}", "rows": 5000,
         "fields": [{"name": "valor", "kind": "integer"}]}
        for i in range(3)
    ]
    with pytest.raises(ValidationError):
        project(tables)


def test_reserved_and_duplicate_field_names_are_rejected():
    with pytest.raises(ValidationError):
        project([{"name": "t", "rows": 1,
                  "fields": [{"name": "id", "kind": "integer"}]}])
    with pytest.raises(ValidationError):
        project([{"name": "t", "rows": 1, "fields": [
            {"name": "valor", "kind": "integer"},
            {"name": "valor", "kind": "boolean"},
        ]}])


def test_invalid_numeric_and_date_ranges_are_rejected():
    with pytest.raises(ValidationError):
        project([{"name": "t", "rows": 1, "fields": [
            {"name": "preco", "kind": "decimal",
             "min_value": 200, "max_value": 10}]}])
    with pytest.raises(ValidationError):
        project([{"name": "t", "rows": 1, "fields": [
            {"name": "quando", "kind": "date",
             "start_date": "2026-01-01", "end_date": "2024-01-01"}]}])


def test_unique_field_cannot_be_nullable():
    with pytest.raises(ValidationError):
        project([{"name": "t", "rows": 1, "fields": [
            {"name": "codigo", "kind": "text",
             "unique": True, "nullable": 0.5}]}])


def test_generated_values_respect_domains():
    data = generate(project([{
        "name": "itens", "rows": 200, "fields": [
            {"name": "preco", "kind": "decimal",
             "min_value": 10, "max_value": 20},
            {"name": "estado", "kind": "enum",
             "choices": ["novo", "usado"]},
            {"name": "quantidade", "kind": "integer",
             "min_value": 1, "max_value": 5},
        ]}], seed=7))
    assert all(10 <= row["preco"] <= 20 for row in data["itens"])
    assert {row["estado"] for row in data["itens"]} <= {"novo", "usado"}
    assert all(1 <= row["quantidade"] <= 5 for row in data["itens"])
    assert [row["id"] for row in data["itens"]] == list(range(1, 201))


def test_fingerprint_is_stable_and_seed_sensitive():
    tables = [{"name": "t", "rows": 2,
               "fields": [{"name": "valor", "kind": "integer"}]}]
    a = project(tables, seed=1)
    b = project(tables, seed=1)
    c = project(tables, seed=2)
    assert fingerprint(a) == fingerprint(b)
    assert fingerprint(a) != fingerprint(c)
    assert len(fingerprint(a)) == 64
