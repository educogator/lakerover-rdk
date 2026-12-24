# Two AI workloads running together on the RDK X5, 24 Dec 2026

Bench test on the real RDK X5 with the live RDK Stereo Camera over MIPI. StereoNet depth and YOLOv2 detection ran at the same time on the BPU as ROS 2 nodes. YOLO reads the left image published by StereoNet, so only one node opens the camera.

## Result (two runs of 60 s, `bench_node`)

| Workload | Model | Topic | Run 1, 22:35 | Run 2, 22:37 |
|---|---|---|---|---|
| Stereo depth | StereoNet DStereoV2.0, 640x352 | `/StereoNetNode/stereonet_depth` | 10.0 FPS (600 frames) | 10.0 FPS (596 frames) |
| Object detection | YOLOv2 darknet19, 608x608 NV12 | `/hobot_dnn_detection` | 10.0 FPS (602 frames) | 10.0 FPS (578 frames) |

| Resource | Run 1 (start / mid / end) | Run 2 (start / mid / end) |
|---|---|---|
| BPU load | 100 / 91 / 96 % | 98 / 100 / 93 % |
| BPU temperature | 62.2 / 61.2 / 60.0 C | 58.5 / 57.3 / 56.8 C |
| System CPU, average of eight cores | 26 % | 26 % |

Raw output: [run 1](benchmark_20261224_223543.md), [run 2](benchmark_20261224_223739.md).

- The YOLO node log, taken a few minutes earlier in the same session, reported 59 to 93 ms inference time per frame in four consecutive lines.
- For comparison, StereoNet ran at 9.95 FPS on the web overlay earlier the same evening: [01_stereonet_live_hand_test.png](01_stereonet_live_hand_test.png). Running YOLO as well did not lower its frame rate.

## Detection test (30 s, person in front of the live camera, 23:10)

| Label | Detections in 269 messages | Highest confidence |
|---|---|---|
| `person` | 245 | 0.92 |
| `tennis racket` | 213 | 0.71 |
| `tv` | 24 | 0.51 |
| `sports ball` | 1 | 0.42 |

These are the raw labels from the stock YOLOv2 model. **`tennis racket` is a false detection:** no racket was in the scene. The person was wearing a badminton-style jersey, which may have caused it, but this was not tested. Overall accuracy was not measured. Summary file: [yolo_objects_30s.txt](yolo_objects_30s.txt).

## Commands

Terminal 1, StereoNet with the live camera:

```bash
source /opt/tros/humble/setup.bash
ros2 launch hobot_stereonet stereonet_model_web_visual.launch.py use_mipi_cam:=True mipi_channel:=0 mipi_channel2:=2
```

Terminal 2, YOLO on the StereoNet left image:

```bash
source /opt/tros/humble/setup.bash
cd ~ && cp -r /opt/tros/humble/lib/dnn_node_example/config ~/
ros2 run dnn_node_example example --ros-args -p feed_type:=1 -p is_shared_mem_sub:=0 \
  -p ros_img_topic_name:=/StereoNetNode/rectify_left_image \
  -p msg_pub_topic_name:=hobot_dnn_detection -p config_file:=config/yolov2workconfig.json --log-level warn
```

Terminal 3, benchmark:

```bash
source /opt/tros/humble/setup.bash
cd ~/lakerover-rdk/src/lakerover_perception
python3 -m lakerover_perception.bench_node --ros-args -p duration_s:=60.0 -p out_dir:=$HOME/evidence
```

`mipi_channel` and `mipi_channel2` depend on which ribbon is in which port. If near objects have no clear outline in the depth map, left and right are swapped: use `2` and `0` instead.

## Limits

- The BPU is close to full with both models at about 10 FPS, so there is little headroom for a third model.
- Latency is `n/a`: the camera timestamps use a different clock from the system time.
- The depth scale is not calibrated. Distances in metres on the overlay are not claimed, only near and far.
- This is an indoor bench test, not a test on water.
