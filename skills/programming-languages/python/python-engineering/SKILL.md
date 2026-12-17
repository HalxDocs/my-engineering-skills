---
name: python-engineering
description: Write production Python - pyproject packaging, typing, dataclasses, errors, async vs threads, pytest, ruff, and security traps.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: python
    version: 0.1.0
    maturity: reviewed
    language: python
    tags: [python, typing, packaging, pytest, asyncio, dataclasses, ruff, security]
    last_reviewed: "2026-12-16"
    references:
      - https://docs.python.org/3/
      - https://packaging.python.org/en/latest/
      - https://docs.astral.sh/ruff/
      - https://mypy.readthedocs.io/
---

# Python Engineering

## Mission and Scope

Write Python that is typed, packaged, tested, and safe: explicit boundaries, dataclasses with invariants, error hierarchies, correct use of asyncio vs threads vs processes, deterministic dependencies, and a toolchain that enforces it.

Targets Python 3.10+; call out version-specific behaviour.

## When to Use

Use when:

- Starting a Python service, CLI, library, or data tool.
- Reviewing Python for correctness, typing, or security.
- Debugging packaging/import/environment problems.
- Deciding between asyncio, threads, and multiprocessing.
- Setting up lint/type/test/CI gates.

When not to use:

- A throwaway notebook cell.
- Data-science modelling questions (statistics/ML discipline).
- Performance work where the bottleneck is the database - profile first.

## Required Inputs

- Python version(s) supported (and interpreter: CPython, PyPy, free-threaded).
- Runtime: service, CLI, library, Lambda, batch job.
- Dependencies and whether a lockfile is used.
- Sync or async framework (FastAPI, Django, Flask, none).
- Deployment target and constraints.

## Workflow

### 1. Project layout and packaging

```text
project/
├── pyproject.toml        # build-system, project metadata, tool config
├── uv.lock / poetry.lock # committed lockfile
├── src/app/             # src layout avoids accidental imports
│   ├── __init__.py
│   ├── orders.py
│   └── api.py
├── tests/
└── README.md
```

- `pyproject.toml` as the single source of metadata; no `setup.py` unless required.
- Lock dependencies (`uv`, `poetry`, `pip-tools`), pin exact versions in deployments, and separate dev extras (`[project.optional-dependencies] dev = ["pytest", "ruff", "mypy", ...]`).
- Declare `requires-python`; test the oldest supported version.
- Never depend on the ambient environment - a venv per project.

### 2. Typing that pays rent

- Annotate public functions and class attributes; run `mypy` or `pyright` in CI.
- Use built-in generics (`list[Order]`, `dict[str, int]`), `X | None`, `Protocol` for duck-typed interfaces, `TypedDict` for JSON shapes, `Literal` for closed sets.
- `Any` only at boundaries you immediately narrow; prefer `object`/`unknown`-style validation.
- Types are not runtime validation: validate external input (pydantic, or explicit checks) - JSON/HTTP/env values are untrusted.
- `from __future__ import annotations` defers evaluation (watch runtime uses like `get_type_hints`).

### 3. Model data with invariants

```python
@dataclass(frozen=True, slots=True)
class Order:
    id: str
    total_cents: int
    currency: str = "USD"

    def __post_init__(self) -> None:
        if self.total_cents < 0:
            raise ValueError("total_cents must be >= 0")
```

Frozen + validated + hashable when appropriate. Avoid mutable default arguments (`field(default_factory=list)`).

### 4. Errors

```python
class OrderError(Exception):
    """Base for order domain errors."""

class OrderNotFound(OrderError):
    def __init__(self, order_id: str) -> None:
        super().__init__(f"order {order_id} not found")
        self.order_id = order_id

try:
    process()
except OrderNotFound as exc:
    raise HTTPException(status_code=404) from exc  # preserve the cause
```

Rules: specific exceptions, never bare `except:`, never swallow silently, chain with `from`, catch only what you can handle, don't use exceptions for control flow in hot paths. Library code raises domain exceptions; boundaries map them.

### 5. Resources and I/O

- `with` for files, sockets, DB connections, locks, temp dirs.
- `pathlib.Path`, explicit `encoding="utf-8"`, newline handling.
- Atomic writes: write a temp file in the same directory, `flush`/`fsync` if durability matters, `os.replace`.
- Time: `datetime.now(timezone.utc)` / `zoneinfo`, never naive datetimes; store UTC.
- Money: `Decimal` or integer cents, never float.

### 6. Async, threads, processes

| Workload | Use |
| --- | --- |
| Many I/O-bound tasks | `asyncio` + async libraries |
| Blocking I/O libs | Threads (`ThreadPoolExecutor`) |
| CPU-bound | Processes (`ProcessPoolExecutor`) |
| Mixed | Async at the edges, executor for blocking/CPU |

The GIL means threads do not speed up pure-Python CPU work (free-threaded builds are a newer option with ecosystem caveats). Never call blocking code inside an event loop (`asyncio.to_thread` for library calls). Use `asyncio.TaskGroup` (3.11+) for structured concurrency and timeouts (`asyncio.timeout`).

### 7. Verified example

This module compiles and runs in the repository's validation:

```python
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True, slots=True)
class Order:
    id: str
    total_cents: int
    currency: str = "USD"

    def __post_init__(self) -> None:
        if self.total_cents < 0:
            raise ValueError("total_cents must be >= 0")


class OrderStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> list[Order]:
        if not self._path.exists():
            return []
        raw = json.loads(self._path.read_text(encoding="utf-8"))
        if not isinstance(raw, list) or not all(isinstance(item, dict) for item in raw):
            raise ValueError("order file must be a list of objects")
        return [Order(**item) for item in raw]

    def save(self, orders: Iterable[Order]) -> None:
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps([asdict(o) for o in orders], indent=2), encoding="utf-8")
        tmp.replace(self._path)  # atomic on the same filesystem
```

Note what it demonstrates: frozen dataclass with validation, JSON treated as untrusted (`isinstance` checks), and an atomic write.

### 8. Testing

```bash
pytest -q
pytest --cov=src --cov-branch --cov-report=term-missing
```

- `tmp_path` for files, `monkeypatch` for env/time, `capsys` for output.
- `@pytest.mark.parametrize` for tables of cases.
- Test behaviour through the public API; fake at boundaries.
- Deterministic: no sleeps, no real network (use `respx`/`responses` or dependency injection), freeze time.
- `hypothesis` for parsers and invariants.
- Coverage is a diagnostic, not a target.

### 9. Tooling gates

```bash
ruff check . && ruff format --check .
mypy src/            # or pyright
pytest -q
pip-audit            # dependency vulnerabilities
```

Pin tool versions in dev dependencies; run all in CI.

## Decision Guide

| Question | Rule |
| --- | --- |
| Dataclass or dict? | Dataclass for domain data with invariants; TypedDict for JSON shapes. |
| Pydantic? | At external boundaries; not for internal domain objects unless it earns it. |
| asyncio? | I/O-bound and the libraries are async; otherwise keep it simple. |
| Threads or processes? | Blocking I/O vs CPU. |
| Exception or return value? | Exception for exceptional failures; `Result`-style for expected ones if the codebase prefers it. |
| Path or str? | `Path`. |
| `requirements.txt` or pyproject? | pyproject + lockfile for apps and libraries; pinned constraints for deployment. |
| Type checker strictness? | Start with `mypy --strict` on new code, or `disallow_untyped_defs` incrementally. |

## Verification

- `ruff`, type checker, and tests pass in CI.
- External inputs validated at boundaries (test with malformed JSON, nulls, wrong types).
- No bare excepts or swallowed errors (grep/review).
- Resources closed (context managers; check file descriptors in tests).
- Async code has no blocking calls in the loop (test with a blocking fake).
- Datetime handling uses UTC aware objects.
- Dependencies locked and audited.
- Packaging builds and installs in a clean environment (`python -m build`, install wheel in a fresh venv).

## Common Mistakes

- Mutable default arguments.
- Late-binding closures in loops (`lambda: i`).
- `is` for value comparison (only for `None`/singletons).
- `except Exception: pass`.
- Unpinned dependencies / no lockfile.
- Global state and import-time side effects.
- `sys.path` hacks instead of packaging.
- Naive datetimes; float money.
- Blocking calls inside `async def`.
- Ignoring context managers for files/connections.
- Catching too broad and re-raising without `from`.
- `eval`/`exec` on input.
- Testing implementation details with mocks everywhere.
- Running tests against the developer's local DB.

## Security Considerations

- `subprocess.run([...], shell=False)` with argument lists - never `shell=True` with input.
- `yaml.safe_load`, never `yaml.load` without a safe loader; never `pickle.load` on untrusted data.
- `secrets` module for tokens (not `random`); constant-time compare (`hmac.compare_digest`).
- Parameterized SQL; allowlist identifiers.
- Prevent path traversal: resolve and verify containment (or `os.open` with dir_fd where appropriate).
- Set timeouts on all network calls (`requests(..., timeout=...)`), verify TLS (never `verify=False`).
- `jinja2` autoescape for HTML; don't build HTML by concatenation.
- Dependency scripts and `pip install` of untrusted packages execute code - review and lock.
- Don't log secrets/PII; scrub exception messages.
- Containers: non-root, pinned base image, no build tools in runtime.

## Deliverables

- `pyproject.toml` with metadata, deps, tool config and lockfile.
- Typed, validated domain models.
- Error hierarchy and boundary mapping.
- Tests with fixtures and coverage report.
- CI gates (ruff, type checker, pytest, audit).
- Dependency and deployment notes.

## Completion Criteria

- [ ] `pyproject.toml` + lockfile; clean install in a fresh environment.
- [ ] Type checker and linter pass in CI.
- [ ] External input validated.
- [ ] Domain invariants enforced in constructors.
- [ ] Errors specific and chained.
- [ ] Tests deterministic and behaviour-focused.
- [ ] Dependencies audited.
- [ ] No blocking calls in async code.
- [ ] Security checklist reviewed.
- [ ] UTF-8, UTC, `Decimal`/cents, `Path` used consistently.
