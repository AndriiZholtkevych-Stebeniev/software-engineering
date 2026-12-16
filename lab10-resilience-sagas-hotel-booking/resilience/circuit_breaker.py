import threading
import time
from enum import Enum
from resilience.errors import CircuitOpenError, TransientError

class State(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

class CircuitBreaker:
    def __init__(self, failure_threshold=5, recovery_timeout=30.0, clock=time.monotonic):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._clock = clock
        self._lock = threading.Lock()
        self._state = State.CLOSED
        self.failure_count = 0
        self.opened_at = None
        self._probe_in_flight = False

    @property
    def state(self):
        with self._lock:
            self._refresh()
            return self._state

    def call(self, fn, *args, **kwargs):
        self._before_call()
        try:
            result = fn(*args, **kwargs)
        except TransientError:
            self._on_failure()
            raise
        except Exception:
            self._on_success()
            raise
        self._on_success()
        return result

    def _refresh(self):
        if self._state == State.OPEN and self._clock() - self.opened_at >= self.recovery_timeout:
            self._state = State.HALF_OPEN
            self._probe_in_flight = False

    def _before_call(self):
        with self._lock:
            self._refresh()
            if self._state == State.OPEN:
                raise CircuitOpenError("circuit is open, call rejected without reaching the dependency")
            if self._state == State.HALF_OPEN:
                if self._probe_in_flight:
                    raise CircuitOpenError("probe call is already in flight")
                self._probe_in_flight = True

    def _on_failure(self):
        with self._lock:
            if self._state == State.HALF_OPEN:
                self._open()
                return
            self.failure_count += 1
            if self.failure_count >= self.failure_threshold:
                self._open()

    def _on_success(self):
        with self._lock:
            self._state = State.CLOSED
            self.failure_count = 0
            self._probe_in_flight = False

    def _open(self):
        self._state = State.OPEN
        self.opened_at = self._clock()
        self.failure_count = 0
        self._probe_in_flight = False
