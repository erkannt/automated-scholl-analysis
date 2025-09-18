import configparser
import os
import traceback
from concurrent.futures import ProcessPoolExecutor
from typing import List

import h5py
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import skimage as ski

from extract_metadata import extract_metadata


series_by_key = extract_metadata()

# LOAD CONFIG
config = configparser.ConfigParser()
if os.path.isfile("config.ini"):
    config.read("config.ini")
else:
    config.read("default.ini")
MASKS_DIR = config.get("paths", "masks")
PX_PER_UM = float(config.get("sholl", "px_per_um"))
SHOLL = {
    "start_px": int(int(config.get("sholl", "start_um")) * PX_PER_UM),
    "step_px": int(int(config.get("sholl", "step_um")) * PX_PER_UM),
    "stop_px": int(int(config.get("sholl", "end_um")) * PX_PER_UM),
}
SHOLL_RADII_PX = range(SHOLL["start_px"], SHOLL["stop_px"], SHOLL["step_px"])
OUTPUT_DIR = os.path.join(config.get("paths", "output"), "sholl")
os.makedirs(OUTPUT_DIR, exist_ok=True)

ANALYSE_FLUO = False


def find_overlapping_nuclei(bf_coords, labeled_nucleus_mask):
    overlapping_nuclei = set()
    for row, column in bf_coords:
        if labeled_nucleus_mask[row, column] > 0:
            overlapping_nuclei.add(labeled_nucleus_mask[row, column])
    return overlapping_nuclei


def get_center(region_props, label):
    for region in region_props:
        if region.label == label:
            return region.centroid


def construct_metadata(series_key: str, region_props):
    parts = series_key.split("_")
    return {
        "region_key": f"{series_key}_region-{region_props.label}",
        "date": parts[0],
        "stiffness": parts[1],
        "condition": parts[2],
        "div": parts[3],
        "series": parts[-1].split("-")[1],
        "region": region_props.label,
        "cell area": region_props.area_filled,
        "comment": "_".join(parts[4:-2]),
    }


def plot_sholl_debug(
    series_key,
    bf_region,
    labeled_brightfield_mask,
    labeled_nucleus_mask,
    nucleus_regions,
    overlapping_nuclei,
    current_bf_region,
    sholl_results,
):
    """
    Create and save a debug-style plot for Sholl analysis.
    """
    fig, axes = plt.subplots(2, 3, figsize=(36, 24))
    brightfield = mpimg.imread(series_by_key[series_key]["brightfield"])
    plot_brightfield(brightfield, axes)
    plot_masks(labeled_brightfield_mask, labeled_nucleus_mask, axes)
    plot_skeleton_with_centers(
        axes, nucleus_regions, overlapping_nuclei, current_bf_region
    )
    axes[1][1].plot(
        sholl_results["circle rows"],
        sholl_results["circle columns"],
        "y.",
        markersize=0.1,
    )

    for subplot_col_idx in [0, 1]:
        axes[1][subplot_col_idx].plot(
            sholl_results["intersection rows"],
            sholl_results["intersection columns"],
            "cx",
            markersize=3,
        )

    axes[1][2].bar(SHOLL_RADII_PX, sholl_results["intersection count"], width=80)

    fig.suptitle(f"{series_key} (region {bf_region.label})")
    plt.tight_layout()
    fig.savefig(os.path.join(OUTPUT_DIR, f"{series_key}_region-{bf_region.label}.png"))
    plt.close()


def plot_sholl_cell_selection(
    series_key,
    region_number,
    image_shape,
    nucleus_regions,
    overlapping_nuclei,
    sholl_results_bf,
    current_bf_region,
    sholl_results_fluo,
    current_fluo_region,
):
    # LOAD AND COPY IMAGES FOR ANNOTATION
    brightfield = ski.color.gray2rgb(
        ski.io.imread(series_by_key[series_key]["brightfield"])
    )
    bf_annotated = brightfield.copy()
    if ANALYSE_FLUO:
        fluo = ski.color.gray2rgb(ski.io.imread(series_by_key[series_key]["cellbody"]))
        fluo_annotated = fluo.copy()

    # CELL BOUNDARIES
    bf_annotated[
        ski.segmentation.find_boundaries(
            ski.morphology.remove_small_holes(current_bf_region, area_threshold=1000),
            mode="outer",
        )
    ] = [220, 20, 60]
    if current_fluo_region is not None:
        fluo_annotated[
            ski.segmentation.find_boundaries(
                ski.morphology.remove_small_holes(
                    current_fluo_region, area_threshold=1000
                ),
                mode="outer",
            )
        ] = [220, 20, 60]

    # NUCLEI
    for nucleus in overlapping_nuclei:
        center = get_center(nucleus_regions, nucleus)
        rr, cc = ski.draw.disk(center, 10, shape=image_shape)
        bf_annotated[rr, cc] = [255, 215, 0]
        if ANALYSE_FLUO:
            fluo_annotated[rr, cc] = [255, 215, 0]

    # SHOLL CIRCLE INTERSECTIONS
    for row, col in zip(
        sholl_results_bf["intersection rows"], sholl_results_bf["intersection columns"]
    ):
        rr, cc = ski.draw.disk((col, row), 5, shape=image_shape)
        bf_annotated[rr, cc] = [0, 183, 235]
    for row, col in zip(
        sholl_results_bf["circle rows"], sholl_results_bf["circle columns"]
    ):
        bf_annotated[col, row] = [255, 215, 0]
    if current_fluo_region is not None:
        for row, col in zip(
            sholl_results_fluo["intersection rows"],
            sholl_results_fluo["intersection columns"],
        ):
            rr, cc = ski.draw.disk((col, row), 5, shape=image_shape)
            fluo_annotated[rr, cc] = [0, 183, 235]

    if ANALYSE_FLUO:
        combined = np.concatenate(
            [brightfield, bf_annotated, fluo_annotated, fluo], axis=1
        )
    else:
        combined = np.concatenate([brightfield, bf_annotated], axis=1)
    ski.io.imsave(
        os.path.join(OUTPUT_DIR, f"{series_key}_region-{region_number}.png"),
        combined,
        check_contrast=False,
    )


def sholl_with_plots(series_key: str, plot_style="debug"):
    # LOAD AND MASKS
    with h5py.File(os.path.join(MASKS_DIR, "channel_masks.h5"), "r") as f:
        brightfield_mask = f["brightfield"][series_key][:]
        nucleus_mask = f["nucleus"][series_key][:]
        fluo_mask = f["cellbody"][series_key][:]

    # LABEL AND SKELETONIZE MASKS
    labeled_brightfield_mask = ski.measure.label(brightfield_mask)
    brightfield_skeleton = ski.morphology.skeletonize(brightfield_mask)
    labeled_brightfield_skeleton = ski.measure.label(brightfield_skeleton)

    if ANALYSE_FLUO:
        labeled_fluo_mask = ski.measure.label(fluo_mask)
        fluo_skeleton = ski.morphology.skeletonize(fluo_mask)
        labeled_fluo_skeleton = ski.measure.label(fluo_skeleton)

    labeled_nucleus_mask = ski.measure.label(nucleus_mask)
    nucleus_regions = ski.measure.regionprops(labeled_nucleus_mask)

    results = []
    for bf_region in ski.measure.regionprops(labeled_brightfield_skeleton):
        # REGION METADATA
        metadata = construct_metadata(series_key, bf_region)

        # SELECT CURRENT BRIGHTFIELD CELL REGION AND FIND OVERLAPPING NUCLEII
        current_bf_region = labeled_brightfield_skeleton == bf_region.label
        overlapping_nuclei = find_overlapping_nuclei(
            bf_region.coords, labeled_nucleus_mask
        )

        if len(overlapping_nuclei) == 0:
            continue

        # PERFORM SHOLL
        center = get_center(nucleus_regions, next(iter(overlapping_nuclei)))
        sholl_results_bf = perform_sholl_analysis(
            brightfield_mask.shape, current_bf_region, center
        )

        # FLUO ANALYSIS
        # if nucleus center is within a fluo region perform sholl on fluo channel
        sholl_results_fluo = None
        current_fluo_region = None
        if ANALYSE_FLUO:
            fluo_label_at_center = labeled_fluo_mask[int(center[0]), int(center[1])]
            if fluo_label_at_center > 0:
                current_fluo_region = labeled_fluo_skeleton == fluo_label_at_center
                sholl_results_fluo = perform_sholl_analysis(
                    brightfield_mask.shape, current_fluo_region, center
                )

        # PLOT RESULTS
        if plot_style == "debug":
            plot_sholl_debug(
                series_key,
                bf_region,
                labeled_brightfield_mask,
                labeled_nucleus_mask,
                nucleus_regions,
                overlapping_nuclei,
                current_bf_region,
                sholl_results_bf,
            )
        if plot_style == "cell-selection":
            plot_sholl_cell_selection(
                series_key,
                bf_region.label,
                brightfield_mask.shape,
                nucleus_regions,
                overlapping_nuclei,
                sholl_results_bf,
                current_bf_region,
                sholl_results_fluo,
                current_fluo_region,
            )

        # APPEND SHOLL COUNT AND OTHER METADATA TO RESULTS
        for sholl_radius, sholl_count, dendrite_area in zip(
            SHOLL_RADII_PX,
            sholl_results_bf["intersection count"],
            sholl_results_bf["dendrite area"],
        ):
            metadata_copy = metadata.copy()
            metadata_copy["sholl radius um"] = sholl_radius / PX_PER_UM
            metadata_copy["sholl count"] = sholl_count
            metadata_copy["dendrite area"] = dendrite_area
            metadata_copy["overlapping nucleus count"] = len(overlapping_nuclei)
            results.append(metadata_copy)
    return results


def perform_sholl_analysis(image_shape, current_bf_skeleton, center):
    distance = np.full(current_bf_skeleton.shape, np.nan)
    skel_rows, skel_cols = np.where(current_bf_skeleton)
    distance[current_bf_skeleton] = np.round(
        np.sqrt((skel_rows - center[0]) ** 2 + (skel_cols - center[1]) ** 2)
    ).astype(int)

    sholl_counts = []
    dendrite_areas = []
    intersecting_rows_all_radii = []
    intersecting_columns_all_radii = []
    sholl_circle_rows = []
    sholl_circle_columns = []
    for radius in SHOLL_RADII_PX:
        # circles
        rr, cc = ski.draw.circle_perimeter(
            int(center[1]),
            int(center[0]),
            method="andres",
            radius=radius,
            shape=image_shape,
        )
        sholl_circle_columns.extend(cc)
        sholl_circle_rows.extend(rr)

        # intersections
        intersecting_pixels = (
            (distance >= radius - 1) & (distance <= radius + 1)
        ).astype(np.uint8)
        unique_intersections = ski.measure.label(
            ski.morphology.dilation(intersecting_pixels, ski.morphology.disk(2)),
            connectivity=2,
        )
        props = ski.measure.regionprops(unique_intersections)
        sholl_counts.append(np.max(unique_intersections))
        intersecting_columns = [int(prop.centroid[0]) for prop in props]
        intersecting_rows = [int(prop.centroid[1]) for prop in props]
        intersecting_columns_all_radii.extend(intersecting_columns)
        intersecting_rows_all_radii.extend(intersecting_rows)

        # dendrite area
        rr, cc = ski.draw.disk(
            (int(center[1]), int(center[0])), radius=radius, shape=image_shape
        )
        dendrite_areas.append(np.sum(current_bf_skeleton[rr, cc]))

    return {
        "intersection count": sholl_counts,
        "intersection columns": intersecting_columns_all_radii,
        "intersection rows": intersecting_rows_all_radii,
        "circle columns": sholl_circle_columns,
        "circle rows": sholl_circle_rows,
        "dendrite area": dendrite_areas,
    }


def plot_skeleton_with_centers(
    axes, nucleus_regions, overlapping_nuclei, current_bf_region
):
    axes[1][1].set_title(f"overlapping nuclei {len(overlapping_nuclei)}")
    axes[1][1].imshow(current_bf_region, cmap="gray")
    for nucleus in overlapping_nuclei:
        center = get_center(nucleus_regions, nucleus)
        axes[1][1].plot(center[1], center[0], "mx", markersize=50)
        axes[1][0].plot(center[1], center[0], "mx", markersize=25)


def plot_masks(labeled_brightfield_mask, labeled_nucleus_mask, axes):
    axes[0][1].set_title("Brightfield Mask")
    axes[0][1].imshow(labeled_brightfield_mask, cmap="viridis")
    axes[0][2].set_title("Nucleus Mask")
    axes[0][2].imshow(labeled_nucleus_mask, cmap="viridis")


def plot_brightfield(brightfield, axes):
    axes[0][0].set_title("Brightfield")
    axes[0][0].imshow(brightfield, cmap="gray")
    axes[1][0].imshow(brightfield, cmap="gray")


def process_series(series_key):
    try:
        return pd.DataFrame(sholl_with_plots(series_key, plot_style="cell-selection"))
    except Exception as e:
        print(f"Error processing series_key '{series_key}': {e}")
        traceback.print_exc()


if __name__ == "__main__":
    with ProcessPoolExecutor() as executor:
        results = executor.map(process_series, series_by_key.keys())
    pd.concat(results).to_csv(os.path.join("results", "sholl-results.csv"), index=False)
