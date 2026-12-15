# proto.py - LakeRover Pico <-> RDK X5 line protocol.
# Works on MicroPython (Pico 2) and CPython (RDK X5, PC tests).
# Spec: docs/PICO_X5_PROTOCOL.md.  Keep this file identical to
# src/lakerover_bridge/lakerover_bridge/protocol.py (scripts/sync_protocol.sh copies it).

MAX_LEN = 120
STATES = ('BOOT', 'STANDBY', 'MANUAL', 'AUTO', 'FAILSAFE')


def checksum(body):
    c = 0
    for ch in body:
        c ^= ord(ch)
    return c


def f1(v):
    return '' if v is None else '%.1f' % v


def f2(v):
    return '' if v is None else '%.2f' % v


def _fmt(v):
    if v is None:
        return ''
    if v is True:
        return '1'
    if v is False:
        return '0'
    return str(v)


def build(typ, *fields):
    """Return a complete protocol line including '$', checksum and newline."""
    body = typ
    for f in fields:
        body = body + ',' + _fmt(f)
    return '$%s*%02X\n' % (body, checksum(body))


def parse(line):
    """Parse one line (str, with or without newline).
    Returns (type, [fields]) or None when malformed / bad checksum."""
    line = line.strip()
    if len(line) < 4 or len(line) > MAX_LEN or line[0] != '$':
        return None
    star = line.rfind('*')
    if star < 0 or len(line) - star != 3:
        return None
    body = line[1:star]
    try:
        given = int(line[star + 1:], 16)
    except ValueError:
        return None
    if checksum(body) != given:
        return None
    parts = body.split(',')
    return parts[0], parts[1:]


class LineParser:
    """Feed raw bytes; get parsed (type, fields) tuples. Never blocks, never raises."""

    def __init__(self):
        self.buf = bytearray()
        self.bad = 0        # lines with bad checksum / format
        self.overflow = 0   # buffer overflows without newline
        self.good = 0

    def feed(self, data):
        out = []
        if not data:
            return out
        self.buf.extend(data)
        while True:
            i = self.buf.find(b'\n')
            if i < 0:
                break
            raw = bytes(self.buf[:i])
            self.buf = self.buf[i + 1:]
            try:
                text = raw.decode('ascii')
            except Exception:
                self.bad += 1
                continue
            if not text.strip():
                continue
            msg = parse(text)
            if msg is None:
                self.bad += 1
            else:
                self.good += 1
                out.append(msg)
        if len(self.buf) > 2 * MAX_LEN:
            self.buf = bytearray()
            self.overflow += 1
        return out


def telemetry(seq, state, auth, vbat, ibat, twater, tbat, tbox, thot, rh, ph,
              flow, tl, reel, estop, thr_l, thr_r, rc_age, hb_age):
    return build('TLM', seq, state, auth, f2(vbat), f2(ibat), f1(twater), f1(tbat),
                 f1(tbox), f1(thot), f1(rh), f2(ph), f2(flow), tl, reel,
                 1 if estop else 0, int(round(thr_l)), int(round(thr_r)),
                 -1 if rc_age is None else int(rc_age),
                 -1 if hb_age is None else int(hb_age))


TLM_FIELDS = ('seq', 'state', 'auth', 'vbat', 'ibat', 'twater', 'tbat', 'tbox', 'thot',
              'rh', 'ph', 'flow', 'tl', 'reel', 'estop', 'thr_l', 'thr_r',
              'rc_age', 'hb_age')


def parse_telemetry(fields):
    """Convert the field list of a $TLM line into a dict with numbers (None when empty)."""
    if len(fields) != len(TLM_FIELDS):
        return None
    d = {}
    for name, raw in zip(TLM_FIELDS, fields):
        if name in ('state', 'auth', 'tl', 'reel'):
            d[name] = raw
        elif raw == '':
            d[name] = None
        else:
            try:
                d[name] = float(raw) if name not in ('seq', 'estop', 'thr_l', 'thr_r',
                                                     'rc_age', 'hb_age') else int(raw)
            except ValueError:
                return None
    return d
