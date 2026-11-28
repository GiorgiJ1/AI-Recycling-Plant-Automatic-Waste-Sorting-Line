import shutil
from collections import Counter
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "dataset6"

IMAGE_EXTS = {".jpg", ".jpeg", ".png"}

# source folder name (lowercase) -> your plant class
# Change this table if you want a different mapping.
MAPPING = {
    "brown-glass": "glass",
    "green-glass": "glass",
    "white-glass": "glass",
    "cardboard": "cardboard",
    "metal": "metal",
    "paper": "paper",
    "plastic": "plastic",
    "trash": "trash",
    "biological": "trash",
    # not used: clothes, shoes, batteries
}

CLASSES = ["cardboard", "glass", "metal", "paper", "plastic", "trash"]


def find_source_folders():
    """Find every folder under RAW_DIR whose name is in MAPPING."""
    folders = []
    for d in RAW_DIR.rglob("*"):
        if d.is_dir() and d.name.lower() in MAPPING:
            folders.append(d)
    return folders


def main():
    if not RAW_DIR.exists():
        print(f"Folder not found: {RAW_DIR}")
        return

    folders = find_source_folders()
    if not folders:
        print("No source folders found. Check that you unzipped into data/raw/")
        return

    if OUT_DIR.exists():
        print(f"Removing old folder: {OUT_DIR}")
        shutil.rmtree(OUT_DIR)
    for c in CLASSES:
        (OUT_DIR / c).mkdir(parents=True, exist_ok=True)

    counts = Counter()
    skipped = Counter()
    broken = []

    for folder in folders:
        src_name = folder.name.lower()
        target = MAPPING[src_name]
        for img_path in sorted(folder.iterdir()):
            if img_path.suffix.lower() not in IMAGE_EXTS:
                continue
            try:
                with Image.open(img_path) as img:
                    img.verify()
            except Exception as e:
                broken.append((img_path, str(e)))
                continue
            # prefix with the source name so files never overwrite each other
            new_name = f"{src_name}_{img_path.name}"
            shutil.copy2(img_path, OUT_DIR / target / new_name)
            counts[target] += 1

    # report what was left out
    for d in RAW_DIR.rglob("*"):
        if d.is_dir() and d.name.lower() not in MAPPING:
            n = sum(1 for f in d.iterdir() if f.suffix.lower() in IMAGE_EXTS)
            if n > 0:
                skipped[d.name] = n

    total = sum(counts.values())
    print()
    print(f"Output folder: {OUT_DIR}")
    print("-" * 40)
    for c in CLASSES:
        n = counts[c]
        percent = (n / total * 100) if total else 0
        print(f"{c:10s} {n:6d}  ({percent:4.1f}%)")
    print("-" * 40)
    print(f"TOTAL      {total:6d}")
    print(f"Needs at least 1000: {'OK' if total >= 1000 else 'NOT ENOUGH'}")

    if skipped:
        print()
        print("Folders not used:")
        for name, n in skipped.items():
            print(f"  {name}: {n} images")

    if broken:
        print()
        print(f"Broken files skipped: {len(broken)}")
        for p, e in broken[:10]:
            print(f"  {p} -> {e}")


if __name__ == "__main__":
    main()