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
# True, withhold_from_training=False, and (num_ohvis_trees_excluded==0 or empty OR min_ht
# <=5).
#
# Two sets of plots are identified, which differ in their tree size and height criteria:
# - strict: as above
# - loose: min_ht <= 10 OR min_dbh < 11.5. This doesn't use min_ht_ohvis, so
#   num_ohvis_trees_excluded doesn't matter. Allometric heights are accepted for trees
#   without a measured height.
#
# Both sets also exclude the plots in EXCLUDED_PLOTS.
MIN_PLOT_AREA_HA = 0.1
MIN_PROP_LIVE_WITH_HEIGHT = 0.9
STRICT_MAX_MIN_HT = 5
STRICT_MAX_MIN_DBH = 5
LOOSE_MAX_MIN_HT = 10
LOOSE_MIN_DBH_BELOW = 11.5

# Plots excluded by ID because they are the wrong forest type
EXCLUDED_PLOTS = [
    "0084",  # Oak woodland
]

# Hardwood species codes in the tree data, excluding shrubs. Any code not listed here,
# including unknown species, counts as not hardwood.
HARDWOOD_SPECIES = [
    "ACCI",  # Acer circinatum, vine maple
    "ACMA3",  # Acer macrophyllum, bigleaf maple
    "ACNE2",  # Acer negundo, boxelder
    "ACRU",  # Acer rubrum, red maple
    "AECA",  # Aesculus californica, California buckeye
    "ALRU2",  # Alnus rubra, red alder
    "AMAL2",  # Amelanchier alnifolia, Saskatoon serviceberry
    "ARME",  # Arbutus menziesii, Pacific madrone
    "BEOC",  # Betula occidentalis, water birch
    "CELE",  # Cercocarpus ledifolius, curl-leaf mountain mahogany
    "CONU4",  # Cornus nuttallii, Pacific dogwood
    "FRLA",  # Fraxinus latifolia, Oregon ash
    "FRPU7",  # Frangula purshiana, cascara
    "NODE3",  # Notholithocarpus densiflorus, tanoak
    "POBAT",  # Populus balsamifera ssp. trichocarpa, black cottonwood
    "POTR5",  # Populus tremuloides, quaking aspen
    "PREM",  # Prunus emarginata, bitter cherry
    "QUAG",  # Quercus agrifolia, coast live oak
    "QUCH2",  # Quercus chrysolepis, canyon live oak
    "QUDE",  # Quercus sp. (deciduous)
    "QUDO",  # Quercus douglasii, blue oak
    "QUEV",  # Quercus sp. (evergreen)
    "QUEXMO",  # Quercus x moreha, oracle oak
    "QUGA4",  # Quercus garryana, Oregon white oak
    "QUKE",  # Quercus kelloggii, California black oak
    "QUWI2",  # Quercus wislizeni, interior live oak
    "RHPU",  # Rhamnus purshiana, cascara (synonym of FRPU7)
    "SALIX",  # Salix sp., willow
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

# Proportion of each plot's trees taller than 10 m and 20 m (live or dead, using
# allometric height where there is no measured height) that are hardwoods. These are
# informational, not used for filtering. Plots with no trees above the height get NaN.
height_any = trees["height"].fillna(trees["height_allometric"])
for min_ht in [10, 20]:
    tall_trees = trees[height_any > min_ht]
    is_hardwood = tall_trees["species_code"].isin(HARDWOOD_SPECIES)
    plots[f"prop_hw_gt_{min_ht}m"] = plots["plot_id"].map(
        is_hardwood.groupby(tall_trees["plot_id"]).mean()
    )

# Criteria that apply to both sets
shared_criteria = {
    "area": plots["plot_area_ha"] > MIN_PLOT_AREA_HA,
    "exhaustive_survey": plots["exhaustive_survey"],
    "includes_snags": plots["includes_snags"],
    "not_withheld": ~plots["withhold_from_training"],
    "not_excluded_by_id": ~plots["plot_id"].isin(EXCLUDED_PLOTS),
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
