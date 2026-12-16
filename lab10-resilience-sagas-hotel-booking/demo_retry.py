import time
from resilience.errors import TransientError
from resilience.retry import call_with_retry

class FlakyRoomInventoryService:
    def __init__(self, failures_before_recovery):
        self.failures_before_recovery = failures_before_recovery
        self.calls = 0

    def check_availability(self):
        self.calls += 1
        if self.calls <= self.failures_before_recovery:
            raise TransientError(f"RoomInventoryService timeout on call {self.calls}")
        return {"hotel_id": 7, "room_type": "deluxe", "available": 3}

def run_scenario(title, failures):
    service = FlakyRoomInventoryService(failures)
    started = time.perf_counter()
    print(title)

    def report(attempt, error, cap, delay):
        elapsed = (time.perf_counter() - started) * 1000
        print(f"  спроба {attempt}: {error}; backoff cap = {cap * 1000:.0f} мс, випадкова затримка = {delay * 1000:.1f} мс (t = {elapsed:.0f} мс)")

    result = call_with_retry(service.check_availability, max_attempts=6, base_delay=0.1, max_delay=2.0, on_retry=report)
    elapsed = (time.perf_counter() - started) * 1000
    print(f"  спроба {service.calls}: успіх {result} (t = {elapsed:.0f} мс)")

class NotTransientFailure:
    def __init__(self):
        self.calls = 0

    def reserve(self):
        self.calls += 1
        raise ValueError("room already taken: business error, not transient")

def main():
    for run in (1, 2):
        run_scenario(f"Прогін {run}: сервіс падає 4 рази і відновлюється на 5-й спробі", 4)
    print("Нетимчасова помилка:")
    service = NotTransientFailure()
    try:
        call_with_retry(service.reserve, max_attempts=6, base_delay=0.1, max_delay=2.0)
    except ValueError as error:
        print(f"  {error}; кількість викликів = {service.calls}, retry не виконувався")

if __name__ == "__main__":
    main()
