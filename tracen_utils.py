"""TRACEN resilience helpers for SecureNet AI.

Implements the applicable rules from the TRACEN Vibe Coding Trail
(Production Readiness checklist):

- Topics 12-13  Retries with exponential backoff + jitter (max 3 attempts,
  transient failures only) — :func:`retry_with_backoff`.
- Topic 1       Rate limiting (in-memory, per key) — :class:`RateLimiter`.
- Topic 2       Caching with TTL + invalidation — :func:`load_cached_dataset`
  / :func:`save_cached_dataset` (dataset CSVs are large; re-reading 8 files
  on every restart wastes minutes).
- Secrets      Env-var config — :func:`env_or_warn` (the book: keep secrets
  out of repos/logs).

Only the standard library is imported at module level. pandas is imported
lazily inside the cache functions so importing this module never requires it.
"""

import hashlib
import json
import os
import random
import threading
import time

CACHE_VERSION = 1


# ---------------------------------------------------------------------------
# Topics 12-13: retries with exponential backoff + jitter
# ---------------------------------------------------------------------------
def retry_with_backoff(fn, *, max_attempts=3, base_delay=1.0, max_delay=30.0,
                       retriable_exceptions=(Exception,),
                       non_retriable_exceptions=(), _sleep=time.sleep):
    """Call ``fn()``; on a transient failure retry with exponential backoff.

    Waits base_delay, 2*base_delay, 4*base_delay ... (capped at max_delay),
    with full jitter — each wait is ``random.uniform(0, delay)`` so many
    clients never retry at the same millisecond (Topic 13).

    Only exceptions in ``retriable_exceptions`` are retried; exceptions in
    ``non_retriable_exceptions`` (e.g. bad credentials) fail immediately
    and are never retried; anything else fails immediately too. After
    ``max_attempts`` the last exception is re-raised — never a silent
    success.
    """
    last_exc = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except non_retriable_exceptions:
            raise
        except retriable_exceptions as exc:
            last_exc = exc
            if attempt == max_attempts:
                raise
            delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
            delay = random.uniform(0, delay)  # full jitter
            print(f"[retry] attempt {attempt}/{max_attempts} failed "
                  f"({type(exc).__name__}: {exc}); retrying in {delay:.1f}s")
            _sleep(delay)
    raise last_exc  # pragma: no cover - loop always raises or returns


# ---------------------------------------------------------------------------
# Topic 1: rate limiting (in-memory sliding window, per key)
# ---------------------------------------------------------------------------
class RateLimiter:
    """Thread-safe per-key sliding-window rate limiter.

    ``is_allowed(key)`` returns ``(allowed, retry_after_seconds)``.
    State lives in memory: the app is a single-process demo, so no Redis
    is needed. If the app ever runs behind multiple workers, move this
    state to Redis (same API, same 429 contract).
    """

    def __init__(self, limit, window_seconds):
        self.limit = limit
        self.window = window_seconds
        self._hits = {}
        self._lock = threading.Lock()

    def is_allowed(self, key):
        now = time.monotonic()
        with self._lock:
            hits = [t for t in self._hits.get(key, []) if now - t < self.window]
            if len(hits) >= self.limit:
                retry_after = self.window - (now - hits[0])
                self._hits[key] = hits
                return False, max(0.0, retry_after)
            hits.append(now)
            self._hits[key] = hits
            return True, 0.0


# ---------------------------------------------------------------------------
# Topic 2: dataset cache with TTL + invalidation
# ---------------------------------------------------------------------------
def _manifest_for(files):
    """Fingerprint the source files: {path: {mtime, size}} or None."""
    manifest = {}
    for path in files:
        try:
            st = os.stat(path)
        except OSError:
            return None  # a source file is missing — caller rebuilds
        manifest[path] = {"mtime": st.st_mtime, "size": st.st_size}
    return manifest


def _cache_paths(cache_dir):
    return (os.path.join(cache_dir, "dataset.pkl"),
            os.path.join(cache_dir, "manifest.json"))


def load_cached_dataset(files, cache_dir=".cache", ttl_days=7):
    """Return the cached combined dataset, or None on any cache miss.

    The cache is valid only when: the manifest matches the current source
    files byte-for-byte (mtime + size), the pickle loads, and the cache is
    younger than ``ttl_days``. Anything else is a miss — the caller reads
    the CSVs and re-saves. A corrupt cache never raises: it is ignored
    with a warning, so a bad cache can never break startup.
    """
    import pandas as pd

    data_path, manifest_path = _cache_paths(cache_dir)
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
    except (OSError, ValueError):
        return None
    if manifest.get("version") != CACHE_VERSION:
        return None
    if time.time() - manifest.get("created_at", 0) > ttl_days * 86400:
        print("[cache] dataset cache expired (TTL) — rebuilding")
        return None
    if manifest.get("files") != _manifest_for(files):
        return None  # source files changed — invalidate
    try:
        df = pd.read_pickle(data_path)
    except Exception as exc:  # corrupt cache: rebuild, never crash
        print(f"[cache] cached dataset unreadable ({exc}) — rebuilding")
        return None
    print(f"[cache] loaded {len(df):,} rows from cache ({cache_dir})")
    return df


def save_cached_dataset(df, files, cache_dir=".cache"):
    """Persist ``df`` + a source fingerprint. Best-effort: never raises."""
    import pandas as pd

    manifest = _manifest_for(files)
    if manifest is None:
        return
    try:
        os.makedirs(cache_dir, exist_ok=True)
        data_path, manifest_path = _cache_paths(cache_dir)
        tmp_path = data_path + ".tmp"
        df.to_pickle(tmp_path)
        os.replace(tmp_path, data_path)
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump({"version": CACHE_VERSION, "created_at": time.time(),
                       "files": manifest,
                       "sha256": hashlib.sha256(
                           open(data_path, "rb").read()).hexdigest()},
                      f)
        print(f"[cache] saved {len(df):,} rows to cache ({cache_dir})")
    except Exception as exc:  # caching must never break the app
        print(f"[cache] could not save dataset cache ({exc})")


# ---------------------------------------------------------------------------
# Secrets: config from the environment, never hardcoded
# ---------------------------------------------------------------------------
def env_or_warn(name, default=None):
    """Return ``os.environ[name]`` or ``default`` (with a loud warning)."""
    value = os.environ.get(name)
    if value:
        return value
    print(f"[config] WARNING: env var {name} is not set; using built-in "
          f"default. Set it before any real deployment.")
    return default
