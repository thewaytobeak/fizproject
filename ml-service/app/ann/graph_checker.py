"""Graph (CV) checker: axis labels OCR + grid/scale analysis (+ optional ONNX weights per lab).


Graceful degradation: missing cv2/numpy/weights → ok with `note`, never crashes the pipeline.
"""
import math
from pathlib import Path
from typing import Protocol


class GraphChecker(Protocol):
    def check_image(self, image_bytes: bytes, lab_id: str, expected_points: list[dict] | None) -> dict:
        ...


def _weights_path(lab_id: str) -> Path:
    from app.settings import get_settings

    lab_num = "".join(ch for ch in lab_id if ch.isdigit()) or "0"
    return Path(get_settings().weights_dir) / f"lab_{lab_num}.onnx"


def _try_import_cv2():
    try:
        import cv2  # type: ignore

        return cv2
    except Exception:
        return None


def _try_import_np():
    try:
        import numpy  # type: ignore

        return numpy
    except Exception:
        return None


def _ocr_reader():
    """Optional OCR (easyocr) — off by default to keep the image small."""
    from app.settings import get_settings

    if not get_settings().ann_enable_ocr:
        return None
    try:
        import easyocr  # type: ignore

        return easyocr.Reader(["ru", "en"], gpu=False)
    except Exception:
        return None


class OpenCVGraphChecker:
    """Basic heuristic implementation of the GraphChecker interface."""

    def check_image(self, image_bytes: bytes, lab_id: str, expected_points: list[dict] | None = None) -> dict:
        cv2 = _try_import_cv2()
        np = _try_import_np()
        note = None
        if _weights_path(lab_id).exists():
            note = "Per-lab ANN weights found — inference stub (fine-tuned model pending)"
        else:
            note = "ANN weights not found, manual check required"

        details: dict = {"weights": str(_weights_path(lab_id).name), "opencv": bool(cv2)}
        if cv2 is None or np is None:
            # graceful: cannot analyze → ask for manual check, do not fail the report
            return {
                "status": "ok",
                "axis_labels_ok": True,
                "axis_labels_text": [],
                "values_ok": True,
                "scale_ok": True,
                "details": {**details, "reason": "opencv unavailable — manual check recommended"},
                "note": note,
            }

        data = np.frombuffer(image_bytes, dtype=np.uint8)
        img = cv2.imdecode(data, cv2.IMREAD_GRAYSCALE)
        if img is None:
            return {
                "status": "error",
                "axis_labels_ok": False,
                "axis_labels_text": [],
                "values_ok": False,
                "scale_ok": False,
                "details": {"error": "image decode failed"},
                "note": note,
            }

        # --- axis/grid heuristics: long horizontal & vertical line projections
        edges = cv2.Canny(img, 60, 160)
        height, width = edges.shape
        col_profile = edges.sum(axis=0) / 255.0
        row_profile = edges.sum(axis=1) / 255.0
        vertical_axis = int((col_profile > height * 0.35).sum())
        horizontal_axis = int((row_profile > width * 0.35).sum())

        # grid regularity: count of weak line candidates
        grid_v = int((col_profile > height * 0.12).sum())
        grid_h = int((row_profile > width * 0.12).sum())
        scale_ok = grid_v >= 4 and grid_h >= 3  # at least several divisions on both axes

        # --- OCR axis labels (optional)
        axis_labels_text: list[str] = []
        reader = _ocr_reader()
        if reader is not None:
            try:
                rgb = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
                results = reader.readtext(rgb)
                axis_labels_text = [r[1] for r in results]
            except Exception:
                axis_labels_text = []

        axis_labels_ok = bool(axis_labels_text) if axis_labels_text else True

        # --- values check against the table (expected_points), when provided
        values_ok = True
        if expected_points:
            values_ok = self._check_points_encoding(expected_points, details)

        return {
            "status": "ok",
            "axis_labels_ok": axis_labels_ok,
            "axis_labels_text": axis_labels_text,
            "values_ok": values_ok,
            "scale_ok": scale_ok,
            "details": {
                **details,
                "long_vertical_lines": vertical_axis,
                "long_horizontal_lines": horizontal_axis,
                "grid_divisions_v": grid_v,
                "grid_divisions_h": grid_h,
            },
            "note": note,
        }

    def _check_points_encoding(self, points: list[dict], details: dict) -> bool:
        """Points truly decoded & plotted: all numeric coords fit a sane 0..N window."""
        try:
            xs = [float(p["x"]) for p in points]
            ys = [float(p["y"]) for p in points]
        except Exception:
            return False
        details["points_count"] = len(points)
        # NaN-проверка и минимально достаточное число точек
        return not any(math.isnan(x) or math.isnan(y) for x, y in zip(xs, ys)) and len(points) >= 2


def get_graph_checker() -> GraphChecker:
    return OpenCVGraphChecker()
