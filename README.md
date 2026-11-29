<div align="center">

<img src="docs/images/banner.svg" alt="AI Recycling Plant" width="100%">

<!-- Animated Typing Subtitle -->
<a href="https://github.com/GiorgiJ1/AI-Recycling-Plant-Automatic-Waste-Sorting-Line">
  <img src="https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=600&size=18&duration=2800&pause=900&color=3DBB8C&center=true&vCenter=true&multiline=false&width=780&height=36&lines=A+conveyor+belt%2C+a+camera%2C+a+neural+network%2C+and+a+control+room.;6+waste+classes+%C2%B7+84.4%25+accuracy+%C2%B7+0.979+macro+AUC.;Real-time+PyQt6+SCADA+running+at+a+smooth+60+FPS." alt="Typing SVG" />
</a>

<br>

![Python](https://img.shields.io/badge/Python-3.14-3776AB?style=for-the-badge&logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-CUDA-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)
![PyQt6](https://img.shields.io/badge/PyQt6-SCADA-41CD52?style=for-the-badge&logo=qt&logoColor=white)
![Fedora](https://img.shields.io/badge/Fedora-Linux-51A2DA?style=for-the-badge&logo=fedora&logoColor=white)

![Accuracy](https://img.shields.io/badge/accuracy-84.4%25-3dbb8c?style=for-the-badge)
![AUC](https://img.shields.io/badge/macro%20AUC-0.979-2f81f7?style=for-the-badge)
![Images](https://img.shields.io/badge/images-7%2C268-b07acc?style=for-the-badge)
![FPS](https://img.shields.io/badge/SCADA-60%20fps-f0c040?style=for-the-badge)

An AI sorts mixed waste into six bins, and a PyQt SCADA system lets you watch and control the whole plant.

[✨ Highlights](#-highlights) · [🎬 Screenshots](#-screenshots) · [🧩 How it works](#-how-it-works) · [📊 Results](#-results) · [🖥️ SCADA](#️-scada-windows) · [🚀 Quick start](#-quick-start) · [🗂️ Structure](#️-project-structure)

<br>

<!-- Custom Animated Conveyor Belt Divider (file provided below) -->
<img src="docs/images/conveyor_divider.svg" alt="Animated Sorting Line" width="100%">

</div>

---

## ✨ Highlights

| | |
|---|---|
| 🧠 **Own neural network** | A residual CNN built from scratch in PyTorch (2.79 M parameters), trained with class weights, label smoothing, AdamW and a cosine schedule. |
| ♻️ **6 waste classes** | cardboard · glass · metal · paper · plastic · trash, from 7,268 images. |
| 🎯 **84.4 % accuracy** | Macro AUC **0.979** on 1,454 validation images. 92.3 % accuracy on the items the AI is sure about. |
| 🛡️ **Confidence rule** | Uncertain items go to the trash bin, so the recycling bins stay clean. The threshold can be changed live. |
| 🏭 **PLC-style controller** | Auto, manual and stop modes, emergency stop, bin-full alarm, forced outputs in manual mode. |
| 🖥️ **6 SCADA windows** | Main, two process windows, statistics, PLC simulation and settings. Smooth 60 fps. |
| ⚡ **Non-blocking AI** | Inference runs in a background thread, so the interface never freezes. |

---

## 🎬 Screenshots

<!-- TIP: Replace scada_process1.png with a screen-recorded scada_process1.gif to show the moving belt & diverters live! -->
<table>
  <tr>
    <td width="50%" align="center"><img src="docs/images/scada_main.png" alt="Main window"><br><sub><b>Main window</b>: status lights, controls, camera result, counters, bin levels</sub></td>
    <td width="50%" align="center"><img src="docs/images/scada_process1.png" alt="Process window 1"><br><sub><b>Process window 1</b>: animated belt, camera scan, diverter arms</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><img src="docs/images/scada_process2.png" alt="Process window 2"><br><sub><b>Process window 2</b>: dials, class probabilities, tanks, lamps, trend</sub></td>
    <td width="50%" align="center"><img src="docs/images/scada_statistics.png" alt="Statistics window"><br><sub><b>Statistics window</b>: time charts, mean / std / min / max table, pie chart</sub></td>
  </tr>
</table>

---

## 🧩 How it works

```mermaid
flowchart LR
    CAM["📷 Camera<br/>(simulated)"] ==> AI["🧠 WasteClassifier<br/>PyTorch CNN"]
    AI ==> CTRL["⚙️ SortingController<br/>PLC logic"]
    CTRL ==> DIV["🔀 6 diverters"]
    DIV ==> BINS["🗑️ 6 bins"]
    CTRL <==> SCADA["🖥️ SCADA<br/>PyQt6 · 6 windows"]

    style CAM fill:#161b22,stroke:#58a6ff,stroke-width:2px,color:#e6edf3
    style AI fill:#161b22,stroke:#f78166,stroke-width:2px,color:#e6edf3
    style CTRL fill:#161b22,stroke:#3fb950,stroke-width:2px,color:#e6edf3
    style DIV fill:#161b22,stroke:#d2a8ff,stroke-width:2px,color:#e6edf3
    style BINS fill:#161b22,stroke:#e3b341,stroke-width:2px,color:#e6edf3
    style SCADA fill:#0d1117,stroke:#3dbb8c,stroke-width:2px,color:#3dbb8c
```

1. Items enter the belt and stop under the **camera**.
2. The **classifier** returns a class and a confidence for the picture.
3. The **controller** applies the rules: confidence at least the threshold goes to its bin, anything less goes to the trash bin. If the target bin is full, the alarm is raised and the line stops.
4. The matching **diverter** swings out and pushes the item into the bin.
5. The **SCADA windows** read the same live state and send the operator commands back.

<details>
<summary><b>📦 Dataset breakdown & preprocessing (7,268 images)</b></summary>
<br>

The plant uses the Kaggle dataset **Garbage Classification (12 classes)**, merged to match the 6 bins:

| Plant class | Images | Built from |
|---|---:|---|
| cardboard | 891 | cardboard |
| glass | 2,011 | brown + green + white glass |
| metal | 769 | metal |
| paper | 1,050 | paper |
| plastic | 865 | plastic |
| trash | 1,682 | trash + biological |
| **Total** | **7,268** | *not used: clothes, shoes, battery* |

**Preparation:** resize to `128×128`, normalize, stratified 80/20 split (`5,814` train / `1,454` validation), augmentation on training images only (flips, rotation, color jitter), and class weights for the imbalance.

</details>

<details>
<summary><b>🧠 Residual CNN architecture & training hyperparameters</b></summary>
<br>

```text
Image 3×128×128
  └─ Stem: Conv + BatchNorm + ReLU (32 channels)
      └─ 3 stages × 2 residual blocks (64 → 128 → 256 channels)
          └─ Global average pooling
              └─ Dropout 0.4 → Linear 256→128 → BatchNorm → ReLU → Dropout 0.2 → Linear 128→6
```

- **Loss:** class-weighted cross-entropy with label smoothing `0.1`
- **Optimizer:** AdamW (`lr = 1e-3`, `weight_decay = 1e-2`) with cosine schedule, batch size `32`, mixed precision
- **Training time:** 60 epochs take ~11.5 minutes on an RTX 3050 Ti Laptop GPU

</details>

---

## 📊 Results

Evaluated on **1,454 validation images** with the best checkpoint.

| Class | Precision | Recall (TPR) | F1 | AUC |
|---|---:|---:|---:|---:|
| cardboard | 0.880 | 0.910 | 0.895 | 0.994 |
| glass | 0.916 | 0.789 | 0.848 | 0.967 |
| metal | 0.693 | 0.896 | 0.782 | 0.977 |
| paper | 0.851 | 0.900 | 0.875 | 0.990 |
| plastic | 0.740 | 0.723 | 0.731 | 0.959 |
| trash | 0.886 | 0.878 | 0.882 | 0.984 |
| **macro** | **0.828** | **0.849** | **0.835** | **0.979** |

> [!NOTE]
> The most frequent mistake is **glass called metal** (32 images). Both materials are shiny or transparent, so they look similar in photos.

<table>
  <tr>
    <td width="50%"><img src="reports/confusion_matrix.png" alt="Confusion matrix"></td>
    <td width="50%"><img src="reports/roc_curves.png" alt="ROC curves"></td>
  </tr>
  <tr>
    <td colspan="2"><img src="reports/training_curves.png" alt="Training curves"></td>
  </tr>
</table>

<details>
<summary><b>👀 What does the network see? (feature maps)</b></summary>
<br>
<img src="reports/feature_maps.png" alt="Feature maps of the network layers">
<br>
<sub>A clear glass goblet, classified as <i>metal</i> with 88 % confidence. Early layers find edges and highlights, deeper layers become abstract.</sub>
</details>

### 🎚️ The confidence rule

Measured on the validation set. A higher threshold gives cleaner bins, but fewer items are sorted automatically.

| Threshold | Sorted automatically | Accuracy of those items |
|---|---:|---:|
| none | 100 % | 84.4 % |
| 50 % | 88.7 % | 89.1 % |
| **60 % (default)** | **79.6 %** | **92.3 %** |
| 75 % | 61.6 % | 96.3 % |
| 90 % | 23.9 % | 98.3 % |

---

## 🖥️ SCADA windows

All windows share one live state. Open them from the **Windows** menu or with the keyboard.

| Key | Window | What it shows |
|:---:|---|---|
| `F1` | **Main window** | Status lights, START / MANUAL / STOP / EMERGENCY STOP, camera result, counters, bin levels, event log |
| `F2` | **Process window 1** | Animated conveyor, camera scan, diverter arms, items sliding into the bins |
| `F3` | **Process window 2** | Dials, class probability bars with the threshold, tank levels, indicator lamps, LCD counters, confidence trend |
| `F4` | **Statistics** | Time charts, mean / std / min / max table, purity per bin, pie chart |
| `F5` | **PLC simulation** | Inputs → program rungs → outputs. In manual mode you can force the diverters by hand |
| `F6` | **Settings** | Live threshold slider with the measured effect, bin capacity, feed interval, simulation speed, reset |

---

## 🚀 Quick start

### 1. Install

```bash
git clone [https://github.com/GiorgiJ1/AI-Recycling-Plant-Automatic-Waste-Sorting-Line.git](https://github.com/GiorgiJ1/AI-Recycling-Plant-Automatic-Waste-Sorting-Line.git)
cd AI-Recycling-Plant-Automatic-Waste-Sorting-Line

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

> [!TIP]
> `requirements.txt` was created on a machine with a CUDA build of PyTorch. If `pip` complains about the `+cu...` tag, install PyTorch first from [pytorch.org](https://pytorch.org/get-started/locally/) and then install the remaining packages.

### 2. Run the SCADA program

The trained model (`models/best.pt`) is included, so you can start right away:

```bash
python src/scada_app.py --bin-capacity 12 --speed 2
```

Press **START**, then open the other windows with `F2` to `F6`. To see the alarm quickly, use a small bin capacity.

| Option | Default | Meaning |
|---|---|---|
| `--threshold` | `0.60` | Minimum confidence to accept an AI decision |
| `--bin-capacity` | `100` | Items per bin before the bin-full alarm |
| `--feed-interval` | `1.6` | Seconds between two new items on the belt |
| `--speed` | `1.0` | Simulation speed |
| `--interval-ms` | `16` | Frame timer (16 ms is about 60 fps) |
| `--profile` | off | Print fps and timing numbers every second |
| `--seed` | random | Fixed random seed for repeatable runs |

### 3. Train it yourself (optional)

<details>
<summary><b>🛠️ View training & evaluation commands</b></summary>
<br>

```bash
# 1. Download "Garbage Classification (12 classes)" from Kaggle (mostafaabla/garbage-classification)
#    and unzip it into data/raw/
# 2. Merge the 12 classes into the 6 plant classes
python src/prepare_classes.py

# 3. Check the data pipeline (also saves figures to reports/)
python src/data.py

# 4. Train, evaluate, visualize
python src/train.py              # add --resume to continue from models/last.pt
python src/evaluate.py           # confusion matrix, ROC, per-class metrics
python src/visualize_layers.py   # filters and feature maps
python src/threshold_sweep.py    # effect of the confidence threshold

# Console demo without the GUI
python src/run_line_demo.py --items 100 --bin-capacity 8
```

</details>

---

## 🗂️ Project structure

```text
.
├── src/
│   ├── config.py              # model and training settings
│   ├── data.py                # transforms, split, class weights, dataloaders
│   ├── model.py               # residual CNN, loss, optimizer, scheduler
│   ├── train.py               # training loop with checkpoints
│   ├── evaluate.py            # metrics, confusion matrix, ROC / AUC
│   ├── visualize_layers.py   # filters and feature maps
│   ├── prepare_classes.py     # merge 12 dataset classes into 6
│   ├── classifier.py          # WasteClassifier (with background prefetch)
│   ├── controller.py          # SortingController (the PLC logic)
│   ├── plant.py               # conveyor / items / diverters simulation
│   ├── threshold_sweep.py     # confidence threshold analysis
│   ├── run_line_demo.py       # console demo
│   ├── scada_app.py           # start the SCADA program
│   └── scada/                 # PyQt6 windows and theme
├── models/                    # trained checkpoints (best.pt, last.pt)
├── reports/                   # figures and metrics
└── docs/images/               # README images
```

---

## ⚠️ Honest notes

- The **camera is simulated**: validation images play the camera pictures. The **PLC is simulated** in Python.
- The best checkpoint was chosen on the same validation set that is used for the evaluation. In this run the best epoch was the last one, so the effect is small.
- The dataset comes from web images. It contains some duplicates, a few wrong labels, and stock-photo watermarks.
- Glass, metal and plastic are the hardest classes. Some confident mistakes remain, so the confidence rule reduces errors but cannot remove them.

## 🔮 Roadmap

- [ ] OPC UA link between the AI side and the SCADA side
- [ ] Pretrained network (for example ResNet18) as a comparison
- [ ] Grad-CAM heatmaps to show where the network looks
- [ ] "Test your own photo" button
- [ ] Export statistics to CSV

## 🙏 Credits

- Dataset: [Garbage Classification (12 classes)](https://www.kaggle.com/datasets/mostafaabla/garbage-classification) by Mostafa Mohamed on Kaggle
- Built with [PyTorch](https://pytorch.org/) and [PyQt6](https://www.riverbankcomputing.com/software/pyqt/)

<div align="center">

<br>

Made with ♻️ by **Giorgi Janikashvili**

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:161b22,50:2f81f7,100:3dbb8c&height=90&section=footer" width="100%" />

</div>