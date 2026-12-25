"""Makes the picture that people look at."""

import io

import numpy as np
from numpy.typing import NDArray
from PIL import Image

MAX_WIDTH = 640
QUALITY = 60


def encode(picture: NDArray[np.uint8]) -> bytes:
    image = Image.fromarray(picture)
    if image.width > MAX_WIDTH:
        image = image.resize((MAX_WIDTH, round(image.height * MAX_WIDTH / image.width)))
    buffer = io.BytesIO()
    image.save(buffer, "WEBP", quality=QUALITY)
    return buffer.getvalue()
