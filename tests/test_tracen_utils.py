"""Tests for tracen_utils.py — TRACEN resilience helpers.

Stdlib + pandas only (no Flask, no TensorFlow), so CI runs these without
the heavy ML stack.
"""

import json
import os
import time

import pandas as pd
import pytest

from tracen_utils import (
    RateLimiter,
    load_cached_dataset,
    retry_with_backoff,
    save_cached_dataset,
)


# --- Topics 12-13: retries ---------------------------------------------------
class TestRetryWithBackoff:
    def test_succeeds_after_transient_failures(self):
        calls = {"n": 0}

        def flaky():
            calls["n"] += 1
            if calls["n"] < 3:
                raise TimeoutError("boom")
            return "ok"

        assert retry_with_backoff(flaky, _sleep=lambda s: None) == "ok"
        assert calls["n"] == 3

    def test_gives_up_after_max_attempts(self):
        calls = {"n": 0}

        def always_fails():
            calls["n"] += 1
            raise TimeoutError("boom")

        with pytest.raises(TimeoutError):
            retry_with_backoff(always_fails, max_attempts=3,
                               _sleep=lambda s: None)
        assert calls["n"] == 3  # exactly max_attempts, no more

    def test_does_not_retry_non_retriable_errors(self):
        calls = {"n": 0}

        def bad_auth():
            calls["n"] += 1
            raise ValueError("bad credentials")

        with pytest.raises(ValueError):
            retry_with_backoff(bad_auth, retriable_exceptions=(TimeoutError,),
                               _sleep=lambda s: None)
        assert calls["n"] == 1  # failed fast, no retries

    def test_non_retriable_wins_over_retriable(self):
        calls = {"n": 0}

        def bad_auth():
            calls["n"] += 1
            raise PermissionError("bad credentials")

        with pytest.raises(PermissionError):
            retry_with_backoff(bad_auth,
                               retriable_exceptions=(Exception,),
                               non_retriable_exceptions=(PermissionError,),
                               _sleep=lambda s: None)
        assert calls["n"] == 1  # auth-style errors are never retried

    def test_backoff_waits_stay_within_jitter_bounds(self):
        waits = []
        calls = {"n": 0}

        def always_fails():
            calls["n"] += 1
            raise TimeoutError("boom")

        with pytest.raises(TimeoutError):
            retry_with_backoff(always_fails, max_attempts=3, base_delay=2.0,
                               _sleep=waits.append)
        assert len(waits) == 2
        assert 0 <= waits[0] <= 2.0   # attempt 1: uniform(0, 2s)
        assert 0 <= waits[1] <= 4.0   # attempt 2: uniform(0, 4s)


# --- Topic 1: rate limiting --------------------------------------------------
class TestRateLimiter:
    def test_allows_up_to_limit_then_blocks(self):
        limiter = RateLimiter(limit=3, window_seconds=60)
        assert limiter.is_allowed("1.2.3.4")[0] is True
        assert limiter.is_allowed("1.2.3.4")[0] is True
        assert limiter.is_allowed("1.2.3.4")[0] is True
        allowed, retry_after = limiter.is_allowed("1.2.3.4")
        assert allowed is False
        assert retry_after > 0

    def test_keys_are_independent(self):
        limiter = RateLimiter(limit=1, window_seconds=60)
        assert limiter.is_allowed("ip-a")[0] is True
        assert limiter.is_allowed("ip-a")[0] is False
        assert limiter.is_allowed("ip-b")[0] is True

    def test_window_expiry_allows_again(self):
        limiter = RateLimiter(limit=1, window_seconds=0.2)
        assert limiter.is_allowed("ip")[0] is True
        assert limiter.is_allowed("ip")[0] is False
        time.sleep(0.25)
        assert limiter.is_allowed("ip")[0] is True


# --- Topic 2: dataset cache --------------------------------------------------
def _write_csv(path, rows):
    pd.DataFrame(rows).to_csv(path, index=False)


class TestDatasetCache:
    def test_miss_then_hit_returns_equal_data(self, tmp_path):
        f1 = tmp_path / "a.csv"
        _write_csv(f1, [{"x": 1, "y": "a"}, {"x": 2, "y": "b"}])
        cache_dir = str(tmp_path / "cache")

        assert load_cached_dataset([str(f1)], cache_dir=cache_dir) is None
        df = pd.read_csv(f1)
        save_cached_dataset(df, [str(f1)], cache_dir=cache_dir)

        cached = load_cached_dataset([str(f1)], cache_dir=cache_dir)
        assert cached is not None
        pd.testing.assert_frame_equal(cached, df)

    def test_source_change_invalidates_cache(self, tmp_path):
        f1 = tmp_path / "a.csv"
        _write_csv(f1, [{"x": 1}])
        cache_dir = str(tmp_path / "cache")
        save_cached_dataset(pd.read_csv(f1), [str(f1)], cache_dir=cache_dir)
        assert load_cached_dataset([str(f1)], cache_dir=cache_dir) is not None

        time.sleep(0.02)
        _write_csv(f1, [{"x": 1}, {"x": 2}])  # new mtime + size
        assert load_cached_dataset([str(f1)], cache_dir=cache_dir) is None

    def test_expired_cache_is_ignored(self, tmp_path):
        f1 = tmp_path / "a.csv"
        _write_csv(f1, [{"x": 1}])
        cache_dir = str(tmp_path / "cache")
        save_cached_dataset(pd.read_csv(f1), [str(f1)], cache_dir=cache_dir)
        assert load_cached_dataset([str(f1)], cache_dir=cache_dir,
                                   ttl_days=0) is None

    def test_corrupt_cache_rebuilds_instead_of_crashing(self, tmp_path):
        f1 = tmp_path / "a.csv"
        _write_csv(f1, [{"x": 1}])
        cache_dir = str(tmp_path / "cache")
        save_cached_dataset(pd.read_csv(f1), [str(f1)], cache_dir=cache_dir)
        # Corrupt the pickle but leave a valid manifest behind.
        with open(os.path.join(cache_dir, "dataset.pkl"), "wb") as fh:
            fh.write(b"not a pickle")
        assert load_cached_dataset([str(f1)], cache_dir=cache_dir) is None

    def test_missing_source_file_is_a_miss_not_a_crash(self, tmp_path):
        cache_dir = str(tmp_path / "cache")
        assert load_cached_dataset([str(tmp_path / "nope.csv")],
                                   cache_dir=cache_dir) is None
