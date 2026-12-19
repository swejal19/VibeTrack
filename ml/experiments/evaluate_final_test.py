"""One-time final evaluation of best_emotion_model_e3_tf220.h5 on official FER2013 test set.

Strict rules:
- Evaluates E3 TF 2.20.0 model EXACTLY ONCE on X_gray_test / y_test (n=7,178).
- Does NOT train, tune, threshold, or modify any model file.
- Verifies SHA-256 hashes of E3 converted, source E3, and both production models.
"""

import hashlib
import json
import os
import sys
import time

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"

import numpy as np
import tensorflow as tf
from tensorflow.keras.models import load_model

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import run_experiment as re_exp

EMOTIONS = ["angry", "disgust", "fear", "happy", "neutral", "sad", "surprise"]
NPZ_PATH = os.path.join("ml", "data", "processed", "emotion_dataset.npz")
E3_H5 = os.path.join("ml", "experiments", "converted", "best_emotion_model_e3_tf220.h5")
SRC_E3_H5 = os.path.join("ml", "experiments", "vibetrack_e2_e4_outputs", "models", "best_emotion_model_e3.h5")
PROD_MODELS = [
    os.path.join("ml", "ml", "best_emotion_model.h5"),
    os.path.join("backend", "ml", "best_emotion_model.h5"),
]
OUT_JSON = os.path.join("ml", "experiments", "converted", "e3_tf220_final_test_metrics.json")
OUT_SVG = os.path.join("ml", "experiments", "converted", "e3_tf220_cm_test.svg")

# Recorded E0 test baseline (from read-only audit of ml/ml/best_emotion_model.h5 on X_gray_test, n=7,178)
E0_TEST_REF = {
    "accuracy": 0.5451,
    "loss_unsmoothed_ce": 1.7694,
    "macro_f1": 0.5128,
    "per_class_f1": {
        "angry": 0.4326,
        "disgust": 0.4217,
        "fear": 0.3576,
        "happy": 0.7611,
        "neutral": 0.5011,
        "sad": 0.4117,
        "surprise": 0.7036,
    },
    "per_class_precision": {
        "angry": 0.4575,
        "disgust": 0.6364,
        "fear": 0.3512,
        "happy": 0.7364,
        "neutral": 0.4680,
        "sad": 0.4373,
        "surprise": 0.7290,
    },
    "per_class_recall": {
        "angry": 0.4102,
        "disgust": 0.3153,
        "fear": 0.3643,
        "happy": 0.7875,
        "neutral": 0.5393,
        "sad": 0.3889,
        "surprise": 0.6799,
    },
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def detailed_eval(model, X, y):
    probs = model.predict(X, batch_size=128, verbose=0)
    preds = np.argmax(probs, axis=1)
    acc = float(np.mean(preds == y))
    ce = float(tf.keras.losses.sparse_categorical_crossentropy(y, probs).numpy().mean())

    cm = np.zeros((7, 7), dtype=int)
    for yt, yp in zip(y, preds):
        cm[int(yt), int(yp)] += 1

    per_class = {}
    precs, recs, f1s, sups = [], [], [], []
    for i, e in enumerate(EMOTIONS):
        tp = int(cm[i, i])
        fp = int(cm[:, i].sum() - tp)
        fn = int(cm[i, :].sum() - tp)
        sup = int(cm[i, :].sum())
        p = tp / (tp + fp) if (tp + fp) else 0.0
        r = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * p * r / (p + r) if (p + r) else 0.0
        precs.append(p)
        recs.append(r)
        f1s.append(f1)
        sups.append(sup)
        per_class[e] = {
            "precision": round(p, 4),
            "recall": round(r, 4),
            "f1": round(f1, 4),
            "support": sup,
            "predicted_count": int(cm[:, i].sum()),
        }

    conf = np.max(probs, axis=1)
    correct = preds == y
    return {
        "n": int(len(y)),
        "accuracy": round(acc, 4),
        "loss_unsmoothed_ce": round(ce, 4),
        "macro_precision": round(float(np.mean(precs)), 4),
        "macro_recall": round(float(np.mean(recs)), 4),
        "macro_f1": round(float(np.mean(f1s)), 4),
        "weighted_f1": round(float(np.average(f1s, weights=sups)), 4),
        "per_class": per_class,
        "prediction_distribution": {e: int(cm[:, i].sum()) for i, e in enumerate(EMOTIONS)},
        "confusion_matrix": cm.tolist(),
        "calibration": {
            "mean_conf_correct": round(float(conf[correct].mean()) if correct.any() else 0.0, 4),
            "mean_conf_wrong": round(float(conf[~correct].mean()) if (~correct).any() else 0.0, 4),
            "pct_wrong_conf_gt_080": round(float(np.mean(conf[~correct] > 0.80) * 100.0) if (~correct).any() else 0.0, 2),
            "pct_wrong_conf_gt_090": round(float(np.mean(conf[~correct] > 0.90) * 100.0) if (~correct).any() else 0.0, 2),
        },
        "softmax_max_sum_err": float(np.max(np.abs(probs.sum(axis=1) - 1.0))),
    }


def main():
    tf.config.set_visible_devices([], "GPU")
    tf.config.threading.set_intra_op_parallelism_threads(1)
    tf.config.threading.set_inter_op_parallelism_threads(1)

    hashes_before = {
        "e3_tf220": sha256_file(E3_H5),
        "source_e3": sha256_file(SRC_E3_H5),
        "prod_ml": sha256_file(PROD_MODELS[0]),
        "prod_backend": sha256_file(PROD_MODELS[1]),
    }

    # Load dataset (read-only) — train hashes used ONLY to compute informational dedup test mask
    data = np.load(NPZ_PATH)
    X_train = data["X_gray_train"].astype(np.float32)
    X_test = data["X_gray_test"].astype(np.float32)
    y_test = data["y_test"].astype(np.int32)
    assert X_test.shape == (7178, 48, 48, 1) and len(y_test) == 7178

    # Informational deduplicated test mask (no tuning/selection)
    tr_hashes = {hashlib.md5(img.tobytes()).hexdigest() for img in X_train}
    seen_te = set()
    keep = np.zeros(len(X_test), dtype=bool)
    n_overlap_tr = 0
    n_dup_te = 0
    for idx, img in enumerate(X_test):
        h = hashlib.md5(img.tobytes()).hexdigest()
        if h in tr_hashes:
            n_overlap_tr += 1
            continue
        if h in seen_te:
            n_dup_te += 1
            continue
        seen_te.add(h)
        keep[idx] = True

    t0 = time.perf_counter()
    model = load_model(E3_H5)
    load_s = round(time.perf_counter() - t0, 3)

    test_full = detailed_eval(model, X_test, y_test)
    test_dedup = detailed_eval(model, X_test[keep], y_test[keep])

    # Single-image warm inference latency (20 runs after warmup)
    sample = X_test[:1]
    tc = time.perf_counter()
    _ = model.predict(sample, verbose=0)
    cold_first_ms = round((time.perf_counter() - tc) * 1000.0, 2)
    lats = []
    for _ in range(20):
        ts = time.perf_counter()
        _ = model.predict(sample, verbose=0)
        lats.append((time.perf_counter() - ts) * 1000.0)

    # Deltas vs E0 official test baseline
    deltas_vs_e0 = {
        "accuracy_pp": round((test_full["accuracy"] - E0_TEST_REF["accuracy"]) * 100.0, 2),
        "loss_unsmoothed_ce": round(test_full["loss_unsmoothed_ce"] - E0_TEST_REF["loss_unsmoothed_ce"], 4),
        "macro_f1": round(test_full["macro_f1"] - E0_TEST_REF["macro_f1"], 4),
        "per_class_f1": {
            e: round(test_full["per_class"][e]["f1"] - E0_TEST_REF["per_class_f1"][e], 4)
            for e in EMOTIONS
        },
    }

    hashes_after = {
        "e3_tf220": sha256_file(E3_H5),
        "source_e3": sha256_file(SRC_E3_H5),
        "prod_ml": sha256_file(PROD_MODELS[0]),
        "prod_backend": sha256_file(PROD_MODELS[1]),
    }
    assert hashes_before == hashes_after, "Hash mismatch detected!"

    report = {
        "evaluation": "one_time_final_official_test_set",
        "model_path": E3_H5,
        "model_size_bytes": os.path.getsize(E3_H5),
        "params": int(model.count_params()),
        "tf_version": tf.__version__,
        "labels": EMOTIONS,
        "hashes_verified_unchanged": hashes_after,
        "load_time_s": load_s,
        "cold_first_inference_ms": cold_first_ms,
        "warm_latency_ms_avg_20": round(float(np.mean(lats)), 2),
        "warm_latency_ms_min": round(float(np.min(lats)), 2),
        "warm_latency_ms_max": round(float(np.max(lats)), 2),
        "dedup_info": {
            "test_full_count": int(len(X_test)),
            "test_dedup_count": int(keep.sum()),
            "removed_overlap_with_train": int(n_overlap_tr),
            "removed_intra_test_duplicates": int(n_dup_te),
        },
        "e0_official_test_ref": E0_TEST_REF,
        "e3_official_test": test_full,
        "e3_dedup_test_audit": test_dedup,
        "deltas_e3_minus_e0_official": deltas_vs_e0,
    }

    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)

    re_exp.save_cm_svg(
        test_full["confusion_matrix"],
        f"E3 TF 2.20 Final Official Test CM (n={test_full['n']})",
        OUT_SVG,
    )

    print("=== E3 TF 2.20 ONE-TIME FINAL TEST EVALUATION ===")
    print(f"Official Test (n={test_full['n']}): Acc={test_full['accuracy']*100:.2f}% | CE={test_full['loss_unsmoothed_ce']:.4f} | MacP={test_full['macro_precision']:.4f} | MacR={test_full['macro_recall']:.4f} | MacF1={test_full['macro_f1']:.4f} | WtdF1={test_full['weighted_f1']:.4f}")
    print(f"Dedup Test Audit (n={test_dedup['n']}, rm_ov={n_overlap_tr}, rm_dup={n_dup_te}): Acc={test_dedup['accuracy']*100:.2f}% | CE={test_dedup['loss_unsmoothed_ce']:.4f} | MacF1={test_dedup['macro_f1']:.4f} | WtdF1={test_dedup['weighted_f1']:.4f}")
    print(f"Deltas vs E0 Official: Acc {deltas_vs_e0['accuracy_pp']:+.2f} pp | CE {deltas_vs_e0['loss_unsmoothed_ce']:+.4f} | MacF1 {deltas_vs_e0['macro_f1']:+.4f}")
    print("\nPER-CLASS OFFICIAL TEST (E3 vs E0 F1):")
    print(f"{'Class':10s} {'Prec':>7s} {'Rec':>7s} {'E3 F1':>7s} {'E0 F1':>7s} {'Delta':>8s} {'Sup':>6s} {'Pred':>6s}")
    for e in EMOTIONS:
        pc = test_full["per_class"][e]
        ef0 = E0_TEST_REF["per_class_f1"][e]
        print(f"{e:10s} {pc['precision']:7.4f} {pc['recall']:7.4f} {pc['f1']:7.4f} {ef0:7.4f} {pc['f1']-ef0:+8.4f} {pc['support']:6d} {pc['predicted_count']:6d}")
    print("\nCALIBRATION (Official Test):", test_full["calibration"])
    print("CALIBRATION (Dedup Audit)  :", test_dedup["calibration"])
    print("LATENCY:", f"load={load_s}s | cold1={cold_first_ms}ms | warm20={report['warm_latency_ms_avg_20']}ms | size={report['model_size_bytes']:,} B")
    print("\nCONFUSION MATRIX (Official Test, rows=true, cols=pred):")
    print("          " + " ".join(f"{e[:5]:>5s}" for e in EMOTIONS))
    for i, e in enumerate(EMOTIONS):
        print(f"{e:9s} " + " ".join(f"{test_full['confusion_matrix'][i][j]:5d}" for j in range(7)))
    print("\nALL INTEGRITY HASHES UNCHANGED:", hashes_after)
    print("SAVED:", OUT_JSON, "and", OUT_SVG)


if __name__ == "__main__":
    main()

