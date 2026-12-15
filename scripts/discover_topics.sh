#!/bin/bash
# Run on the RDK X5 WHILE the camera/StereoNet/YOLO stack is running.
# Prints the real topic names, message types, and one sample of each, so perception params can be fixed.
source /opt/tros/humble/setup.bash
echo "== topics =="; ros2 topic list -t
echo; echo "== depth candidates =="; ros2 topic list | grep -i -E "depth|stereo" || echo "none"
echo; echo "== detection candidates =="; ros2 topic list | grep -i -E "dnn|detect|perception" || echo "none"
for t in $(ros2 topic list | grep -i -E "stereonet_depth|depth_image"); do
  echo; echo "== info $t =="; ros2 topic info "$t"
  timeout 5 ros2 topic echo --once --no-arr "$t" 2>/dev/null | head -20
  timeout 6 ros2 topic hz "$t" 2>/dev/null | tail -3
done
for t in $(ros2 topic list | grep -i -E "hobot_dnn_detection"); do
  echo; echo "== info $t =="; ros2 topic info "$t"
  timeout 5 ros2 topic echo --once "$t" 2>/dev/null | head -40
done
echo; echo "== packages =="; ros2 pkg list | grep -i -E "mipi|stereo|dnn|ai_msgs"
