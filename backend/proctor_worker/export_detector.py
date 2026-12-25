"""Makes the ONNX file of RF-DETR Nano (Apache-2.0). Only needed once for a build.

It needs PyTorch, which the worker does not, so run it in an environment of its own:
pip install -r proctor_worker/requirements-export.txt
python proctor_worker/export_detector.py proctor_worker/models
"""

import hashlib
import shutil
import sys
import tempfile
from pathlib import Path

from rfdetr import RFDETRNano

# The weights of rfdetr 1.14.0
SHA256 = "d8d6b9ee57d4d0ed2b1f305163624712a0532cb7bce0c747317984fc5457440d"
WEIGHTS = "rf-detr-nano.pth"
FILE = "rf-detr-nano.onnx"


def main() -> None:
    target = Path(sys.argv[1])
    model = RFDETRNano()
    weights = Path.home() / ".cache/roboflow/models" / WEIGHTS
    if hashlib.sha256(weights.read_bytes()).hexdigest() != SHA256:
        sys.exit("The downloaded weights are not the expected ones. Nothing was saved.")
    with tempfile.TemporaryDirectory() as folder:
        made = model.export(output_dir=folder, verbose=False)
        target.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(made, target / FILE)
    print(f"Saved {target / FILE}")


if __name__ == "__main__":
    main()
