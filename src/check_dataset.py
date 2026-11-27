from pathlib import Path
from collections import Counter
from PIL import Image

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
CLASSES = ["cardboard", "glass", "metal", "paper", "plastic", "trash", "battery"]
IMAGE_EXTS = {".jpg", ".jpeg", ".png"}


def main():
    counts = Counter()
    bad_files = []
    sizes = Counter()

    for path in RAW_DIR.rglob("*"):
        if path.suffix.lower() not in IMAGE_EXTS:
            continue
        label = path.parent.name.lower()
        if label not in CLASSES:
            continue
        try:
            with Image.open(path) as img:
                img.verify()
            with Image.open(path) as img:
                sizes[img.size] += 1
            counts[label] += 1
        except Exception as e:
            bad_files.append((path, str(e)))

    total = sum(counts.values())
    print(f"Dataset folder: {RAW_DIR}")
    print("-" * 40)
    for c in CLASSES:
        n = counts[c]
        percent = (n / total * 100) if total else 0
        print(f"{c:10s} {n:5d}  ({percent:4.1f}%)")
    print("-" * 40)
    print(f"TOTAL      {total:5d}")
    print(f"Needs at least 1000: {'OK' if total >= 1000 else 'NOT ENOUGH'}")

    print()
    print("Most common image sizes (width, height):")
    for size, n in sizes.most_common(3):
        print(f"  {size}: {n} images")

    if bad_files:
        print()
        print(f"Broken files: {len(bad_files)}")
        for p, e in bad_files[:10]:
            print(f"  {p} -> {e}")
    else:
        print()
        print("No broken images found.")


if __name__ == "__main__":
    main()