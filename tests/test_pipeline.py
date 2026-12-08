import numpy as np
import json

from aquasat.indices import compute_indices, water_mask
from aquasat.detection import detect, otsu_threshold, otsu_separability
from aquasat.model import feature_matrix, fit_evaluate, weak_labels, load_hand_labels


def bands(shape=(8, 8)):
    return {k: np.full(shape, v, dtype=np.float32) for k, v in {
        "B02": .04, "B03": .08, "B04": .06, "B05": .07, "B06": .08,
        "B07": .09, "B08": .05, "B8A": .06, "B11": .02, "B12": .01}.items()}


def test_index_formulas():
    b = bands()
    ix = compute_indices(b)
    assert np.isclose(ix["MNDWI"][0, 0], (.08 - .02) / (.08 + .02))
    assert np.isclose(ix["NDVI"][0, 0], (.05 - .06) / (.05 + .06))
    assert np.isclose(ix["NDTI"][0, 0], (.06 - .08) / (.06 + .08))
    assert set(ix) == {"MNDWI", "NDVI", "FAI", "FDI", "NDCI", "NDTI"}


def test_otsu_separates_bimodal_histogram():
    values = np.r_[np.linspace(0, .1, 500), np.linspace(.8, 1, 500)]
    threshold = otsu_threshold(values)
    assert .1 < threshold < .8
    assert otsu_separability(values) >= .95


def test_bimodality_guard_falls_back_for_homogeneous_water():
    water = np.ones((12, 12), dtype=bool)
    ix = {"FAI": np.full(water.shape, .03), "FDI": np.full(water.shape, .01)}
    result = detect(ix, water, min_pixels=1)
    assert result["otsu_accepted"] is False
    assert result["adaptive_path"] == "FAI fallback (0.02)"
    assert result["otsu"].all()


def test_bimodality_guard_uses_otsu_when_water_signal_is_separable():
    water = np.ones((20, 50), dtype=bool)
    values = np.r_[np.full(500, .01), np.full(500, .20)].reshape(water.shape)
    result = detect({"FAI": values, "FDI": np.zeros_like(values)}, water, min_pixels=1)
    assert result["otsu_accepted"] is True
    assert result["adaptive_path"] == "otsu"
    assert result["otsu"].sum() == 500


def test_hand_label_loader_defaults_to_independent_test(tmp_path):
    (tmp_path / "labels.json").write_text(json.dumps({"labels": [{"scene_id": "S1", "row": 1,
        "col": 2, "class": "Open water"}]}))
    labels = load_hand_labels(tmp_path)
    assert labels == [{"scene_id": "S1", "row": 1, "col": 2, "class": "Open water", "class_id": 0, "split": "test"}]


def test_water_mask_uses_mndwi_and_scl():
    ix = {"MNDWI": np.array([[.5, -.4], [.2, .1]]), "NDVI": np.array([[0., 0.], [.6, .1]])}
    mask = water_mask(ix, np.array([[6, 6], [4, 9]]))
    assert mask.tolist() == [[True, False], [True, False]]


def test_baseline_and_otsu_on_clean_lake():
    b = bands((30, 30))
    # A clean, homogeneous lake has no floating-signal patches; top-15% still marks pixels.
    ix = compute_indices(b)
    water = np.ones((30, 30), dtype=bool)
    result = detect(ix, water, min_pixels=1)
    assert result["baseline"].sum() > 0
    assert result["otsu"].sum() == 0


def test_random_forest_pipeline_shapes():
    rng = np.random.default_rng(9)
    samples = []
    for lake in ["A", "B"]:
        b = bands((20, 20))
        b["B08"] = rng.uniform(.01, .5, (20, 20)).astype(np.float32)
        b["B04"] = rng.uniform(.01, .3, (20, 20)).astype(np.float32)
        ix = compute_indices(b)
        water = np.ones((20, 20), dtype=bool)
        x = feature_matrix(b, ix)
        y = weak_labels(b, ix, water)
        assert x.shape == (20, 20, 16)
        assert y.shape == (20, 20)
        samples.append((lake, x, y))
    model, metrics = fit_evaluate(samples)
    assert model.n_features_in_ == 16
    assert metrics["holdout_lake"] == "B"
    assert len(metrics["confusion_matrix"]) == 5
    assert 0 <= metrics["macro_f1"] <= 1
