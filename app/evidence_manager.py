import cv2
import threading
import time
from pathlib import Path

from .database import update_video_path
from .cloud_backup import upload_evidence

BASE_DIR = Path(__file__).resolve().parent.parent
LOCAL_EVIDENCE = BASE_DIR / "evidence" / "local"


class EvidenceManager:
    def __init__(self, camera_service):
        self.camera = camera_service
        LOCAL_EVIDENCE.mkdir(parents=True, exist_ok=True)

    def capture_event(self, event_id):
        result = self.camera.get_latest_result()
        if result is None:
            return None

        image_path = LOCAL_EVIDENCE / f"intrusion_{event_id}.jpg"
        if not cv2.imwrite(str(image_path), result["frame"]):
            return None

        # Upload is optional; local evidence remains if upload fails.
        upload_evidence(image_path)

        thread = threading.Thread(
            target=self._record_video,
            args=(event_id, result["frame"].shape[1], result["frame"].shape[0]),
            daemon=True,
        )
        thread.start()
        return str(image_path)

    def _record_video(self, event_id, width, height):
        video_path = LOCAL_EVIDENCE / f"intrusion_{event_id}.mp4"
        writer = cv2.VideoWriter(
            str(video_path), cv2.VideoWriter_fourcc(*"mp4v"),
            10.0, (width, height)
        )
        if not writer.isOpened():
            writer.release()
            return

        start = time.time()
        try:
            while time.time() - start < 10:
                result = self.camera.get_latest_result()
                if result is not None:
                    frame = result["frame"]
                    if frame.shape[1] == width and frame.shape[0] == height:
                        writer.write(frame)
                time.sleep(0.1)
        finally:
            writer.release()

        if video_path.exists() and video_path.stat().st_size > 0:
            update_video_path(event_id, str(video_path))
            upload_evidence(video_path)
        elif video_path.exists():
            video_path.unlink()
