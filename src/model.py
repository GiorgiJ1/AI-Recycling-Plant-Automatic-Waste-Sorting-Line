from pathlib import Path

import torch
from torch import nn

from config import (
    BATCH_SIZE,
    CHANNELS,
    CLASSIFIER_DROPOUT,
    EPOCHS,
    HIDDEN_UNITS,
    IMG_SIZE,
    LABEL_SMOOTHING,
    LEARNING_RATE,
    NUM_CLASSES,
    WEIGHT_DECAY,
)

ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = ROOT / "reports"


class ResidualBlock(nn.Module):
    """Two 3x3 convolutions + a skip connection (input is added to the output)."""

    def __init__(self, in_ch, out_ch, stride=1):
        super().__init__()
        self.conv1 = nn.Conv2d(in_ch, out_ch, 3, stride=stride, padding=1, bias=False)
        self.bn1 = nn.BatchNorm2d(out_ch)
        self.conv2 = nn.Conv2d(out_ch, out_ch, 3, stride=1, padding=1, bias=False)
        self.bn2 = nn.BatchNorm2d(out_ch)
        self.relu = nn.ReLU(inplace=True)

        # If the size or channels change, the skip path needs a 1x1 conv to match.
        if stride != 1 or in_ch != out_ch:
            self.shortcut = nn.Sequential(
                nn.Conv2d(in_ch, out_ch, 1, stride=stride, bias=False),
                nn.BatchNorm2d(out_ch),
            )
        else:
            self.shortcut = nn.Identity()

    def forward(self, x):
        out = self.relu(self.bn1(self.conv1(x)))
        out = self.bn2(self.conv2(out))
        out = out + self.shortcut(x)
        return self.relu(out)


class RecyclingNet(nn.Module):
    def __init__(
        self,
        num_classes=NUM_CLASSES,
        channels=CHANNELS,
        hidden=HIDDEN_UNITS,
        dropout=CLASSIFIER_DROPOUT,
    ):
        super().__init__()
        c0, c1, c2, c3 = channels

        # Stem: first look at the image
        self.stem = nn.Sequential(
            nn.Conv2d(3, c0, 3, padding=1, bias=False),
            nn.BatchNorm2d(c0),
            nn.ReLU(inplace=True),
        )

        # Feature blocks: 3 stages, 2 residual blocks each
        self.features = nn.Sequential(
            ResidualBlock(c0, c1, stride=2),
            ResidualBlock(c1, c1),
            ResidualBlock(c1, c2, stride=2),
            ResidualBlock(c2, c2),
            ResidualBlock(c2, c3, stride=2),
            ResidualBlock(c3, c3),
        )

        self.pool = nn.AdaptiveAvgPool2d(1)

        # Classification block
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Dropout(dropout),
            nn.Linear(c3, hidden),
            nn.BatchNorm1d(hidden),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout / 2),
            nn.Linear(hidden, num_classes),
        )

        self._init_weights()

    def _init_weights(self):
        for m in self.modules():
            if isinstance(m, nn.Conv2d):
                nn.init.kaiming_normal_(m.weight, mode="fan_out", nonlinearity="relu")
            elif isinstance(m, (nn.BatchNorm2d, nn.BatchNorm1d)):
                nn.init.ones_(m.weight)
                nn.init.zeros_(m.bias)

    def forward(self, x):
        x = self.stem(x)
        x = self.features(x)
        x = self.pool(x)
        return self.classifier(x)


def count_parameters(model):
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


def build_training_objects(model, class_weights, device):
    """Loss function, optimizer and learning rate scheduler."""
    criterion = nn.CrossEntropyLoss(
        weight=class_weights.to(device),
        label_smoothing=LABEL_SMOOTHING,
    )
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=LEARNING_RATE,
        weight_decay=WEIGHT_DECAY,
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=EPOCHS)
    return criterion, optimizer, scheduler


def main():
    from data import compute_class_weights, get_datasets

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device}")
    if device.type == "cuda":
        print(f"GPU: {torch.cuda.get_device_name(0)}")

    model = RecyclingNet().to(device)
    print(f"Trainable parameters: {count_parameters(model):,}")

    # Check the shapes with a fake batch
    model.eval()
    with torch.no_grad():
        fake = torch.randn(2, 3, IMG_SIZE, IMG_SIZE, device=device)
        out = model(fake)
    print(f"Input shape:  {tuple(fake.shape)}")
    print(f"Output shape: {tuple(out.shape)}  (should be (2, {NUM_CLASSES}))")

    # Build loss, optimizer, scheduler with the real class weights
    _, _, class_names, train_t, _ = get_datasets()
    class_weights = compute_class_weights(train_t, len(class_names))
    criterion, optimizer, scheduler = build_training_objects(model, class_weights, device)

    summary = [
        "MODEL CONFIGURATION",
        "-" * 40,
        f"Classes:            {class_names}",
        f"Image size:         {IMG_SIZE}x{IMG_SIZE}",
        f"Batch size:         {BATCH_SIZE}",
        f"Epochs:             {EPOCHS}",
        f"Parameters:         {count_parameters(model):,}",
        f"Loss:               CrossEntropyLoss (class weights, label smoothing {LABEL_SMOOTHING})",
        f"Optimizer:          AdamW (lr={LEARNING_RATE}, weight decay={WEIGHT_DECAY})",
        f"Scheduler:          CosineAnnealingLR (T_max={EPOCHS})",
        f"Classifier dropout: {CLASSIFIER_DROPOUT} and {CLASSIFIER_DROPOUT / 2}",
        "",
        "ARCHITECTURE",
        "-" * 40,
        str(model),
    ]
    REPORTS_DIR.mkdir(exist_ok=True)
    (REPORTS_DIR / "model_summary.txt").write_text("\n".join(summary), encoding="utf-8")
    print(f"Saved: {REPORTS_DIR / 'model_summary.txt'}")


if __name__ == "__main__":
    main()