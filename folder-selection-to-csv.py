import os

import pandas as pd


FOLDER_WITH_SELECTIONS = (
    "/home/hff/eva-sync/2025-05-28--sholl-results-for-sorting/sorted/"
)

selections = []
for root, _, files in os.walk(FOLDER_WITH_SELECTIONS):
    for f in files:
        if not f.endswith(".png"):
            continue
        selections.append(
            {"region_key": f.removesuffix(".png"), "selection": os.path.basename(root)}
        )

pd.DataFrame(selections).to_csv("./results/selections.csv", index=False)
