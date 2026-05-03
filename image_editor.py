"""
Image processing utilities using Pillow.
Blur/mosaic, crop, save in multiple formats.
"""

import os
from pathlib import Path

from PIL import Image, ImageFilter


def apply_blur(image: Image.Image, region: tuple[int, int, int, int],
               block_size: int = 10) -> Image.Image:
    """
    Apply mosaic/pixelation blur to a rectangular region.
    region: (x, y, width, height) in pixel coords.
    Returns a new Image with the region pixelated.
    """
    x, y, w, h = region
    if w <= 0 or h <= 0:
        return image

    result = image.copy()
    box = (x, y, x + w, y + h)

    # Crop the region, downscale then upscale with NEAREST for mosaic effect
    cropped = result.crop(box)
    small_w = max(1, w // block_size)
    small_h = max(1, h // block_size)
    small = cropped.resize((small_w, small_h), Image.Resampling.NEAREST)
    pixelated = small.resize((w, h), Image.Resampling.NEAREST)

    result.paste(pixelated, (x, y))
    return result


def crop_image(image: Image.Image, region: tuple[int, int, int, int]) -> Image.Image:
    """
    Crop image to a rectangular region.
    region: (x, y, width, height).
    """
    x, y, w, h = region
    return image.crop((x, y, x + w, y + h))


def save_image(image: Image.Image, folder: str, filename: str,
               image_format: str = "png", quality: int = 95) -> str:
    """
    Save a PIL Image to disk.
    Returns the full file path.
    """
    Path(folder).mkdir(parents=True, exist_ok=True)
    path = os.path.join(folder, filename)

    save_kwargs = {}
    if image_format.lower() in ("jpg", "jpeg"):
        # JPEG doesn't support RGBA
        if image.mode == "RGBA":
            image = image.convert("RGB")
        save_kwargs["quality"] = quality
    elif image_format.lower() == "png":
        save_kwargs["compress_level"] = 6

    image.save(path, **save_kwargs)
    return path
