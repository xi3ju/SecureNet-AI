# SecureNet AI — TRACEN production-readiness notes

Rules from the TRACEN Vibe Coding Trail applied to this repo. No features,
results, figures or README content were changed. All new behaviour is in
`tracen_utils.py`, `tests/`, `.github/workflows/ci.yml`, `Dockerfile`, and
small surgical edits in `app.py`.

## Applied

| TRACEN rule | Where | What it does |
|---|---|---|
| 1. Rate limiting | `app.py` (`login_limiter`, `predict_limiter`, `_rate_limit`) | Per-IP limits: login 10/min, `/predict` 30/min. Over the limit → HTTP 429 with `Retry-After`. In-memory (single-process demo); move to Redis if the app ever runs on several workers. |
| 2. Caching with TTL | `tracen_utils.py` (`load_cached_dataset` / `save_cached_dataset`), wired into `NetworkIntrusionDetector.load_simulation_data` | The 8 CIC-IDS CSVs are combined once and cached in `.cache/` (pickle + manifest). Cache key = source file mtimes + sizes; TTL 7 days. Stale, changed or corrupt cache is ignored and the CSVs are re-read. Cache failures never break startup. `.cache/` is gitignored. |
| 6. CI/CD | `.github/workflows/ci.yml` | On push/PR to main: compile check + flake8 (E9 syntax errors, F821 undefined names), pytest unit tests, notebook JSON validation. A broken commit fails the build. |
| 7. Docker | `Dockerfile`, `.dockerignore` | Pinned `python:3.11-slim`, pinned `requirements.txt`, non-root user, dataset mounted at runtime (it is not in the repo). |
| 10-11. Timeouts + circuit-breaker thinking | `send_alert_email` | SMTP connect has a strict 10s timeout. There is no circuit breaker around email because alerts are best-effort by design: a failed alert never blocks a detection (recorded with `alert_sent=False`). |
| 12-13. Retries + backoff + jitter | `tracen_utils.py` (`retry_with_backoff`), used by `send_alert_email` | Max 3 attempts, exponential backoff with full jitter. Only transient SMTP/network errors are retried; auth failures fail immediately and are never retried. |
| 14. Idempotency | — (see Skipped) | No payment/creation endpoint exists in this app; nothing to key. |
| Secrets out of repos | `app.py` (`env_or_warn`), `send_alert_email` | Flask secret key and all SMTP credentials now come from env vars (`FLASK_SECRET_KEY`, `SECURENET_SMTP_USER`, `SECURENET_SMTP_PASSWORD`, `SECURENET_ALERT_TO`, optional `SECURENET_SMTP_SERVER`/`SECURENET_SMTP_PORT`). Missing vars → clear warning + degraded behaviour, never a crash. |
| Graceful degradation | `app.py` | Simulation data missing → the app already fell back to synthetic traffic; kept. Label-encoding failure is now logged instead of silently zero-filling (see Fixes). |

## Bug fixes found while applying the rules

1. **Simulation thread died on the first transient error.** The `except`
   handler of the main simulation loop contained a leftover duplicate block
   referencing an undefined variable. Any error in one simulation step raised
   an uncaught `NameError` inside the handler and killed the thread. The
   duplicate block is removed; the handler now logs and continues with the
   next record.
2. **`LabelEncoder` was used but never imported** in `app.py`
   (`preprocess_data`). The bare `except:` swallowed the `NameError` and
   silently zero-filled every categorical column — a silent wrong result.
   The import is fixed and the failure is now logged.

## Security note — action needed by the owner

A Gmail app password used to be hardcoded in `app.py` (`send_alert_email`).
It is removed from the code, but it still exists in git history and must be
**revoked in the Google account** (Google Account → Security → App passwords)
and replaced with a fresh one stored only in the environment. The old value
is not reproduced anywhere in this note.

## Skipped (and why)

- **API gateway / load balancer / reverse proxy (Topics 3-5):** single Flask
  process demo with no microservices; nothing to route. Put Nginx/Cloudflare
  in front if it is ever exposed publicly.
- **Kubernetes / service discovery (Topics 8-9):** one container; massive
  overhead for an MVP demo.
- **Message queues / pub-sub / EDA / sagas / distributed transactions
  (Topics 15-19):** no async work, no events, one SQLite database. The
  simulation already runs on a background thread; a queue would add a broker
  for no benefit.
- **Cron jobs (Topic 20):** no scheduled work in this app.
- **Idempotency keys (Topic 14):** no money/email-send creation endpoint
  that a client can retry (alert email is server-side, best-effort).
- **Notebook execution in CI:** the training notebook needs the CIC-IDS2017
  CSVs (not in the repo) and a GPU-heavy TensorFlow run, so CI validates its
  JSON instead of executing it. Re-running training is a manual step.

## Run the checks locally

```
pip install pytest pandas numpy flake8
python -m pytest tests/ -q
python -m py_compile app.py tracen_utils.py tests/test_tracen_utils.py
python -m flake8 app.py tracen_utils.py tests/test_tracen_utils.py --select=E9,F821 --max-line-length=120
```

## Env vars

```
FLASK_SECRET_KEY=...            # required in production (dev default warns)
SECURENET_SMTP_USER=...         # Gmail address sending alerts
SECURENET_SMTP_PASSWORD=...     # Gmail app password (revoke the old one first)
SECURENET_ALERT_TO=...          # address receiving alerts
SECURENET_SMTP_SERVER=smtp.gmail.com   # optional
SECURENET_SMTP_PORT=587                # optional
```
