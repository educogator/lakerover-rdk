"""ROS 2 node: fuse StereoNet depth with YOLO detections into /lakerover/perception (JSON String).

Inputs (topic names are PARAMETERS - run scripts/discover_topics.sh on the board and fix them):
  depth_topic  sensor_msgs/Image                 default /StereoNetNode/stereonet_depth
  det_topic    ai_msgs/PerceptionTargets          default /hobot_dnn_detection
Output: /lakerover/perception at the depth frame rate.
"""
import json
import time
from collections import deque

import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import String
from sensor_msgs.msg import Image

from . import fusion

try:
    from ai_msgs.msg import PerceptionTargets
except ImportError:          # depth-only mode (e.g. development PC)
    PerceptionTargets = None


def parse_targets(msg):
    """Defensive parse of ai_msgs/PerceptionTargets -> [{cls, conf, box}]."""
    out = []
    for t in getattr(msg, 'targets', []):
        cls = getattr(t, 'type', '')
        for roi in getattr(t, 'rois', []):
            rect = getattr(roi, 'rect', None)
            if rect is None:
                continue
            out.append({'cls': cls,
                        'conf': float(getattr(roi, 'confidence', 0.0)),
                        'box': (rect.x_offset, rect.y_offset, rect.width, rect.height)})
    return out


class PerceptionNode(Node):
    def __init__(self):
        super().__init__('lakerover_perception')
        P = self.declare_parameter
        P('depth_topic', '/StereoNetNode/stereonet_depth')
        P('det_topic', '/hobot_dnn_detection')
        P('det_width', 640)           # VERIFY: input size the detector reports boxes in
        P('det_height', 352)
        P('depth_scale', 1.0)         # multiply depth values to get metres
        P('stop_m', 1.5)
        P('slow_m', 3.0)
        P('roi_top', 0.35)
        P('roi_bottom', 0.85)
        P('det_max_age_s', 0.5)

        self.dets = []
        self.det_t = None
        self.det_times = deque(maxlen=30)
        self.depth_times = deque(maxlen=30)
        self.pub = self.create_publisher(String, '/lakerover/perception', 10)
        self.create_subscription(Image, self.get_parameter('depth_topic').value,
                                 self.on_depth, qos_profile_sensor_data)
        if PerceptionTargets is not None:
            self.create_subscription(PerceptionTargets, self.get_parameter('det_topic').value,
                                     self.on_det, qos_profile_sensor_data)
        else:
            self.get_logger().warn('ai_msgs not found: depth-only mode')
        self.get_logger().info('perception up (depth=%s det=%s)' % (
            self.get_parameter('depth_topic').value, self.get_parameter('det_topic').value))

    @staticmethod
    def _hz(times):
        if len(times) < 2:
            return 0.0
        dt = times[-1] - times[0]
        return (len(times) - 1) / dt if dt > 0 else 0.0

    def on_det(self, msg):
        self.dets = parse_targets(msg)
        self.det_t = time.monotonic()
        self.det_times.append(self.det_t)

    def on_depth(self, msg):
        now = time.monotonic()
        self.depth_times.append(now)
        enc = msg.encoding
        if enc in ('32FC1',):
            arr = np.frombuffer(msg.data, dtype=np.float32)
        elif enc in ('64FC1',):
            arr = np.frombuffer(msg.data, dtype=np.float64)
        elif enc in ('16UC1', 'mono16'):
            arr = np.frombuffer(msg.data, dtype=np.uint16)
        else:
            self.get_logger().warn('unsupported depth encoding %s' % enc, throttle_duration_sec=5.0)
            return
        try:
            arr = arr.reshape(msg.height, msg.width)
        except ValueError:
            row = msg.step // arr.itemsize
            arr = arr.reshape(msg.height, row)[:, :msg.width]
        depth = fusion.depth_to_m(arr, enc, self.get_parameter('depth_scale').value)
        dets = self.dets if (self.det_t is not None and
                             now - self.det_t <= self.get_parameter('det_max_age_s').value) else []
        rep = fusion.build_report(
            depth, dets,
            (self.get_parameter('det_width').value, self.get_parameter('det_height').value),
            self.get_parameter('stop_m').value, self.get_parameter('slow_m').value,
            (self.get_parameter('roi_top').value, self.get_parameter('roi_bottom').value))
        rep['t'] = time.time()
        rep['fps_depth'] = round(self._hz(self.depth_times), 1)
        rep['fps_det'] = round(self._hz(self.det_times), 1)
        self.pub.publish(String(data=json.dumps(rep)))


def main(args=None):
    rclpy.init(args=args)
    node = PerceptionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
