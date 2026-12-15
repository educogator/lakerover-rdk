"""ROS 2 node: serial bridge between the Pico firmware and the rest of the rover stack.

Publishes   /lakerover/telemetry  std_msgs/String  JSON of the latest $TLM (+ link_age_s)
            /lakerover/events     std_msgs/String  JSON {code, detail, t}
Subscribes  /lakerover/cmd        geometry_msgs/Twist  linear.x = throttle -1..1, angular.z = steer -1..1
            /lakerover/action     std_msgs/String  'reel:D|U|S', 'pump:1:20', 'pump:0', 'rst', 'ping'
The heartbeat is sent at hb_hz ALWAYS. $CMD is only sent while /lakerover/cmd is fresh;
otherwise zero is sent, and the Pico also treats stale commands as neutral.
"""
import json

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from geometry_msgs.msg import Twist

from .bridge_core import BridgeCore


class BridgeNode(Node):
    def __init__(self):
        super().__init__('lakerover_bridge')
        self.declare_parameter('port', '/dev/ttyS1')
        self.declare_parameter('baud', 115200)
        self.declare_parameter('hb_hz', 5.0)
        self.declare_parameter('cmd_hz', 10.0)
        self.declare_parameter('cmd_timeout_s', 0.5)

        import serial  # imported here so the package can be inspected without pyserial
        port = serial.Serial(self.get_parameter('port').value,
                             self.get_parameter('baud').value, timeout=0)
        self.core = BridgeCore(port)

        self.tlm_pub = self.create_publisher(String, '/lakerover/telemetry', 10)
        self.evt_pub = self.create_publisher(String, '/lakerover/events', 10)
        self.create_subscription(Twist, '/lakerover/cmd', self.on_cmd, 10)
        self.create_subscription(String, '/lakerover/action', self.on_action, 10)

        self.cmd = (0.0, 0.0)
        self.cmd_t = None
        self.create_timer(1.0 / self.get_parameter('hb_hz').value, self.core.send_heartbeat)
        self.create_timer(1.0 / self.get_parameter('cmd_hz').value, self.send_cmd)
        self.create_timer(0.02, self.poll)
        self.get_logger().info('bridge up on %s' % self.get_parameter('port').value)

    def on_cmd(self, msg):
        self.cmd = (msg.linear.x, msg.angular.z)
        self.cmd_t = self.get_clock().now()

    def on_action(self, msg):
        try:
            self.core.handle_action(msg.data)
            self.get_logger().info('action %s' % msg.data)
        except ValueError as e:
            self.get_logger().warn(str(e))

    def send_cmd(self):
        fresh = False
        if self.cmd_t is not None:
            age = (self.get_clock().now() - self.cmd_t).nanoseconds / 1e9
            fresh = age <= self.get_parameter('cmd_timeout_s').value
        thr, st = self.cmd if fresh else (0.0, 0.0)
        self.core.send_cmd(thr, st)

    def poll(self):
        for kind, payload in self.core.poll():
            if kind == 'TLM':
                d = dict(payload)
                d['link_age_s'] = 0.0
                self.tlm_pub.publish(String(data=json.dumps(d)))
            elif kind == 'EVT':
                code, detail, t = payload
                self.evt_pub.publish(String(data=json.dumps(
                    {'code': code, 'detail': detail, 't': t})))
                self.get_logger().warn('Pico event %s %s' % (code, detail))
            elif kind == 'ACK':
                typ, ok, reason = payload
                if not ok:
                    self.get_logger().warn('Pico refused %s: %s' % (typ, reason))


def main(args=None):
    rclpy.init(args=args)
    node = BridgeNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            node.core.send_cmd(0.0, 0.0)   # best effort: tell the Pico to stop
        except Exception:
            pass
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
