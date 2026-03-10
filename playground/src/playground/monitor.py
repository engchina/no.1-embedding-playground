"""Performance monitor - tracks latency and error metrics (same pattern as reference)"""

import threading
import time
from collections import deque
from contextlib import contextmanager


class PerformanceMonitor:
    """Thread-safe performance monitor with P95/P99 tracking."""

    def __init__(self, window_size: int = 1000):
        self._window_size = window_size
        self._lock = threading.Lock()
        self._timings: dict[str, deque[float]] = {}
        self._error_counts: dict[str, int] = {}
        self._call_counts: dict[str, int] = {}

    @contextmanager
    def track(self, operation: str):
        start = time.perf_counter()
        try:
            yield
            elapsed = time.perf_counter() - start
            self._record(operation, elapsed)
        except Exception:
            self._record_error(operation)
            raise

    def _record(self, operation: str, elapsed: float) -> None:
        with self._lock:
            if operation not in self._timings:
                self._timings[operation] = deque(maxlen=self._window_size)
                self._call_counts[operation] = 0
            self._timings[operation].append(elapsed)
            self._call_counts[operation] += 1

    def _record_error(self, operation: str) -> None:
        with self._lock:
            self._error_counts[operation] = self._error_counts.get(operation, 0) + 1

    def get_stats(self, operation: str) -> dict:
        with self._lock:
            timings = list(self._timings.get(operation, []))
            calls = self._call_counts.get(operation, 0)
            errors = self._error_counts.get(operation, 0)

        if not timings:
            return {"operation": operation, "calls": 0, "errors": errors}

        timings.sort()
        n = len(timings)
        return {
            "operation": operation,
            "calls": calls,
            "errors": errors,
            "avg_ms": round(sum(timings) / n * 1000, 2),
            "p95_ms": round(timings[int(n * 0.95)] * 1000, 2),
            "p99_ms": round(timings[int(n * 0.99)] * 1000, 2),
            "min_ms": round(min(timings) * 1000, 2),
            "max_ms": round(max(timings) * 1000, 2),
        }

    def get_all_stats(self) -> list[dict]:
        with self._lock:
            operations = list(self._timings.keys())
        return [self.get_stats(op) for op in operations]
