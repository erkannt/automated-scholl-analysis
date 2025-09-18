import configparser
import os

import altair as alt
import pandas as pd
from altair_theme import greyrange, largefont, scatter_args
from bs4 import BeautifulSoup


def insert_data_as_table_into_html(div_id: str, df: pd.DataFrame):
    html_file_path = "./results.html"

    table_as_html = df.to_html(index=False, border=0) + "\n"

    with open(html_file_path, "r") as file:
        soup = BeautifulSoup(file, "html.parser")

    pre_tag = soup.find("div", {"id": div_id})
    if pre_tag:
        pre_tag.clear()
        pre_tag.append(BeautifulSoup(table_as_html, "html.parser"))

    with open(html_file_path, "w") as file:
        file.write(str(soup))


config = configparser.ConfigParser()
if os.path.isfile("config.ini"):
    config.read("config.ini")
else:
    config.read("default.ini")
PX_PER_UM = float(config.get("sholl", "px_per_um"))
RESULTS_DIR = "results"

# LOAD DATA
results = pd.read_csv(os.path.join(RESULTS_DIR, "sholl-results.csv"))
selections = pd.read_csv(os.path.join(RESULTS_DIR, "selections.csv"))
results["sholl radius um"] = results["sholl radius um"].round().astype(int)

results = results.merge(
    selections[["region_key", "selection"]], on="region_key", how="left"
)
missing_keys = results[results["selection"].isna()]["region_key"].unique()
if len(missing_keys) > 0:
    print("ERROR: The following keys in results are not in selections:")
    print(missing_keys)
    exit(1)

only_yes_cells = results[results["selection"] == "yes"]

# SHOLL COUNT CURVES
relevant_rings = results[
    (results["sholl radius um"] <= 250) & (results["sholl radius um"] >= 20)
]
mean_of_count = alt.Chart().mark_line().encode(y="mean(sholl count)")
errorband_of_count = alt.Chart().mark_errorband().encode(y="sholl count")

(errorband_of_count + mean_of_count).encode(
    x="sholl radius um", color="stiffness"
).properties(height=150).facet(
    data=relevant_rings,
    column="condition",
).save(
    os.path.join(RESULTS_DIR, "sholl-counts.svg")
)

# AREA UNDER CURVE BOX+SCATTER
area_under_curve = (
    only_yes_cells.groupby(["region_key", "condition", "stiffness"])["sholl count"]
    .sum()
    .reset_index(name="area under curve")
)
(
    alt.Chart().mark_boxplot(outliers=False)
    + alt.Chart().mark_circle(**scatter_args, size=4)
).encode(
    x="stiffness",
    y="area under curve",
    color=alt.Color("stiffness").scale(range=greyrange),
).facet(
    column="condition", data=area_under_curve
).save(
    os.path.join(RESULTS_DIR, "area-under-curve.svg")
)


# CELL COUNTS
alt.Chart(results).mark_bar().encode(
    x="selection", y="distinct(region_key)", color="stiffness"
).properties(height=100).facet(column="condition").save(
    os.path.join(RESULTS_DIR, "sample-counts.svg")
)

only_yes_cells.to_csv("./results/morphology-results-as-plotted.csv", index=False)
insert_data_as_table_into_html(
    "cell-counts",
    only_yes_cells.groupby(["condition", "stiffness"])
    .region_key.nunique()
    .reset_index(name="count"),
)

# DENDRITE LENGTH
dendrite_area_df = (
    only_yes_cells[only_yes_cells["sholl radius um"].isin([20, 250])]
    .pivot_table(
        index=["region_key", "condition", "stiffness"],
        columns="sholl radius um",
        values="dendrite area",
    )
    .reset_index()
    .rename(columns={20: "area_20", 250: "area_250"})
)
dendrite_area_df["area"] = dendrite_area_df["area_250"] - dendrite_area_df["area_20"]
dendrite_area_df = dendrite_area_df[["region_key", "condition", "stiffness", "area"]]
dendrite_area_df["length"] = dendrite_area_df["area"] / PX_PER_UM
dendrite_area_df["stiffness"] = (
    dendrite_area_df["stiffness"]
    .str.replace("100Pa", "0.1 kPa")
    .str.replace("10kPa", "10 kPa")
)
dendrite_area_df.to_csv("./results/dendrite-area.csv", index=False)

(
    alt.Chart().mark_boxplot(outliers=False)
    + alt.Chart().mark_circle(**scatter_args, size=4)
).encode(
    x="stiffness",
    y=alt.Y("length", title="Length [μm]"),
    color=alt.Color("stiffness").scale(range=greyrange),
).facet(
    column="condition", data=dendrite_area_df
).save(
    os.path.join(RESULTS_DIR, "dendrite-length.svg")
)

dendrite_ratios = (
    dendrite_area_df.groupby(["condition", "stiffness"])["area"]
    .median()
    .unstack("stiffness")
    .assign(**{"length soft/length stiff": lambda df: df["0.1 kPa"] / df["10 kPa"]})
    .reset_index()[["condition", "length soft/length stiff"]]
)
dendrite_ratios.columns = ["condition", "length soft/length stiff"]
insert_data_as_table_into_html("dendrite-length-ratio", dendrite_ratios)

only_wildtype = dendrite_area_df[dendrite_area_df["condition"] == "HWT"]
