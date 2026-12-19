"""Controlled FER2013 experiment runner for VibeTrack (E0 eval, E1-E4).

Strict rules:
- Never modifies ml/ml/best_emotion_model.h5 or backend/ml/best_emotion_model.h5.
- Never reads or evaluates X_gray_test / y_test during E1-E4 experimentation.
- Saves every candidate model separately under ml/experiments/models/.
- Preserves exact input shape (48, 48, 1) [0, 1] and 7-class label order.
"""

import argparse
import ctypes
import hashlib
import json
import os
import random
import time
from ctypes import wintypes

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"

import numpy as np
import tensorflow as tf
from tensorflow.keras import Input, Sequential
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint, ReduceLROnPlateau
from tensorflow.keras.layers import BatchNormalization, Conv2D, Dense, Dropout, Flatten, MaxPooling2D
from tensorflow.keras.models import load_model

SEED = 42
EMOTIONS = ["angry", "disgust", "fear", "happy", "neutral", "sad", "surprise"]
NUM_CLASSES = 7
INPUT_SHAPE = (48, 48, 1)

NPZ_PATH = os.path.join("ml", "data", "processed", "emotion_dataset.npz")
EXP_DIR = os.path.join("ml", "experiments")
MODELS_DIR = os.path.join(EXP_DIR, "models")
RESULTS_DIR = os.path.join(EXP_DIR, "results")
PLOTS_DIR = os.path.join(EXP_DIR, "plots")


def set_seed(seed=SEED):
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    np.random.seed(seed)
    tf.random.set_seed(seed)


def get_process_memory_mb():
    """Return (current_rss_mb, peak_rss_mb) using Windows WinAPI or Linux /proc."""
    if os.name == "nt":
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        try:
            k32 = ctypes.windll.kernel32
            psapi = ctypes.windll.psapi
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            psapi.GetProcessMemoryInfo.argtypes = [
                wintypes.HANDLE,
                ctypes.POINTER(PROCESS_MEMORY_COUNTERS),
                wintypes.DWORD,
            ]
            psapi.GetProcessMemoryInfo.restype = wintypes.BOOL

            counters = PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(counters)
            handle = k32.GetCurrentProcess()
            if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return (
                    round(counters.WorkingSetSize / (1024 * 1024), 2),
                    round(counters.PeakWorkingSetSize / (1024 * 1024), 2),
                )
        except Exception:
            return None, None
    elif os.path.exists("/proc/self/status"):
        try:
            cur_kb = peak_kb = None
            with open("/proc/self/status", "r", encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("VmRSS:"):
                        cur_kb = int(line.split()[1])
                    elif line.startswith("VmHWM:"):
                        peak_kb = int(line.split()[1])
            return (
                round(cur_kb / 1024.0, 2) if cur_kb is not None else None,
                round(peak_kb / 1024.0, 2) if peak_kb is not None else None,
            )
        except Exception:
            return None, None
    return None, None


def configure_device(force_cpu=False):
    """Enable GPU by default (e.g. Colab T4), or force CPU when requested."""
    if force_cpu:
        tf.config.set_visible_devices([], "GPU")
        return "CPU (forced)"
    gpus = tf.config.list_physical_devices("GPU")
    if gpus:
        for gpu in gpus:
            try:
                tf.config.experimental.set_memory_growth(gpu, True)
            except Exception:
                pass
        return f"GPU ({len(gpus)}: {[g.name for g in gpus]})"
    return "CPU (no GPU detected)"


def load_train_val_only(npz_path=NPZ_PATH):
    """Load ONLY train and val splits. Test split is intentionally never loaded."""
    data = np.load(npz_path)
    X_train = data["X_gray_train"].astype(np.float32)
    y_train = data["y_train"].astype(np.int32)
    X_val = data["X_gray_val"].astype(np.float32)
    y_val = data["y_val"].astype(np.int32)

    # Deduplicated validation mask: exclude any val image present in train AND intra-val duplicates.
    train_hashes = {hashlib.md5(img.tobytes()).hexdigest() for img in X_train}
    seen_val = set()
    keep = np.zeros(len(X_val), dtype=bool)
    n_overlap_train = 0
    n_dup_val = 0
    for idx, img in enumerate(X_val):
        h = hashlib.md5(img.tobytes()).hexdigest()
        if h in train_hashes:
            n_overlap_train += 1
            continue
        if h in seen_val:
            n_dup_val += 1
            continue
        seen_val.add(h)
        keep[idx] = True

    dedup_info = {
        "val_full_count": int(len(X_val)),
        "val_dedup_count": int(keep.sum()),
        "removed_overlap_with_train": int(n_overlap_train),
        "removed_intra_val_duplicates": int(n_dup_val),
    }
    return X_train, y_train, X_val, y_val, keep, dedup_info


def build_baseline_architecture():
    """Exact same CNN topology as original best_emotion_model.h5 (356,745 params)."""
    return Sequential(
        [
            Input(shape=INPUT_SHAPE),
            Conv2D(32, (3, 3), activation="relu"),
            BatchNormalization(),
            MaxPooling2D((2, 2)),
            Conv2D(64, (3, 3), activation="relu"),
            BatchNormalization(),
            MaxPooling2D((2, 2)),
            Conv2D(128, (3, 3), activation="relu"),
            BatchNormalization(),
            MaxPooling2D((2, 2)),
            Flatten(),
            Dense(128, activation="relu"),
            Dropout(0.5),
            Dense(NUM_CLASSES, activation="softmax"),
        ],
        name="vibetrack_cnn_baseline_arch",
    )


def augment_image(image, label):
    """Realistic facial augmentation applied ONLY during training."""
    # Random horizontal flip (preserves facial emotion semantics)
    image = tf.image.random_flip_left_right(image)

    # Random small translation & zoom via pad + random crop + resize back to 48x48
    pad = 4  # ~8% shift
    padded = tf.image.pad_to_bounding_box(image, pad, pad, 48 + 2 * pad, 48 + 2 * pad)
    crop_size = tf.random.uniform([], minval=44, maxval=53, dtype=tf.int32)
    cropped = tf.image.random_crop(padded, size=[crop_size, crop_size, 1])
    image = tf.image.resize(cropped, [48, 48], method=tf.image.ResizeMethod.BILINEAR)

    # Small random rotation (+-10 degrees) via nearest-compatible affine using tf.raw_ops or shear-free roll
    angle_deg = tf.random.uniform([], minval=-10.0, maxval=10.0, dtype=tf.float32)
    angle_rad = angle_deg * (np.pi / 180.0)
    cos_a = tf.cos(angle_rad)
    sin_a = tf.sin(angle_rad)
    cx = 23.5
    cy = 23.5
    # Inverse affine matrix (a0, a1, a2, b0, b1, b2, c0, c1) for ImageProjectiveTransformV3
    tx = cx - cos_a * cx - sin_a * cy
    ty = cy + sin_a * cx - cos_a * cy
    transform = tf.stack([cos_a, sin_a, tx, -sin_a, cos_a, ty, 0.0, 0.0])
    image = tf.raw_ops.ImageProjectiveTransformV3(
        images=tf.expand_dims(image, 0),
        transforms=tf.expand_dims(transform, 0),
        output_shape=tf.constant([48, 48], dtype=tf.int32),
        fill_value=0.0,
        interpolation="BILINEAR",
        fill_mode="REFLECT",
    )[0]

    # Mild brightness & contrast variation
    image = tf.image.random_brightness(image, max_delta=0.12)
    image = tf.image.random_contrast(image, lower=0.85, upper=1.15)
    image = tf.clip_by_value(image, 0.0, 1.0)
    return image, label


def make_datasets(X_train, y_train, X_val, y_val, batch_size, augment=False, one_hot=False):
    yt = tf.one_hot(y_train, NUM_CLASSES, dtype=tf.float32) if one_hot else y_train
    yv = tf.one_hot(y_val, NUM_CLASSES, dtype=tf.float32) if one_hot else y_val

    train_ds = tf.data.Dataset.from_tensor_slices((X_train, yt))
    train_ds = train_ds.shuffle(buffer_size=len(X_train), seed=SEED, reshuffle_each_iteration=True)
    if augment:
        train_ds = train_ds.map(augment_image, num_parallel_calls=tf.data.AUTOTUNE)
    train_ds = train_ds.batch(batch_size).prefetch(tf.data.AUTOTUNE)

    val_ds = tf.data.Dataset.from_tensor_slices((X_val, yv)).batch(128).prefetch(tf.data.AUTOTUNE)
    return train_ds, val_ds


def compute_dampened_class_weights(y_train, power=0.5):
    counts = np.bincount(y_train, minlength=NUM_CLASSES).astype(np.float64)
    total = counts.sum()
    raw = (total / (NUM_CLASSES * np.maximum(counts, 1.0))) ** power
    # Normalize so mean weight across classes is 1.0
    norm = raw / raw.mean()
    return {i: round(float(norm[i]), 4) for i in range(NUM_CLASSES)}


def compute_metrics(model, X, y):
    probs = model.predict(X, batch_size=128, verbose=0)
    preds = np.argmax(probs, axis=1)
    acc = float(np.mean(preds == y))
    ce = float(tf.keras.losses.sparse_categorical_crossentropy(y, probs).numpy().mean())

    cm = np.zeros((NUM_CLASSES, NUM_CLASSES), dtype=int)
    for yt, yp in zip(y, preds):
        cm[int(yt), int(yp)] += 1

    per_class = {}
    f1s = []
    for i, e in enumerate(EMOTIONS):
        tp = int(cm[i, i])
        fp = int(cm[:, i].sum() - tp)
        fn = int(cm[i, :].sum() - tp)
        sup = int(cm[i, :].sum())
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        f1s.append(f1)
        per_class[e] = {
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "support": sup,
        }

    conf = np.max(probs, axis=1)
    correct = preds == y
    return {
        "n": int(len(y)),
        "accuracy": round(acc, 4),
        "loss_unsmoothed_ce": round(ce, 4),
        "macro_f1": round(float(np.mean(f1s)), 4),
        "per_class": per_class,
        "confusion_matrix": cm.tolist(),
        "calibration": {
            "mean_conf_correct": round(float(conf[correct].mean()) if correct.any() else 0.0, 4),
            "mean_conf_wrong": round(float(conf[~correct].mean()) if (~correct).any() else 0.0, 4),
            "pct_wrong_conf_gt_080": round(float(np.mean(conf[~correct] > 0.80) * 100.0) if (~correct).any() else 0.0, 2),
        },
    }


def save_curves_svg(history_dict, title, out_path):
    """Write a crisp standalone SVG showing train/val accuracy & loss curves."""
    acc = history_dict.get("accuracy", [])
    val_acc = history_dict.get("val_accuracy", [])
    loss = history_dict.get("loss", [])
    val_loss = history_dict.get("val_loss", [])
    n = len(acc)
    if n == 0:
        return

    W, H = 900, 360
    panels = [
        (45, 50, 380, 260, "Accuracy", acc, val_acc, 0.2, 1.0),
        (485, 50, 380, 260, "Loss", loss, val_loss, 0.0, max(2.2, max(loss + val_loss) * 1.05)),
    ]

    def polyline(vals, x0, y0, pw, ph, ymin, ymax):
        pts = []
        for i, v in enumerate(vals):
            x = x0 + (i / max(1, n - 1)) * pw
            t = (max(ymin, min(ymax, v)) - ymin) / max(1e-6, ymax - ymin)
            y = y0 + ph - t * ph
            pts.append(f"{x:.1f},{y:.1f}")
        return " ".join(pts)

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="background:#0f1117;font-family:Segoe UI,Arial,sans-serif">',
        f'<text x="{W/2}" y="26" fill="#f0f2f5" font-size="16" font-weight="bold" text-anchor="middle">{title}</text>',
    ]
    for x0, y0, pw, ph, label, tr, va, ymin, ymax in panels:
        lines.append(f'<rect x="{x0}" y="{y0}" width="{pw}" height="{ph}" fill="#181b26" stroke="#30364a"/>')
        for g in range(5):
            gy = y0 + (g / 4.0) * ph
            gv = ymax - (g / 4.0) * (ymax - ymin)
            lines.append(f'<line x1="{x0}" y1="{gy:.1f}" x2="{x0+pw}" y2="{gy:.1f}" stroke="#252a3a" stroke-dasharray="3,3"/>')
            lines.append(f'<text x="{x0-6}" y="{gy+4:.1f}" fill="#9aa4b2" font-size="10" text-anchor="end">{gv:.2f}</text>')
        lines.append(f'<text x="{x0+pw/2}" y="{y0-8}" fill="#d8deea" font-size="13" text-anchor="middle">{label}</text>')
        lines.append(f'<text x="{x0+pw/2}" y="{y0+ph+24}" fill="#9aa4b2" font-size="11" text-anchor="middle">Epoch (1-{n})</text>')
        lines.append(f'<polyline fill="none" stroke="#60a5fa" stroke-width="2" points="{polyline(tr, x0, y0, pw, ph, ymin, ymax)}"/>')
        lines.append(f'<polyline fill="none" stroke="#f59e0b" stroke-width="2" points="{polyline(va, x0, y0, pw, ph, ymin, ymax)}"/>')
    lines.append('<rect x="330" y="330" width="12" height="3" fill="#60a5fa"/><text x="348" y="335" fill="#d8deea" font-size="11">Train</text>')
    lines.append('<rect x="405" y="330" width="12" height="3" fill="#f59e0b"/><text x="423" y="335" fill="#d8deea" font-size="11">Val</text>')
    lines.append("</svg>")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def save_cm_svg(cm_list, title, out_path):
    """Write a crisp standalone SVG row-normalized confusion matrix heatmap."""
    cm = np.array(cm_list, dtype=np.float64)
    row_sums = np.maximum(cm.sum(axis=1, keepdims=True), 1.0)
    norm = cm / row_sums
    cell = 58
    x_off, y_off = 90, 56
    W = x_off + 7 * cell + 24
    H = y_off + 7 * cell + 50
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="background:#0f1117;font-family:Segoe UI,Arial,sans-serif">',
        f'<text x="{W/2}" y="26" fill="#f0f2f5" font-size="14" font-weight="bold" text-anchor="middle">{title}</text>',
    ]
    for j, e in enumerate(EMOTIONS):
        lines.append(f'<text x="{x_off + j*cell + cell/2}" y="{y_off - 10}" fill="#c5ccd9" font-size="11" text-anchor="middle">{e[:5]}</text>')
    for i, e in enumerate(EMOTIONS):
        lines.append(f'<text x="{x_off - 10}" y="{y_off + i*cell + cell/2 + 4}" fill="#c5ccd9" font-size="11" text-anchor="end">{e}</text>')
        for j in range(7):
            v = norm[i, j]
            r = int(24 + v * 100)
            g = int(28 + v * 64)
            b = int(42 + v * 213)
            txt_col = "#ffffff" if v > 0.3 else "#b8c0cf"
            x = x_off + j * cell
            y = y_off + i * cell
            lines.append(f'<rect x="{x}" y="{y}" width="{cell-2}" height="{cell-2}" rx="4" fill="rgb({r},{g},{b})"/>')
            lines.append(f'<text x="{x+(cell-2)/2}" y="{y+25}" fill="{txt_col}" font-size="11" font-weight="bold" text-anchor="middle">{int(cm[i,j])}</text>')
            lines.append(f'<text x="{x+(cell-2)/2}" y="{y+41}" fill="{txt_col}" font-size="9" text-anchor="middle">{v*100:.0f}%</text>')
    lines.append(f'<text x="{x_off + 3.5*cell}" y="{H - 16}" fill="#9aa4b2" font-size="11" text-anchor="middle">Predicted Label</text>')
    lines.append("</svg>")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def run_eval_e0(X_val, y_val, dedup_mask, dedup_info):
    model_path = os.path.join("ml", "ml", "best_emotion_model.h5")
    t0 = time.perf_counter()
    model = load_model(model_path)
    load_s = round(time.perf_counter() - t0, 3)

    val_full = compute_metrics(model, X_val, y_val)
    val_dedup = compute_metrics(model, X_val[dedup_mask], y_val[dedup_mask])
    sample = X_val[:1]
    _ = model.predict(sample, verbose=0)
    lats = []
    for _ in range(15):
        ts = time.perf_counter()
        _ = model.predict(sample, verbose=0)
        lats.append((time.perf_counter() - ts) * 1000)

    out = {
        "experiment": "E0_original_baseline",
        "model_path": model_path,
        "model_size_bytes": os.path.getsize(model_path),
        "params": int(model.count_params()),
        "load_time_s": load_s,
        "warm_latency_ms_avg": round(float(np.mean(lats)), 2),
        "dedup_info": dedup_info,
        "val_full": val_full,
        "val_dedup": val_dedup,
    }
    os.makedirs(RESULTS_DIR, exist_ok=True)
    os.makedirs(PLOTS_DIR, exist_ok=True)
    with open(os.path.join(RESULTS_DIR, "e0_metrics.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    save_cm_svg(val_dedup["confusion_matrix"], "E0 Original Baseline — Deduplicated Val Confusion Matrix", os.path.join(PLOTS_DIR, "e0_cm_val_dedup.svg"))
    print(f"[E0] val_full: acc={val_full['accuracy']*100:.2f}% loss={val_full['loss_unsmoothed_ce']:.4f} macro_f1={val_full['macro_f1']:.4f}")
    print(f"[E0] val_dedup (n={val_dedup['n']}): acc={val_dedup['accuracy']*100:.2f}% loss={val_dedup['loss_unsmoothed_ce']:.4f} macro_f1={val_dedup['macro_f1']:.4f}")


def run_training_exp(
    exp_id,
    epochs,
    batch_size,
    augment,
    use_class_weight,
    label_smoothing,
    lr=1e-3,
    patience=10,
    weight_power=0.5,
    npz_path=NPZ_PATH,
    out_dir=EXP_DIR,
    force_cpu=False,
):
    set_seed(SEED)
    device_label = configure_device(force_cpu=force_cpu)

    models_dir = os.path.join(out_dir, "models")
    results_dir = os.path.join(out_dir, "results")
    plots_dir = os.path.join(out_dir, "plots")
    os.makedirs(models_dir, exist_ok=True)
    os.makedirs(results_dir, exist_ok=True)
    os.makedirs(plots_dir, exist_ok=True)

    X_train, y_train, X_val, y_val, dedup_mask, dedup_info = load_train_val_only(npz_path=npz_path)
    one_hot = label_smoothing > 0.0
    train_ds, val_ds = make_datasets(X_train, y_train, X_val, y_val, batch_size=batch_size, augment=augment, one_hot=one_hot)

    model = build_baseline_architecture()
    if one_hot:
        loss_fn = tf.keras.losses.CategoricalCrossentropy(label_smoothing=label_smoothing)
    else:
        loss_fn = tf.keras.losses.SparseCategoricalCrossentropy()

    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=lr), loss=loss_fn, metrics=["accuracy"])

    class_weight = compute_dampened_class_weights(y_train, power=weight_power) if use_class_weight else None

    model_path = os.path.join(models_dir, f"best_emotion_model_{exp_id}.h5")
    model_path_acc = os.path.join(models_dir, f"best_emotion_model_{exp_id}_valacc.h5")
    callbacks = [
        ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=4, min_lr=1e-5, verbose=1),
        EarlyStopping(monitor="val_loss", patience=patience, restore_best_weights=True, verbose=1),
        ModelCheckpoint(model_path, monitor="val_loss", save_best_only=True, verbose=1),
        ModelCheckpoint(model_path_acc, monitor="val_accuracy", save_best_only=True, verbose=0),
    ]

    config = {
        "experiment": exp_id,
        "seed": SEED,
        "tf_version": tf.__version__,
        "device": device_label,
        "npz_path": npz_path,
        "train_samples": int(len(X_train)),
        "val_full_samples": int(len(X_val)),
        "val_dedup_samples": int(dedup_info["val_dedup_count"]),
        "architecture": "baseline_3block_conv_bn_pool_dense128_dropout05",
        "params": int(model.count_params()),
        "batch_size": batch_size,
        "max_epochs": epochs,
        "learning_rate": lr,
        "lr_schedule": "ReduceLROnPlateau(monitor=val_loss, factor=0.5, patience=4, min_lr=1e-5)",
        "early_stopping": f"EarlyStopping(monitor=val_loss, patience={patience}, restore_best_weights=True)",
        "checkpoint": "ModelCheckpoint(monitor=val_loss, save_best_only=True)",
        "augmentation": "flip_h + pad4_crop44_52_resize48 + rot10deg + brightness0.12 + contrast0.85_1.15" if augment else "none",
        "class_weight_power": weight_power if use_class_weight else None,
        "class_weights": class_weight,
        "label_smoothing": label_smoothing,
        "labels": EMOTIONS,
    }

    print(f"\n===== CONFIG {exp_id.upper()} =====")
    print(json.dumps(config, indent=2))

    t_start = time.perf_counter()
    history = model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=epochs,
        class_weight=class_weight,
        callbacks=callbacks,
        verbose=2,
    )
    train_seconds = round(time.perf_counter() - t_start, 2)

    hist_dict = {k: [round(float(v), 5) for v in vals] for k, vals in history.history.items()}
    best_epoch_idx = int(np.argmin(hist_dict["val_loss"]))

    # Reload best saved .h5 checkpoint to verify TF/Keras deserialization AND evaluate exact saved weights!
    t_load = time.perf_counter()
    best_model = load_model(model_path)
    load_s = round(time.perf_counter() - t_load, 3)

    val_full = compute_metrics(best_model, X_val, y_val)
    val_dedup = compute_metrics(best_model, X_val[dedup_mask], y_val[dedup_mask])

    # Also record the companion best-val-accuracy checkpoint (val only, never test).
    best_acc_ckpt = None
    if os.path.exists(model_path_acc):
        acc_model = load_model(model_path_acc)
        acc_vf = compute_metrics(acc_model, X_val, y_val)
        acc_vd = compute_metrics(acc_model, X_val[dedup_mask], y_val[dedup_mask])
        best_acc_ckpt = {
            "model_path": model_path_acc,
            "model_size_bytes": os.path.getsize(model_path_acc),
            "best_val_acc_epoch": int(np.argmax(hist_dict["val_accuracy"])) + 1,
            "val_full": acc_vf,
            "val_dedup": acc_vd,
        }

    sample = X_val[:1]
    _ = best_model.predict(sample, verbose=0)
    lats = []
    for _ in range(15):
        ts = time.perf_counter()
        _ = best_model.predict(sample, verbose=0)
        lats.append((time.perf_counter() - ts) * 1000)

    cur_rss, peak_rss = get_process_memory_mb()

    result = {
        "config": config,
        "dedup_info": dedup_info,
        "epochs_run": len(hist_dict["loss"]),
        "best_epoch": best_epoch_idx + 1,
        "train_time_s": train_seconds,
        "sec_per_epoch": round(train_seconds / max(1, len(hist_dict["loss"])), 2),
        "best_train_acc_at_best_epoch": hist_dict["accuracy"][best_epoch_idx],
        "best_train_loss_at_best_epoch": hist_dict["loss"][best_epoch_idx],
        "best_val_acc_at_best_epoch": hist_dict["val_accuracy"][best_epoch_idx],
        "best_val_loss_at_best_epoch": hist_dict["val_loss"][best_epoch_idx],
        "model_path": model_path,
        "model_size_bytes": os.path.getsize(model_path),
        "load_time_s": load_s,
        "warm_latency_ms_avg": round(float(np.mean(lats)), 2),
        "rss_mb_end": cur_rss,
        "peak_rss_mb": peak_rss,
        "val_full": val_full,
        "val_dedup": val_dedup,
        "best_val_acc_checkpoint": best_acc_ckpt,
        "history": hist_dict,
    }

    with open(os.path.join(results_dir, f"{exp_id}_metrics.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2)

    save_curves_svg(hist_dict, f"{exp_id.upper()} Training & Validation Curves (best epoch={best_epoch_idx+1})", os.path.join(plots_dir, f"{exp_id}_curves.svg"))
    save_cm_svg(val_dedup["confusion_matrix"], f"{exp_id.upper()} — Deduplicated Val Confusion Matrix (n={val_dedup['n']})", os.path.join(plots_dir, f"{exp_id}_cm_val_dedup.svg"))

    print(f"\n===== DONE {exp_id.upper()} =====")
    print(f"Epochs run: {result['epochs_run']} | Best epoch: {result['best_epoch']} | Time: {train_seconds}s ({result['sec_per_epoch']}s/ep)")
    print(f"At best epoch: train_acc={result['best_train_acc_at_best_epoch']*100:.2f}% | val_acc={result['best_val_acc_at_best_epoch']*100:.2f}% | val_loss={result['best_val_loss_at_best_epoch']:.4f}")
    print(f"Reloaded .h5 val_full : acc={val_full['accuracy']*100:.2f}% | ce={val_full['loss_unsmoothed_ce']:.4f} | macro_f1={val_full['macro_f1']:.4f}")
    print(f"Reloaded .h5 val_dedup: acc={val_dedup['accuracy']*100:.2f}% | ce={val_dedup['loss_unsmoothed_ce']:.4f} | macro_f1={val_dedup['macro_f1']:.4f}")
    print(f"Size: {result['model_size_bytes']:,} bytes | Load: {load_s}s | Warm latency: {result['warm_latency_ms_avg']}ms | Peak RSS: {peak_rss} MB")
    print("Per-class val_dedup F1:", {k: v["f1"] for k, v in val_dedup["per_class"].items()})
    if best_acc_ckpt:
        print(
            f"[COMPANION best-val-acc ep={best_acc_ckpt['best_val_acc_epoch']}] "
            f"val_full: acc={best_acc_ckpt['val_full']['accuracy']*100:.2f}% ce={best_acc_ckpt['val_full']['loss_unsmoothed_ce']:.4f} f1={best_acc_ckpt['val_full']['macro_f1']:.4f} | "
            f"val_dedup: acc={best_acc_ckpt['val_dedup']['accuracy']*100:.2f}% ce={best_acc_ckpt['val_dedup']['loss_unsmoothed_ce']:.4f} f1={best_acc_ckpt['val_dedup']['macro_f1']:.4f}"
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--exp", required=True, choices=["e0", "e1", "e2", "e3", "e4"])
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--weight-power", type=float, default=0.5)
    parser.add_argument("--label-smoothing", type=float, default=0.05)
    parser.add_argument("--npz-path", type=str, default=NPZ_PATH)
    parser.add_argument("--out-dir", type=str, default=EXP_DIR)
    parser.add_argument("--cpu", action="store_true", help="Force CPU execution instead of GPU.")
    args = parser.parse_args()

    if args.exp == "e0":
        configure_device(force_cpu=args.cpu)
        _, _, X_val, y_val, dedup_mask, dedup_info = load_train_val_only(npz_path=args.npz_path)
        print("DEDUP INFO:", dedup_info)
        run_eval_e0(X_val, y_val, dedup_mask, dedup_info)
    elif args.exp == "e1":
        run_training_exp("e1", epochs=args.epochs or 40, batch_size=args.batch_size, augment=False, use_class_weight=False, label_smoothing=0.0, patience=10, npz_path=args.npz_path, out_dir=args.out_dir, force_cpu=args.cpu)
    elif args.exp == "e2":
        run_training_exp("e2", epochs=args.epochs or 60, batch_size=args.batch_size, augment=True, use_class_weight=False, label_smoothing=0.0, patience=12, npz_path=args.npz_path, out_dir=args.out_dir, force_cpu=args.cpu)
    elif args.exp == "e3":
        run_training_exp("e3", epochs=args.epochs or 60, batch_size=args.batch_size, augment=True, use_class_weight=True, label_smoothing=0.0, patience=12, weight_power=args.weight_power, npz_path=args.npz_path, out_dir=args.out_dir, force_cpu=args.cpu)
    elif args.exp == "e4":
        run_training_exp("e4", epochs=args.epochs or 60, batch_size=args.batch_size, augment=True, use_class_weight=False, label_smoothing=args.label_smoothing, patience=12, npz_path=args.npz_path, out_dir=args.out_dir, force_cpu=args.cpu)


if __name__ == "__main__":
    main()

