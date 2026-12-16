import time

class SlowRoomAvailabilityService:
    """Емулює похід у реляційну базу даних: кожен виклик -- 150 мс затримки."""
    def __init__(self):
        self._db = {f"room-{i}": {"id": f"room-{i}", "price": 100 + i, "available": True} for i in range(1, 51)}
        self.db_calls = 0

    def get_availability(self, room_id: str) -> dict:
        time.sleep(0.15)
        self.db_calls += 1
        return self._db.get(room_id)
