#!/bin/bash
# Starts the YOLO detector (BPU) from dnn_node_example. It publishes /hobot_dnn_detection.
# IMPORTANT (verify on the board): the camera is already used by the StereoNet launch. The detector must
# read an image from that stream instead of opening the MIPI camera a second time.
# Check what this version of dnn_node_example accepts:
#   ros2 launch dnn_node_example dnn_node_example.launch.py --show-args
# and the image topics that exist (scripts/discover_topics.sh), then set the arguments below.
source /opt/tros/humble/setup.bash
cd "$HOME" && cp -rn /opt/tros/humble/lib/dnn_node_example/config/ . 2>/dev/null
CONFIG=${CONFIG:-config/yolov2workconfig.json}      # Stage 1 used YOLOv2; YOLOv8 configs also exist
exec ros2 launch dnn_node_example dnn_node_example.launch.py \
  dnn_example_config_file:=$CONFIG "$@"
