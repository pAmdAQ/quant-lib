# CLAUDE.md — quant-lib work spec

## Project

`quant-lib` — a quantitative trading backtesting library. Focus: strategy backtesting engine, signal generation, slippage/commission modeling, and performance analysis.

## Environment

- **Language**: Python 3.10+
- **Package manager**: pip / venv
- **No external build tools unless specified**

## Code conventions

- Follow PEP 8
- Type hints on all public APIs
- Docstrings for public functions (NumPy style)
- Prefer standard library + numpy/pandas as foundations; pull additional deps only when clearly justified
- Keep files focused — one responsibility per module

## Workflow

- Make small, incremental commits
- Each commit should be self-contained and buildable
- Write tests alongside implementation (pytest)
- Run tests before declaring work done:
  `python -m pytest tests/ -v`

## Project structure (to be built incrementally)

```
quant-lib/
├── quant_lib/          # package source
│   ├── __init__.py
│   ├── engine/         # backtesting engine
│   ├── signals/        # signal generation
│   ├── costs/          # slippage & commission
│   └── performance/    # metrics & reporting
├── tests/
├── docs/
└── examples/
```

## Rules

- Never modify files outside `quant-lib/`
- No emoji in code or commit messages
- Keep it simple — YAGNI
- Write tests, run tests, then report success
