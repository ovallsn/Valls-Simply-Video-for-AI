"""Optional, offline DirectML OCR worker for English text."""
from __future__ import annotations

import ctypes as ct
import json
import sys
import uuid
from pathlib import Path


def nvidia_adapter() -> int | None:
    # DirectML device IDs follow the DXGI adapter order, not the CUDA order.
    class Adapter(ct.Structure):
        _fields_ = [("name", ct.c_wchar * 128), ("vendor", ct.c_uint), ("padding", ct.c_byte * 128)]

    def method(obj, index, result, *args):
        table = ct.cast(obj, ct.POINTER(ct.POINTER(ct.c_void_p))).contents
        return ct.WINFUNCTYPE(result, ct.c_void_p, *args)(table[index])

    factory = ct.c_void_p()
    iid = uuid.UUID("770aae78-f26f-4dba-a829-253c83d1b387").bytes_le
    if ct.windll.dxgi.CreateDXGIFactory1(iid, ct.byref(factory)) != 0:
        return None
    try:
        for index in range(16):
            adapter = ct.c_void_p()
            enum = method(factory, 12, ct.c_long, ct.c_uint, ct.POINTER(ct.c_void_p))
            if enum(factory, index, ct.byref(adapter)) != 0:
                break
            try:
                desc = Adapter()
                get_desc = method(adapter, 10, ct.c_long, ct.POINTER(Adapter))
                if get_desc(adapter, ct.byref(desc)) == 0 and desc.vendor == 0x10DE:
                    return index
            finally:
                method(adapter, 2, ct.c_ulong)(adapter)
    finally:
        method(factory, 2, ct.c_ulong)(factory)
    return None


def recognize_files(folder: Path, paths: list[str]) -> list[list[dict]]:
    import cv2
    import numpy as np
    import onnxruntime as ort
    from rapidocr import RapidOCR

    device = nvidia_adapter()
    if device is None or "DmlExecutionProvider" not in ort.get_available_providers():
        raise RuntimeError("DirectML")
    detector = folder / "ch_PP-OCRv4_det_infer.onnx"
    recognizer = folder / "en_PP-OCRv4_rec_infer.onnx"
    classifier = folder / "ch_ppocr_mobile_v2.0_cls_infer.onnx"
    if not all(p.is_file() for p in (detector, recognizer, classifier)):
        raise FileNotFoundError(folder)
    engine = RapidOCR(params={"Global.use_cls": False, "Global.log_level": "error",
                              "Det.model_path": str(detector), "Rec.model_path": str(recognizer),
                              "Cls.model_path": str(classifier), "EngineConfig.onnxruntime.intra_op_num_threads": 4})
    for target, model in ((engine.text_det, detector), (engine.text_rec, recognizer)):
        opts = ort.SessionOptions()
        opts.enable_mem_pattern = False
        opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        opts.intra_op_num_threads = 4
        opts.log_severity_level = 3
        session = ort.InferenceSession(str(model), sess_options=opts,
                                       providers=[("DmlExecutionProvider", {"device_id": device}), "CPUExecutionProvider"])
        if session.get_providers()[0] != "DmlExecutionProvider":
            raise RuntimeError("DirectML")
        target.session.session = session
    results = []
    for path in paths:
        image = cv2.imdecode(np.fromfile(path, dtype="uint8"), cv2.IMREAD_COLOR)
        if image is None:
            raise OSError(path)
        height, width = image.shape[:2]
        result = engine(image, use_cls=False)
        lines = []
        if result.boxes is not None:
            for value, score, box in zip(result.txts, result.scores, result.boxes):
                if score < .68 or sum(c.isalnum() for c in value) < 2:
                    continue
                x, y = box.min(axis=0)
                right, bottom = box.max(axis=0)
                lines.append({"text": value, "confidence": float(score) * 100,
                              "box": [float(x / width), float(y / height),
                                      float((right - x) / width), float((bottom - y) / height)]})
        results.append(lines)
    return results


def main():
    request = Path(sys.argv[-1])
    payload = json.loads(request.read_text("utf8"))
    results = recognize_files(Path(payload["models"]), payload["images"])
    with request.with_suffix(".out").open("x", encoding="utf8") as output:
        json.dump(results, output, ensure_ascii=False)


if __name__ == "__main__":
    main()
