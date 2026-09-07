<div align="center">

# LLM Inference Gateway

> A single OpenAI-compatible endpoint in front of many LLM providers, with streaming, budgets and rate limits.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![uv](https://img.shields.io/badge/uv-DE5FE9?style=for-the-badge&logo=uv&logoColor=white)
![Ruff](https://img.shields.io/badge/Ruff-D7FF64?style=for-the-badge&logo=ruff&logoColor=black)
![mypy](https://img.shields.io/badge/mypy-strict-2A6DB2?style=for-the-badge)
![Tests](https://img.shields.io/badge/Tests-Pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)

</div>

---

## 🚀 Run it

```bash
cp .env.example .env
docker compose up --build
curl localhost:8000/health
```

App on `:8000`, Postgres on `:5432`, Redis on `:6379`. The app waits for both to
report healthy before it starts.

Without Docker:

```bash
uv sync
uv run uvicorn gateway.main:app --reload
```

## 🛠️ Stack

| Concern | Tool |
| --- | --- |
| Packaging | `uv` + `uv_build`, `src/` layout |
| API | FastAPI, async throughout |
| Config | `pydantic-settings`, `GATEWAY_` prefix, no defaults for connection strings |
| Lint & format | `ruff` |
| Types | `mypy --strict` |
| Tests | `pytest` + `pytest-asyncio`, in-process ASGI transport |
| CI | GitHub Actions on every push and PR |

## 📐 Architecture

Not built yet — routing, streaming, auth, rate limiting and cost tracking are
the milestones ahead. What exists today:

```
src/gateway/
├── app.py        # FastAPI instance
├── config.py     # settings, read once per process
├── main.py       # composition root: mounts the routers
└── health/       # GET /health
```

## ✅ Quality gates

Every push runs the same four commands you can run locally:

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
```

## 📖 Decisions

Architectural choices — options, decision, rationale, cost — are recorded in
[`docs/DECISIONS.md`](docs/DECISIONS.md).
