import argparse
import random

from PIL import Image

from classifier import WasteClassifier
from controller import DEFAULT_BIN_CAPACITY, DEFAULT_THRESHOLD, SortingController
from data import get_datasets


def load_validation_items():
    """The validation images play the role of the camera pictures."""
    _, val_subset, class_names, _, _ = get_datasets()
    dataset = val_subset.dataset
    items = [dataset.samples[i] for i in val_subset.indices]   # (path, label)
    return items, class_names


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--items", type=int, default=40)
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    parser.add_argument("--bin-capacity", type=int, default=DEFAULT_BIN_CAPACITY)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    items, class_names = load_validation_items()
    random.seed(args.seed)
    sample = random.sample(items, min(args.items, len(items)))

    classifier = WasteClassifier()
    controller = SortingController(classifier, args.threshold, args.bin_capacity)
    print(f"Model: models/best.pt (epoch {classifier.checkpoint_epoch}) on {classifier.device}")
    print(f"Confidence threshold: {args.threshold}   Bin capacity: {args.bin_capacity}")

    controller.start()
    print("Line started.\n")
    print(f"{'#':>3} {'true':10s} {'predicted':10s} {'conf':>5s}  {'bin':10s} {'diverter':8s} result")

    processed = 0
    correct_bin = 0
    accepted = 0
    accepted_correct = 0
    alarms = 0

    for n, (path, label) in enumerate(sample, start=1):
        true_name = class_names[label]
        image = Image.open(path).convert("RGB")
        decision = controller.process_item(image, item_id=n)

        if decision.action == "bin_full":
            alarms += 1
            full_bins = [b for b in controller.bins if controller.is_bin_full(b)]
            print(f"{n:3d} ALARM: {decision.note}")
            print(f"    -> operator empties: {', '.join(full_bins)} and restarts the line")
            for b in full_bins:
                controller.empty_bin(b)
            controller.start()
            decision = controller.process_item(image, item_id=n)

        if decision.action == "line_stopped":
            print(f"{n:3d} line stopped, ending the demo")
            break

        processed += 1
        ok = decision.target_bin == true_name
        correct_bin += int(ok)
        if decision.action == "sorted":
            accepted += 1
            accepted_correct += int(ok)

        diverter = f"D{decision.diverter}" if decision.diverter else "-"
        flag = "OK" if ok else "WRONG"
        extra = "  (low confidence -> trash)" if decision.action == "low_confidence" else ""
        print(f"{n:3d} {true_name:10s} {decision.predicted:10s} "
              f"{decision.confidence * 100:4.0f}%  {decision.target_bin:10s} {diverter:8s} {flag}{extra}")

    snap = controller.snapshot()
    print()
    print("SUMMARY")
    print("-" * 44)
    print(f"Items sorted:                  {snap['total_sorted']}")
    if processed:
        print(f"Into the correct bin (all):    {correct_bin} ({correct_bin / processed * 100:.1f}%)")
    if accepted:
        print(f"Accepted by the AI:            {accepted} ({accepted / processed * 100:.1f}% of items)")
        print(f"Accuracy of accepted items:    {accepted_correct / accepted * 100:.1f}%")
    print(f"Low confidence -> trash:       {snap['low_confidence']}")
    print(f"Bin-full alarms:               {alarms}")
    print("Bin levels: " + ", ".join(f"{b}={c}" for b, c in snap["bin_counts"].items()))


if __name__ == "__main__":
    main()