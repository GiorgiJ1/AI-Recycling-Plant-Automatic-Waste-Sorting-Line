import argparse
import sys

from PyQt6.QtWidgets import QApplication

from classifier import WasteClassifier
from controller import DEFAULT_BIN_CAPACITY, DEFAULT_THRESHOLD, SortingController
from plant import PlantSimulator, load_validation_pool
from scada.context import AppContext
from scada.main_window import MainWindow
from scada.theme import DARK_QSS


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    parser.add_argument("--bin-capacity", type=int, default=DEFAULT_BIN_CAPACITY)
    parser.add_argument("--feed-interval", type=float, default=1.6,
                        help="seconds between two new items on the belt")
    parser.add_argument("--speed", type=float, default=1.0,
                        help="simulation speed, 1.0 is normal, 3.0 is three times faster")
    parser.add_argument("--interval-ms", type=int, default=30,
                        help="time between two frames in milliseconds (30 = about 33 fps, 16 = about 60 fps)")
    parser.add_argument("--profile", action="store_true",
                        help="print fps and timing numbers once per second")
    parser.add_argument("--seed", type=int, default=None)
    args, qt_args = parser.parse_known_args()

    print("Loading the AI model ...")
    classifier = WasteClassifier()
    controller = SortingController(classifier, args.threshold, args.bin_capacity)
    pool = load_validation_pool()
    plant = PlantSimulator(controller, pool, seed=args.seed, feed_interval=args.feed_interval)

    print("Warming up the AI (the first GPU call is slow) ...")
    classifier.predict(pool[0][0])
    classifier.inference_ms(pool[0][0])
    print(f"Ready: {len(pool)} camera images, model epoch {classifier.checkpoint_epoch} on {classifier.device}")

    app = QApplication([sys.argv[0]] + qt_args)
    app.setStyleSheet(DARK_QSS)

    ctx = AppContext(classifier, controller, plant, interval_ms=args.interval_ms, profile=args.profile)
    ctx.speed_factor = args.speed

    window = MainWindow(ctx)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()