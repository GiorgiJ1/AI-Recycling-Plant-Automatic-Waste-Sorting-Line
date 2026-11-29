import random
import time
from collections import deque
from dataclasses import dataclass
from typing import Optional

from controller import Decision


@dataclass
class BeltItem:
    item_id: int
    path: str
    true_label: str
    x: float = 0.0                       # position on the belt, 0 to 100
    decision: Optional[Decision] = None
    state: str = "belt"                  # "belt", "at_camera", "pushing"
    skipped_camera: bool = False
    push_bin: Optional[str] = None
    push_progress: float = 0.0           # 0 to 1, animation of the diverter push
    entry: Optional[dict] = None         # the history record of this item


def load_validation_pool():
    """Validation images play the role of the camera pictures: (path, true class name)."""
    from data import get_datasets

    _, val_subset, class_names, _, _ = get_datasets()
    dataset = val_subset.dataset
    pool = []
    for i in val_subset.indices:
        path, label = dataset.samples[i]
        pool.append((path, class_names[label]))
    return pool


class PlantSimulator:
    BELT_LENGTH = 100.0
    CAMERA_X = 16.0
    DIVERTER_X0 = 34.0          # first diverter position
    DIVERTER_STEP = 11.0        # distance between diverters
    BELT_SPEED = 14.0           # belt units per second
    MIN_GAP = 7.0               # minimum distance between two items
    PUSH_TIME = 0.5             # seconds a diverter needs to push an item

    def __init__(self, controller, pool, seed=None, feed_interval=1.6):
        self.controller = controller
        self.pool = list(pool)
        self.rng = random.Random(seed)
        self.feed_interval = feed_interval
        self.feeding = True

        self.items = []
        self.stats = {"spawned": 0, "delivered": 0, "correct": 0, "missed": 0}
        self.events = deque(maxlen=300)
        self.event_count = 0
        self.last_camera = None
        self.diverter_timers = {b: 0.0 for b in controller.bins}

        # data for the instruments and the statistics window
        self.sim_time = 0.0
        self.history = deque(maxlen=500)          # one record per classified item
        self.delivered_log = deque(maxlen=500)    # True/False for every delivered item
        self.delivered_by_bin = {b: 0 for b in controller.bins}
        self.correct_by_bin = {b: 0 for b in controller.bins}

        self._spawn_timer = 0.0
        self._next_id = 1

    # ---------- helpers ----------
    def diverter_x(self, bin_name):
        return self.DIVERTER_X0 + self.DIVERTER_STEP * self.controller.bins.index(bin_name)

    def add_event(self, text):
        self.event_count += 1
        self.events.append((self.event_count, text))

    def items_per_minute(self):
        """How many items were classified in the last (up to) 60 simulated seconds."""
        if self.sim_time < 5.0:
            return 0.0
        window = min(60.0, self.sim_time)
        n = sum(1 for e in self.history if e["t"] >= self.sim_time - window)
        return n / window * 60.0

    def rolling_accuracy(self, n=20):
        """Share of correct deliveries among the last n delivered items (0..1), or None."""
        flags = list(self.delivered_log)[-n:]
        if not flags:
            return None
        return sum(1 for f in flags if f) / len(flags)

    # ---------- one simulation step ----------
    def tick(self, dt):
        c = self.controller
        self.sim_time += dt
        self._update_diverter_timers(dt)
        self._update_pushing(dt)

        if c.conveyor_on:
            self._spawn(dt)
            self._move_items(dt)

        self._camera_station()
        self._start_pushes()
        self._manual_pushes()
        self._remove_missed()

    def _update_diverter_timers(self, dt):
        for name, remaining in list(self.diverter_timers.items()):
            if remaining > 0:
                remaining -= dt
                if remaining <= 0:
                    remaining = 0.0
                    self.controller.diverters[name] = False
                self.diverter_timers[name] = remaining

    def _update_pushing(self, dt):
        for item in list(self.items):
            if item.state != "pushing":
                continue
            item.push_progress += dt / self.PUSH_TIME
            if item.push_progress >= 1.0:
                self._deliver(item)

    def _deliver(self, item):
        self.items.remove(item)
        self.stats["delivered"] += 1
        correct = item.push_bin == item.true_label
        if item.decision is None:
            self._manual_bin_update(item.push_bin)      # pushed by hand in manual mode

        self.delivered_log.append(correct)
        self.delivered_by_bin[item.push_bin] += 1
        if correct:
            self.correct_by_bin[item.push_bin] += 1

        if item.entry is not None:
            item.entry["correct"] = correct
            item.entry["travel_s"] = self.sim_time - item.entry["t"]

        if correct:
            self.stats["correct"] += 1
            self.add_event(f"#{item.item_id} -> bin {item.push_bin} (correct)")
        else:
            self.add_event(f"#{item.item_id} -> bin {item.push_bin} (WRONG, it was {item.true_label})")

    def _spawn(self, dt):
        if not self.feeding or not self.pool:
            return
        self._spawn_timer += dt
        if self._spawn_timer < self.feed_interval:
            return
        # wait until the start of the belt is free
        if any(i.x < self.MIN_GAP for i in self.items if i.state != "pushing"):
            return
        self._spawn_timer = 0.0
        path, label = self.rng.choice(self.pool)
        self.items.append(BeltItem(self._next_id, path, label))
        if self.controller.mode == "auto":
            self.controller.classifier.prefetch(path)   # the AI starts working in the background
        self._next_id += 1
        self.stats["spawned"] += 1

    def _move_items(self, dt):
        c = self.controller
        moving = [i for i in self.items if i.state != "pushing"]
        moving.sort(key=lambda i: -i.x)          # front item first

        ahead_x = None
        for item in moving:
            if item.state == "at_camera":
                ahead_x = item.x
                continue

            new_x = item.x + self.BELT_SPEED * dt
            if ahead_x is not None:
                new_x = min(new_x, ahead_x - self.MIN_GAP)

            # the camera: in auto mode the item must stop and wait for the AI
            if item.decision is None and not item.skipped_camera and item.x < self.CAMERA_X <= new_x:
                if c.mode == "auto":
                    new_x = self.CAMERA_X
                    item.state = "at_camera"
                else:
                    item.skipped_camera = True

            item.x = new_x
            ahead_x = item.x

    def _camera_station(self):
        c = self.controller
        for item in self.items:
            if item.state != "at_camera":
                continue
            if c.mode != "auto" or not c.conveyor_on or c.emergency:
                continue                          # the item waits

            decision = c.decide(item.path, item.item_id)
            inference_ms = c.classifier.inference_ms(item.path)

            if decision.action == "bin_full":
                self.add_event(f"ALARM: bin '{decision.target_bin}' is full. Line stopped.")
                return
            if decision.action == "line_stopped":
                continue

            item.decision = decision
            item.state = "belt"

            entry = {
                "item_id": item.item_id,
                "t": self.sim_time,
                "predicted": decision.predicted,
                "confidence": decision.confidence,
                "target": decision.target_bin,
                "true": item.true_label,
                "action": decision.action,
                "inference_ms": inference_ms,
                "correct": None,
                "travel_s": None,
            }
            item.entry = entry
            self.history.append(entry)

            self.last_camera = {
                "item_id": item.item_id,
                "path": item.path,
                "predicted": decision.predicted,
                "confidence": decision.confidence,
                "target_bin": decision.target_bin,
                "action": decision.action,
                "true_label": item.true_label,
                "probabilities": getattr(decision, "probabilities", None),
                "inference_ms": inference_ms,
            }
            extra = " [low confidence -> trash]" if decision.action == "low_confidence" else ""
            self.add_event(f"#{item.item_id} camera: {decision.predicted} "
                           f"({decision.confidence * 100:.0f}%) -> bin {decision.target_bin}{extra}")

    def _start_pushes(self):
        for item in self.items:
            if item.state != "belt" or item.decision is None:
                continue
            target = item.decision.target_bin
            dx = self.diverter_x(target)
            if item.x >= dx:
                item.x = dx
                item.state = "pushing"
                item.push_bin = target
                item.push_progress = 0.0
                self.diverter_timers[target] = self.PUSH_TIME
                self.controller.diverters[target] = True

    def _manual_pushes(self):
        """In manual mode an item is pushed into a bin if the operator switched that diverter on."""
        c = self.controller
        if c.mode != "manual" or c.emergency:
            return
        for item in self.items:
            if item.state != "belt" or item.decision is not None:
                continue
            for name in c.bins:
                if not c.diverters[name]:
                    continue
                dx = self.diverter_x(name)
                if dx - 0.5 <= item.x <= dx + 2.0:
                    item.x = dx
                    item.state = "pushing"
                    item.push_bin = name
                    item.push_progress = 0.0
                    break

    def _manual_bin_update(self, bin_name):
        """Count an item that was pushed by hand and stop the line if the bin is now full."""
        c = self.controller
        c.bin_counts[bin_name] += 1
        if c.is_bin_full(bin_name):
            c.alarm = True
            c.conveyor_on = False
            c.mode = "stop"
            c._release_diverters()
            c.bin_full_alarms += 1
            self.add_event(f"ALARM: bin '{bin_name}' is full. Line stopped.")

    def _remove_missed(self):
        for item in list(self.items):
            if item.state == "belt" and item.x >= self.BELT_LENGTH:
                self.items.remove(item)
                self.stats["missed"] += 1
                self.add_event(f"#{item.item_id} reached the end of the belt without a bin (missed)")

    def snapshot(self):
        return {"stats": dict(self.stats), "items_on_belt": len(self.items)}