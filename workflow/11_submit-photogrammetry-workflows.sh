for ID in 01 02 03 04 05 06 07 08 09; do
  argo submit -n argo argo-workflows/metashape-workflow.yaml \
    --name "itd-transferability-$ID" \
    -p CONFIG_LIST="$CONFIGS/config-$ID/config-list-reduced.txt" \
    -p PHOTOGRAMMETRY_CONFIG_ID="$ID" \
    -p COMPLETION_LOG_PATH="$CONFIGS/config-$ID/completion-log-reduced.jsonl" \
    -p SKIP_IF_COMPLETE=true \
    -p TEMP_WORKING_DIR="/data/argo-output/temp-dir/$RUN" \
    -p S3_BUCKET_INTERNAL=ofo-internal \
    -p S3_PHOTOGRAMMETRY_DIR="$RUN" \
    -p AUTOMATE_METASHAPE_IMAGE_TAG=dy-metashape-v2.4.0 \
    -p WORKFLOW_UTILS_IMAGE_TAG=pr-110
done