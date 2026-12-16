import threading
import time
import unittest
from payment.payment_service import PaymentService

class CountingGateway:
    def __init__(self, latency=0.0):
        self.latency = latency
        self.charges = 0
        self._lock = threading.Lock()

    def charge(self, booking_id, amount_uah):
        time.sleep(self.latency)
        with self._lock:
            self.charges += 1
            return f"txn-{self.charges}"

class IdempotencyTest(unittest.TestCase):
    def setUp(self):
        self.body = {"booking_id": 9981, "amount_uah": 4500}
        self.headers = {"Idempotency-Key": "7f3a-booking-9981-charge"}

    def test_retry_with_same_key_charges_exactly_once(self):
        gateway = CountingGateway()
        service = PaymentService(gateway)
        first = service.post_payment(self.headers, self.body)
        retry = service.post_payment(self.headers, self.body)
        self.assertEqual(first[0], 201)
        self.assertEqual(retry, first)
        self.assertEqual(gateway.charges, 1)

    def test_concurrent_retries_with_same_key_charge_exactly_once(self):
        gateway = CountingGateway(latency=0.05)
        service = PaymentService(gateway)
        responses = []
        threads = [threading.Thread(target=lambda: responses.append(service.post_payment(self.headers, self.body))) for _ in range(10)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(gateway.charges, 1)
        self.assertEqual(len({response[1]["payment_id"] for response in responses}), 1)

    def test_request_without_key_is_rejected(self):
        gateway = CountingGateway()
        status, _ = PaymentService(gateway).post_payment({}, self.body)
        self.assertEqual(status, 400)
        self.assertEqual(gateway.charges, 0)

if __name__ == "__main__":
    unittest.main()
