"""Safely convert E3 (TF 2.22.0 / Keras 3.15.1 HDF5) to TF 2.20.0 / Keras 3.11.3 HDF5.

Strict rules:
- E3 ONLY, include_optimizer=False.
- Never modifies the source E3 checkpoint or either production .h5 model.
- Verifies SHA-256 hashes before and after conversion.
- Never loads or accesses X_gray_test / y_test.
- Transfers all 22 float32 weight tensors directly from HDF5 via h5py (zero config deserialization).
- Reloads via tensorflow.keras.models.load_model() (exact production loading path).
"""

import argparse
import hashlib
import json
import os
import sys
import time

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"

import h5py
import numpy as np
import tensorflow as tf
from tensorflow.keras.models import load_model

# Reuse exact architecture, label order, metrics, and train/val-only loader
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import run_experiment as re_exp

SRC_H5 = os.path.join("ml", "experiments", "vibetrack_e2_e4_outputs", "models", "best_emotion_model_e3.h5")
E3_METRICS_JSON = os.path.join("ml", "experiments", "vibetrack_e2_e4_outputs", "results", "e3_metrics.json")
GRAY_NPZ = os.path.join("ml", "data", "processed", "emotion_dataset_gray_trainval.npz")
OUT_DIR = os.path.join("ml", "experiments", "converted")
DST_H5 = os.path.join(OUT_DIR, "best_emotion_model_e3_tf220.h5")
REPORT_JSON = os.path.join(OUT_DIR, "e3_tf220_conversion_report.json")
PREDS_256_NPY = os.path.join(OUT_DIR, "e3_tf220_valdedup256_preds.npy")

PROD_MODELS = [
    os.path.join("ml", "ml", "best_emotion_model.h5"),
    os.path.join("backend", "ml", "best_emotion_model.h5"),
]

MODEL_GROUP_NAME = "vibetrack_cnn_baseline_arch"
LAYER_VAR_ORDER = {
    "conv2d": ["kernel", "bias"],
    "batch_normalization": ["gamma", "beta", "moving_mean", "moving_variance"],
    "conv2d_1": ["kernel", "bias"],
    "batch_normalization_1": ["gamma", "beta", "moving_mean", "moving_variance"],
    "conv2d_2": ["kernel", "bias"],
    "batch_normalization_2": ["gamma", "beta", "moving_mean", "moving_variance"],
    "dense": ["kernel", "bias"],
    "dense_1": ["kernel", "bias"],
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def verify_layer_config_parity(src_h5_path, dst_model):
    """Assert source HDF5 layer hyperparameters match reconstructed TF 2.20 model."""
    with h5py.File(src_h5_path, "r") as f:
        src_cfg = json.loads(f.attrs["model_config"])
        src_layers = src_cfg["config"]["layers"]
        src_meta = {
            "keras_version": str(f.attrs.get("keras_version", "")),
            "backend": str(f.attrs.get("backend", "")),
        }

    # Include InputLayer parity check
    dst_layers_by_name = {lyr.name: lyr for lyr in dst_model.layers}
    checked = []
    for sl in src_layers:
        cls_name = sl["class_name"]
        cfg = sl["config"]
        name = cfg["name"]
        if cls_name == "InputLayer":
            assert list(dst_model.input_shape) == [None, 48, 48, 1], f"Input shape mismatch: {dst_model.input_shape}"
            checked.append({"name": name, "class": cls_name, "verified": True})
            continue
        assert name in dst_layers_by_name, f"Missing layer in reconstructed model: {name}"
        dlyr = dst_layers_by_name[name]
        dcfg = dlyr.get_config()
        if cls_name == "Conv2D":
            for key in ("filters", "kernel_size", "strides", "padding", "activation", "use_bias"):
                assert tuple(dcfg[key]) if isinstance(dcfg[key], (list, tuple)) else dcfg[key] == (
                    tuple(cfg[key]) if isinstance(cfg[key], (list, tuple)) else cfg[key]
                ), f"Conv2D {name}.{key} mismatch: {dcfg[key]} vs {cfg[key]}"
        elif cls_name == "BatchNormalization":
            for key in ("axis", "momentum", "epsilon", "center", "scale"):
                assert dcfg[key] == cfg[key], f"BN {name}.{key} mismatch: {dcfg[key]} vs {cfg[key]}"
        elif cls_name == "MaxPooling2D":
            for key in ("pool_size", "strides", "padding"):
                assert tuple(dcfg[key]) == tuple(cfg[key]), f"Pool {name}.{key} mismatch: {dcfg[key]} vs {cfg[key]}"
        elif cls_name == "Dense":
            for key in ("units", "activation", "use_bias"):
                assert dcfg[key] == cfg[key], f"Dense {name}.{key} mismatch: {dcfg[key]} vs {cfg[key]}"
        elif cls_name == "Dropout":
            assert dcfg["rate"] == cfg["rate"], f"Dropout {name}.rate mismatch: {dcfg['rate']} vs {cfg['rate']}"
        checked.append({"name": name, "class": cls_name, "verified": True})
    return src_meta, checked


def load_weights_from_h5(src_h5_path, model):
    """Read all 22 float32 weight tensors directly from HDF5 and assign by exact layer name."""
    layers_by_name = {lyr.name: lyr for lyr in model.layers}
    src_tensors = {}
    with h5py.File(src_h5_path, "r") as f:
        mw = f["model_weights"]
        for lyr_name, var_names in LAYER_VAR_ORDER.items():
            assert lyr_name in layers_by_name, f"Layer missing: {lyr_name}"
            tensors = []
            for var_name in var_names:
                ds_path = f"{lyr_name}/{MODEL_GROUP_NAME}/{lyr_name}/{var_name}"
                assert ds_path in mw, f"Dataset missing in source H5: {ds_path}"
                arr = np.array(mw[ds_path])
                assert arr.dtype == np.float32, f"Unexpected dtype for {ds_path}: {arr.dtype}"
                assert np.all(np.isfinite(arr)), f"Non-finite values in {ds_path}"
                tensors.append(arr)
                src_tensors[f"{lyr_name}/{var_name}"] = arr
            expected_shapes = [w.shape for w in layers_by_name[lyr_name].get_weights()]
            actual_shapes = [t.shape for t in tensors]
            assert expected_shapes == actual_shapes, (
                f"Shape mismatch on {lyr_name}: expected {expected_shapes}, got {actual_shapes}"
            )
            layers_by_name[lyr_name].set_weights(tensors)
    assert len(src_tensors) == 22, f"Expected 22 tensors, loaded {len(src_tensors)}"
    return src_tensors


def read_h5_weights_flat(h5_path):
    """Read all 22 tensors from either Keras 3.15 or Keras 3.11 HDF5 into canonical dict."""
    out = {}
    with h5py.File(h5_path, "r") as f:
        mw = f["model_weights"]
        for lyr_name, var_names in LAYER_VAR_ORDER.items():
            for var_name in var_names:
                # Try canonical nested path first, then fall back to scanning layer group
                p1 = f"{lyr_name}/{MODEL_GROUP_NAME}/{lyr_name}/{var_name}"
                if p1 in mw:
                    out[f"{lyr_name}/{var_name}"] = np.array(mw[p1])
                    continue
                found = None
                def _find(subname, obj):
                    nonlocal found
                    if isinstance(obj, h5py.Dataset) and subname.split("/")[-1] == var_name:
                        found = np.array(obj)
                mw[lyr_name].visititems(_find)
                assert found is not None, f"Could not find {lyr_name}/{var_name} in {h5_path}"
                out[f"{lyr_name}/{var_name}"] = found
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref-preds", type=str, default=None, help="Optional TF 2.22 .npy preds on first 256 val_dedup images.")
    args = parser.parse_args()

    tf.config.set_visible_devices([], "GPU")
    os.makedirs(OUT_DIR, exist_ok=True)

    # 1. Pre-conversion integrity hashes
    pre_hashes = {
        "source_e3": sha256_file(SRC_H5),
        "prod_ml": sha256_file(PROD_MODELS[0]),
        "prod_backend": sha256_file(PROD_MODELS[1]),
    }
    print("PRE-CONVERSION SHA-256:")
    for k, v in pre_hashes.items():
        print(f"  {k:14s}: {v}")

    # 2. Build exact TF 2.20.0 / Keras 3.11.3 architecture & verify config parity
    model = re_exp.build_baseline_architecture()
    src_meta, config_checks = verify_layer_config_parity(SRC_H5, model)
    assert model.count_params() == 356743, f"Unexpected param count: {model.count_params()}"
    trainable_params = int(sum(np.prod(w.shape) for w in model.trainable_weights))
    nontrainable_params = int(sum(np.prod(w.shape) for w in model.non_trainable_weights))
    print(f"\nARCHITECTURE VERIFIED: {model.count_params():,} params (trainable={trainable_params:,}, non-trainable={nontrainable_params:,})")
    print(f"Source HDF5 meta: {src_meta}")

    # 3. Transfer all 22 float32 tensors directly via h5py
    src_tensors = load_weights_from_h5(SRC_H5, model)
    print(f"TRANSFERRED: {len(src_tensors)}/22 float32 tensors (all finite, shapes exact)")

    # 4. Save converted model ONLY to ml/experiments/converted/best_emotion_model_e3_tf220.h5
    model.save(DST_H5, include_optimizer=False)
    dst_size = os.path.getsize(DST_H5)
    print(f"SAVED: {DST_H5} ({dst_size:,} bytes, include_optimizer=False)")

    # 5. Reload via exact production call (tensorflow.keras.models.load_model)
    t_load0 = time.perf_counter()
    reloaded = load_model(DST_H5)
    load_time_s = round(time.perf_counter() - t_load0, 3)
    assert reloaded.input_shape == (None, 48, 48, 1)
    assert reloaded.output_shape == (None, 7)
    assert reloaded.count_params() == 356743
    print(f"RELOADED via load_model() in {load_time_s:.3f}s | in={reloaded.input_shape} out={reloaded.output_shape}")

    # 6. Bit-exact weight verification across all 22 tensors (saved DST_H5 vs SRC_H5)
    dst_tensors = read_h5_weights_flat(DST_H5)
    assert len(dst_tensors) == 22
    weight_checks = []
    all_exact = True
    global_max_diff = 0.0
    for key in sorted(src_tensors.keys()):
        a = src_tensors[key]
        b = dst_tensors[key]
        same_shape = a.shape == b.shape
        same_dtype = a.dtype == b.dtype
        exact = bool(np.array_equal(a, b))
        max_diff = float(np.max(np.abs(a - b)))
        global_max_diff = max(global_max_diff, max_diff)
        all_exact = all_exact and same_shape and same_dtype and exact
        weight_checks.append({
            "tensor": key,
            "shape": list(a.shape),
            "dtype": str(a.dtype),
            "exact": exact,
            "max_abs_diff": max_diff,
        })
    assert all_exact, "Weight mismatch detected!"
    print(f"WEIGHT CHECK: 22/22 tensors bit-exact (global max_abs_diff={global_max_diff})")

    # 7. Validation checks (train/val NPZ ONLY — zero test data ever loaded!)
    _, _, X_val, y_val, dedup_mask, dedup_info = re_exp.load_train_val_only(GRAY_NPZ)
    val_full = re_exp.compute_metrics(reloaded, X_val, y_val)
    val_dedup = re_exp.compute_metrics(reloaded, X_val[dedup_mask], y_val[dedup_mask])

    # Output probability sanity check & save first 256 val_dedup predictions for optional Colab diff
    probs_256 = reloaded.predict(X_val[dedup_mask][:256], batch_size=128, verbose=0)
    assert probs_256.shape == (256, 7)
    assert np.all(np.isfinite(probs_256))
    assert np.all((probs_256 >= 0.0) & (probs_256 <= 1.0))
    row_sum_err = float(np.max(np.abs(probs_256.sum(axis=1) - 1.0)))
    assert row_sum_err < 1e-5, f"Softmax sum error too high: {row_sum_err}"
    np.save(PREDS_256_NPY, probs_256)

    # Compare against recorded TF 2.22.0 Colab metrics in e3_metrics.json
    with open(E3_METRICS_JSON, "r", encoding="utf-8") as fh:
        ref = json.load(fh)

    cm_diff_full = int(np.sum(np.abs(np.array(val_full["confusion_matrix"]) - np.array(ref["val_full"]["confusion_matrix"]))))
    cm_diff_dedup = int(np.sum(np.abs(np.array(val_dedup["confusion_matrix"]) - np.array(ref["val_dedup"]["confusion_matrix"]))))

    print("\nVALIDATION EQUIVALENCE vs. COLAB TF 2.22.0 (e3_metrics.json):")
    print(
        f"  val_full : acc={val_full['accuracy']*100:.2f}% (ref {ref['val_full']['accuracy']*100:.2f}%) | "
        f"CE={val_full['loss_unsmoothed_ce']:.4f} (ref {ref['val_full']['loss_unsmoothed_ce']:.4f}) | "
        f"macro_f1={val_full['macro_f1']:.4f} (ref {ref['val_full']['macro_f1']:.4f}) | "
        f"CM L1 diff={cm_diff_full}"
    )
    print(
        f"  val_dedup: acc={val_dedup['accuracy']*100:.2f}% (ref {ref['val_dedup']['accuracy']*100:.2f}%) | "
        f"CE={val_dedup['loss_unsmoothed_ce']:.4f} (ref {ref['val_dedup']['loss_unsmoothed_ce']:.4f}) | "
        f"macro_f1={val_dedup['macro_f1']:.4f} (ref {ref['val_dedup']['macro_f1']:.4f}) | "
        f"CM L1 diff={cm_diff_dedup}"
    )
    print(f"  softmax max |sum - 1.0| = {row_sum_err:.2e}")

    # Optional direct per-sample probability comparison against TF 2.22.0 .npy file
    direct_diff = None
    if args.ref_preds and os.path.exists(args.ref_preds):
        ref_probs = np.load(args.ref_preds)
        assert ref_probs.shape == probs_256.shape, f"Shape mismatch: {ref_probs.shape} vs {probs_256.shape}"
        abs_diff = np.abs(ref_probs - probs_256)
        argmax_mismatch = int(np.sum(np.argmax(ref_probs, axis=1) != np.argmax(probs_256, axis=1)))
        direct_diff = {
            "ref_file": args.ref_preds,
            "n_samples": int(len(probs_256)),
            "max_abs_diff": float(np.max(abs_diff)),
            "mean_abs_diff": float(np.mean(abs_diff)),
            "argmax_mismatches": argmax_mismatch,
        }
        print(f"DIRECT TF 2.22 vs 2.20 DIFF: {direct_diff}")

    # 8. Warm single-image latency on local CPU (20 runs after warmup)
    sample = X_val[:1]
    _ = reloaded.predict(sample, verbose=0)
    lats = []
    for _ in range(20):
        ts = time.perf_counter()
        _ = reloaded.predict(sample, verbose=0)
        lats.append((time.perf_counter() - ts) * 1000.0)
    cur_rss, peak_rss = re_exp.get_process_memory_mb()

    # 9. Post-conversion integrity hashes (must be 100% identical!)
    post_hashes = {
        "source_e3": sha256_file(SRC_H5),
        "prod_ml": sha256_file(PROD_MODELS[0]),
        "prod_backend": sha256_file(PROD_MODELS[1]),
    }
    assert pre_hashes == post_hashes, f"INTEGRITY FAILURE! {pre_hashes} != {post_hashes}"
    dst_sha = sha256_file(DST_H5)
    print(f"\nPOST-CONVERSION INTEGRITY: ALL SOURCE & PRODUCTION HASHES UNCHANGED")
    print(f"  converted_e3_tf220 SHA-256: {dst_sha}")

    report = {
        "conversion": {
            "source_path": SRC_H5,
            "source_sha256": pre_hashes["source_e3"],
            "source_size_bytes": os.path.getsize(SRC_H5),
            "source_meta": src_meta,
            "target_path": DST_H5,
            "target_sha256": dst_sha,
            "target_size_bytes": dst_size,
            "target_tf_version": tf.__version__,
            "include_optimizer": False,
            "params_total": 356743,
            "params_trainable": trainable_params,
            "params_non_trainable": nontrainable_params,
            "input_shape": [None, 48, 48, 1],
            "output_shape": [None, 7],
            "labels": re_exp.EMOTIONS,
            "layers_config_checked": config_checks,
            "tensors_verified": 22,
            "all_tensors_bit_exact": all_exact,
            "global_weight_max_abs_diff": global_max_diff,
            "weight_checks": weight_checks,
            "softmax_max_sum_err": row_sum_err,
        },
        "integrity_hashes_before_after_match": True,
        "production_models_sha256": {
            PROD_MODELS[0]: post_hashes["prod_ml"],
            PROD_MODELS[1]: post_hashes["prod_backend"],
        },
        "validation_equivalence": {
            "dedup_info": dedup_info,
            "cm_l1_diff_full_vs_tf222": cm_diff_full,
            "cm_l1_diff_dedup_vs_tf222": cm_diff_dedup,
            "val_full_tf220": val_full,
            "val_full_tf222_ref": {
                "accuracy": ref["val_full"]["accuracy"],
                "loss_unsmoothed_ce": ref["val_full"]["loss_unsmoothed_ce"],
                "macro_f1": ref["val_full"]["macro_f1"],
            },
            "val_dedup_tf220": val_dedup,
            "val_dedup_tf222_ref": {
                "accuracy": ref["val_dedup"]["accuracy"],
                "loss_unsmoothed_ce": ref["val_dedup"]["loss_unsmoothed_ce"],
                "macro_f1": ref["val_dedup"]["macro_f1"],
            },
            "direct_256_sample_diff": direct_diff,
            "tf220_256_sample_preds_path": PREDS_256_NPY,
        },
        "benchmark_conversion_process": {
            "load_time_s": load_time_s,
            "warm_latency_ms_avg_20": round(float(np.mean(lats)), 2),
            "warm_latency_ms_min": round(float(np.min(lats)), 2),
            "warm_latency_ms_max": round(float(np.max(lats)), 2),
            "rss_mb_end": cur_rss,
            "peak_rss_mb_with_val_dataset": peak_rss,
        },
    }

    with open(REPORT_JSON, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print(f"REPORT SAVED: {REPORT_JSON}")


if __name__ == "__main__":
    main()

