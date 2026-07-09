"""Tests for problem schema registry."""

from app.schema_registry import SchemaRegistry, get_registry


def test_registry_loads_four_presets():
    registry = get_registry()
    schemas = registry.list_all()
    ids = {s.problem_schema_id for s in schemas}
    assert ids == {
        "scheduling.interval_job_shop",
        "scheduling.interval_job_shop_reschedule",
        "routing.basic_vrp",
        "packing.container_3d",
    }


def test_default_solver_resolution():
    registry = get_registry()
    schema = registry.require("scheduling.interval_job_shop")
    assert schema.resolve_solver(None) == "cp_sat"
    assert schema.resolve_solver("cp_sat") == "cp_sat"


def test_invalid_solver_raises():
    registry = get_registry()
    schema = registry.require("routing.basic_vrp")
    try:
        schema.resolve_solver("cp_sat")
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_adapter_load():
    registry = SchemaRegistry()
    schema = registry.require("scheduling.interval_job_shop")
    adapter = schema.load_adapter()
    assert hasattr(adapter, "solve")
