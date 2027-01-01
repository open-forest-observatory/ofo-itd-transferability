"""
For each selected drone-ground pair, subset the drone mission to the images around the
ground plot, and save the metadata of the subset to S3.

Writes, to paths.MISSION_SUBSETS/<mission_id>_<plot_id>/:

    metadata-images/<mission_id>_<plot_id>_image-metadata.gpkg
    metadata-mission/<mission_id>_<plot_id>_mission-metadata.gpkg

The images themselves are not copied. The photogrammetry workflow in ofo-argo downloads
them from the source mission, using the subset image metadata to define which ones to include.

Needs S3 credentials (see paths.py). Existing metadata is overwritten.
"""

import tempfile
from pathlib import Path

import geopandas as gpd
import paths
from shapely import MultiPolygon

# Keep images within this distance (m) of the ground plot: 5 photos beyond plot plus 20
# m for potential alignment error.
PLOT_BUFFER_M = 12.7 * 5 + 20

# Tolerance (m) for simplifying the convex hull of those images into the subset polygon
SIMPLIFY_TOLERANCE_M = 5

# Projected CRS in meters (CONUS Albers), for buffering and simplifying
BUFFER_CRS = "EPSG:5070"

# Name of the folder on S3 with the missions that the images belong to
SOURCE_MISSION_SET = paths.DRONE_MISSIONS.parent.name

# Load data
pairs = gpd.read_file(paths.SELECTED_PAIRS)
with paths.DRONE_MISSIONS.open("rb") as f:
    missions = gpd.read_file(f)
mission_ids = ", ".join(f"'{m}'" for m in pairs["mission_id"].unique())
with paths.DRONE_IMAGES.open("rb") as f:
    images = gpd.read_file(f, where=f"mission_id IN ({mission_ids})")


def summarize_images(images, polygon):
    """Return the mission attributes that describe a set of images and their polygon.

    These follow the definitions used to create the mission metadata, in
    ofo-catalog-data-prep (*_derived) and ofo-argo (agl_*).

    Args:
        images: Image metadata in EPSG:4326.
        polygon: One-row GeoSeries with the mission polygon, in a projected CRS.
    """
    times = images["datetime_local"]
    first, last = times.min(), times.max()

    pitch_low, pitch_mid, pitch_high = (
        images["camera_pitch"].abs().quantile([0.1, 0.5, 0.9])
    )
    smart_oblique = pitch_high - pitch_low >= 10

    # Altitude above ground, excluding the highest and lowest 10%
    agl = images["photogrammetry_altitude_agl"].dropna()
    agl = agl[(agl > agl.quantile(0.1)) & (agl < agl.quantile(0.9))]

    white_balance = images["white_balance"].value_counts(normalize=True)
    centroid = images.geometry.get_coordinates().mean()
    area_ha = polygon.area.item() / 10_000

    return {
        "camera_pitch_derived": round(pitch_high if smart_oblique else pitch_mid, 2),
        "smart_oblique_derived": smart_oblique,
        "earliest_date_derived": first.strftime("%Y-%m-%d"),
        "earliest_datetime_local_derived": first.strftime("%Y-%m-%d %H:%M:%S"),
        "latest_datetime_local_derived": last.strftime("%Y-%m-%d %H:%M:%S"),
        "single_date_derived": times.dt.date.nunique() == 1,
        "earliest_time_local_derived": first.strftime("%H:%M:%S"),
        "latest_time_local_derived": last.strftime("%H:%M:%S"),
        "earliest_year_derived": first.strftime("%Y"),
        "centroid_lon_derived": centroid["x"],
        "centroid_lat_derived": centroid["y"],
        "image_count_derived": len(images),
        "file_size_derived": round(images["file_size_gb"].sum(), 2),
        "percent_images_rtk_derived": round(images["rtk_fix"].mean() * 100),
        "white_balance_mode_derived": white_balance.index[0],
        "white_balance_pct_mode_derived": round(white_balance.iloc[0] * 100),
        "exposure_median_derived": round(images["exposure"].median(), 6),
        "exposure_cv_derived": round(
            images["exposure"].std() / images["exposure"].median(), 2
        ),
        "area_derived": round(area_ha, 2),
        "image_density_derived": round(len(images) / area_ha, 2),
        "agl_mean": round(agl.mean(), 1),
        "agl_fidelity": round(max(0, 100 - 2 * agl.std())),
    }


def make_subset(pair, subset_id):
    """Return the image and mission metadata for one drone-ground pair's subset."""
    mission = missions[missions["mission_id"] == pair.mission_id].copy()
    mission_images = images[images["mission_id"] == pair.mission_id]
    points = mission_images.geometry.to_crs(BUFFER_CRS)

    # The subset polygon is the simplified convex hull of the images near the plot.
    # Simplifying drops some of the hull's corners, so also drop images now outside it.
    # Use intersects, not within, because the remaining corners are themselves images.
    plot = gpd.GeoSeries([pair.geometry], crs=pairs.crs).to_crs(BUFFER_CRS)
    near_plot = points.intersects(plot.buffer(PLOT_BUFFER_M).item())
    hull = points[near_plot].union_all().convex_hull
    hull = hull.buffer(1)
    polygon = gpd.GeoSeries([hull.simplify(SIMPLIFY_TOLERANCE_M)], crs=BUFFER_CRS)
    if polygon.geom_type.item() != "Polygon" or not polygon.covers(plot).item():
        raise ValueError(f"{subset_id}: images do not surround the ground plot")
    subset_images = mission_images[points.intersects(polygon.item())].copy()

    # Attributes that aren't recomputed here (e.g. nominal values, flight speed, and
    # anomalies) still describe the whole source mission
    for column, value in summarize_images(subset_images, polygon).items():
        mission[column] = value
    # Source mission polygons are all multipolygons, so make this one too
    polygon = polygon.to_crs(missions.crs).map(lambda p: MultiPolygon([p]))
    mission = mission.set_geometry(polygon.values)

    for data in [mission, subset_images]:
        data["mission_subset_id"] = subset_id
        data["plot_id"] = pair.plot_id
        data["source_mission_set"] = SOURCE_MISSION_SET
    return subset_images, mission


def write_gpkg(data, path):
    """Write a GeoDataFrame to a gpkg on S3, with the layer named after the file."""
    with tempfile.TemporaryDirectory() as temp_dir:
        local_path = Path(temp_dir) / path.name
        data.to_file(local_path)
        path.write_bytes(local_path.read_bytes())


# Define all the subsets before writing any, so that a problem with one stops them all
subsets = {}
for pair in pairs.itertuples():
    subset_id = f"{pair.mission_id}_{pair.plot_id}"
    subsets[subset_id] = make_subset(pair, subset_id)

for i, (subset_id, (subset_images, mission)) in enumerate(subsets.items(), start=1):
    subset_dir = paths.MISSION_SUBSETS / subset_id
    write_gpkg(
        subset_images,
        subset_dir / "metadata-images" / f"{subset_id}_image-metadata.gpkg",
    )
    write_gpkg(
        mission,
        subset_dir / "metadata-mission" / f"{subset_id}_mission-metadata.gpkg",
    )
    print(f"[{i}/{len(subsets)}] {subset_id}: {len(subset_images)} images")
