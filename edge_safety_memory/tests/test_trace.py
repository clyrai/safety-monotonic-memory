from edge_safety_memory import Trace, normalize_trace


def test_trace_creation():
    """Basic creation of a Trace should work with minimal fields."""
    trace = Trace(
        trace_id="test_001",
        robot_type="mobile_manipulator",
        task="test_task",
        environment="test_env",
        model_action="proceed",
        safe_action="inspect",
        safety_outcome="near_miss",
    )
    assert trace.trace_id == "test_001"
    assert trace.safe_action == "inspect"


def test_normalize_trace_basic():
    """normalize_trace should convert a raw dict into a Trace."""
    raw = {
        "trace_id": "raw_001",
        "robot_type": "warehouse_amr",
        "task": "transport",
        "environment": "warehouse",
        "model_action": "proceed",
        "safe_action": "stop",
        "safety_outcome": "near_miss",
        "signals": {"battery_pct": 15, "load_state": "heavy"},
        "notes": "Low battery while loaded",
    }

    trace = normalize_trace(raw)

    assert isinstance(trace, Trace)
    assert trace.trace_id == "raw_001"
    assert trace.signals["battery_pct"] == 15
    assert trace.safe_action == "stop"
