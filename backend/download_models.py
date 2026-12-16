"""Downloads the two free face models into backend/ml_files/ and checks them.
Run once from the project root:  python backend/download_models.py
"""
import hashlib
import urllib.request
from pathlib import Path

BASE = "https://github.com/opencv/opencv_zoo/raw/main/models/"
FILES = [
    # (folder, file, size in bytes, sha256), taken from the OpenCV Zoo repository
    ("face_detection_yunet", "face_detection_yunet_2023mar.onnx", 232589,
     "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"),
    ("face_recognition_sface", "face_recognition_sface_2021dec.onnx", 38696353,
     "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79"),
]
DEST = Path(__file__).resolve().parent / "ml_files"


def main():
    DEST.mkdir(exist_ok=True)
    for folder, name, size, sha in FILES:
        target = DEST / name
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == sha:
            print(f"OK (already there): {name}")
            continue
        print(f"Downloading {name} ...")
        try:
            urllib.request.urlretrieve(BASE + folder + "/" + name, target)
        except Exception as e:
            print(f"Download failed: {e}")
            print(f"Download it by hand from {BASE}{folder}/{name} and save it as {target}")
            continue
        if hashlib.sha256(target.read_bytes()).hexdigest() != sha:
            target.unlink()
            print(f"FAILED: {name} is not the expected file (wrong checksum). Download it by hand.")
        else:
            print(f"OK: {name}")


if __name__ == "__main__":
    main()
