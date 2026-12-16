from concurrent.futures import ThreadPoolExecutor

class Bulkhead:
    def __init__(self, name, max_workers):
        self.name = name
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix=name)

    def submit(self, fn, *args, **kwargs):
        return self._pool.submit(fn, *args, **kwargs)

    def call(self, fn, *args, timeout=None, **kwargs):
        return self._pool.submit(fn, *args, **kwargs).result(timeout=timeout)

    def shutdown(self, wait=True):
        self._pool.shutdown(wait=wait, cancel_futures=not wait)
