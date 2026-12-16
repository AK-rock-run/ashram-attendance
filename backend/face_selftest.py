"""Quick check of the face models on your own computer.
From the project root:
  python -m backend.face_selftest photo1.jpg            (finds the face)
  python -m backend.face_selftest photo1.jpg photo2.jpg (also compares two photos)
Use your own photos only.
"""
import sys

from backend.core import face_engine


def main():
    paths = sys.argv[1:3]
    if not paths:
        print(__doc__)
        return
    vectors = []
    for p in paths:
        with open(p, "rb") as f:
            try:
                v = face_engine.extract_embedding(f.read())
            except face_engine.FaceError as e:
                print(f"{p}: {e}")
                return
        print(f"{p}: 1 face found, {len(v)} numbers")
        vectors.append(v)
    if len(vectors) == 2:
        s = face_engine.cosine(*vectors)
        verdict = "same person" if s >= face_engine.MATCH_THRESHOLD else "different people"
        print(f"Similarity {s:.2f} (threshold {face_engine.MATCH_THRESHOLD}) -> {verdict}")


if __name__ == "__main__":
    main()
