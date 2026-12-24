#!/bin/bash
# Starts the YOLO detector (BPU) next to StereoNet. It publishes /hobot_dnn_detection.
# YOLO reads the left image published by StereoNet, so the MIPI camera is opened only once.
# Start scripts/run_perception_stack.sh first. Verified on the RDK X5 on 24 Dec 2026 with YOLOv2.
source /opt/tros/humble/setup.bash
cd "$HOME" && cp -rn /opt/tros/humble/lib/dnn_node_example/config/ . 2>/dev/null
CONFIG=${CONFIG:-config/yolov2workconfig.json}
IMAGE_TOPIC=${IMAGE_TOPIC:-/StereoNetNode/rectify_left_image}
exec ros2 run dnn_node_example example --ros-args \
  -p feed_type:=1 -p is_shared_mem_sub:=0 \
  -p ros_img_topic_name:="$IMAGE_TOPIC" \
  -p msg_pub_topic_name:=hobot_dnn_detection \
  -p config_file:="$CONFIG" --log-level warn
