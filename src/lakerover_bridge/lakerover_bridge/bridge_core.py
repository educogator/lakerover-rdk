"""ROS-free core of the serial bridge (testable with a fake serial port)."""
import time

from . import protocol as proto


class BridgeCore:
    """Talks the Pico protocol over any object with read(n)/write(bytes) methods."""

    def __init__(self, port, now=time.monotonic):
        self.port = port
        self.now = now
        self.parser = proto.LineParser()
        self.hb_seq = 0
        self.last_tlm = None          # dict from proto.parse_telemetry
        self.last_tlm_t = None
        self.acks = []                # (type, ok, reason)
        self.events = []              # (code, detail, t)
        self.tx_lines = 0

    # ---- outgoing --------------------------------------------------------
    def _send(self, line):
        self.port.write(line.encode('ascii'))
        self.tx_lines += 1

    def send_heartbeat(self):
        self.hb_seq = (self.hb_seq + 1) & 0xFFFF
        self._send(proto.build('HB', self.hb_seq))

    def send_cmd(self, thr, steer):
        """thr, steer in -1..1 -> integer percent."""
        t = int(round(max(-1.0, min(1.0, thr)) * 100))
        s = int(round(max(-1.0, min(1.0, steer)) * 100))
        self._send(proto.build('CMD', t, s))

    def send_reel(self, c):
        if c not in ('D', 'U', 'S'):
            raise ValueError('reel command must be D, U or S')
        self._send(proto.build('REEL', c))

    def send_pump(self, on, seconds=0):
        self._send(proto.build('PUMP', 1 if on else 0, int(seconds)))

    def send_reset(self):
        self._send(proto.build('RST'))

    def send_ping(self):
        self._send(proto.build('PING'))

    def handle_action(self, text):
        """Text actions from the /lakerover/action topic: 'reel:D', 'pump:1:20', 'pump:0', 'rst', 'ping'."""
        parts = text.strip().split(':')
        key = parts[0].lower()
        if key == 'reel' and len(parts) == 2:
            self.send_reel(parts[1].upper())
        elif key == 'pump' and len(parts) >= 2:
            self.send_pump(parts[1] == '1', float(parts[2]) if len(parts) > 2 else 0)
        elif key == 'rst':
            self.send_reset()
        elif key == 'ping':
            self.send_ping()
        else:
            raise ValueError('unknown action: %r' % text)

    # ---- incoming --------------------------------------------------------
    def poll(self):
        """Read available bytes, update state. Returns list of new (type, payload) items."""
        try:
            data = self.port.read(512)
        except Exception:
            data = b''
        new = []
        for typ, f in self.parser.feed(data):
            if typ == 'TLM':
                d = proto.parse_telemetry(f)
                if d is not None:
                    self.last_tlm = d
                    self.last_tlm_t = self.now()
                    new.append(('TLM', d))
            elif typ == 'ACK' and len(f) >= 2:
                a = (f[0], f[1] == '1', f[2] if len(f) > 2 else '')
                self.acks.append(a)
                new.append(('ACK', a))
            elif typ == 'EVT' and f:
                e = (f[0], f[1] if len(f) > 1 else '', self.now())
                self.events.append(e)
                new.append(('EVT', e))
        return new

    def link_age(self):
        """Seconds since last telemetry (None if never)."""
        return None if self.last_tlm_t is None else self.now() - self.last_tlm_t
