#!/usr/bin/env python3
"""Fake Pico for testing the X5 side WITHOUT hardware.

Runs the REAL safety controller (firmware/pico2/controller.py) and the real protocol, simulating an RC
transmitter that is on, e-stop closed, and a reel that takes a few seconds. Creates a pseudo-terminal:

    python3 tools/fake_pico.py            # prints e.g. /dev/pts/4
    ros2 run lakerover_bridge bridge_node --ros-args -p port:=/dev/pts/4

Keyboard in the terminal running fake_pico: a = toggle RC mode switch (AUTO), e = toggle e-stop open,
r = send local reset, q = quit.
"""
import os
import pty
import select
import sys
import termios
import time
import tty

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'firmware', 'pico2'))
import config as cfg          # noqa: E402
import proto                  # noqa: E402
from controller import Controller, Inputs   # noqa: E402


class FakePico:
    def __init__(self, reel_time=3.0):
        self.ctl = Controller()
        self.inp = Inputs()
        self.inp.rc_age = 20
        self.parser = proto.LineParser()
        self.hb_t = None
        self.cmd_t = None
        self.reel = 'UP'
        self.reel_until = None
        self.reel_time = reel_time
        self.seq = 0
        self.tlm_t = -1
        self.pending_rst = False
        self.out = None
        self.vbat = 12.9

    def feed(self, data, now):
        """Process bytes from the X5; returns bytes to send back (ACKs)."""
        out = ''
        for typ, f in self.parser.feed(data):
            if typ == 'HB':
                self.hb_t = now
            elif typ == 'CMD' and len(f) == 2:
                self.inp.cmd_thr, self.inp.cmd_str = float(f[0]), float(f[1])
                self.cmd_t = now
            elif typ == 'REEL' and len(f) == 1:
                if self.out and self.out.state == 'FAILSAFE':
                    out += proto.build('ACK', 'REEL', 0, 'FAILSAFE')
                else:
                    if f[0] == 'D' and self.reel != 'DOWN':
                        self.reel, self.reel_until = 'MOVING_D', now + self.reel_time
                    elif f[0] == 'U' and self.reel != 'UP':
                        self.reel, self.reel_until = 'MOVING_U', now + self.reel_time
                    elif f[0] == 'S':
                        self.reel, self.reel_until = 'FAULT', None
                    out += proto.build('ACK', 'REEL', 1)
            elif typ == 'PUMP':
                out += proto.build('ACK', 'PUMP', 1)
            elif typ == 'RST':
                self.pending_rst = True
            elif typ == 'PING':
                out += proto.build('ACK', 'PING', 1)
        return out.encode()

    def tick(self, now):
        """Advance simulation; returns bytes (TLM / EVT / ACK) to send to the X5."""
        out = ''
        ms = int(now * 1000)
        self.inp.hb_age = None if self.hb_t is None else int((now - self.hb_t) * 1000)
        self.inp.cmd_age = None if self.cmd_t is None else int((now - self.cmd_t) * 1000)
        self.inp.rst_request = self.pending_rst
        self.inp.vbat = self.vbat
        if self.reel_until is not None and now >= self.reel_until:
            self.reel = 'DOWN' if self.reel == 'MOVING_D' else 'UP'
            self.reel_until = None
        o = self.ctl.step(ms, self.inp)
        self.out = o
        if self.pending_rst and o.rst_result is not None:
            out += proto.build('ACK', 'RST', 1 if o.rst_result[0] else 0, o.rst_result[1])
        self.pending_rst = False
        for code, detail in o.events:
            out += proto.build('EVT', code, detail)
        if now - self.tlm_t >= cfg.TLM_PERIOD_MS / 1000.0:
            self.tlm_t = now
            self.seq = (self.seq + 1) & 0xFFFF
            out += proto.telemetry(self.seq, o.state, o.auth, self.vbat, 3.2, 28.4, 31.0, 35.0, 41.0, 57.0,
                                   7.12, 0.0, o.tower, self.reel, self.inp.estop_open, o.thr_l, o.thr_r,
                                   self.inp.rc_age, self.inp.hb_age)
        return out.encode()


def main():
    master, slave = pty.openpty()
    print('fake pico on', os.ttyname(slave), '(keys: a=AUTO switch, e=e-stop, r=reset, q=quit)')
    fp = FakePico()
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        while True:
            now = time.monotonic()
            r, _, _ = select.select([master, sys.stdin], [], [], 0.02)
            if master in r:
                try:
                    data = os.read(master, 512)
                except OSError:
                    data = b''
                resp = fp.feed(data, now)
                if resp:
                    os.write(master, resp)
            if sys.stdin in r:
                k = sys.stdin.read(1)
                if k == 'q':
                    break
                if k == 'a':
                    fp.inp.rc_mode_high = not fp.inp.rc_mode_high
                    print('RC mode switch high =', fp.inp.rc_mode_high)
                if k == 'e':
                    fp.inp.estop_open = not fp.inp.estop_open
                    print('e-stop open =', fp.inp.estop_open)
                if k == 'r':
                    fp.pending_rst = True
            resp = fp.tick(time.monotonic())
            if resp:
                os.write(master, resp)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


if __name__ == '__main__':
    main()
