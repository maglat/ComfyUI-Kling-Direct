"""CPU-only reference-image preparation shared by Kling Image and Video 4.0.

ComfyUI image inputs are RGB/RGBA float tensors in [B,H,W,C].
Kling's 4.0 image requirements are at least 300x300 pixels and a
width-to-height ratio between 2:5 and 5:2.
"""

from __future__ import annotations

import math
from typing import Any

import torch
import torch.nn.functional as F


_MIN_DIM = 300
_MAX_LONG_EDGE = 4096  # Plugin safety default, not a Kling API limit.
_MIN_RATIO = 0.4
_MAX_RATIO = 2.5


def _resize(frame: torch.Tensor, height: int, width: int) -> torch.Tensor:
    return F.interpolate(
        frame.permute(2, 0, 1).unsqueeze(0),
        size=(height, width),
        mode="bilinear", align_corners=False, antialias=True,
    )[0].permute(1, 2, 0).contiguous()


def _pad_ratio(frame: torch.Tensor) -> torch.Tensor:
    height, width = frame.shape[:2]
    target_w = max(width, math.ceil(height * _MIN_RATIO))
    target_h = max(height, math.ceil(width / _MAX_RATIO))
    if target_w == width and target_h == height:
        return frame
    dw, dh = target_w - width, target_h - height
    return F.pad(
        frame.permute(2, 0, 1).unsqueeze(0),
        (dw // 2, dw - dw // 2, dh // 2, dh - dh // 2),
        mode="replicate",
    )[0].permute(1, 2, 0).contiguous()


def prepare_kling4_image(image: Any, label: str) -> torch.Tensor:
    """Return a compliant 1-frame ComfyUI IMAGE [1,H,W,C] without cropping.

    - No changes to valid reference images smaller than 4096px.
    - Small images are upscaled; extreme ratios are padded at the edges.
    - Huge images are downscaled to avoid excessive payload sizes.
    - Absent slots (None) must be filtered by the caller, never passed here.
    """
    if not isinstance(image, torch.Tensor):
        raise ValueError(f"{label}: expected a ComfyUI IMAGE tensor, got {type(image).__name__}.")
    if image.ndim == 4:
        if image.shape[0] == 0:
            raise ValueError(f"{label}: empty image batch; select an actual reference image.")
        if image.shape[0] > 1:
            print(f"[KLING 4.0] {label}: input has {image.shape[0]} frames; using the first frame.")
        frame = image[0]
    elif image.ndim == 3:
        frame = image
    else:
        raise ValueError(f"{label}: expected IMAGE [H,W,C] or [B,H,W,C], got {tuple(image.shape)}.")
    if frame.ndim != 3 or frame.shape[-1] not in (3, 4):
        raise ValueError(f"{label}: expected RGB/RGBA image, got {tuple(frame.shape)}.")

    height, width = int(frame.shape[0]), int(frame.shape[1])
    if height <= 8 or width <= 8:
        raise ValueError(
            f"{label}: received a {width}x{height}px placeholder or invalid image. "
            "Load a real image or disconnect this optional input."
        )
    original = (width, height)
    frame = frame.detach().to(device="cpu", dtype=torch.float32).clamp(0, 1)
    if not torch.isfinite(frame).all():
        raise ValueError(f"{label}: contains non-finite pixel values.")

    if max(height, width) > _MAX_LONG_EDGE:
        scale = _MAX_LONG_EDGE / max(height, width)
        height, width = max(1, round(height * scale)), max(1, round(width * scale))
        frame = _resize(frame, height, width)

    frame = _pad_ratio(frame)
    height, width = frame.shape[:2]
    if min(height, width) < _MIN_DIM:
        scale = _MIN_DIM / min(height, width)
        height, width = math.ceil(height * scale), math.ceil(width * scale)
        frame = _resize(frame, height, width)
        frame = _pad_ratio(frame)  # Protect against rounding at ratio boundary.

    height, width = frame.shape[:2]
    if min(width, height) < _MIN_DIM or not _MIN_RATIO <= width / height <= _MAX_RATIO:
        raise ValueError(f"{label}: couldn't prepare {original[0]}x{original[1]}px for Kling 4.0.")
    if (width, height) != original:
        print(
            f"[KLING 4.0] {label}: automatically prepared "
            f"{original[0]}x{original[1]}px -> {width}x{height}px "
            "(preserved image content; padded when necessary)."
        )
    return frame.unsqueeze(0)
