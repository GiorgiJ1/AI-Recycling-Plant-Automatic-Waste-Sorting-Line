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
    """Loads the trained network and classifies one image at a time."""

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

    def predict(self, image):
        """image: a PIL image or a path to an image file."""
        if isinstance(image, (str, Path)):
            image = Image.open(image)
        image = image.convert("RGB")

        x = self.transform(image).unsqueeze(0).to(self.device)
        with torch.no_grad():
            probs = F.softmax(self.model(x), dim=1)[0].cpu()

        index = int(probs.argmax())
        return Prediction(
            label=self.class_names[index],
            index=index,
            confidence=float(probs[index]),
            probabilities={name: float(p) for name, p in zip(self.class_names, probs)},
        )