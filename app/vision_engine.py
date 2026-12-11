import cv2
import numpy as np
from pathlib import Path
import os


class VisionEngine:
    def __init__(self, threshold=0.363):
        self.base_dir = Path(__file__).resolve().parent.parent
        self.model_dir = self.base_dir / "intrusion_models"
        self.owner_file = self.base_dir / "intrusion_data" / "owner_face.npy"
        self.threshold = float(os.getenv("FACE_MATCH_THRESHOLD", threshold))
        yunet = self.model_dir / "yunet.onnx"
        sface = self.model_dir / "sface.onnx"
        for path in (yunet, sface, self.owner_file):
            if not path.is_file():
                raise FileNotFoundError(f"Required file not found: {path}")
        self.detector = cv2.FaceDetectorYN.create(str(yunet), "", (320, 320), 0.8, 0.3, 5000)
        self.recognizer = cv2.FaceRecognizerSF.create(str(sface), "")
        self.owner_features = self._normalise(np.load(self.owner_file).astype(np.float32).reshape(1, -1))
        self.authorised_features = []

    @staticmethod
    def _normalise(features):
        features = np.asarray(features, dtype=np.float32).reshape(1, -1)
        norm = float(np.linalg.norm(features))
        if not np.isfinite(norm) or norm == 0:
            raise ValueError("Face embedding is invalid.")
        return features / norm

    def extract_embedding(self, image):
        if image is None or image.size == 0:
            raise ValueError("The uploaded image could not be read.")
        height, width = image.shape[:2]
        if min(height, width) < 120:
            raise ValueError("Use a clearer image with a face at least 120 pixels across.")
        self.detector.setInputSize((width, height))
        _, faces = self.detector.detect(image)
        if faces is None or len(faces) == 0:
            raise ValueError("No face was detected. Use a clear, front-facing photograph.")
        face = max(faces, key=lambda f: f[2] * f[3])
        aligned = self.recognizer.alignCrop(image, face)
        features = self.recognizer.feature(aligned)
        return self._normalise(features), face

    def set_owner_embedding(self, embedding):
        self.owner_features = self._normalise(embedding)

    def refresh_authorised_users(self):
        from .database import get_authorised_embeddings
        refreshed = []
        for user_id, name, blob in get_authorised_embeddings():
            try:
                vector = np.frombuffer(blob, dtype=np.float32)
                refreshed.append((user_id, name, self._normalise(vector)))
            except (ValueError, TypeError):
                continue
        self.authorised_features = refreshed

    def recognise_face(self, frame):
        height, width = frame.shape[:2]
        self.detector.setInputSize((width, height))
        _, faces = self.detector.detect(frame)
        if faces is None or len(faces) == 0:
            return "NO FACE", None, None

        results = []
        for face in faces:
            aligned = self.recognizer.alignCrop(frame, face)
            features = self._normalise(self.recognizer.feature(aligned))
            owner_score = float(self.recognizer.match(
                self.owner_features, features, cv2.FaceRecognizerSF_FR_COSINE
            ))
            if owner_score >= self.threshold:
                results.append(("OWNER", owner_score, face))
                continue

            best_name, best_score = None, -1.0
            for _, name, known in self.authorised_features:
                score = float(self.recognizer.match(
                    known, features, cv2.FaceRecognizerSF_FR_COSINE
                ))
                if score > best_score:
                    best_name, best_score = name, score
            if best_name is not None and best_score >= self.threshold:
                results.append((f"AUTHORISED: {best_name}", best_score, face))
            else:
                results.append(("UNKNOWN", owner_score, face))

        # Any unmatched face takes priority, even if the owner or a trusted
        # person is also visible in the frame.
        unknown = [item for item in results if item[0] == "UNKNOWN"]
        if unknown:
            return max(unknown, key=lambda item: item[2][2] * item[2][3])
        owners = [item for item in results if item[0] == "OWNER"]
        if owners:
            return max(owners, key=lambda item: item[1])
        authorised = [item for item in results if item[0].startswith("AUTHORISED:")]
        return max(authorised, key=lambda item: item[1])
