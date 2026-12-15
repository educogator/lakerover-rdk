"""End-to-end (no hardware): real BridgeCore <-> FakePico (real controller + protocol)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from fake_pico import FakePico                      # noqa: E402
from lakerover_bridge.bridge_core import BridgeCore  # noqa: E402


class Loop:
    """In-memory link between BridgeCore and FakePico."""

    def __init__(self):
        self.fp = FakePico(reel_time=2.0)
        self.t = 0.0
        self.to_x5 = b''
        self.bridge = BridgeCore(self, now=lambda: self.t)

    def write(self, b):                       # X5 -> Pico
        self.to_x5 += self.fp.feed(b, self.t)

    def read(self, n):                        # Pico -> X5
        out, self.to_x5 = self.to_x5[:n], self.to_x5[n:]
        return out

    def run(self, seconds, cmd=(0.0, 0.0), hb=True):
        end = self.t + seconds
        while self.t < end:
            if hb and int(self.t * 1000) % 200 == 0:
                self.bridge.send_heartbeat()
            if int(self.t * 1000) % 100 == 0:
                self.bridge.send_cmd(*cmd)
            self.to_x5 += self.fp.tick(self.t)
            self.bridge.poll()
            self.t = round(self.t + 0.02, 3)


def test_auto_drive_then_heartbeat_loss_failsafe_then_reset():
    L = Loop()
    L.run(3.0)
    assert L.bridge.last_tlm['state'] == 'MANUAL'
    L.fp.inp.rc_mode_high = True
    L.run(2.0, cmd=(0.5, 0.0))
    tl = L.bridge.last_tlm
    assert tl['state'] == 'AUTO' and tl['auth'] == 'X5' and tl['thr_l'] == 50   # 0.5 -> 50 %, below the 60 % cap
    L.run(3.0, cmd=(1.0, 0.0))
    tl = L.bridge.last_tlm
    assert tl['thr_l'] == 60 and tl['thr_r'] == 60                                # THRUST_CAP
    L.run(2.0, cmd=(1.0, 0.0), hb=False)                                          # X5 "crashes"
    tl = L.bridge.last_tlm
    assert tl['state'] == 'FAILSAFE' and tl['thr_l'] == 0 and tl['tl'] == 'R'
    assert any(e[0] == 'HB_LOST' for e in L.bridge.events)
    L.fp.inp.rc_mode_high = False
    L.run(1.0)                                # heartbeat back, still latched
    assert L.bridge.last_tlm['state'] == 'FAILSAFE'
    L.bridge.send_reset()
    L.run(0.5)
    assert ('RST', True, '') in L.bridge.acks
    assert L.bridge.last_tlm['state'] in ('STANDBY', 'MANUAL')


def test_reel_commands_and_failsafe_refusal():
    L = Loop()
    L.run(3.0)
    L.bridge.send_reel('D')
    L.run(1.0)
    assert L.bridge.last_tlm['reel'] == 'MOVING_D'
    L.run(2.0)
    assert L.bridge.last_tlm['reel'] == 'DOWN'
    L.fp.inp.estop_open = True
    L.run(0.5)
    assert L.bridge.last_tlm['state'] == 'FAILSAFE' and L.bridge.last_tlm['estop'] == 1
    L.bridge.send_reel('U')
    L.run(0.3)
    assert ('REEL', False, 'FAILSAFE') in L.bridge.acks
