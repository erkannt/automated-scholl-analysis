import configparser
import os
from concurrent.futures import ThreadPoolExecutor

from extract_metadata import extract_metadata

from PIL import Image

config = configparser.ConfigParser()
if os.path.isfile("config.ini"):
    config.read("config.ini")
else:
    config.read("default.ini")
OUTPUT_DIR = os.path.join(config.get("paths", "output"), "channel_overview")
os.makedirs(OUTPUT_DIR, exist_ok=True)


def put_all_channel_images_next_to_each_other(series_key, channels):
    if len(channels) != 3:
        print(f"WARN: Series {series_key} does not have exactly 3 channels")
        return

    # Load images for the series
    images = [Image.open(channels[channel]) for channel in sorted(channels.keys())]

    # Combine images horizontally
    widths, heights = zip(*(img.size for img in images))
    total_width = sum(widths)
    max_height = max(heights)

    combined_image = Image.new("L", (total_width, max_height))
    x_offset = 20
    for img in images:
        combined_image.paste(img, (x_offset, 0))
        x_offset += img.width

    # Save the combined image as PNG
    output_path = os.path.join(OUTPUT_DIR, f"{series_key}.png")
    combined_image.save(output_path)


series_dict = extract_metadata()

# Use ThreadPoolExecutor to process series in parallel
with ThreadPoolExecutor() as executor:
    futures = [
        executor.submit(put_all_channel_images_next_to_each_other, series_key, channels)
        for series_key, channels in series_dict.items()
    ]
    for future in futures:
        future.result()  # Wait for all tasks to complete
