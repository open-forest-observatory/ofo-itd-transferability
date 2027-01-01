"""
Create the configs for running photogrammetry on each mission subset (from script 08)
with each set of photogrammetry settings.

Each file in paths.PHOTOGRAMMETRY_BASE_CONFIGS, config-<config_id>.yml, is one set of
settings. For each, writes to paths.PHOTOGRAMMETRY_CONFIGS/config-<config_id>/:

    <mission_id>_<plot_id>.yml: Copy of the base config with the subset's details added
    config-list.txt: Names of all of those files

Then run metashape-workflow.yaml, in ofo-argo, once per config ID, with its config list
as CONFIG_LIST and the config ID as PHOTOGRAMMETRY_CONFIG_ID.
"""

import geopandas as gpd
import paths
import yaml

pairs = gpd.read_file(paths.SELECTED_PAIRS)
source_dir = paths.DRONE_MISSIONS.parent

# Define the settings that are specific to each subset, by section of the config
subset_settings = {}
for pair in pairs.itertuples():
    subset_id = f"{pair.mission_id}_{pair.plot_id}"
    image_metadata = (
        paths.MISSION_SUBSETS
        / subset_id
        / "metadata-images"
        / f"{subset_id}_image-metadata.gpkg"
    )
    subset_settings[subset_id] = {
        "project": {
            "project_name": subset_id,
            # The workflow downloads the images to a folder with this name
            "photo_path": f"__DOWNLOADED__/{pair.mission_id}_images",
        },
        # Download the images from the source mission, but only the ones in the subset
        "argo": {
            "s3_imagery_download": (source_dir / pair.mission_id).path,
            "s3_imagery_subset_path": image_metadata.path,
        },
    }

base_config_paths = sorted(paths.PHOTOGRAMMETRY_BASE_CONFIGS.glob("config-*.yml"))
for base_config_path in base_config_paths:
    output_dir = paths.PHOTOGRAMMETRY_CONFIGS / base_config_path.stem
    output_dir.mkdir(parents=True, exist_ok=True)

    for subset_id, settings in subset_settings.items():
        config = yaml.safe_load(base_config_path.read_text())
        for section, values in settings.items():
            config[section].update(values)
        config_text = yaml.safe_dump(config, sort_keys=False)
        (output_dir / f"{subset_id}.yml").write_text(config_text)

    config_list = "".join(f"{subset_id}.yml\n" for subset_id in subset_settings)
    (output_dir / "config-list.txt").write_text(config_list)
    print(f"{output_dir}: {len(subset_settings)} configs")
