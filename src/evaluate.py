import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
import torch.nn.functional as F
from sklearn.metrics import confusion_matrix, roc_auc_score, roc_curve
from sklearn.preprocessing import label_binarize

from data import get_dataloaders
from model import RecyclingNet

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "reports"


def safe_div(a, b):
    return float(a) / float(b) if b > 0 else 0.0


def predict_all(model, loader, device):
    """Run the model on the whole validation set. Returns logits and labels."""
    all_logits, all_labels = [], []
    model.eval()
    with torch.no_grad():
        for images, labels in loader:
            logits = model(images.to(device, non_blocking=True))
            all_logits.append(logits.cpu())
            all_labels.append(labels)
    return torch.cat(all_logits), torch.cat(all_labels)


def per_class_metrics(cm, class_names):
    """TP, TN, FP, FN and rates for each class (one class vs all others)."""
    total = cm.sum()
    rows = []
    for i, name in enumerate(class_names):
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn = cm[i, :].sum() - tp
        tn = total - tp - fp - fn
        precision = safe_div(tp, tp + fp)
        recall = safe_div(tp, tp + fn)          # same as TPR
        fpr = safe_div(fp, fp + tn)
        f1 = safe_div(2 * precision * recall, precision + recall)
        rows.append(
            {
                "class": name,
                "TP": int(tp), "TN": int(tn), "FP": int(fp), "FN": int(fn),
                "precision": precision,
                "recall_TPR": recall,
                "FPR": fpr,
                "F1": f1,
                "support": int(cm[i, :].sum()),
            }
        )
    return rows


def plot_confusion_matrices(cm, class_names):
    n = len(class_names)
    cm_norm = cm / cm.sum(axis=1, keepdims=True)

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    panels = [
        (axes[0], cm, "Confusion matrix (counts)", "d"),
        (axes[1], cm_norm, "Confusion matrix (each row sums to 1)", ".2f"),
    ]
    for ax, data, title, fmt in panels:
        ax.imshow(data, cmap="Blues")
        ax.set_xticks(range(n))
        ax.set_yticks(range(n))
        ax.set_xticklabels(class_names, rotation=45, ha="right")
        ax.set_yticklabels(class_names)
        ax.set_xlabel("predicted class")
        ax.set_ylabel("true class")
        ax.set_title(title)
        threshold = data.max() / 2
        for i in range(n):
            for j in range(n):
                ax.text(
                    j, i, format(data[i, j], fmt),
                    ha="center", va="center",
                    color="white" if data[i, j] > threshold else "black",
                )
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "confusion_matrix.png", dpi=150)
    plt.close(fig)


def plot_roc(labels, probs, class_names):
    n = len(class_names)
    y_bin = label_binarize(labels, classes=list(range(n)))

    plt.figure(figsize=(7, 6))
    aucs = {}
    for i, name in enumerate(class_names):
        fpr, tpr, _ = roc_curve(y_bin[:, i], probs[:, i])
        auc = roc_auc_score(y_bin[:, i], probs[:, i])
        aucs[name] = float(auc)
        plt.plot(fpr, tpr, label=f"{name} (AUC = {auc:.3f})")

    macro_auc = float(roc_auc_score(y_bin, probs, average="macro"))
    plt.plot([0, 1], [0, 1], "k--", label="random guess")
    plt.xlabel("False Positive Rate (FPR)")
    plt.ylabel("True Positive Rate (TPR)")
    plt.title(f"ROC curves (one vs rest), macro AUC = {macro_auc:.3f}")
    plt.legend(loc="lower right")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "roc_curves.png", dpi=150)
    plt.close()
    return aucs, macro_auc


def plot_loss_curve(best_epoch):
    history_path = REPORTS_DIR / "history.json"
    if not history_path.exists():
        return
    history = json.loads(history_path.read_text(encoding="utf-8"))
    epochs = [h["epoch"] for h in history]

    plt.figure(figsize=(7, 5))
    plt.plot(epochs, [h["train_loss"] for h in history], label="training loss")
    plt.plot(epochs, [h["val_loss"] for h in history], label="validation loss")
    plt.axvline(best_epoch, color="gray", linestyle="--", label=f"best epoch ({best_epoch})")
    plt.xlabel("epoch")
    plt.ylabel("loss")
    plt.title("Training loss vs validation loss")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "loss_curve.png", dpi=150)
    plt.close()


def main():
    REPORTS_DIR.mkdir(exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    ckpt = torch.load(MODELS_DIR / "best.pt", map_location=device, weights_only=False)
    class_names = ckpt["class_names"]
    best_epoch = ckpt["epoch"]

    model = RecyclingNet().to(device)
    model.load_state_dict(ckpt["model_state_dict"])
    print(f"Loaded models/best.pt (epoch {best_epoch})")

    _, val_loader, _, _ = get_dataloaders(batch_size=64, num_workers=2)
    logits, labels_t = predict_all(model, val_loader, device)

    probs = F.softmax(logits, dim=1).numpy()
    labels = labels_t.numpy()
    preds = probs.argmax(axis=1)

    val_loss_plain = F.cross_entropy(logits, labels_t).item()
    accuracy = float((preds == labels).mean())

    cm = confusion_matrix(labels, preds, labels=list(range(len(class_names))))
    rows = per_class_metrics(cm, class_names)

    macro_precision = float(np.mean([r["precision"] for r in rows]))
    macro_recall = float(np.mean([r["recall_TPR"] for r in rows]))
    macro_f1 = float(np.mean([r["F1"] for r in rows]))
    macro_fpr = float(np.mean([r["FPR"] for r in rows]))

    plot_confusion_matrices(cm, class_names)
    aucs, macro_auc = plot_roc(labels, probs, class_names)
    plot_loss_curve(best_epoch)

    # ---- text report ----
    lines = []
    lines.append("EVALUATION ON THE VALIDATION SET")
    lines.append("=" * 72)
    lines.append(f"Checkpoint epoch:                         {best_epoch}")
    lines.append(f"Validation images:                        {len(labels)}")
    lines.append(f"Validation loss (training loss function): {ckpt['best_val_loss']:.4f}")
    lines.append(f"Validation loss (plain cross-entropy):    {val_loss_plain:.4f}")
    lines.append(f"Accuracy:                                 {accuracy * 100:.2f}%")
    lines.append("")
    lines.append("CONFUSION MATRIX (rows = true class, columns = predicted class)")
    header = " " * 11 + "".join(f"{n[:9]:>10s}" for n in class_names)
    lines.append(header)
    for i, name in enumerate(class_names):
        lines.append(f"{name:11s}" + "".join(f"{cm[i, j]:10d}" for j in range(len(class_names))))
    lines.append("")
    lines.append("PER-CLASS METRICS (one class vs all the others)")
    lines.append(f"{'class':10s} {'TP':>5s} {'TN':>6s} {'FP':>5s} {'FN':>5s} "
                 f"{'precision':>10s} {'recall/TPR':>11s} {'FPR':>7s} {'F1':>7s} {'AUC':>7s}")
    for r in rows:
        lines.append(
            f"{r['class']:10s} {r['TP']:5d} {r['TN']:6d} {r['FP']:5d} {r['FN']:5d} "
            f"{r['precision']:10.3f} {r['recall_TPR']:11.3f} {r['FPR']:7.3f} "
            f"{r['F1']:7.3f} {aucs[r['class']]:7.3f}"
        )
    lines.append("-" * 72)
    lines.append(f"{'macro avg':10s} {'':5s} {'':6s} {'':5s} {'':5s} "
                 f"{macro_precision:10.3f} {macro_recall:11.3f} {macro_fpr:7.3f} "
                 f"{macro_f1:7.3f} {macro_auc:7.3f}")

    report = "\n".join(lines)
    print()
    print(report)

    (REPORTS_DIR / "evaluation_report.txt").write_text(report, encoding="utf-8")
    (REPORTS_DIR / "metrics.json").write_text(
        json.dumps(
            {
                "epoch": best_epoch,
                "accuracy": accuracy,
                "val_loss_training_loss_function": ckpt["best_val_loss"],
                "val_loss_plain_cross_entropy": val_loss_plain,
                "macro_precision": macro_precision,
                "macro_recall": macro_recall,
                "macro_f1": macro_f1,
                "macro_fpr": macro_fpr,
                "macro_auc": macro_auc,
                "per_class": rows,
                "auc_per_class": aucs,
                "confusion_matrix": cm.tolist(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print()
    print(f"Saved in {REPORTS_DIR}:")
    print("  confusion_matrix.png, roc_curves.png, loss_curve.png,")
    print("  evaluation_report.txt, metrics.json")


if __name__ == "__main__":
    main()