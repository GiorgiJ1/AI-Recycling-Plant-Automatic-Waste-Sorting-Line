from dataclasses import dataclass
from typing import Optional

DEFAULT_THRESHOLD = 0.60       # below this confidence the item goes to the trash bin
DEFAULT_BIN_CAPACITY = 100     # items per bin before the "bin full" alarm
UNKNOWN_BIN = "trash"          # safe bin for items the AI is not sure about


@dataclass
class Decision:
    item_id: int
    predicted: Optional[str]
    confidence: float
    target_bin: Optional[str]
    action: str                # "sorted", "low_confidence", "bin_full", "line_stopped"
    diverter: Optional[int]    # diverter number 1..6, or None
    note: str = ""
    probabilities: Optional[dict] = None


class SortingController:
    def __init__(self, classifier, threshold=DEFAULT_THRESHOLD, bin_capacity=DEFAULT_BIN_CAPACITY):
        self.classifier = classifier
        self.bins = list(classifier.class_names)
        if UNKNOWN_BIN not in self.bins:
            raise ValueError(f"The class '{UNKNOWN_BIN}' must exist in the model.")

        self.threshold = threshold
        self.bin_capacity = bin_capacity

        # outputs and state (what a PLC would hold in memory)
        self.mode = "stop"                  # "auto", "manual", "stop"
        self.emergency = False
        self.conveyor_on = False
        self.alarm = False
        self.diverters = {b: False for b in self.bins}

        # counters
        self.bin_counts = {b: 0 for b in self.bins}
        self.predicted_counts = {b: 0 for b in self.bins}
        self.total_sorted = 0
        self.low_confidence = 0
        self.bin_full_alarms = 0
        self.last_decision = None

    # ---------- operator commands ----------
    def start(self):
        if self.emergency or self.alarm:
            return False
        self.mode = "auto"
        self.conveyor_on = True
        return True

    def set_manual(self):
        if self.emergency or self.alarm:
            return False
        self.mode = "manual"
        self.conveyor_on = True
        self._release_diverters()
        return True

    def stop(self):
        self.mode = "stop"
        self.conveyor_on = False
        self._release_diverters()

    def emergency_stop(self):
        self.emergency = True
        self.alarm = True
        self.stop()

    def reset_emergency(self):
        self.emergency = False
        self.alarm = self.any_bin_full()

    def empty_bin(self, bin_name):
        self.bin_counts[bin_name] = 0
        self.alarm = self.emergency or self.any_bin_full()

    def manual_diverter(self, bin_name, on):
        """In manual mode the operator can move a diverter by hand."""
        if self.mode != "manual" or self.emergency:
            return False
        self.diverters[bin_name] = bool(on)
        return True

    # ---------- helpers ----------
    def is_bin_full(self, bin_name):
        return self.bin_counts[bin_name] >= self.bin_capacity

    def any_bin_full(self):
        return any(self.is_bin_full(b) for b in self.bins)

    def _release_diverters(self):
        for b in self.bins:
            self.diverters[b] = False

    # ---------- the decision at the camera ----------
    def decide(self, image, item_id=None):
        """Classify one item and choose its bin. Does not move any diverter.
        The plant simulation moves the diverter later, when the item arrives."""
        if item_id is None:
            item_id = self.total_sorted + 1

        if self.emergency or self.mode != "auto" or not self.conveyor_on:
            decision = Decision(item_id, None, 0.0, None, "line_stopped", None,
                                "line is not running in auto mode")
            self.last_decision = decision
            return decision

        prediction = self.classifier.predict(image)

        # confidence rule
        if prediction.confidence < self.threshold:
            target = UNKNOWN_BIN
            action = "low_confidence"
        else:
            target = prediction.label
            action = "sorted"

        # bin-full protection: stop the line and raise the alarm
        if self.is_bin_full(target):
            self.alarm = True
            self.conveyor_on = False
            self.mode = "stop"
            self.bin_full_alarms += 1
            decision = Decision(item_id, prediction.label, prediction.confidence, target,
                                "bin_full", None, f"bin '{target}' is full, line stopped",
                                prediction.probabilities)
            self.last_decision = decision
            return decision

        # normal case: reserve a place in the bin and count the item
        self.bin_counts[target] += 1
        self.predicted_counts[prediction.label] += 1
        self.total_sorted += 1
        if action == "low_confidence":
            self.low_confidence += 1

        decision = Decision(item_id, prediction.label, prediction.confidence, target,
                            action, self.bins.index(target) + 1, "", prediction.probabilities)
        self.last_decision = decision
        return decision

    def process_item(self, image, item_id=None):
        """Simple version for the console demo: decide and pulse the diverter at once."""
        self._release_diverters()
        decision = self.decide(image, item_id)
        if decision.target_bin is not None and decision.diverter is not None:
            self.diverters[decision.target_bin] = True
        return decision

    def snapshot(self):
        """All data in one dictionary. The SCADA windows use this."""
        return {
            "mode": self.mode,
            "emergency": self.emergency,
            "conveyor_on": self.conveyor_on,
            "alarm": self.alarm,
            "threshold": self.threshold,
            "bin_capacity": self.bin_capacity,
            "diverters": dict(self.diverters),
            "bin_counts": dict(self.bin_counts),
            "bin_full": {b: self.is_bin_full(b) for b in self.bins},
            "predicted_counts": dict(self.predicted_counts),
            "total_sorted": self.total_sorted,
            "low_confidence": self.low_confidence,
            "bin_full_alarms": self.bin_full_alarms,
        }