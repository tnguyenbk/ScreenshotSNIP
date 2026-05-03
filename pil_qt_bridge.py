"""
Bridge between PIL Image and Qt QPixmap/QImage.
Replaces broken PIL.ImageQt for Pillow 11.x + PyQt5.
"""

from PIL import Image
from PyQt5.QtGui import QPixmap, QImage


def pil_to_qpixmap(image: Image.Image) -> QPixmap:
    """Convert a PIL Image to a Qt QPixmap."""
    return QPixmap.fromImage(pil_to_qimage(image))


def pil_to_qimage(image: Image.Image) -> QImage:
    """Convert a PIL Image to a Qt QImage."""
    if image.mode == "RGBA":
        data = image.tobytes("raw", "BGRA")
        qimg = QImage(data, image.width, image.height, QImage.Format_ARGB32)
    elif image.mode == "RGB":
        # Pad to 4 bytes per pixel for alignment
        data = image.tobytes("raw", "RGBX")
        qimg = QImage(data, image.width, image.height, QImage.Format_RGBX8888)
    else:
        image = image.convert("RGBA")
        data = image.tobytes("raw", "BGRA")
        qimg = QImage(data, image.width, image.height, QImage.Format_ARGB32)

    # QImage doesn't copy data — we must keep a reference
    qimg._pil_data = data
    return qimg
