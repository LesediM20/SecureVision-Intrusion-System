import cv2
import threading
import time


class CameraService:
    def __init__(self, vision_engine, camera_index=0):
        self.vision = vision_engine
        self.camera_index = camera_index
        self.camera = None
        self.thread = None
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.latest_frame = None
        self.latest_label = "NO FACE"
        self.latest_score = None
        self.latest_face = None
        self.latest_updated_at = None
        self.status = "STOPPED"
        self.error = None

    def start(self):
        if self.thread and self.thread.is_alive():
            return True
        self.camera = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
        if not self.camera.isOpened():
            self.error = "Could not open webcam."
            self.status = "ERROR"
            self.camera.release()
            self.camera = None
            return False
        with self.lock:
            self.latest_frame = None
            self.latest_label = "NO FACE"
            self.latest_score = None
            self.latest_face = None
            self.latest_updated_at = None
        self.stop_event.clear()
        self.error = None
        self.status = "STARTING"
        self.thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.thread.start()
        return True

    def _capture_loop(self):
        failures = 0
        last_registry_refresh = 0
        self.status = "RUNNING"
        while not self.stop_event.is_set():
            success, frame = self.camera.read()
            if not success:
                failures += 1
                if failures >= 10:
                    self.error = "Unable to retrieve camera frames."
                    self.status = "ERROR"
                    break
                time.sleep(0.1)
                continue
            failures = 0
            try:
                if time.monotonic() - last_registry_refresh >= 2:
                    self.vision.refresh_authorised_users()
                    last_registry_refresh = time.monotonic()
                label, score, face = self.vision.recognise_face(frame)
                with self.lock:
                    self.latest_frame = frame.copy()
                    self.latest_label = label
                    self.latest_score = score
                    self.latest_face = face.copy() if face is not None else None
                    self.latest_updated_at = time.monotonic()
            except Exception as exc:
                self.error = str(exc)
                self.status = "ERROR"
                break
        if self.status != "ERROR":
            self.status = "STOPPED"

    def get_latest_result(self):
        with self.lock:
            if self.latest_frame is None:
                return None
            return {"frame": self.latest_frame.copy(), "label": self.latest_label,
                    "score": self.latest_score,
                    "face": self.latest_face.copy() if self.latest_face is not None else None,
                    "updated_at": self.latest_updated_at}

    def get_display_frame(self):
        result = self.get_latest_result()
        if result is None:
            return None
        frame, face, label = result["frame"], result["face"], result["label"]
        if face is not None:
            x, y, w, h = face[:4].astype(int)
            colour = (0, 255, 0) if label == "OWNER" or label.startswith("AUTHORISED:") else (0, 0, 255)
            cv2.rectangle(frame, (x, y), (x + w, y + h), colour, 2)
            score = result["score"]
            text = label if score is None else f"{label} | {score:.3f}"
            cv2.putText(frame, text, (x, max(y - 10, 20)), cv2.FONT_HERSHEY_SIMPLEX, 0.65, colour, 2)
        return frame

    def get_status(self):
        with self.lock:
            label = self.latest_label
            score = self.latest_score
        return {"status": self.status, "error": self.error, "recognition": label, "confidence": round(score, 3) if score is not None else None}

    def stop(self):
        self.stop_event.set()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=3)
        if self.camera is not None:
            self.camera.release()
            self.camera = None
        self.status = "STOPPED"
