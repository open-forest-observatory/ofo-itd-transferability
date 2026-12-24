# Purpose: Detect trees in the benchmarking CHM dataset using TDF geometric detector and save the
# results to a gpkg
DATA_DIR="/ofo-share/project-data/itd-transferability_data/tdf-r-comparison"

docker run --rm --user "$(id -u):$(id -g)" \
    -v "${DATA_DIR}:/data" \
    ghcr.io/open-forest-observatory/tree-detection-framework:latest \
    python -m tree_detection_framework.entrypoints.detect_geometric_two_stage \
        /data/input-data/composite1_chm-mesh.tif \
        /data/detections/ttops_tdf-geometric_composite1_v01.gpkg \
        --tree-top-detector-kwargs '{"a": 0, "b": 0.055, "c": 0.0, "min_ht": 5}' \
        --resolution 0.2656907782329941
