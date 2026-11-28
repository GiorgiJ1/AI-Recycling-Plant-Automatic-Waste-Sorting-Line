from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from classifier import WasteClassifier
from data import get_datasets

ROOT = Path(__file__).resolve().parent.parent
REPORTS_DIR = ROOT / "reports"


def main():
    REPORTS_DIR.mkdir(exist_ok=True)

    _, val_subset, class_names, _, _ = get_datasets()
    dataset = val_subset.dataset
    items = [dataset.samples[i] for i in val_subset.indices]
    trash_idx = class_names.index("trash")

    classifier = WasteClassifier()
    preds, confs, labels = [], [], []
    for k, (path, label) in enumerate(items, start=1):
        p = classifier.predict(path)
        preds.append(p.index)
        confs.append(p.confidence)
        labels.append(label)
        if k % 300 == 0 or k == len(items):
            print(f"  classified {k}/{len(items)}")

    preds = np.array(preds)
    confs = np.array(confs)
    labels = np.array(labels)
    correct = preds == labels

    print()
    print(f"Mean confidence when the AI is right: {confs[correct].mean():.3f}")
    print(f"Mean confidence when the AI is wrong: {confs[~correct].mean():.3f}")
    print(f"Highest confidence seen:              {confs.max():.3f}")
    print()
    print(f"{'threshold':>9} {'accepted':>9} {'coverage':>9} {'accuracy of accepted':>21} {'whole line correct':>19}")

    thresholds = np.round(np.arange(0.0, 0.91, 0.05), 2)
    coverage_list, accepted_acc_list, line_list = [], [], []

    for t in thresholds:
        accepted = confs >= t
        n_acc = int(accepted.sum())
        coverage = n_acc / len(confs)
        acc_accepted = float(correct[accepted].mean()) if n_acc else float("nan")
        # items below the threshold go to the trash bin, so they are correct only if they really are trash
        line_ok = float(np.where(accepted, correct, labels == trash_idx).mean())

        coverage_list.append(coverage * 100)
        accepted_acc_list.append(acc_accepted * 100)
        line_list.append(line_ok * 100)
        print(f"{t:9.2f} {n_acc:9d} {coverage * 100:8.1f}% {acc_accepted * 100:20.1f}% {line_ok * 100:18.1f}%")

    plt.figure(figsize=(8, 5))
    plt.plot(thresholds, accepted_acc_list, marker="o", label="accuracy of accepted items")
    plt.plot(thresholds, coverage_list, marker="o", label="coverage (share of items accepted)")
    plt.plot(thresholds, line_list, marker="o", label="whole line correct (rejected -> trash bin)")
    plt.xlabel("confidence threshold")
    plt.ylabel("percent")
    plt.title("Effect of the confidence threshold")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "threshold_sweep.png", dpi=150)
    plt.close()
    print()
    print(f"Saved: {REPORTS_DIR / 'threshold_sweep.png'}")


if __name__ == "__main__":
    main()