# Purpose: Detect trees in benchmarking CHM using lidR lmf, and save results to a gpkg

#### Setup

# Load necessary packages
library(tidyverse)
library(sf)
library(terra)
library(lidR)

# Configure packages
set_lidr_threads(8)


# PATHS

CHM_FILEPATH = "/ofo-share/project-data/itd-transferability_data/tdf-r-comparison/input-data/composite1_chm-mesh.tif"
DETECTIONS_FILEPATH = "/ofo-share/project-data/itd-transferability_data/tdf-r-comparison/detections/ttops_lidr_composite1_v01.gpkg"


## Functions

# Function to create a variable radius window function for LMF
make_win_fun <- function(a, b, c, diam_min, diam_max) {
  win_fun <- function(x) {
    win <- a + b*x + c*x^2
    win[win < diam_min] = diam_min
    win[win > diam_max] = diam_max
    return(win)
  }
  return(win_fun)
}

# Function to resample and smooth a CHM
resample_and_smooth_chm = function(chm, res, smooth_width) {
  chm_resamp <- terra::project(chm, terra::crs(chm), res = res, method = "bilinear")
  chm_smooth <- terra::focal(chm_resamp, w = matrix(1, smooth_width, smooth_width), mean, na.rm = TRUE)
  return(chm_smooth)
}

# Function to predict trees from a prepped (resampled and smoothed) CHM
predict_trees_from_chm <- function(chm, lmf_a, lmf_b, lmf_c, lmf_diam_min, lmf_diam_max) {
  win_fun <- make_win_fun(lmf_a, lmf_b, lmf_c, lmf_diam_min, lmf_diam_max)
  ttops <- lidR::locate_trees(chm, algorithm = lmf(ws = win_fun, shape = "circular", hmin = 5), )
  return(ttops)
}




# Load CHM
chm = rast(CHM_FILEPATH)

chm = terra::project(chm, terra::crs(chm), res = 0.2656907782329941, method = "bilinear")

# Predict trees for a single plot, using a single parameter set
ttops <- predict_trees_from_chm(
    chm = chm,
    lmf_a = 0,
    lmf_b = 0.11,
    lmf_c = 0,
    lmf_diam_min = 0.5,
    lmf_diam_max = 100
)

ttops = ttops[ttops$Z >= 5, ] # Filter out trees below 5m height

# Write predicted trees
st_write(ttops, DETECTIONS_FILEPATH, delete_dsn = TRUE)

