import json
import signal
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class HousekeepingService:
    def __init__(self, db, consumer, deregistration_delay=5.0, drain_timeout=20.0, heartbeat_timeout=30.0, clock=time.monotonic):
        self._db = db
        self._consumer = consumer
        self._deregistration_delay = deregistration_delay
        self._drain_timeout = drain_timeout
        self._heartbeat_timeout = heartbeat_timeout
        self._clock = clock
        self._ready = False
        self._in_flight = 0
        self._idle = threading.Condition()
        self._stop_worker = threading.Event()
        self._last_heartbeat = clock()
        self._worker = threading.Thread(target=self._consume, name="housekeeping-worker")

    def start(self):
        self._db.warm_up_cache()
        self._worker.start()
        self._ready = True

    def live(self):
        return self._clock() - self._last_heartbeat < self._heartbeat_timeout

    def ready(self):
        return self._ready and self._db.ping() and self._consumer.is_connected()

    def room_readiness(self, room_number):
        with self._idle:
            self._in_flight += 1
        try:
            return self._db.room_condition(room_number)
        finally:
            with self._idle:
                self._in_flight -= 1
                self._idle.notify_all()

    def shutdown(self, server):
        self._ready = False
        time.sleep(self._deregistration_delay)
        server.shutdown()
        with self._idle:
            self._idle.wait_for(lambda: self._in_flight == 0, timeout=self._drain_timeout)
        self._stop_worker.set()
        self._worker.join(timeout=self._drain_timeout)
        self._consumer.close()
        self._db.close()
        server.server_close()

    def _consume(self):
        while not self._stop_worker.is_set():
            self._last_heartbeat = self._clock()
            event = self._consumer.poll(timeout=1.0)
            if event is not None:
                self._db.schedule_cleaning(event)
                self._consumer.commit(event)

def make_handler(service):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            parts = self.path.strip("/").split("/")
            if self.path == "/health/live":
                alive = service.live()
                self._reply(200 if alive else 503, {"status": "alive" if alive else "stuck"})
            elif self.path == "/health/ready":
                ready = service.ready()
                self._reply(200 if ready else 503, {"status": "ready" if ready else "not_ready"})
            elif len(parts) == 4 and parts[:2] == ["v1", "rooms"] and parts[3] == "readiness":
                self._reply(200, service.room_readiness(parts[2]))
            else:
                self._reply(404, {"error": "not found"})

        def _reply(self, status, body):
            payload = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format, *args):
            pass

    return Handler

def run(service, host="0.0.0.0", port=8080):
    server = ThreadingHTTPServer((host, port), make_handler(service))
    sigterm = threading.Event()
    signal.signal(signal.SIGTERM, lambda signum, frame: sigterm.set())
    threading.Thread(target=server.serve_forever, name="http", daemon=True).start()
    service.start()
    sigterm.wait()
    service.shutdown(server)
