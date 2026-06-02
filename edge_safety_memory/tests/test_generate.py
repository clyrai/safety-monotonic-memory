from edge_safety_memory import generate_synthetic_traces


def test_generate_includes_various_risk_types():
    """With enough samples, we should see multiple risk types."""
    traces = generate_synthetic_traces(100, seed=42)
    notes = [t.notes for t in traces]
    risk_types = set()
    for note in notes:
        if ": " in note:
            risk_types.add(note.split(": ")[1])

    # We currently support 4 simple risk types
    assert len(risk_types) >= 3, f"Expected at least 3 risk types, got {risk_types}"
