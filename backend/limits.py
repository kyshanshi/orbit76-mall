"""Slows down guessing: only so many attempts are allowed within a period of time."""
import math
import threading
import time


class Limiter:
    """Counts the attempts for each key, such as an account or an address.

    The counts are kept in memory: every process counts for itself, and a restart starts again from zero.
    """

    def __init__(self, attempts, seconds):
        self.attempts = attempts
        self.seconds = seconds
        self._times = {}
        self._lock = threading.Lock()

    def wait(self, key):
        """Counts an attempt and returns 0, or returns the seconds to wait if there were too many already."""
        now = time.monotonic()
        with self._lock:  # Counted before the password is checked, so that many requests at once do not slip through
            if len(self._times) >= 10_000:
                self._times = {k: times for k, times in self._times.items() if times[-1] > now - self.seconds}
            times = [t for t in self._times.get(key, ()) if t > now - self.seconds]
            if len(times) >= self.attempts:
                return math.ceil(times[0] + self.seconds - now)
            self._times[key] = [*times, now]
            return 0

    def forget(self, key):
        """Starts the count for a key again."""
        with self._lock:
            self._times.pop(key, None)

    def take_back(self, key):
        """Does not count the last attempt for a key."""
        with self._lock:
            if len(self._times.get(key, ())) > 1:
                self._times[key].pop()
            else:
                self._times.pop(key, None)

    def reset(self):
        with self._lock:
            self._times.clear()
