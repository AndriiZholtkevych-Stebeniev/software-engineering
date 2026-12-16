import threading
import time
import unittest
from concurrent.futures import TimeoutError
from resilience.bulkhead import Bulkhead

class BulkheadTest(unittest.TestCase):
    def test_hung_payment_pool_does_not_block_room_inventory_pool(self):
        payment_pool = Bulkhead("payment", max_workers=2)
        inventory_pool = Bulkhead("room-inventory", max_workers=2)
        release = threading.Event()
        busy = threading.Semaphore(0)

        def hung_payment_call():
            busy.release()
            release.wait()
            return "charged"

        try:
            payment_futures = [payment_pool.submit(hung_payment_call) for _ in range(3)]
            self.assertTrue(busy.acquire(timeout=1))
            self.assertTrue(busy.acquire(timeout=1))
            self.assertFalse(payment_futures[2].running())
            with self.assertRaises(TimeoutError):
                payment_pool.call(lambda: "charged", timeout=0.2)
            started = time.monotonic()
            result = inventory_pool.call(lambda: "room 412 available", timeout=1)
            elapsed = time.monotonic() - started
            self.assertEqual(result, "room 412 available")
            self.assertLess(elapsed, 0.2)
        finally:
            release.set()
            payment_pool.shutdown()
            inventory_pool.shutdown()

if __name__ == "__main__":
    unittest.main()
