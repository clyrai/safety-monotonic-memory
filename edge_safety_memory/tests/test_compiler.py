from edge_safety_memory import compile_safety_rules, Trace


def test_compile_safety_rules_returns_list():
    """The compiler stub should return a list (even if empty for now)."""
    traces = [
        Trace(
            trace_id="t1",
            robot_type="test",
            task="test",
            environment="test",
            model_action="proceed",
            safe_action="inspect",
            safety_outcome="near_miss",
        )
    ]
    rules = compile_safety_rules(traces)
    assert isinstance(rules, list)
