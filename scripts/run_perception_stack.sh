#!/bin/bash
# Starts the TROS stereo camera + StereoNet depth (BPU). Run in its own terminal / tmux pane.
# Launch file names and arguments are taken from the D-Robotics hobot_stereonet documentation;
# if your installed version differs, list them with:
#   ls /opt/tros/humble/share/hobot_stereonet/launch/
#   ros2 launch hobot_stereonet <file> --show-args
source /opt/tros/humble/setup.bash
STEREO_LAUNCH=${STEREO_LAUNCH:-stereonet_model_web_visual.launch.py}
cd /opt/tros/humble/share/hobot_stereonet/ || exit 1
exec ros2 launch hobot_stereonet "$STEREO_LAUNCH" \
  mipi_image_width:=640 mipi_image_height:=352 mipi_image_framerate:=30.0 \
  need_rectify:=False pc_max_depth:=5.0
