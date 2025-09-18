import configparser
import json
import os
import traceback
from concurrent.futures import ProcessPoolExecutor
from typing import Dict

import h5py
import matplotlib.image as mpimg

import matplotlib.pyplot as plt

import numpy as np
import skimage as ski
from extract_metadata import Channel_Name, extract_metadata, File_Path
from PIL import Image

# LOAD CONFIG
config = configparser.ConfigParser()
if os.path.isfile("config.ini"):
    config.read("config.ini")
else:
    config.read("default.ini")
RIDGE_OPERATOR_SIGMAS = json.loads(config.get("segmentation", "ridge_operator_sigmas"))
CLOSING_DISK_RADIUS = int(config.get("segmentation", "closing_disk_radius"))
MIN_REGION_AREA = int(config.get("segmentation", "min_region_area"))
OUTPUT_DIR = os.path.join(config.get("paths", "output"), "segmentation")
MASKS_DIR = config.get("paths", "masks")

# ENSURE OUTPUT DIRECTORIES EXIST
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(MASKS_DIR, exist_ok=True)

# LOAD METADATA
series_by_key = extract_metadata()

# CREATE SPACE FOR DUMPING MASKS
masks_by_channel: Dict[Channel_Name, Dict[str, np.array]] = {
    "nucleus": {},
    "brightfield": {},
    "cellbody": {},
}


def compare_threshold_algos(series_key: str):
    channel_names = list(Channel_Name.__args__)

    for channel_name in channel_names:
        img_as_array = np.array(Image.open(series_by_key[series_key][channel_name]))
        sub_fig, _ = ski.filters.try_all_threshold(
            img_as_array, figsize=(6, 8), verbose=False
        )

        plt.tight_layout()
        sub_fig.suptitle(channel_name.upper())
        sub_fig.savefig(f"/tmp/{series_key}_{channel_name}.png")
        plt.close(sub_fig)

    fig, axes = plt.subplots(1, 3, figsize=(18, 8))
    for channel_name, ax in zip(channel_names, axes):
        img = mpimg.imread(f"/tmp/{series_key}_{channel_name}.png")
        ax.imshow(img)
        ax.axis("off")

    plt.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, f"{series_key}.png"))
    plt.close(fig)


def ridges_and_thresholds(series_key: str):
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))

    nucleus = mpimg.imread(series_by_key[series_key]["nucleus"])
    brightfield = mpimg.imread(series_by_key[series_key]["brightfield"])
    cellbody = mpimg.imread(series_by_key[series_key]["cellbody"])

    # Original images
    plt.gray()
    axes[0][0].set_title("Nucleus")
    axes[0][0].imshow(nucleus)
    axes[0][1].set_title("Brightfield")
    axes[0][1].imshow(brightfield)
    axes[0][2].set_title("cellbody")
    axes[0][2].imshow(cellbody)

    plt.set_cmap("viridis")

    # Nucleus segmentation
    axes[1][0].set_title("Otsu")
    axes[1][0].imshow(nucleus > ski.filters.threshold_otsu(nucleus))

    # Brightfield segmentation
    axes[1][1].set_title("ridges")
    axes[1][1].imshow(ski.filters.meijering(brightfield, [1, 2]))

    # cellbody segmentation
    axes[1][2].set_title("Triangle")
    axes[1][2].imshow(cellbody > ski.filters.threshold_triangle(cellbody))

    fig.suptitle(series_key)
    for row in axes:
        for ax in row:
            ax.axis("off")
    plt.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, f"{series_key}.png"))
    plt.close()


def maximize_dynamic_range(arr):
    arr_min = np.min(arr)
    arr_max = np.max(arr)
    # Avoid division by zero if all values are equal
    if arr_max == arr_min:
        return np.zeros_like(arr, dtype=np.uint8)
    stretched = (arr - arr_min) / (arr_max - arr_min) * 255
    return stretched.astype(np.uint8)


def bf_only_processing(series_key: str):
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))

    brightfield = mpimg.imread(series_by_key[series_key]["brightfield"])

    # ORIGINAL IMAGE
    plt.gray()
    axes[0][0].set_title("Brightfield")
    axes[0][0].imshow(maximize_dynamic_range(brightfield))

    plt.set_cmap("viridis")

    ridges, triangle_ridges, mask, filtered_mask = segment_brightfield(brightfield)

    # RIDGE OPERATOR
    axes[0][1].set_title("ridges")
    axes[0][1].imshow(ridges)

    # THRESHOLD THE RIDGES
    otsu_ridges = ridges > ski.filters.threshold_otsu(ridges)
    axes[0][2].set_title("ridges otsu")
    axes[0][2].imshow(otsu_ridges)

    axes[1][0].set_title("ridges triangle")
    axes[1][0].imshow(triangle_ridges)

    # CLOSE GAPS
    axes[1][1].set_title("mask after speckle removal and closing")
    axes[1][1].imshow(mask)

    # FILTER BY AREA

    axes[1][2].set_title("small regions removed")
    axes[1][2].imshow(ski.measure.label(filtered_mask))

    # TIDY UP AND SAVE FIGURE
    fig.suptitle(series_key)
    for row in axes:
        for ax in row:
            ax.axis("off")
    plt.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, f"{series_key}.png"))
    plt.close()


def segment_all_channels(series_key: str):
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))

    nucleus = mpimg.imread(series_by_key[series_key]["nucleus"])
    brightfield = mpimg.imread(series_by_key[series_key]["brightfield"])
    cellbody = mpimg.imread(series_by_key[series_key]["cellbody"])

    # ORIGINAL IMAGES
    plt.gray()
    axes[0][0].set_title("Nucleus")
    axes[0][0].imshow(nucleus)
    axes[0][1].set_title("Brightfield")
    axes[0][1].imshow(brightfield)
    axes[0][2].set_title("cellbody")
    axes[0][2].imshow(cellbody)

    # SEGMENTATIONS
    plt.set_cmap("viridis")

    nucleus_mask = filter_with_min_area(
        nucleus > ski.filters.threshold_otsu(nucleus), 1000
    )
    _, _, _, filtered_brightfield_mask = segment_brightfield(brightfield)
    cellbody_mask = filter_with_min_area(
        cellbody > ski.filters.threshold_triangle(cellbody), MIN_REGION_AREA
    )

    # Nucleus segmentation
    axes[1][0].set_title("Otsu threshold")
    axes[1][0].imshow(nucleus_mask)

    # Brightfield segmentation
    axes[1][1].set_title("Processed ridges")
    axes[1][1].imshow(filtered_brightfield_mask)

    # cellbody segmentation
    axes[1][2].set_title("Triangle threshold")
    axes[1][2].imshow(cellbody_mask)

    # TIDY UP AND SAVE FIGURE
    fig.suptitle(series_key)
    for row in axes:
        for ax in row:
            ax.axis("off")
    plt.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, f"{series_key}.png"))
    plt.close()

    # RETURN MASKS FOR ACCUMULATION
    return series_key, nucleus_mask, filtered_brightfield_mask, cellbody_mask


def segment_brightfield(brightfield):
    ridges = ski.filters.meijering(brightfield, RIDGE_OPERATOR_SIGMAS)
    triangle_ridges = ridges > ski.filters.threshold_triangle(ridges)
    removed_specles = filter_with_min_area(triangle_ridges, 50)
    mask = ski.morphology.binary_closing(
        removed_specles, ski.morphology.disk(CLOSING_DISK_RADIUS)
    )
    filtered_mask = filter_with_min_area(mask, MIN_REGION_AREA)
    return ridges, triangle_ridges, mask, filtered_mask


def filter_with_min_area(mask, min_area):
    labeled_mask = ski.measure.label(mask)
    filtered_mask = np.zeros_like(mask)
    for region in ski.measure.regionprops(labeled_mask):
        if region.area >= min_area:
            filtered_mask[labeled_mask == region.label] = 1
    return filtered_mask


def process_series(series_key):
    try:
        return segment_all_channels(series_key)
    except Exception as e:
        print(f"Error processing series_key '{series_key}': {e}")
        traceback.print_exc()


if __name__ == "__main__":
    results = []
    with ProcessPoolExecutor() as executor:
        results = executor.map(process_series, series_by_key.keys())

    with h5py.File(os.path.join(MASKS_DIR, "channel_masks.h5"), "w") as f:
        nucleus_group = f.create_group("nucleus")
        brightfield_group = f.create_group("brightfield")
        cellbody_group = f.create_group("cellbody")
        for res in results:
            series_key, nucleus_mask, brightfield_mask, cellbody_mask = res
            print(series_key)
            nucleus_group.create_dataset(series_key, data=nucleus_mask)
            brightfield_group.create_dataset(series_key, data=brightfield_mask)
            cellbody_group.create_dataset(series_key, data=cellbody_mask)
