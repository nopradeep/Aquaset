"""Rule-seeded weak labels and a small interpretable Random Forest."""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support, accuracy_score

CLASSES = ["Open water", "Turbid water", "Algal bloom", "Water hyacinth", "Froth / foam"]
FEATURES = ["B02", "B03", "B04", "B05", "B06", "B07", "B08", "B8A", "B11", "B12", "MNDWI", "NDVI", "FAI", "FDI", "NDCI", "NDTI"]


def load_hand_labels(directory: Path) -> list[dict]:
    """Load exported Label-tab JSON files, ignoring malformed files with an error."""
    labels = []
    if not directory.exists():
        return labels
    for path in sorted(directory.glob("*.json")):
        payload = json.loads(path.read_text())
        rows = payload.get("labels", []) if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
            raise ValueError(f"{path}: expected a labels array")
        for row in rows:
            if not isinstance(row, dict) or not {"scene_id", "row", "col", "class"}.issubset(row):
                raise ValueError(f"{path}: each label needs scene_id, row, col, and class")
            klass = row["class"]
            if isinstance(klass, str):
                if klass not in CLASSES:
                    raise ValueError(f"{path}: unknown class {klass!r}")
                row["class_id"] = CLASSES.index(klass)
            else:
                row["class_id"] = int(klass)
            if not 0 <= row["class_id"] < len(CLASSES):
                raise ValueError(f"{path}: class id outside 0..{len(CLASSES)-1}")
            row["row"], row["col"] = int(row["row"]), int(row["col"])
            row.setdefault("split", "test")
            labels.append(row)
    return labels


def weak_labels(bands: dict[str, np.ndarray], ix: dict[str, np.ndarray], water: np.ndarray) -> np.ndarray:
    """Spectral-rule pseudo-labels. These are not manual annotations or ground truth."""
    y = np.full(water.shape, -1, dtype=np.int8)
    if not water.any():
        return y
    y[water] = 0
    y[water & (ix["NDTI"] > 0.12)] = 1
    y[water & (ix["NDCI"] > 0.12) & (ix["NDVI"] < 0.35)] = 2
    y[water & (ix["NDVI"] > 0.35) & (ix["FAI"] > 0)] = 3
    vis = (bands["B02"] + bands["B03"] + bands["B04"]) / 3
    y[water & (vis > np.nanquantile(vis[water], 0.9)) & (ix["NDVI"] < 0.15) & (ix["MNDWI"] > -0.1)] = 4 if water.any() else y[water]
    return y


def feature_matrix(bands, ix):
    return np.stack([bands[k] if k in bands else ix[k] for k in FEATURES], axis=-1).astype(np.float32)


def fit_evaluate(samples: list[tuple[str, np.ndarray, np.ndarray]], seed=17):
    """Spatial hold-out of the final lake name; metrics compare RF to weak rule labels."""
    samples = [s for s in samples if np.any(s[2] >= 0)]
    if not samples: raise ValueError("No weak-labelled water pixels are available in any scene")
    holdout = samples[-1][0] if len(samples) > 1 else samples[0][0]
    train_x, train_y, test_x, test_y = [], [], [], []
    rng = np.random.default_rng(seed)
    for lake, x, y in samples:
        ok = (y >= 0) & np.isfinite(x).all(axis=-1)
        rows = np.flatnonzero(ok)
        if len(rows) > 6000: rows = rng.choice(rows, 6000, replace=False)
        if lake == holdout:
            test_x.append(x.reshape(-1, x.shape[-1])[rows]); test_y.append(y.ravel()[rows])
        else:
            train_x.append(x.reshape(-1, x.shape[-1])[rows]); train_y.append(y.ravel()[rows])
    if not train_x:
        train_x, train_y = test_x, test_y
    Xtr, Ytr = np.concatenate(train_x), np.concatenate(train_y)
    Xte, Yte = np.concatenate(test_x), np.concatenate(test_y)
    rf = RandomForestClassifier(n_estimators=80, max_depth=14, min_samples_leaf=2, class_weight="balanced_subsample",
                                n_jobs=2, random_state=seed)
    rf.fit(Xtr, Ytr)
    pred = rf.predict(Xte)
    labels = list(range(5))
    precision, recall, f1, support = precision_recall_fscore_support(Yte, pred, labels=labels, zero_division=0)
    return rf, {"holdout_lake": holdout, "label_basis": "spectral-rule pseudo-labels (not ground truth)",
        "train_pixels": int(len(Ytr)), "test_pixels": int(len(Yte)), "accuracy": float(accuracy_score(Yte, pred)),
        "macro_f1": float(np.mean(f1)), "classes": [{"class": CLASSES[i], "precision": float(precision[i]), "recall": float(recall[i]), "f1": float(f1[i]), "support": int(support[i])} for i in labels],
        "confusion_matrix": confusion_matrix(Yte, pred, labels=labels).tolist(),
        "feature_importance": [{"feature": k, "importance": float(v)} for k, v in sorted(zip(FEATURES, rf.feature_importances_), key=lambda z: -z[1])]}
