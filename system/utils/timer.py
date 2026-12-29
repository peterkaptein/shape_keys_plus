import time


class Timer:
    """
    Simple timer object.

    Each call to .elapsed() prints how much time has passed since
    instantiation (and since the previous call, optionally).
    """

    def __init__(self, name=None, verbose=True):
        self.name = name
        self.verbose = verbose
        self._start = time.perf_counter()
        self._last = self._start
        self._calls = 0

    def elapsed(self, label=None):
        """
        Print elapsed time since instantiation and return it (seconds).
        """
        now = time.perf_counter()
        since_start = now - self._start
        since_last = now - self._last
        self._last = now
        self._calls += 1

        prefix = f"[{self.name}] " if self.name else ""
        tag = f" {label} " if label else ""
        if self.verbose:
            print(
                f"{prefix} elapsed, call #{self._calls} {tag}: "
                f"delta={since_last*1000:.3f} ms, "
                f"total={since_start*1000:.3f} ms "
            )
        return since_start

    def reset(self):
        """Restart the timer from now."""
        self._start = time.perf_counter()
        self._last = self._start
        self._calls = 0

    @property
    def total(self):
        """Elapsed seconds since instantiation, without printing."""
        return time.perf_counter() - self._start