#!/bin/bash
# Starts the TROS stereo camera + StereoNet depth (BPU). Run in its own terminal / tmux pane.
# Verified on the RDK X5 on 24 Dec 2026.
# MIPI_LEFT / MIPI_RIGHT depend on which camera ribbon is in which port. If near objects have no clear
# outline in the depth map, left and right are swapped: run with MIPI_LEFT=2 MIPI_RIGHT=0.
source /opt/tros/humble/setup.bash
MIPI_LEFT=${MIPI_LEFT:-0}
MIPI_RIGHT=${MIPI_RIGHT:-2}
exec ros2 launch hobot_stereonet stereonet_model_web_visual.launch.py \
  use_mipi_cam:=True mipi_channel:="$MIPI_LEFT" mipi_channel2:="$MIPI_RIGHT" "$@"
