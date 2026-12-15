"""ROS 2 node: read NMEA from a USB-serial GPS (NEO-6M) and publish /lakerover/gps (JSON String) at 2 Hz."""
import json

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from .gps import GpsState, parse


class GpsNode(Node):
    def __init__(self):
        super().__init__('lakerover_gps')
        self.declare_parameter('port', '/dev/ttyUSB0')   # VERIFY with ls /dev/ttyUSB* /dev/ttyACM*
        self.declare_parameter('baud', 9600)
        import serial
        self.ser = serial.Serial(self.get_parameter('port').value, self.get_parameter('baud').value, timeout=0)
        self.buf = b''
        self.state = GpsState()
        self.pub = self.create_publisher(String, '/lakerover/gps', 10)
        self.create_timer(0.05, self.poll)
        self.create_timer(0.5, self.publish)

    def poll(self):
        self.buf += self.ser.read(256)
        while b'\n' in self.buf:
            line, self.buf = self.buf.split(b'\n', 1)
            try:
                self.state.update(parse(line.decode('ascii', 'ignore')))
            except Exception:
                pass
        if len(self.buf) > 1000:
            self.buf = b''

    def publish(self):
        self.pub.publish(String(data=json.dumps(self.state.as_dict())))


def main(args=None):
    rclpy.init(args=args)
    node = GpsNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
