import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import torch
import torch.nn.functional as F
from PIL import Image

from data import build_transforms
from model import RecyclingNet

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CHECKPOINT = ROOT / "models" / "best.pt"


@dataclass
class Prediction:
    label: str            # for example "plastic"
    index: int            # class number
    confidence: float     # 0.0 to 1.0
    probabilities: dict   # class name -> probability


class WasteClassifier:
    """Loads the trained network and classifies one image at a time.

    prefetch(path) starts a prediction in a background thread.
    predict(path) then returns the finished result at once (or computes it if there was no prefetch).
    """

    MAX_PENDING = 64

    def __init__(self, checkpoint_path=DEFAULT_CHECKPOINT, device=None):
        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.device = torch.device(device)

        ckpt = torch.load(checkpoint_path, map_location=self.device, weights_only=False)
        self.class_names = list(ckpt["class_names"])
        self.checkpoint_epoch = ckpt["epoch"]

        self.model = RecyclingNet(num_classes=len(self.class_names)).to(self.device)
        self.model.load_state_dict(ckpt["model_state_dict"])
        self.model.eval()

        # Same preprocessing as the validation set: resize + normalize only
        self.transform = build_transforms()[1]

        # background work (one worker thread, so the single model is never used twice at once)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ai")
        self._pending = {}          # path -> Future  (only touched by the calling thread)
        self._inference_ms = {}     # path -> milliseconds of the last prediction

    def _run(self, image):
        """The real work. Returns (Prediction, milliseconds)."""
        t0 = time.perf_counter()
        if isinstance(image, (str, Path)):
            image = Image.open(image)
        image = image.convert("RGB")

        x = self.transform(image).unsqueeze(0).to(self.device)
        with torch.no_grad():
            probs = F.softmax(self.model(x), dim=1)[0].cpu()

        index = int(probs.argmax())
        prediction = Prediction(
            label=self.class_names[index],
            index=index,
            confidence=float(probs[index]),
            probabilities={name: float(p) for name, p in zip(self.class_names, probs)},
        )
        return prediction, (time.perf_counter() - t0) * 1000.0

    def prefetch(self, path):
        """Start the prediction for an image file in the background."""
        key = str(path)
        if key in self._pending:
            return
        if len(self._pending) >= self.MAX_PENDING:
            oldest = next(iter(self._pending))
            self._pending.pop(oldest).cancel()
        self._pending[key] = self._executor.submit(self._run, path)

    def predict(self, image):
        """image: a PIL image or a path to an image file."""
        if isinstance(image, (str, Path)):
            key = str(image)
            future = self._pending.pop(key, None)
            if future is not None:
                prediction, ms = future.result()
            else:
                prediction, ms = self._run(image)
            self._inference_ms[key] = ms
            return prediction

        prediction, _ = self._run(image)
        return prediction

    def inference_ms(self, path):
        """Time the AI needed for this image file (read once)."""
        return self._inference_ms.pop(str(path), 0.0)