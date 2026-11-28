import argparse
import json
import random
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch

from config import BATCH_SIZE, EPOCHS
from data import get_dataloaders
from model import RecyclingNet, build_training_objects, count_parameters

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "reports"
SEED = 42


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def run_epoch(model, loader, criterion, device, optimizer=None, scaler=None, use_amp=False):
    """One pass over the data. Trains if an optimizer is given, otherwise only evaluates."""
    training = optimizer is not None
    model.train(training)

    total_loss = 0.0
    correct = 0
    total = 0

    context = torch.enable_grad() if training else torch.no_grad()
    with context:
        for images, labels in loader:
            images = images.to(device, non_blocking=True)
            labels = labels.to(device, non_blocking=True)

            with torch.autocast(device_type=device.type, enabled=use_amp):
                outputs = model(images)
                loss = criterion(outputs, labels)

            if training:
                optimizer.zero_grad(set_to_none=True)
                scaler.scale(loss).backward()
                scaler.step(optimizer)
                scaler.update()

            total_loss += loss.item() * images.size(0)
            correct += (outputs.argmax(dim=1) == labels).sum().item()
            total += images.size(0)

    return total_loss / total, correct / total


def save_checkpoint(path, epoch, model, optimizer, scheduler, history, best_val_loss, class_names):
    torch.save(
        {
            "epoch": epoch,
            "model_state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
            "scheduler_state_dict": scheduler.state_dict(),
            "train_losses": [h["train_loss"] for h in history],
            "val_losses": [h["val_loss"] for h in history],
            "history": history,
            "best_val_loss": best_val_loss,
            "class_names": class_names,
        },
        path,
    )


def save_history_and_plot(history):
    REPORTS_DIR.mkdir(exist_ok=True)
    (REPORTS_DIR / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")

    if not history:
        return
    epochs = [h["epoch"] for h in history]

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

    axes[0].plot(epochs, [h["train_loss"] for h in history], label="train loss")
    axes[0].plot(epochs, [h["val_loss"] for h in history], label="validation loss")
    axes[0].set_xlabel("epoch")
    axes[0].set_ylabel("loss")
    axes[0].set_title("Loss")
    axes[0].legend()
    axes[0].grid(alpha=0.3)

    axes[1].plot(epochs, [h["train_acc"] * 100 for h in history], label="train accuracy")
    axes[1].plot(epochs, [h["val_acc"] * 100 for h in history], label="validation accuracy")
    axes[1].set_xlabel("epoch")
    axes[1].set_ylabel("accuracy (%)")
    axes[1].set_title("Accuracy")
    axes[1].legend()
    axes[1].grid(alpha=0.3)

    plt.tight_layout()
    plt.savefig(REPORTS_DIR / "training_curves.png", dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true", help="continue from models/last.pt")
    args = parser.parse_args()

    set_seed(SEED)
    MODELS_DIR.mkdir(exist_ok=True)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_amp = device.type == "cuda"
    torch.backends.cudnn.benchmark = True
    print(f"Device: {device}  (mixed precision: {use_amp})")

    train_loader, val_loader, class_names, class_weights = get_dataloaders(
        batch_size=BATCH_SIZE, num_workers=4
    )
    print(f"Train batches: {len(train_loader)}  Validation batches: {len(val_loader)}")

    model = RecyclingNet().to(device)
    criterion, optimizer, scheduler = build_training_objects(model, class_weights, device)
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)
    print(f"Parameters: {count_parameters(model):,}")

    history = []
    best_val_loss = float("inf")
    start_epoch = 0

    last_path = MODELS_DIR / "last.pt"
    best_path = MODELS_DIR / "best.pt"

    if args.resume:
        if not last_path.exists():
            print("No checkpoint found at models/last.pt, starting from the beginning.")
        else:
            ckpt = torch.load(last_path, map_location=device, weights_only=False)
            model.load_state_dict(ckpt["model_state_dict"])
            optimizer.load_state_dict(ckpt["optimizer_state_dict"])
            scheduler.load_state_dict(ckpt["scheduler_state_dict"])
            history = ckpt["history"]
            best_val_loss = ckpt["best_val_loss"]
            start_epoch = ckpt["epoch"]
            print(f"Resumed from epoch {start_epoch}")

    print()
    print(f"{'epoch':>5} {'train loss':>11} {'train acc':>10} {'val loss':>9} {'val acc':>8} {'lr':>9} {'time':>6}")

    try:
        for epoch in range(start_epoch + 1, EPOCHS + 1):
            t0 = time.time()

            train_loss, train_acc = run_epoch(
                model, train_loader, criterion, device,
                optimizer=optimizer, scaler=scaler, use_amp=use_amp,
            )
            val_loss, val_acc = run_epoch(
                model, val_loader, criterion, device, use_amp=use_amp,
            )

            lr = optimizer.param_groups[0]["lr"]
            scheduler.step()

            history.append(
                {
                    "epoch": epoch,
                    "train_loss": train_loss,
                    "train_acc": train_acc,
                    "val_loss": val_loss,
                    "val_acc": val_acc,
                    "lr": lr,
                }
            )

            is_best = val_loss < best_val_loss
            if is_best:
                best_val_loss = val_loss
                save_checkpoint(best_path, epoch, model, optimizer, scheduler,
                                history, best_val_loss, class_names)
            save_checkpoint(last_path, epoch, model, optimizer, scheduler,
                            history, best_val_loss, class_names)
            save_history_and_plot(history)

            marker = "  <- best" if is_best else ""
            print(f"{epoch:5d} {train_loss:11.4f} {train_acc * 100:9.2f}% "
                  f"{val_loss:9.4f} {val_acc * 100:7.2f}% {lr:9.6f} {time.time() - t0:5.1f}s{marker}")

    except KeyboardInterrupt:
        print()
        print("Stopped by you (Ctrl+C). Progress is saved, use --resume to continue.")

    save_history_and_plot(history)
    print()
    print(f"Best validation loss: {best_val_loss:.4f}")
    print(f"Checkpoints: {MODELS_DIR}")
    print(f"Curves:      {REPORTS_DIR / 'training_curves.png'}")


if __name__ == "__main__":
    main()