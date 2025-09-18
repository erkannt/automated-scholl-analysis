import configparser
import os

import numpy as np
from PIL import Image

from readlif.reader import LifFile, LifImage


# LOAD CONFIG
config = configparser.ConfigParser()
if os.path.isfile("config.ini"):
    config.read("config.ini")
else:
    config.read("default.ini")
RAW_DATA = config.get("paths", "raw_data")
TIFF_DIR = config.get("paths", "input_as_tiffs")


def process_image(image: LifImage, name: str):
    if image.channels != 3:
        return
    print(image.dims, f"channels: {image.channels}")
    for channel_idx, channel in enumerate(image.get_iter_c()):
        img_array = np.array(channel)
        scaled = (
            ((img_array - img_array.min()) / (img_array.max() - img_array.min())) * 255
        ).astype(np.uint8)
        grayscale_image = Image.fromarray(scaled, mode="L")
        grayscale_image.save(
            os.path.join(TIFF_DIR, f"{name}_channel-{channel_idx}.tiff")
        )


def process_lif(lif_path: str, name: str):
    print(f"INFO: processing {lif_path}")
    for i, image in enumerate(LifFile(lif_path).get_iter_image()):
        process_image(image, f"{name}_series-{i}")


print(RAW_DATA)
for root, _, files in os.walk(RAW_DATA):
    print(root)
    for file in files:
        if not file.endswith(".lif"):
            continue
        process_lif(os.path.join(root, file), os.path.basename(root))
