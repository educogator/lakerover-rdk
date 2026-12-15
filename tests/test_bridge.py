import filecmp
import os

from lakerover_bridge.bridge_core import BridgeCore
from lakerover_bridge import protocol as proto

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class FakePort:
    def __init__(self):
        self.tx = b''
        self.rx = b''

    def write(self, b):
        self.tx += b

    def read(self, n):
        out, self.rx = self.rx[:n], self.rx[n:]
        return out


def lines(port):
    return [proto.parse(l) for l in port.tx.decode().splitlines()]


def test_protocol_copy_is_identical_to_firmware():
    a = os.path.join(ROOT, 'firmware', 'pico2', 'proto.py')
    b = os.path.join(ROOT, 'src', 'lakerover_bridge', 'lakerover_bridge', 'protocol.py')
    assert filecmp.cmp(a, b, shallow=False), 'run scripts/sync_protocol.sh'


def test_outgoing_commands():
    p = FakePort()
    b = BridgeCore(p)
    b.send_heartbeat()
    b.send_heartbeat()
    b.send_cmd(0.5, -0.25)
    b.send_cmd(5, -5)               # clamped
    b.handle_action('reel:d')
    b.handle_action('pump:1:20')
    b.handle_action('pump:0')
    b.handle_action('rst')
    assert lines(p) == [('HB', ['1']), ('HB', ['2']), ('CMD', ['50', '-25']), ('CMD', ['100', '-100']),
                        ('REEL', ['D']), ('PUMP', ['1', '20']), ('PUMP', ['0', '0']), ('RST', [])]


def test_bad_actions_rejected():
    b = BridgeCore(FakePort())
    for bad in ('reel:X', 'pump', 'fly', 'reel'):
        try:
            b.handle_action(bad)
            assert False, bad
        except ValueError:
            pass


def test_incoming_telemetry_ack_event():
    p = FakePort()
    t = [100.0]
    b = BridgeCore(p, now=lambda: t[0])
    assert b.link_age() is None
    tlm = proto.telemetry(1, 'AUTO', 'X5', 12.9, None, 28.0, None, None, None, None, None,
                          0.0, 'G', 'UP', False, 10, 10, 20, 100)
    p.rx = (tlm + proto.build('ACK', 'REEL', 0, 'FAILSAFE') + proto.build('EVT', 'ESTOP', 'open')
            + 'junk\n').encode()
    new = b.poll()
    kinds = [k for k, _ in new]
    assert kinds == ['TLM', 'ACK', 'EVT']
    assert b.last_tlm['state'] == 'AUTO' and b.last_tlm['vbat'] == 12.9
    assert b.acks[0] == ('REEL', False, 'FAILSAFE')
    assert b.events[0][:2] == ('ESTOP', 'open')
    t[0] = 101.5
    assert abs(b.link_age() - 1.5) < 1e-9
    assert b.parser.bad == 1
