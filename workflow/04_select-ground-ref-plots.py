"""
Read ground reference plot data from gpkgs on data volume and filter to plots retained
for this analysis.
"""

import geopandas as gpd
import paths

# Load data
plots = gpd.read_file(paths.GROUND_REF_PLOTS)
trees = gpd.read_file(paths.GROUND_REF_TREES)


# Require plot area > 0.1 ha (1000 sq m), height measured (> 90% of live trees have
# height), (min_ht <=5 OR min_ht_ohvis <= 5), exhaustive_survey = True, includes_snags =
# True, withhold_from_training=False, (num_ohvis_trees_excluded==0 or empty OR min_ht
# <=5)
MIN_PLOT_AREA_HA = 0.1
MIN_PROP_LIVE_WITH_HEIGHT = 0.9
MAX_MIN_HT = 5
MAX_MIN_DBH = 5

# Proportion of each plot's live trees that have a measured (not allometric) height.
# Plots with no trees recorded as live get NaN, which fails the filter.
live_trees = trees[trees["live_dead"] == "L"]
prop_with_height = live_trees["height"].notna().groupby(live_trees["plot_id"]).mean()
plots["prop_live_with_height"] = plots["plot_id"].map(prop_with_height)

# A missing min_ht, min_ht_ohvis, or min_dbh counts as not meeting its threshold
criteria = {
    "area": plots["plot_area_ha"] > MIN_PLOT_AREA_HA,
    "height_measured": plots["prop_live_with_height"] > MIN_PROP_LIVE_WITH_HEIGHT,
    # A small enough min_dbh overrides the minimum height requirement
    "min_ht_or_dbh": (plots["min_ht"] <= MAX_MIN_HT)
    | (plots["min_ht_ohvis"] <= MAX_MIN_HT)
    | (plots["min_dbh"] <= MAX_MIN_DBH),
    "exhaustive_survey": plots["exhaustive_survey"],
    "includes_snags": plots["includes_snags"],
    "not_withheld": ~plots["withhold_from_training"],
    # Excluded overhead-visible trees only matter if min_ht is above the threshold
    "no_ohvis_trees_excluded": (plots["num_ohvis_trees_excluded"].fillna(0) == 0)
    | (plots["min_ht"] <= MAX_MIN_HT),
}

# Report how many plots remain as each criterion is applied in turn
keep = plots["plot_id"].notna()
print(f"All plots: {keep.sum()}")
for name, passes in criteria.items():
    keep &= passes
    print(f"After {name}: {keep.sum()} ({passes.sum()} pass this criterion alone)")

selected_plots = plots[keep]
