import random
import time
from cached_room_availability_service import CachedRoomAvailabilityService
from room_availability_service import SlowRoomAvailabilityService

REQUESTS = 500
HOT_ROOMS = [f"room-{i}" for i in range(1, 11)]
OTHER_ROOMS = [f"room-{i}" for i in range(11, 51)]

def generate_requests(count: int, seed: int = 42) -> list[str]:
    rng = random.Random(seed)
    return [rng.choice(HOT_ROOMS) if rng.random() < 0.8 else rng.choice(OTHER_ROOMS) for _ in range(count)]

def run(service, requests: list[str]) -> float:
    start = time.perf_counter()
    for room_id in requests:
        service.get_availability(room_id)
    return time.perf_counter() - start

def main():
    requests = generate_requests(REQUESTS)
    hot_share = sum(room_id in HOT_ROOMS for room_id in requests) / len(requests)
    print(f"Requests: {len(requests)}, hot rooms share: {hot_share:.1%}, distinct rooms: {len(set(requests))}")
    direct = SlowRoomAvailabilityService()
    direct_time = run(direct, requests)
    backend = SlowRoomAvailabilityService()
    cached_time = run(CachedRoomAvailabilityService(backend), requests)
    print(f"{'Variant':<36}{'Total, s':>10}{'Avg, ms':>10}{'db_calls':>10}")
    print(f"{'SlowRoomAvailabilityService':<36}{direct_time:>10.2f}{direct_time / len(requests) * 1000:>10.2f}{direct.db_calls:>10}")
    print(f"{'CachedRoomAvailabilityService':<36}{cached_time:>10.2f}{cached_time / len(requests) * 1000:>10.2f}{backend.db_calls:>10}")
    print(f"Response time reduced: {direct_time / cached_time:.1f}x")
    print(f"Database load reduced: {direct.db_calls / backend.db_calls:.1f}x")

if __name__ == "__main__":
    main()
