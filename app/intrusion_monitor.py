import threading
import time
from .database import add_event, update_notification_status, record_notification, log_activity, add_recognition_failure
from .notifications import send_intrusion_alert


class IntrusionMonitor:
    def __init__(self, camera_service, alarm_system, evidence_manager):
        self.camera = camera_service
        self.alarm = alarm_system
        self.evidence = evidence_manager
        self.armed = False
        self.monitor_thread = None
        self.stop_event = threading.Event()
        self.unknown_latched = False
        self.unknown_since = None
        self.last_event_time = 0
        self.last_processed_frame = None
        self.event_cooldown = 15
        self.confirmation_seconds = 1.5

    def arm(self):
        if self.armed:
            return True
        if not self.camera.start():
            return False
        self.stop_event.clear()
        self.unknown_latched = False
        self.unknown_since = None
        self.last_processed_frame = None
        self.armed = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        log_activity("SYSTEM", "Monitoring was armed.")
        return True

    def _monitor_loop(self):
        while not self.stop_event.is_set():
            result = self.camera.get_latest_result()
            if result is None:
                self.unknown_since = None
                time.sleep(0.2)
                continue
            updated_at = result.get("updated_at")
            if updated_at is None:
                time.sleep(0.2)
                continue
            now = time.monotonic()
            if now - updated_at > 1.0:
                self.unknown_since = None
                time.sleep(0.2)
                continue
            if updated_at == self.last_processed_frame:
                time.sleep(0.2)
                continue
            self.last_processed_frame = updated_at
            label, face = result["label"], result["face"]
            if label == "UNKNOWN" and face is not None:
                if self.unknown_since is None:
                    self.unknown_since = now
                if now - self.unknown_since >= self.confirmation_seconds and not self.unknown_latched:
                    if now - self.last_event_time >= self.event_cooldown:
                        self.unknown_latched = True
                        self.last_event_time = now
                        self._handle_intrusion(result.get("score"))
            else:
                self.unknown_since = None
                if label in ("OWNER", "NO FACE") or label.startswith("AUTHORISED:"):
                    self.unknown_latched = False
            time.sleep(0.2)

    def _handle_intrusion(self, confidence=None):
        self.alarm.activate("Unknown person detected")
        event_id = add_event("INTRUSION", "Unknown person detected by facial recognition.")
        add_recognition_failure(confidence, "Face did not match the owner or an authorised person.", event_id)
        image_path = self.evidence.capture_event(event_id)
        if image_path:
            from .database import get_connection
            with get_connection() as conn:
                conn.execute("UPDATE intrusion_events SET image_path=? WHERE id=?", (image_path, event_id))
        threading.Thread(target=self._send_notifications, args=(event_id,), daemon=True).start()

    def _send_notifications(self, event_id):
        results = send_intrusion_alert()
        if isinstance(results, dict):
            for channel, ok in results.items():
                record_notification(event_id, channel.upper(), "SENT" if ok else "NOT SENT", "Automatic intrusion alert")
            sent = any(results.values())
        else:
            sent = bool(results)
            record_notification(event_id, "EMAIL/SMS", "SENT" if sent else "NOT SENT", "Automatic intrusion alert")
        update_notification_status(event_id, "SENT" if sent else "NOT SENT")

    def disarm(self):
        if not self.armed:
            return
        self.stop_event.set()
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=3)
        self.camera.stop()
        self.armed = False
        self.unknown_since = None
        self.unknown_latched = False
        self.last_processed_frame = None
        log_activity("SYSTEM", "Monitoring was disarmed. Alarm state was left unchanged.")

    def activate_alarm(self):
        self.alarm.activate("Manually activated by owner")
        log_activity("ALARM", "Alarm was manually activated by the owner.")

    def silence_alarm(self):
        self.alarm.silence()
        log_activity("ALARM", "Alarm was silenced.")

    def reset_alarm(self):
        self.alarm.reset()
        log_activity("ALARM", "Alarm was reset.")

    def get_status(self):
        result = self.camera.get_status()
        return {"monitoring": "ARMED" if self.armed else "DISARMED",
                "camera": result, "alarm": self.alarm.get_status()}
