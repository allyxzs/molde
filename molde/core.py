"""Deterministic, synthetic data generation with relation checks."""
from __future__ import annotations

import csv
import io
import json
import random
import zipfile
from datetime import date, timedelta
from hashlib import sha256
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

NAME = r"^[a-z][a-z0-9_]{0,39}$"
Kind = Literal["integer", "decimal", "boolean", "text", "enum", "date", "reference"]
ADJECTIVES = ("claro", "azul", "verde", "solar", "norte", "leve", "novo", "alto", "doce", "vivo", "calmo", "forte")
NOUNS = ("item", "peca", "bloco", "modulo", "pacote", "lote", "produto", "grupo", "codigo", "kit", "caixa", "modelo")


class FieldSpec(BaseModel):
    name: str = Field(pattern=NAME)
    kind: Kind
    unique: bool = False
    nullable: float = Field(default=0, ge=0, le=1)
    min_value: float | None = None
    max_value: float | None = None
    choices: list[str] = Field(default_factory=list, max_length=100)
    prefix: str = Field(default="", max_length=20)
    start_date: date | None = None
    end_date: date | None = None
    reference_table: str | None = None

    @model_validator(mode="after")
    def check_rules(self):
        if self.unique and self.nullable:
            raise ValueError(f"{self.name}: campo único não pode gerar valores vazios")
        if self.kind == "enum" and (not self.choices or any(not x or len(x) > 80 for x in self.choices) or len(set(self.choices)) != len(self.choices)):
            raise ValueError(f"{self.name}: informe opções distintas e não vazias")
        if self.kind == "reference" and not self.reference_table:
            raise ValueError(f"{self.name}: escolha a tabela de referência")
        if self.kind in {"integer", "decimal"}:
            lo = self.min_value if self.min_value is not None else 1
            hi = self.max_value if self.max_value is not None else 1000
            if not (-1_000_000 <= lo <= hi <= 1_000_000):
                raise ValueError(f"{self.name}: intervalo numérico inválido")
            if self.kind == "integer" and (not float(lo).is_integer() or not float(hi).is_integer()):
                raise ValueError(f"{self.name}: inteiros exigem limites inteiros")
        if self.kind == "date":
            lo = self.start_date or date(2024, 1, 1)
            hi = self.end_date or date(2026, 12, 31)
            if lo > hi:
                raise ValueError(f"{self.name}: intervalo de datas inválido")
        return self


class TableSpec(BaseModel):
    name: str = Field(pattern=NAME)
    rows: int = Field(ge=1, le=5000)
    fields: list[FieldSpec] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def unique_fields(self):
        names = [field.name for field in self.fields]
        if "id" in names or len(set(names)) != len(names):
            raise ValueError(f"{self.name}: nomes de campos devem ser únicos; 'id' é reservado")
        return self


class Project(BaseModel):
    name: str = Field(default="meu_projeto", pattern=NAME)
    seed: int = Field(default=42, ge=0, le=2**32-1)
    tables: list[TableSpec] = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def relations(self):
        if sum(table.rows for table in self.tables) > 10000:
            raise ValueError("Limite de 10.000 linhas no projeto")
        previous: dict[str, int] = {}
        for table in self.tables:
            if table.name in previous:
                raise ValueError("Nomes de tabelas devem ser únicos")
            for field in table.fields:
                if field.kind == "reference" and field.reference_table not in previous:
                    raise ValueError(f"{table.name}.{field.name}: referência deve apontar para uma tabela anterior")
                capacity = _capacity(field, previous)
                if field.unique and capacity is not None and capacity < table.rows:
                    raise ValueError(f"{table.name}.{field.name}: o domínio possui só {capacity} valores distintos")
            previous[table.name] = table.rows
        return self


def _capacity(field: FieldSpec, previous: dict[str, int]) -> int | None:
    if field.kind == "boolean": return 2
    if field.kind == "enum": return len(field.choices)
    if field.kind == "reference": return previous.get(field.reference_table or "", 0)
    if field.kind == "integer":
        lo = int(field.min_value if field.min_value is not None else 1)
        hi = int(field.max_value if field.max_value is not None else 1000)
        return hi - lo + 1
    if field.kind == "date": return ((field.end_date or date(2026,12,31)) - (field.start_date or date(2024,1,1))).days + 1
    if field.kind == "decimal":
        lo = round((field.min_value if field.min_value is not None else 1)*100)
        hi = round((field.max_value if field.max_value is not None else 1000)*100)
        return hi - lo + 1
    return None


def _value(field: FieldSpec, rng: random.Random, generated: dict[str, list[dict[str, Any]]]) -> Any:
    if field.nullable and rng.random() < field.nullable: return None
    if field.kind == "boolean": return bool(rng.getrandbits(1))
    if field.kind == "enum": return rng.choice(field.choices)
    if field.kind == "reference": return rng.randint(1, len(generated[field.reference_table or ""]))
    if field.kind == "integer": return rng.randint(int(field.min_value if field.min_value is not None else 1), int(field.max_value if field.max_value is not None else 1000))
    if field.kind == "decimal":
        lo = round((field.min_value if field.min_value is not None else 1)*100)
        hi = round((field.max_value if field.max_value is not None else 1000)*100)
        return rng.randint(lo, hi) / 100
    if field.kind == "date":
        lo = field.start_date or date(2024,1,1)
        hi = field.end_date or date(2026,12,31)
        return (lo + timedelta(days=rng.randint(0,(hi-lo).days))).isoformat()
    return f"{field.prefix}{rng.choice(ADJECTIVES)}-{rng.choice(NOUNS)}-{rng.randint(0,9999):04d}"


def generate(project: Project) -> dict[str, list[dict[str, Any]]]:
    rng = random.Random(project.seed)
    generated: dict[str, list[dict[str, Any]]] = {}
    for table in project.tables:
        rows: list[dict[str, Any]] = []
        used: dict[str, set[Any]] = {field.name: set() for field in table.fields if field.unique}
        for index in range(1, table.rows+1):
            row: dict[str, Any] = {"id": index}
            for field in table.fields:
                for _ in range(1000):
                    value = _value(field, rng, generated)
                    if not field.unique or value not in used[field.name]: break
                else:
                    raise ValueError(f"{table.name}.{field.name}: não foi possível obter {table.rows} valores únicos; aumente o intervalo")
                row[field.name] = value
                if field.unique: used[field.name].add(value)
            rows.append(row)
        generated[table.name] = rows
    return generated


def fingerprint(project: Project) -> str:
    return sha256(json.dumps(project.model_dump(mode="json"), sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def json_bytes(project: Project, data: dict[str, list[dict[str, Any]]]) -> bytes:
    return (json.dumps({"project": project.name, "seed": project.seed, "schema_sha256": fingerprint(project), "tables": data}, indent=2, ensure_ascii=False)+"\n").encode()


def csv_zip(project: Project, data: dict[str, list[dict[str, Any]]]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for table in project.tables:
            text = io.StringIO(newline="")
            writer = csv.DictWriter(text, fieldnames=["id", *[field.name for field in table.fields]], lineterminator="\n")
            writer.writeheader()
            for row in data[table.name]:
                safe = {key: ("'"+value if isinstance(value,str) and value.startswith(("=","+","-","@","\t","\r")) else value) for key,value in row.items()}
                writer.writerow(safe)
            archive.writestr(table.name+".csv", "\ufeff"+text.getvalue())
    return buffer.getvalue()
