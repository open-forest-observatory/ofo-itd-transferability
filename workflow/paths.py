"""File paths for data read and written by the workflow scripts.

Usage, from a script in this folder:

    import paths

    paths.SELECTED_PLOTS

S3 paths are UPath objects, which work like pathlib.Path objects. Non-public buckets
need credentials in the AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY environment
variables or in ~/.aws/credentials.
"""

from pathlib import Path

from upath import UPath

# Roots
DATA_DIR = Path("/ofo-share/project-data/ofo-itd-transferability_data")
S3_BUCKET_PUBLIC = UPath(
    "s3://ofo-public/",
    endpoint_url="https://js2.jetstream-cloud.org:8001",
)

# Inputs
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

# Outputs
SELECTED_PLOTS = DATA_DIR / "ground-ref" / "selected-plots.gpkg"
