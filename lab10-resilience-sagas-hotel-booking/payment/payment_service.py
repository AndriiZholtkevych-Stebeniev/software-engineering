import threading
import uuid

class PaymentService:
    def __init__(self, gateway):
        self._gateway = gateway
        self._responses = {}
        self._key_locks = {}
        self._guard = threading.Lock()

    def post_payment(self, headers, body):
        key = headers.get("Idempotency-Key")
        if not key:
            return 400, {"error": "Idempotency-Key header is required"}
        with self._lock_for(key):
            if key in self._responses:
                return self._responses[key]
            transaction_id = self._gateway.charge(body["booking_id"], body["amount_uah"])
            response = 201, {
                "payment_id": str(uuid.uuid4()),
                "booking_id": body["booking_id"],
                "amount_uah": body["amount_uah"],
                "transaction_id": transaction_id,
                "status": "captured",
            }
            self._responses[key] = response
            return response

    def _lock_for(self, key):
        with self._guard:
            return self._key_locks.setdefault(key, threading.Lock())
