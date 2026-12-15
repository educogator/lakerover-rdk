"""ROS 2 node: waypoint mission + sampling sequence.

Subscribes /lakerover/telemetry, /lakerover/gps, /lakerover/perception (all JSON String)
           /lakerover/mission_cmd (String: 'start' | 'abort')
Publishes  /lakerover/cmd (Twist: linear.x thr, angular.z steer), /lakerover/action (String),
           /lakerover/mission_status (String JSON)
The mission only produces motion while the Pico reports state AUTO (RC mode switch high).
Waypoints: parameter 'waypoints_file' (JSON list of [lat, lon, name]).
Samples are appended to 'samples_file' (JSON lines).
"""
import json
import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from geometry_msgs.msg import Twist

from .nav import Mission, Params


class MissionNode(Node):
    def __init__(self):
        super().__init__('lakerover_mission')
        self.declare_parameter('waypoints_file', 'config/waypoints.json')
        self.declare_parameter('samples_file', 'samples.jsonl')
        self.declare_parameter('rate_hz', 5.0)
        with open(self.get_parameter('waypoints_file').value) as f:
            wps = [tuple(w) for w in json.load(f)]
        self.mission = Mission(wps, Params())
        self.tele = None
        self.tele_t = None
        self.gps = None
        self.perc = None
        self.perc_t = None
        self.n_samples_written = 0
        self.create_subscription(String, '/lakerover/telemetry', self.on_tele, 10)
        self.create_subscription(String, '/lakerover/gps', self.on_gps, 10)
        self.create_subscription(String, '/lakerover/perception', self.on_perc, 10)
        self.create_subscription(String, '/lakerover/mission_cmd', self.on_cmd, 10)
        self.cmd_pub = self.create_publisher(Twist, '/lakerover/cmd', 10)
        self.act_pub = self.create_publisher(String, '/lakerover/action', 10)
        self.st_pub = self.create_publisher(String, '/lakerover/mission_status', 10)
        self.create_timer(1.0 / self.get_parameter('rate_hz').value, self.tick)
        self.get_logger().info('mission ready: %d waypoint(s)' % len(wps))

    def on_tele(self, m):
        self.tele = json.loads(m.data)
        self.tele_t = time.monotonic()

    def on_gps(self, m):
        self.gps = json.loads(m.data)

    def on_perc(self, m):
        self.perc = json.loads(m.data)
        self.perc_t = time.monotonic()

    def on_cmd(self, m):
        now = time.monotonic()
        if m.data == 'start':
            self.mission.start(now)
        elif m.data == 'abort':
            self.mission.abort(now)
        self.get_logger().info('mission_cmd %s -> %s' % (m.data, self.mission.state))

    def tick(self):
        now = time.monotonic()
        tele = self.tele if (self.tele_t and now - self.tele_t < 1.0) else None
        perc = None
        if self.perc and self.perc_t:
            perc = dict(self.perc)
            perc['age_s'] = now - self.perc_t
        thr, steer, acts, status = self.mission.step(now, tele, self.gps, perc)
        tw = Twist()
        tw.linear.x = float(thr)
        tw.angular.z = float(steer)
        self.cmd_pub.publish(tw)
        for a in acts:
            self.act_pub.publish(String(data=a))
            self.get_logger().info('action %s' % a)
        while self.n_samples_written < len(self.mission.samples):
            with open(self.get_parameter('samples_file').value, 'a') as f:
                f.write(json.dumps(self.mission.samples[self.n_samples_written]) + '\n')
            self.n_samples_written += 1
        self.st_pub.publish(String(data=json.dumps(
            {'state': self.mission.state, 'status': status, 'wp_index': self.mission.idx,
             'wp_total': len(self.mission.waypoints), 'samples': len(self.mission.samples)})))


def main(args=None):
    rclpy.init(args=args)
    node = MissionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
