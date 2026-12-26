import base64
import io
from pathlib import Path
from typing import Any


class IndustrialDefectError(Exception):
    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class CheckpointNotFoundError(IndustrialDefectError):
    def __init__(self, message: str):
        super().__init__(message, status_code=503)


class InferenceDependencyError(IndustrialDefectError):
    def __init__(self, message: str):
        super().__init__(message, status_code=503)


class InvalidImageError(IndustrialDefectError):
    def __init__(self, message: str):
        super().__init__(message, status_code=400)


DEFAULT_CHECKPOINT_DIR = Path(__file__).resolve().parent / "checkpoints"
PREFERRED_CHECKPOINTS = (
    "mt_teacher_seed0.pt",
    "mt_student_seed0.pt",
    "supervised_seed0.pt",
)


def _import_runtime():
    try:
        import numpy as np
        import torch
        from PIL import Image
        from ml.industrial_defect.model import IMG_H, IMG_W, MIN_AREA, UNetPyTorch
    except ImportError as exc:
        raise InferenceDependencyError(
            "ML inference dependencies (torch, numpy, pillow) are not installed in this environment. "
            "Install ml/industrial_defect/requirements.txt to enable industrial defect inference."
        ) from exc
    return np, torch, Image, UNetPyTorch, IMG_W, IMG_H, MIN_AREA


def resolve_checkpoint_path(configured_path: str | None = None) -> Path | None:
    if configured_path:
        candidate = Path(configured_path)
        if candidate.is_file():
            return candidate
        return None

    if not DEFAULT_CHECKPOINT_DIR.is_dir():
        return None

    for name in PREFERRED_CHECKPOINTS:
        candidate = DEFAULT_CHECKPOINT_DIR / name
        if candidate.is_file():
            return candidate

    pt_files = sorted(DEFAULT_CHECKPOINT_DIR.glob("*.pt"))
    return pt_files[0] if pt_files else None


def check_inference_readiness(configured_path: str | None = None) -> dict[str, Any]:
    deps_ready = True
    deps_error = None
    try:
        _import_runtime()
    except InferenceDependencyError as exc:
        deps_ready = False
        deps_error = exc.message

    ckpt = resolve_checkpoint_path(configured_path)
    return {
        "available": bool(deps_ready and ckpt is not None),
        "dependencies_installed": deps_ready,
        "checkpoint_loaded": ckpt is not None,
        "checkpoint_name": ckpt.name if ckpt else None,
        "model_architecture": "UNetPyTorch (KolektorSDD2, 144x400)",
        "note": (
            deps_error
            if not deps_ready
            else (
                None
                if ckpt is not None
                else "No trained .pt checkpoint found in ml/industrial_defect/checkpoints/. "
                "Train the model with ml/industrial_defect/train.py or place a trained .pt checkpoint there."
            )
        ),
    }


def load_unet_checkpoint(checkpoint_path: Path, device: Any = None):
    _, torch, _, UNetPyTorch, _, _, _ = _import_runtime()
    if not checkpoint_path.is_file():
        raise CheckpointNotFoundError(
            f"Trained checkpoint not found at '{checkpoint_path}'."
        )

    target_device = device or torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = UNetPyTorch().to(target_device)

    try:
        raw = torch.load(checkpoint_path, map_location=target_device, weights_only=True)
    except TypeError:
        raw = torch.load(checkpoint_path, map_location=target_device)
    except Exception as exc:
        raise CheckpointNotFoundError(
            f"Failed to load checkpoint '{checkpoint_path.name}': {exc}"
        ) from exc

    state_dict = raw["state_dict"] if isinstance(raw, dict) and "state_dict" in raw else raw
    model.load_state_dict(state_dict)
    model.eval()
    return model, target_device


def _encode_png_base64(pil_image: Any) -> str:
    buf = io.BytesIO()
    pil_image.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def run_defect_segmentation(
    image_bytes: bytes,
    checkpoint_path: Path,
    threshold: float = 0.5,
) -> dict[str, Any]:
    np, torch, Image, _, img_w, img_h, min_area = _import_runtime()

    if not 0.05 <= threshold <= 0.95:
        raise InvalidImageError("Threshold must be between 0.05 and 0.95.")

    try:
        original = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except Exception as exc:
        raise InvalidImageError("Uploaded file is not a valid readable image.") from exc

    orig_w, orig_h = original.size

    # Match notebook preprocessing: resize to (IMG_W=144, IMG_H=400) and scale uint8 -> [0, 1]
    try:
        import cv2

        rgb_np = np.array(original)
        resized_np = cv2.resize(rgb_np, (img_w, img_h), interpolation=cv2.INTER_AREA)
    except ImportError:
        resized_np = np.array(original.resize((img_w, img_h), Image.Resampling.BILINEAR))

    tensor = (
        torch.from_numpy(resized_np.transpose(2, 0, 1))
        .unsqueeze(0)
        .float()
        .div(255.0)
    )

    model, device = load_unet_checkpoint(checkpoint_path)
    with torch.no_grad():
        logits = model(tensor.to(device))
        probs = torch.sigmoid(logits).squeeze(0).squeeze(0).cpu().numpy()

    binary_small = (probs > threshold).astype(np.uint8)
    defect_pixels = int(binary_small.sum())
    total_pixels = int(binary_small.size)
    defect_pct = round((defect_pixels / max(total_pixels, 1)) * 100.0, 3)
    max_prob = round(float(probs.max()), 4)
    defect_detected = defect_pixels >= min_area

    # Resize predicted binary mask back to original resolution for clean visual comparison
    mask_small_img = Image.fromarray((binary_small * 255).astype(np.uint8), mode="L")
    mask_full_img = mask_small_img.resize((orig_w, orig_h), Image.Resampling.NEAREST)

    # Create translucent red (#E9432E) defect overlay on top of original image
    orig_rgba = original.convert("RGBA")
    overlay_layer = Image.new("RGBA", (orig_w, orig_h), (233, 67, 46, 0))
    alpha_mask = Image.fromarray((np.array(mask_full_img) > 0).astype(np.uint8) * 165, mode="L")
    red_fill = Image.new("RGBA", (orig_w, orig_h), (233, 67, 46, 255))
    overlay_layer.paste(red_fill, (0, 0), alpha_mask)
    combined = Image.alpha_composite(orig_rgba, overlay_layer).convert("RGB")

    return {
        "defect_detected": defect_detected,
        "defect_pixel_count": defect_pixels,
        "total_pixels": total_pixels,
        "defect_area_percent": defect_pct,
        "max_probability": max_prob,
        "threshold": round(float(threshold), 2),
        "input_size": f"{img_w}x{img_h}",
        "original_size": f"{orig_w}x{orig_h}",
        "model_name": "UNetPyTorch (KolektorSDD2)",
        "checkpoint_name": checkpoint_path.name,
        "mask_image_base64": f"data:image/png;base64,{_encode_png_base64(mask_full_img)}",
        "overlay_image_base64": f"data:image/png;base64,{_encode_png_base64(combined)}",
        "disclaimer": (
            "Research Demo Only: This KolektorSDD2 industrial surface-defect model is trained "
            "for manufacturing surface inspection and must NOT be used for medical diagnosis."
        ),
    }
