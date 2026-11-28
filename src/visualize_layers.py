import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import torch
import torch.nn.functional as F

from data import denormalize, get_datasets
from model import RecyclingNet

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "reports"

MAPS_PER_LAYER = 8


def plot_filters(model):
    """First convolution: 32 filters of size 3x3 with 3 color channels."""
    weights = model.stem[0].weight.detach().cpu()   # (32, 3, 3, 3)
    n = weights.shape[0]
    cols = 8
    rows = (n + cols - 1) // cols

    fig, axes = plt.subplots(rows, cols, figsize=(12, 1.6 * rows + 0.8))
    for ax, filt in zip(axes.flat, weights):
        img = filt.permute(1, 2, 0).numpy()
        img = (img - img.min()) / (img.max() - img.min() + 1e-8)
        ax.imshow(img, interpolation="nearest")
        ax.axis("off")
    for ax in axes.flat[n:]:
        ax.axis("off")
    fig.suptitle("Filters of the first convolution layer (3x3, RGB)")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "filters_stem.png", dpi=150)
    plt.close(fig)


def pick_image(target_class):
    """Take the first validation image of the chosen class."""
    val_ds_subset = get_datasets()[1]
    class_names = get_datasets()[2]
    if target_class not in class_names:
        raise SystemExit(f"Unknown class '{target_class}'. Choose from: {class_names}")
    target = class_names.index(target_class)

    targets = val_ds_subset.dataset.targets
    for k, idx in enumerate(val_ds_subset.indices):
        if targets[idx] == target:
            image, label = val_ds_subset[k]
            return image, label, class_names
    raise SystemExit("No image found for this class.")


def plot_feature_maps(model, device, image, class_names, true_label):
    layers = [
        ("stem", model.stem),
        ("stage 1", model.features[1]),
        ("stage 2", model.features[3]),
        ("stage 3", model.features[5]),
    ]

    captured = {}
    hooks = []
    for name, module in layers:
        hooks.append(
            module.register_forward_hook(
                lambda m, i, o, name=name: captured.__setitem__(name, o.detach().cpu()[0])
            )
        )

    model.eval()
    with torch.no_grad():
        logits = model(image.unsqueeze(0).to(device))
    for h in hooks:
        h.remove()

    probs = F.softmax(logits, dim=1)[0].cpu()
    pred = int(probs.argmax())
    print(f"True class:      {class_names[true_label]}")
    print(f"Predicted class: {class_names[pred]} ({probs[pred] * 100:.1f}% confidence)")

    rows = len(layers) + 1
    fig, axes = plt.subplots(rows, MAPS_PER_LAYER, figsize=(14, 1.9 * rows))
    for ax in axes.flat:
        ax.axis("off")

    axes[0, 0].imshow(denormalize(image))
    axes[0, 0].set_title(
        f"input\ntrue: {class_names[true_label]}\npred: {class_names[pred]} ({probs[pred] * 100:.0f}%)",
        fontsize=8,
    )

    for r, (name, _) in enumerate(layers, start=1):
        fmap = captured[name]   # (channels, H, W)
        channels, h, w = fmap.shape
        for c in range(MAPS_PER_LAYER):
            fm = fmap[c]
            fm = (fm - fm.min()) / (fm.max() - fm.min() + 1e-8)
            axes[r, c].imshow(fm.numpy(), cmap="viridis")
            if c == 0:
                axes[r, c].set_title(f"{name}: {channels} ch, {h}x{w}", fontsize=8, loc="left")

    fig.suptitle("Feature maps (first 8 channels of each layer)")
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "feature_maps.png", dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--target-class", default="plastic",
                        help="class of the validation image to show")
    args = parser.parse_args()

    REPORTS_DIR.mkdir(exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    ckpt = torch.load(MODELS_DIR / "best.pt", map_location=device, weights_only=False)
    model = RecyclingNet().to(device)
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()

    plot_filters(model)

    image, true_label, class_names = pick_image(args.target_class)
    plot_feature_maps(model, device, image, class_names, true_label)

    print(f"Saved: {REPORTS_DIR / 'filters_stem.png'}")
    print(f"Saved: {REPORTS_DIR / 'feature_maps.png'}")


if __name__ == "__main__":
    main()