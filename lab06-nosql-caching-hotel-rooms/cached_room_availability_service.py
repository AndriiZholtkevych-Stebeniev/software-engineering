import time
from room_availability_service import SlowRoomAvailabilityService

class CachedRoomAvailabilityService:
    def __init__(self, service: SlowRoomAvailabilityService, ttl_seconds: float = 60):
        self._service = service
        self._ttl_seconds = ttl_seconds
        self._cache = {}

    def get_availability(self, room_id: str) -> dict:
        entry = self._cache.get(room_id)
        if entry is not None and time.monotonic() < entry[1]:
            return entry[0]
        room = self._service.get_availability(room_id)
        self._cache[room_id] = (room, time.monotonic() + self._ttl_seconds)
        return room
