"""File paths for data read and written by the workflow scripts.

Usage, from a script in this folder:

    import paths

    paths.SELECTED_PLOTS

S3 paths are UPath objects, which work like pathlib.Path objects. Non-public buckets,
and writing to public ones, need credentials in the AWS_ACCESS_KEY_ID and
AWS_SECRET_ACCESS_KEY environment variables or in ~/.aws/credentials.
"""

from pathlib import Path

from upath import UPath

S3_ENDPOINT = "https://js2.jetstream-cloud.org:8001"

# Roots
DATA_DIR = Path("/ofo-share/project-data/ofo-itd-transferability_data")
S3_BUCKET_PUBLIC = UPath(
    "s3://ofo-public/",
    anon=True,
    endpoint_url=S3_ENDPOINT,
)
# The same bucket, for writing, which needs credentials
S3_BUCKET_PUBLIC_WRITE = UPath("s3://ofo-public/", endpoint_url=S3_ENDPOINT)

GROUND_REF_PLOTS = (
    DATA_DIR
    / "0_inputs-provided"
    / "ground-reference"
    / "ofo_ground-reference_plots.gpkg"
)
GROUND_REF_TREES = (
    DATA_DIR
    / "0_inputs-provided"
    / "ground-reference"
    / "ofo_ground-reference_trees.gpkg"
)

DRONE_MISSIONS = (
    S3_BUCKET_PUBLIC / "drone" / "missions_03" / "metadata-missions-compiled.gpkg"
)
DRONE_IMAGES = DRONE_MISSIONS.with_name("metadata-images-compiled.gpkg")

SELECTED_PLOTS = (
    DATA_DIR / "1_selected-datasets" / "ground-reference" / "selected-plots.gpkg"
)

SELECTED_DRONE = DATA_DIR / "1_selected-datasets" / "drone" / "selected-missions.gpkg"

SELECTED_PAIRS = (
    DATA_DIR / "1_selected-datasets" / "pairs" / "selected-drone-ground-pairs.gpkg"
)

# Metadata of the subset of images for each selected pair, in <mission_id>_<plot_id>/
MISSION_SUBSETS = S3_BUCKET_PUBLIC_WRITE / "drone" / "mission-subsets_01"

# Photogrammetry settings to compare, one config-<config_id>.yml for each
PHOTOGRAMMETRY_BASE_CONFIGS = Path(__file__).parents[1] / "photogrammetry-configs"

# Photogrammetry configs to run, in config-<config_id>/<mission_id>_<plot_id>.yml. This
# has to be within /ofo-share/argo-data, which the Argo cluster mounts as /data.
PHOTOGRAMMETRY_CONFIGS = Path(
    "/ofo-share/argo-data/argo-input/ofo-itd-transferability/photogrammetry-configs"
)
