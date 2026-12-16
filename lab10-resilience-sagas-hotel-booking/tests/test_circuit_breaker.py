import unittest
from resilience.circuit_breaker import CircuitBreaker, State
from resilience.errors import CircuitOpenError, TransientError

class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds

class FakeRoomInventory:
    def __init__(self):
        self.calls = 0
        self.healthy = False

    def __call__(self):
        self.calls += 1
        if not self.healthy:
            raise TransientError("RoomInventoryService timeout")
        return "room available"

class CircuitBreakerTest(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.dependency = FakeRoomInventory()
        self.breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=10.0, clock=self.clock)

    def fail(self, times):
        for _ in range(times):
            with self.assertRaises(TransientError):
                self.breaker.call(self.dependency)

    def open_breaker(self):
        self.fail(3)
        self.assertEqual(self.breaker.state, State.OPEN)

    def test_closed_to_open_after_threshold_consecutive_failures(self):
        self.fail(2)
        self.assertEqual(self.breaker.state, State.CLOSED)
        self.dependency.healthy = True
        self.breaker.call(self.dependency)
        self.dependency.healthy = False
        self.fail(2)
        self.assertEqual(self.breaker.state, State.CLOSED)
        self.fail(1)
        self.assertEqual(self.breaker.state, State.OPEN)

    def test_open_rejects_calls_without_calling_dependency(self):
        self.open_breaker()
        calls_before = self.dependency.calls
        for _ in range(5):
            with self.assertRaises(CircuitOpenError):
                self.breaker.call(self.dependency)
        self.assertEqual(self.dependency.calls, calls_before)

    def test_open_to_half_open_only_after_recovery_timeout(self):
        self.open_breaker()
        self.clock.advance(9.9)
        self.assertEqual(self.breaker.state, State.OPEN)
        with self.assertRaises(CircuitOpenError):
            self.breaker.call(self.dependency)
        self.clock.advance(0.1)
        self.assertEqual(self.breaker.state, State.HALF_OPEN)

    def test_half_open_allows_exactly_one_probe_call(self):
        self.open_breaker()
        self.clock.advance(10.0)
        calls_before = self.dependency.calls
        rejected = []

        def probe():
            try:
                self.breaker.call(self.dependency)
            except CircuitOpenError:
                rejected.append(True)
            return "probe done"

        self.breaker.call(probe)
        self.assertEqual(rejected, [True])
        self.assertEqual(self.dependency.calls, calls_before)

    def test_half_open_to_closed_on_successful_probe(self):
        self.open_breaker()
        self.clock.advance(10.0)
        self.dependency.healthy = True
        self.assertEqual(self.breaker.call(self.dependency), "room available")
        self.assertEqual(self.breaker.state, State.CLOSED)
        self.assertEqual(self.breaker.failure_count, 0)

    def test_half_open_to_open_on_failed_probe_and_counter_restarts_from_zero(self):
        self.open_breaker()
        self.clock.advance(10.0)
        calls_before = self.dependency.calls
        self.fail(1)
        self.assertEqual(self.dependency.calls, calls_before + 1)
        self.assertEqual(self.breaker.state, State.OPEN)
        self.assertEqual(self.breaker.opened_at, self.clock.now)
        self.assertEqual(self.breaker.failure_count, 0)
        self.clock.advance(10.0)
        self.dependency.healthy = True
        self.breaker.call(self.dependency)
        self.dependency.healthy = False
        self.fail(2)
        self.assertEqual(self.breaker.state, State.CLOSED)
        self.assertEqual(self.breaker.failure_count, 2)

if __name__ == "__main__":
    unittest.main()
