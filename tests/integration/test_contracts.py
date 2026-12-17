"""Every fixture and library file must validate against its JSON schema.

Run from the repository root:  python -m pytest tests/integration -q
"""
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = {p.name: json.loads(p.read_text(encoding="utf-8"))
           for p in list((ROOT / "contracts" / "schemas").glob("*.json")) + [ROOT / "library" / "schemas" / "move.schema.json"]}
REGISTRY = Registry().with_resources([(s["$id"], Resource.from_contents(s)) for s in SCHEMAS.values()])


def validator(name):
    return Draft202012Validator(SCHEMAS[name], registry=REGISTRY)


def _load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


@pytest.mark.parametrize("schema", sorted(SCHEMAS))
def test_schemas_are_valid(schema):
    Draft202012Validator.check_schema(SCHEMAS[schema])


@pytest.mark.parametrize("path", sorted((ROOT / "tests" / "fixtures" / "sample").glob("*.pose.json")), ids=lambda p: p.name)
def test_pose_fixtures(path):
    validator("pose.schema.json").validate(_load(path))


@pytest.mark.parametrize("path", sorted((ROOT / "tests" / "fixtures" / "sample" / "results").glob("*.analysis.json")), ids=lambda p: p.name)
def test_analysis_fixtures(path):
    validator("analysis.schema.json").validate(_load(path))


def test_adaptation_fixture():
    validator("adaptation.schema.json").validate(_load(ROOT / "tests/fixtures/sample/results/adaptation_17_20.json"))


@pytest.mark.parametrize("path", sorted((ROOT / "library" / "moves").glob("*.json")), ids=lambda p: p.name)
def test_library_moves(path):
    validator("move.schema.json").validate(_load(path))


@pytest.mark.parametrize("path", sorted((ROOT / "contracts" / "examples").glob("*.json")), ids=lambda p: p.name)
def test_contract_examples(path):
    data = _load(path)
    schema = data.get("_schema")
    if schema:
        validator(schema).validate(data["body"])
