# Edge Safety Memory

Ultra-lightweight, deterministic, experience-based safety memory for small language models on edge robots.

**Current Focus (2026-05-24):**  
Building a clean, professional foundation for a narrow, high-value problem in Edge AI + Robotics under very tight constraints (8 GB MacBook + zero budget).

This project follows a disciplined, minimal approach as described in the plan document.

## Current Status

- **Phase**: Early foundation setup
- **Constraints**: 8 GB M1 MacBook, $0 budget, Edge AI + Robotics only
- **Goal**: Produce results strong enough that others in the field would consider adopting the approach

## Structure

- `src/edge_safety_memory/` — Core library
- `data/` — Traces and datasets (managed carefully)
- `docs/` — Planning and documentation
- `scripts/` — Data generation and utility scripts

## Philosophy

This project prioritizes:
- Simplicity over features
- Auditability and determinism
- Reproducibility on low-end hardware
- Honest evaluation

More details in `docs/PLAN_EdgeAI_Robotics_Safety_Memory_Compiler_2026-05-24.md`

## Development Setup

```bash
# Create and activate a virtual environment (recommended)
python3 -m venv .venv
source .venv/bin/activate

# Install the package in editable mode with dev tools
pip install -e ".[dev]"

# Run tests
make test
# or
python -m pytest tests/ -v
```

Currently in early professional foundation phase (basic data model + normalization + IO + simple generator).

To run tests without installing dev dependencies:
```bash
python -m pytest tests/ -v --tb=short
```

## License

MIT (to be confirmed)
