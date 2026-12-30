"""
Pair each selected ground reference plot with the drone mission that fully covers it
with a margin, meets the flight criteria, and was collected closest in time to the
ground survey.
"""

import geopandas as gpd
import pandas as pd
import paths

# Require camera pitch < 10 degrees from nadir, altitude > 100 m, front and side overlap
# >= 85%, and collection <= 5 years before or after the ground survey.
MAX_PITCH_BELOW = 10
MIN_ALTITUDE_ABOVE = 100
MIN_OVERLAP = 85
MAX_YEARS_APART = 5

# Among missions the same number of years (rounded) from the survey, prefer the one
# whose mean altitude above ground (m) is closest to this
TARGET_ALTITUDE = 120

# Require plots to be at least this far inside the edge of the mission footprint, where
# image overlap is lower
MIN_INSET_M = 30

# Projected CRS in meters (CONUS Albers), for buffering plots
BUFFER_CRS = "EPSG:5070"

# Load data
plots = gpd.read_file(paths.SELECTED_PLOTS)
with paths.DRONE_MISSIONS.open("rb") as f:
    missions = gpd.read_file(f)


def parse_nominal(values):
    """Return the lowest number in each string.

    Missions with differing sub-missions have values like "90, 80", so using the lowest
    means that all sub-missions must exceed a minimum. Missing values become NaN, which
    fails the filter.
    """
    parts = values.str.split(",", expand=True)
    return parts.apply(pd.to_numeric).min(axis=1)


# Filter missions to those meeting the flight criteria. Pitch is the value derived from
# the image metadata, because the nominal pitch is wrong for some missions. Altitude and
# overlap are nominal: there is no derived overlap, and derived altitude has gaps.
mission_criteria = {
    "pitch": missions["camera_pitch_derived"] < MAX_PITCH_BELOW,
    "altitude": parse_nominal(missions["altitude_agl_nominal"]) > MIN_ALTITUDE_ABOVE,
    "front_overlap": parse_nominal(missions["overlap_front_nominal"]) >= MIN_OVERLAP,
    "side_overlap": parse_nominal(missions["overlap_side_nominal"]) >= MIN_OVERLAP,
}
keep = missions["mission_id"].notna()
print(f"All missions: {keep.sum()}")
for name, passes in mission_criteria.items():
    keep &= passes
    print(f"After {name}: {keep.sum()} ({passes.sum()} pass this criterion alone)")
missions = missions[keep]

# Survey dates are recorded as YYYYMMDD, YYYYMM, or YYYY. Represent each as the first
# and last day it could refer to.
survey_date = plots["survey_date"].astype("Int64").astype("string")
plots["survey_start"] = pd.NaT
plots["survey_end"] = pd.NaT
date_formats = [(8, "%Y%m%d", "D"), (6, "%Y%m", "M"), (4, "%Y", "Y")]
for n_digits, date_format, period in date_formats:
    rows = survey_date.str.len() == n_digits
    periods = pd.to_datetime(survey_date[rows], format=date_format).dt.to_period(period)
    plots.loc[rows, "survey_start"] = periods.dt.start_time
    plots.loc[rows, "survey_end"] = periods.dt.end_time.dt.normalize()
if plots["survey_start"].isna().any():
    bad_plots = plots.loc[plots["survey_start"].isna(), "plot_id"].tolist()
    raise ValueError(f"Missing or unrecognized survey_date for plots: {bad_plots}")

missions["mission_start"] = pd.to_datetime(missions["earliest_date_derived"])
missions["mission_end"] = pd.to_datetime(
    missions["latest_datetime_local_derived"]
).dt.normalize()

# Find all plot-mission pairs where the plot is inside the mission footprint by at least
# the minimum inset
plot_columns = [
    "plot_id",
    "survey_date",
    "survey_date_approx",
    "in_strict_set",
    "in_loose_set",
    "survey_start",
    "survey_end",
    "geometry",
]
mission_columns = [
    "mission_id",
    "mission_start",
    "mission_end",
    "camera_pitch_derived",
    "altitude_agl_nominal",
    "agl_mean",
    "overlap_front_nominal",
    "overlap_side_nominal",
    "geometry",
]
buffered_plots = plots[plot_columns].to_crs(BUFFER_CRS)
buffered_plots["geometry"] = buffered_plots.buffer(MIN_INSET_M)
pairs = buffered_plots.sjoin(
    missions[mission_columns].to_crs(BUFFER_CRS), predicate="within"
)
pairs = pairs.drop(columns="index_right")

# Restore the original plot polygons (pairs keeps the index of plots)
pairs = pairs.set_geometry(plots.geometry.loc[pairs.index])


def days_from_survey(dates):
    """Return days from each date to the nearest day the survey could have been."""
    before = (pairs["survey_start"] - dates).dt.days
    after = (dates - pairs["survey_end"]).dt.days
    return pd.concat([before, after], axis=1).max(axis=1).clip(lower=0)


# For missions flown over multiple days, use the day farthest from the survey, so that
# all of the imagery is within the limit
pairs["days_apart"] = pd.concat(
    [days_from_survey(pairs["mission_start"]), days_from_survey(pairs["mission_end"])],
    axis=1,
).max(axis=1)
print(f"\nPlots: {len(plots)}")
print(f"Plots inside a qualifying mission: {pairs['plot_id'].nunique()}")
pairs = pairs[pairs["days_apart"] <= MAX_YEARS_APART * 365.25]
print(f"Plots with one <= {MAX_YEARS_APART} years apart: {pairs['plot_id'].nunique()}")

# Select the mission closest in time to each plot, in years rounded to the nearest whole
# year. Ties go to the one with mean altitude closest to the target (missing altitudes
# last), then the lowest mission ID.
pairs["years_apart"] = (pairs["days_apart"] / 365.25).round().astype(int)
pairs["altitude_diff"] = (pairs["agl_mean"] - TARGET_ALTITUDE).abs()
pairs = pairs.sort_values(["plot_id", "years_apart", "altitude_diff", "mission_id"])
pairs = pairs.drop(columns="altitude_diff")
pairs["n_candidates"] = pairs.groupby("plot_id")["mission_id"].transform("size")
pairs["selected"] = ~pairs["plot_id"].duplicated()

selected_pairs = pairs[pairs["selected"]].drop(columns="selected")
selected_missions = missions[missions["mission_id"].isin(selected_pairs["mission_id"])]

# Report
report_columns = [
    "plot_id",
    "mission_id",
    "days_apart",
    "years_apart",
    "agl_mean",
    "selected",
]
multiple = pairs[pairs["n_candidates"] > 1]
print(f"\nPlots with multiple candidate missions: {multiple['plot_id'].nunique()}")
print(multiple[report_columns].to_string(index=False))

unpaired = plots.loc[~plots["plot_id"].isin(pairs["plot_id"]), "plot_id"]
print(f"\nPlots with no candidate mission: {len(unpaired)}")
print(", ".join(sorted(unpaired)))
print(f"\nSelected pairs: {len(selected_pairs)}")
print(f"Selected missions: {len(selected_missions)}")

# Write all candidate pairs, the selected pairs (both with plot polygons), and the
# selected missions
for data, path in [
    (selected_pairs, paths.SELECTED_PAIRS),
    (selected_missions, paths.SELECTED_DRONE),
]:
    path.parent.mkdir(parents=True, exist_ok=True)
    data.to_file(path)
