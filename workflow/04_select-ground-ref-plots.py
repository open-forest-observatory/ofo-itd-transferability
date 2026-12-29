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
# height), (min_ht <=5 or min_ht_ohvis <= 5 OR min_dbh <= 5), exhaustive_survey = True, includes_snags =
# True, withhold_from_training=False, (num_ohvis_trees_excluded==0 or empty OR min_ht
# <=5), and percent hardwood <= 30% (among trees taller than 15 m).
#
# Two sets of plots are identified, which differ in their tree size and height criteria:
# - strict: as above
# - loose: min_ht <= 10 OR min_dbh < 11.5. This doesn't use min_ht_ohvis, so
#   num_ohvis_trees_excluded doesn't matter. Allometric heights are accepted for trees
#   without a measured height.
#
# Both sets also require that <= 30% of trees taller than 15 m (live or dead, using
# allometric height where there is no measured height) are hardwoods.
MIN_PLOT_AREA_HA = 0.1
MIN_PROP_LIVE_WITH_HEIGHT = 0.9
STRICT_MAX_MIN_HT = 5
STRICT_MAX_MIN_DBH = 5
LOOSE_MAX_MIN_HT = 10
LOOSE_MIN_DBH_BELOW = 11.5
MAX_PROP_HARDWOOD = 0.3
HARDWOOD_MIN_HT = 15

# Hardwood species codes among the trees taller than HARDWOOD_MIN_HT in any plot.
# Any code not listed here, including unknown species, counts as not hardwood.
HARDWOOD_SPECIES = [
    "ACMA3",  # Acer macrophyllum, bigleaf maple
    "ALRU2",  # Alnus rubra, red alder
    "ARME",  # Arbutus menziesii, Pacific madrone
    "CONU4",  # Cornus nuttallii, Pacific dogwood
    "FRLA",  # Fraxinus latifolia, Oregon ash
    "NODE3",  # Notholithocarpus densiflorus, tanoak
    "PREM",  # Prunus emarginata, bitter cherry
    "QUCH2",  # Quercus chrysolepis, canyon live oak
    "QUDE",  # Quercus sp. (deciduous)
    "QUEV",  # Quercus sp. (evergreen)
    "QUGA4",  # Quercus garryana, Oregon white oak
    "QUKE",  # Quercus kelloggii, California black oak
    "SASC",  # Salix scouleriana, Scouler's willow
    "UMCA",  # Umbellularia californica, California bay
]

# Proportion of each plot's live trees that have a height: measured only, or measured or
# allometric. Plots with no trees recorded as live get NaN, which fails the filter.
live_trees = trees[trees["live_dead"] == "L"]
has_measured = live_trees["height"].notna()
has_any = has_measured | live_trees["height_allometric"].notna()
plots["prop_live_with_measured_height"] = plots["plot_id"].map(
    has_measured.groupby(live_trees["plot_id"]).mean()
)
plots["prop_live_with_any_height"] = plots["plot_id"].map(
    has_any.groupby(live_trees["plot_id"]).mean()
)

# Proportion of each plot's tall trees that are hardwoods. Plots with no tall trees get
# NaN, which fails the filter.
height_any = trees["height"].fillna(trees["height_allometric"])
tall_trees = trees[height_any > HARDWOOD_MIN_HT]
is_hardwood = tall_trees["species_code"].isin(HARDWOOD_SPECIES)
plots["prop_hardwood"] = plots["plot_id"].map(
    is_hardwood.groupby(tall_trees["plot_id"]).mean()
)

# Criteria that apply to both sets
shared_criteria = {
    "area": plots["plot_area_ha"] > MIN_PLOT_AREA_HA,
    "exhaustive_survey": plots["exhaustive_survey"],
    "includes_snags": plots["includes_snags"],
    "not_withheld": ~plots["withhold_from_training"],
    "hardwood": plots["prop_hardwood"] <= MAX_PROP_HARDWOOD,
}

# Tree height and size criteria. A missing min_ht, min_ht_ohvis, or min_dbh counts as
# not meeting its threshold.
strict_criteria = {
    "height_measured": plots["prop_live_with_measured_height"]
    > MIN_PROP_LIVE_WITH_HEIGHT,
    "min_ht_or_dbh": (plots["min_ht"] <= STRICT_MAX_MIN_HT)
    | (plots["min_ht_ohvis"] <= STRICT_MAX_MIN_HT)
    | (plots["min_dbh"] <= STRICT_MAX_MIN_DBH),
    # Excluded overhead-visible trees only matter if min_ht is above the threshold
    "no_ohvis_trees_excluded": (plots["num_ohvis_trees_excluded"].fillna(0) == 0)
    | (plots["min_ht"] <= STRICT_MAX_MIN_HT),
}
loose_criteria = {
    "height_measured_or_allometric": plots["prop_live_with_any_height"]
    > MIN_PROP_LIVE_WITH_HEIGHT,
    "min_ht_or_dbh": (plots["min_ht"] <= LOOSE_MAX_MIN_HT)
    | (plots["min_dbh"] < LOOSE_MIN_DBH_BELOW),
}


def apply_criteria(label, criteria):
    """Return which plots pass all criteria, printing how many remain after each."""
    keep = plots["plot_id"].notna()
    print(f"\n{label}\nAll plots: {keep.sum()}")
    for name, passes in criteria.items():
        keep &= passes
        print(f"After {name}: {keep.sum()} ({passes.sum()} pass this criterion alone)")
    return keep


plots["in_strict_set"] = apply_criteria("Strict set", shared_criteria | strict_criteria)
plots["in_loose_set"] = apply_criteria("Loose set", shared_criteria | loose_criteria)

# Keep plots in either set; use the in_strict_set and in_loose_set columns to subset
selected_plots = plots[plots["in_strict_set"] | plots["in_loose_set"]]
print(f"\nSelected plots (either set): {len(selected_plots)}")

# Write selected plots
paths.SELECTED_PLOTS.parent.mkdir(parents=True, exist_ok=True)
selected_plots.to_file(paths.SELECTED_PLOTS)
