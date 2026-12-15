"""Benchmark node for Stage 3: measures both AI workloads running together.

Usage (with the perception stack running):
    ros2 run lakerover_perception bench_node --ros-args -p duration_s:=30 -p out_dir:=docs/benchmarks
Writes a Markdown table + the raw `hrut_somstatus` output (BPU / temperature evidence) and prints both.
Per topic: frame count, Hz, latency (header stamp -> arrival) mean / p95, plus system CPU %, temperature.
Note: latency is only meaningful if the camera node stamps messages with the same clock.
"""
import os
import subprocess
import time

import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image

try:
    from ai_msgs.msg import PerceptionTargets
except ImportError:
    PerceptionTargets = None


def read_cpu():
    with open('/proc/stat') as f:
        p = [int(x) for x in f.readline().split()[1:]]
    idle = p[3] + p[4]
    return idle, sum(p)


def read_temps():
    out = {}
    base = '/sys/class/thermal'
    try:
        for z in sorted(os.listdir(base)):
            if z.startswith('thermal_zone'):
                with open(os.path.join(base, z, 'type')) as f:
                    name = f.read().strip()
                with open(os.path.join(base, z, 'temp')) as f:
                    out[name] = int(f.read().strip()) / 1000.0
    except OSError:
        pass
    return out


def somstatus():
    try:
        return subprocess.run(['hrut_somstatus'], capture_output=True, text=True, timeout=10).stdout
    except Exception as e:
        return 'hrut_somstatus not available: %s' % e


class Stats:
    def __init__(self):
        self.n = 0
        self.t0 = None
        self.t1 = None
        self.lat = []

    def add(self, stamp_s):
        now = time.monotonic()
        self.t0 = self.t0 or now
        self.t1 = now
        self.n += 1
        if stamp_s:
            lat = time.time() - stamp_s
            if 0 <= lat < 5:
                self.lat.append(lat * 1000.0)

    def row(self, name, note):
        hz = (self.n - 1) / (self.t1 - self.t0) if self.n > 1 and self.t1 > self.t0 else 0.0
        if self.lat:
            m, p = float(np.mean(self.lat)), float(np.percentile(self.lat, 95))
            lat = '%.0f / %.0f' % (m, p)
        else:
            lat = 'n/a'
        return '| %s | %d | %.1f | %s | %s |' % (name, self.n, hz, lat, note)


class Bench(Node):
    def __init__(self):
        super().__init__('lakerover_bench')
        self.declare_parameter('duration_s', 30.0)
        self.declare_parameter('depth_topic', '/StereoNetNode/stereonet_depth')
        self.declare_parameter('det_topic', '/hobot_dnn_detection')
        self.declare_parameter('out_dir', 'docs/benchmarks')
        self.depth = Stats()
        self.det = Stats()
        self.create_subscription(Image, self.get_parameter('depth_topic').value,
                                 lambda m: self.depth.add(m.header.stamp.sec + m.header.stamp.nanosec * 1e-9),
                                 qos_profile_sensor_data)
        if PerceptionTargets is not None:
            self.create_subscription(PerceptionTargets, self.get_parameter('det_topic').value,
                                     lambda m: self.det.add(m.header.stamp.sec + m.header.stamp.nanosec * 1e-9),
                                     qos_profile_sensor_data)
        self.cpu0 = read_cpu()
        self.temps0 = read_temps()
        self.som_start = somstatus()
        self.start = time.monotonic()
        self.temps_mid = {}
        self.create_timer(1.0, self.tick)

    def tick(self):
        el = time.monotonic() - self.start
        if el >= self.get_parameter('duration_s').value / 2 and not self.temps_mid:
            self.temps_mid = read_temps()
            self.som_mid = somstatus()
        if el >= self.get_parameter('duration_s').value:
            self.finish()

    def finish(self):
        i0, t0 = self.cpu0
        i1, t1 = read_cpu()
        cpu = 100.0 * (1 - (i1 - i0) / float(t1 - t0)) if t1 > t0 else 0.0
        temps = read_temps()
        som_end = somstatus()
        dur = self.get_parameter('duration_s').value
        md = ['# Benchmark (both AI workloads running concurrently)', '',
              'Duration: %.0f s. Date: %s' % (dur, time.strftime('%Y-%m-%d %H:%M:%S')), '',
              '| Workload / topic | Frames | FPS | Latency ms (mean / p95) | Note |',
              '|---|---|---|---|---|',
              self.depth.row('StereoNet depth (BPU)', self.get_parameter('depth_topic').value),
              self.det.row('YOLO detection (BPU)', self.get_parameter('det_topic').value), '',
              '- System CPU average: %.0f %%' % cpu,
              '- Temperatures start: %s' % self.temps0,
              '- Temperatures mid: %s' % self.temps_mid,
              '- Temperatures end: %s' % temps, '',
              '## BPU evidence: hrut_somstatus (start / mid / end)', '```', self.som_start, '---',
              getattr(self, 'som_mid', ''), '---', som_end, '```']
        text = '\n'.join(md)
        out_dir = self.get_parameter('out_dir').value
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, 'benchmark_%s.md' % time.strftime('%Y%m%d_%H%M%S'))
        with open(path, 'w') as f:
            f.write(text)
        print(text)
        print('\nSaved:', path)
        raise SystemExit(0)


def main(args=None):
    rclpy.init(args=args)
    node = Bench()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
