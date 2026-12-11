import threading
import time

try:
    import winsound
except ImportError:
    winsound = None


class AlarmSystem:
    def __init__(self):
        self.active = False
        self.silenced = False
        self.reason = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread = None

    def activate(self, reason="Unknown person detected"):
        with self._lock:
            if self.active:
                return
            self.active = True
            self.silenced = False
            self.reason = reason
            self._stop.clear()
            self._thread = threading.Thread(target=self._sound_loop, daemon=True)
            self._thread.start()

    def _sound_loop(self):
        while not self._stop.is_set():
            if winsound:
                try:
                    winsound.Beep(1200, 700)
                except RuntimeError:
                    break
            else:
                print("ALARM:", self.reason)
            self._stop.wait(0.3)

    def silence(self):
        with self._lock:
            if self.active:
                self.silenced = True
                self._stop.set()

    def reset(self):
        with self._lock:
            self._stop.set()
            self.active = False
            self.silenced = False
            self.reason = None

    def get_status(self):
        with self._lock:
            status = "INACTIVE" if not self.active else (
                "SILENCED" if self.silenced else "ACTIVE"
            )
            return {
                "status": status,
                "active": self.active,
                "silenced": self.silenced,
                "reason": self.reason,
            }
