"""Downloads the face model of MediaPipe (Apache-2.0) and checks that it is the right one.

Run with: python -m proctor_worker.fetch_face_model
"""

import hashlib
import sys
import urllib.request
from pathlib import Path

URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/"
    "float16/1/face_landmarker.task"
)
SHA256 = "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"
TARGET = Path(__file__).parent / "models" / "face_landmarker.task"


def main() -> None:
    with urllib.request.urlopen(URL, timeout=60) as response:
        content: bytes = response.read()
    if hashlib.sha256(content).hexdigest() != SHA256:
        sys.exit("The downloaded model is not the expected one. Nothing was saved.")
    TARGET.parent.mkdir(exist_ok=True)
    TARGET.write_bytes(content)
    print(f"Saved {TARGET}")


if __name__ == "__main__":
    main()
