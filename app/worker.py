"""Background loop: sends due texts and runs retention cleanup. Runs inside the app process."""
import logging
import threading

from . import db, messaging, retention, settings

log = logging.getLogger("review_texting")


def run_cycle() -> None:
    messaging.process_due()
    with db.tx() as conn:
        cfg = settings.load(conn)
        retention.run(conn, cfg, cfg.now())


class Worker:
    def __init__(self, interval_seconds: int = 60):
        self.interval = interval_seconds
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> "Worker":
        self._thread = threading.Thread(target=self._loop, name="review-worker", daemon=True)
        self._thread.start()
        return self

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                run_cycle()
            except Exception:  # keep running; details stay out of the log on purpose
                log.error("Background step failed. It will try again in a minute.")
            self._stop.wait(self.interval)

    def stop(self) -> None:
        self._stop.set()
