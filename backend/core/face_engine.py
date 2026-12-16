"""Finds a face in a photo (YuNet) and turns it into 128 numbers (SFace), using OpenCV.

Model files live in backend/ml_files/. Get them with: python backend/download_models.py
"""
import threading
from pathlib import Path

import cv2
import numpy as np

MODEL_DIR = Path(__file__).resolve().parents[1] / "ml_files"
DETECTOR_FILE = MODEL_DIR / "face_detection_yunet_2023mar.onnx"
RECOGNIZER_FILE = MODEL_DIR / "face_recognition_sface_2021dec.onnx"

MIN_FACE_PX = 80  # smaller faces are too far away
MAX_SIDE = 960  # big photos are shrunk to this
# OpenCV's suggested cosine threshold for SFace. Tune it later with real photos.
MATCH_THRESHOLD = 0.363

_lock = threading.Lock()
_detector = None
_recognizer = None


class FaceError(Exception):
    """A problem the person can fix by retaking the photo."""


def _load():
    global _detector, _recognizer
    if _detector is None:
        for f in (DETECTOR_FILE, RECOGNIZER_FILE):
            if not f.exists():
                raise RuntimeError(f"Missing {f.name}. Run: python backend/download_models.py")
        _detector = cv2.FaceDetectorYN.create(str(DETECTOR_FILE), "", (320, 320), 0.8, 0.3, 5000)
        _recognizer = cv2.FaceRecognizerSF.create(str(RECOGNIZER_FILE), "")


def decode_image(data: bytes):
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise FaceError("This is not a valid photo.")
    h, w = img.shape[:2]
    scale = MAX_SIDE / max(h, w)
    if scale < 1:
        img = cv2.resize(img, (int(w * scale), int(h * scale)))
    return img


def to_jpeg(data: bytes) -> bytes:
    """Re-encode as a clean JPEG (also removes hidden data such as GPS tags)."""
    ok, buf = cv2.imencode(".jpg", decode_image(data), [cv2.IMWRITE_JPEG_QUALITY, 90])
    return buf.tobytes()


def extract_embedding(data: bytes) -> list[float]:
    img = decode_image(data)
    h, w = img.shape[:2]
    with _lock:
        _load()
        _detector.setInputSize((w, h))
        _, faces = _detector.detect(img)
        if faces is None or len(faces) == 0:
            raise FaceError("No face found. Face the camera in good light.")
        big = [f for f in faces if f[2] >= MIN_FACE_PX]
        if len(big) > 1:
            raise FaceError("More than one face found. Only you should be in the photo.")
        if not big:
            raise FaceError("Your face is too small. Move closer to the camera.")
        aligned = _recognizer.alignCrop(img, big[0])
        feature = _recognizer.feature(aligned)
    return [float(x) for x in feature.flatten()]


def cosine(a, b) -> float:
    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
