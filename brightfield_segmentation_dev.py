import os
import traceback
from concurrent.futures import ProcessPoolExecutor

from extract_metadata import extract_metadata
from segmentation import bf_only_processing


def process_series(series_key):
    try:
        return bf_only_processing(series_key)
    except Exception as e:
        print(f"Error processing series_key '{series_key}': {e}")
        traceback.print_exc()


FOLDER_WITH_SELECTIONS = (
    "/home/hff/eva-sync/2025-05-23--sholl-results-for-sorting/problematic_examples"
)


def filepath_matches_selection_entry(filepath: str, selection: list[str]):
    return False


if __name__ == "__main__":
    selection = []
    for file in os.listdir(FOLDER_WITH_SELECTIONS):
        if not file.endswith(".png"):
            continue
        selection.append("_".join(file.removesuffix(".png").split("_")[:-1]))
    series_by_key = extract_metadata()
    filtered_series = {
        key: value for key, value in series_by_key.items() if key in selection
    }
    print(f"Running BF segmentation for {len(filtered_series)} series")
    with ProcessPoolExecutor() as executor:
        executor.map(process_series, filtered_series.keys())
