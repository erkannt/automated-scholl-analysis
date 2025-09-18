import configparser
import os
import re
from typing import Dict, Literal, Tuple, TypeAlias

# LOAD CONFIG
config = configparser.ConfigParser()
if os.path.isfile("config.ini"):
    config.read("config.ini")
else:
    config.read("default.ini")
INPUT_DIR = config.get("paths", "input_as_tiffs")

Channel_Name = Literal["brightfield", "nucleus", "cellbody"]
File_Path: TypeAlias = str
Series_Key: TypeAlias = str

CHANNEL_ORDER: Dict[str, Tuple[Channel_Name, Channel_Name, Channel_Name]] = {
    "20250429": ["brightfield", "nucleus", "cellbody"],
    "20250506": ["nucleus", "cellbody", "brightfield"],
    "20250512": ["nucleus", "brightfield", "cellbody"],
    "20250513": ["nucleus", "brightfield", "cellbody"],
}


def extract_metadata() -> Dict[Series_Key, Dict[Channel_Name, File_Path]]:
    """
    Extract image filepaths and associated metadata from input tiff folder
    """
    series_by_key = {}

    for filename in os.listdir(INPUT_DIR):
        if not filename.endswith(".tiff"):
            continue
        if "DIV3" in filename:
            continue

        match = re.match(r"(.*)_series-(\d+)_channel-(\d+)\.tiff", filename)
        if not match:
            print(f"WARN: failed to extract meta data from {filename}")
            continue

        name = match.group(1)
        date = name.split("_")[0]
        series = match.group(2)
        channel = int(match.group(3))  # Convert channel to integer for sorting
        channel_name = CHANNEL_ORDER[date][channel]

        # Group images by series
        series_key = f"{name}_series-{series}"
        if series_key not in series_by_key:
            series_by_key[series_key] = {}
        series_by_key[series_key][channel_name] = os.path.join(INPUT_DIR, filename)

    return series_by_key
