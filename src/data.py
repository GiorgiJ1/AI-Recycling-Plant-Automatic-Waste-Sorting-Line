from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, Subset
from torchvision import datasets, transforms

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "dataset6"
REPORTS_DIR = ROOT / "reports"

IMG_SIZE = 128          # every image becomes 128 x 128
SEED = 42               # same split every time
VAL_FRACTION = 0.2      # 80% train, 20% validation
MEAN = [0.485, 0.456, 0.406]   # standard ImageNet values
STD = [0.229, 0.224, 0.225]


def build_transforms():
    """Training gets augmentation. Validation only gets resize + normalize."""
    train_tf = transforms.Compose([
        transforms.Resize((IMG_SIZE, IMG_SIZE)),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandomRotation(20),
        transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
        transforms.ToTensor(),                 # image -> tensor, values 0..1
        transforms.Normalize(MEAN, STD),       # normalization
    ])
    val_tf = transforms.Compose([
        transforms.Resize((IMG_SIZE, IMG_SIZE)),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])
    return train_tf, val_tf


def get_datasets():
    train_tf, val_tf = build_transforms()

    # Two copies of the same folder, one for each transform set.
    full_train = datasets.ImageFolder(DATA_DIR, transform=train_tf)
    full_val = datasets.ImageFolder(DATA_DIR, transform=val_tf)

    targets = np.array(full_train.targets)
    indices = np.arange(len(targets))

    # Stratified split: every class keeps the same 80/20 ratio.
    train_idx, val_idx = train_test_split(
        indices,
        test_size=VAL_FRACTION,
        stratify=targets,
        random_state=SEED,
    )

    train_ds = Subset(full_train, train_idx)
    val_ds = Subset(full_val, val_idx)
    return train_ds, val_ds, full_train.classes, targets[train_idx], targets[val_idx]


def compute_class_weights(train_targets, num_classes):
    """Small classes get a bigger weight, so the loss treats all classes fairly."""
    counts = np.bincount(train_targets, minlength=num_classes)
    weights = len(train_targets) / (num_classes * counts)
    return torch.tensor(weights, dtype=torch.float32)


def get_dataloaders(batch_size=32, num_workers=4):
    train_ds, val_ds, class_names, train_t, val_t = get_datasets()
    class_weights = compute_class_weights(train_t, len(class_names))

    pin = torch.cuda.is_available()
    train_loader = DataLoader(
        train_ds, batch_size=batch_size, shuffle=True,
        num_workers=num_workers, pin_memory=pin,
    )
    val_loader = DataLoader(
        val_ds, batch_size=batch_size, shuffle=False,
        num_workers=num_workers, pin_memory=pin,
    )
    return train_loader, val_loader, class_names, class_weights


def denormalize(tensor):
    img = tensor.permute(1, 2, 0).numpy()
    img = img * np.array(STD) + np.array(MEAN)
    return np.clip(img, 0, 1)


def save_class_distribution(class_names, train_t, val_t):
    REPORTS_DIR.mkdir(exist_ok=True)
    train_counts = np.bincount(train_t, minlength=len(class_names))
    val_counts = np.bincount(val_t, minlength=len(class_names))

    x = np.arange(len(class_names))
    width = 0.4
    plt.figure(figsize=(8, 5))
    plt.bar(x - width / 2, train_counts, width, label="train")
    plt.bar(x + width / 2, val_counts, width, label="validation")
    plt.xticks(x, class_names)
    plt.ylabel("number of images")
    plt.title("Class distribution")
    plt.legend()
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "class_distribution.png", dpi=150)
    plt.close()


def save_augmentation_preview(loader, class_names):
    REPORTS_DIR.mkdir(exist_ok=True)
    images, labels = next(iter(loader))
    fig, axes = plt.subplots(3, 4, figsize=(10, 8))
    for ax, img, lbl in zip(axes.flat, images[:12], labels[:12]):
        ax.imshow(denormalize(img))
        ax.set_title(class_names[lbl])
        ax.axis("off")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "augmentation_preview.png", dpi=150)
    plt.close()


def main():
    train_ds, val_ds, class_names, train_t, val_t = get_datasets()
    print(f"Classes: {class_names}")
    print(f"Train images:      {len(train_ds)}")
    print(f"Validation images: {len(val_ds)}")
    print()

    train_counts = np.bincount(train_t, minlength=len(class_names))
    val_counts = np.bincount(val_t, minlength=len(class_names))
    weights = compute_class_weights(train_t, len(class_names))
    print(f"{'class':10s} {'train':>6s} {'val':>6s} {'weight':>8s}")
    for i, name in enumerate(class_names):
        print(f"{name:10s} {train_counts[i]:6d} {val_counts[i]:6d} {weights[i].item():8.3f}")

    train_loader, val_loader, _, _ = get_dataloaders(batch_size=32, num_workers=2)
    images, labels = next(iter(train_loader))
    print()
    print(f"One batch -> images: {tuple(images.shape)}, dtype: {images.dtype}")
    print(f"One batch -> labels: {tuple(labels.shape)}, dtype: {labels.dtype}")

    save_class_distribution(class_names, train_t, val_t)
    save_augmentation_preview(train_loader, class_names)
    print()
    print(f"Saved pictures in: {REPORTS_DIR}")


if __name__ == "__main__":
    main()