"""Automated scheduling loop with graceful shutdown."""
from __future__ import annotations

import logging
import signal
import time
from typing import Callable, Optional

log = logging.getLogger(__name__)


class Scheduler:
    def __init__(self, job: Callable[[], object], interval: float,
                 sleep: Callable[[float], None] = time.sleep):
        self.job, self.interval, self._sleep = job, interval, sleep
        self._stop = False

    def stop(self, *_args) -> None:
        self._stop = True

    def run(self, max_runs: Optional[int] = None, install_signals: bool = True) -> int:
        if install_signals:
            signal.signal(signal.SIGINT, self.stop)
            signal.signal(signal.SIGTERM, self.stop)
        runs = 0
        while not self._stop and (max_runs is None or runs < max_runs):
            try:
                self.job()
            except Exception:
                log.exception("Job crashed; will retry next interval")
            runs += 1
            if max_runs is not None and runs >= max_runs:
                break
            # sleep in small slices so Ctrl+C is responsive
            waited = 0.0
            while waited < self.interval and not self._stop:
                step = min(0.5, self.interval - waited)
                self._sleep(step)
                waited += step
        log.info("Scheduler stopped after %d run(s)", runs)
        return runs
