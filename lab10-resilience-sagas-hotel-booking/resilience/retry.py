import random
import time
from resilience.errors import TransientError

def backoff_cap(attempt, base_delay, max_delay):
    return min(base_delay * 2 ** attempt, max_delay)

def call_with_retry(fn, max_attempts=5, base_delay=0.1, max_delay=10.0, sleep=time.sleep, on_retry=None):
    for attempt in range(max_attempts):
        try:
            return fn()
        except TransientError as error:
            if attempt == max_attempts - 1:
                raise
            cap = backoff_cap(attempt, base_delay, max_delay)
            delay = random.uniform(0, cap)
            if on_retry is not None:
                on_retry(attempt + 1, error, cap, delay)
            sleep(delay)
