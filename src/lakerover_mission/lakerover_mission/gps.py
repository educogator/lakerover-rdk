"""NMEA parsing (GGA + RMC) without external libraries. ROS-free."""


def nmea_ok(line):
    line = line.strip()
    if not line.startswith('$') or '*' not in line:
        return False
    body, _, cs = line[1:].rpartition('*')
    try:
        want = int(cs[:2], 16)
    except ValueError:
        return False
    c = 0
    for ch in body:
        c ^= ord(ch)
    return c == want


def _deg(v, hemi):
    if not v:
        return None
    dot = v.index('.')
    d = int(v[:dot - 2])
    m = float(v[dot - 2:])
    r = d + m / 60.0
    return -r if hemi in ('S', 'W') else r


def parse(line):
    """Returns dict with any of: lat, lon, sats, fix, sog_ms, cog_deg, valid; or None."""
    if not nmea_ok(line):
        return None
    f = line.strip()[1:].split('*')[0].split(',')
    kind = f[0][-3:]
    try:
        if kind == 'GGA' and len(f) >= 8:
            return {'kind': 'GGA', 'lat': _deg(f[2], f[3]), 'lon': _deg(f[4], f[5]),
                    'fix': int(f[6] or 0), 'sats': int(f[7] or 0)}
        if kind == 'RMC' and len(f) >= 9:
            return {'kind': 'RMC', 'valid': f[2] == 'A', 'lat': _deg(f[3], f[4]),
                    'lon': _deg(f[5], f[6]),
                    'sog_ms': float(f[7] or 0) * 0.514444,
                    'cog_deg': float(f[8]) if f[8] else None}
    except (ValueError, IndexError):
        return None
    return None


class GpsState:
    """Merge GGA/RMC into one state."""

    def __init__(self):
        self.lat = self.lon = None
        self.fix = 0
        self.sats = 0
        self.sog_ms = 0.0
        self.cog_deg = None
        self.valid = False

    def update(self, msg):
        if not msg:
            return
        if msg['kind'] == 'GGA':
            self.fix, self.sats = msg['fix'], msg['sats']
            if msg['lat'] is not None:
                self.lat, self.lon = msg['lat'], msg['lon']
        else:
            self.valid = msg['valid']
            self.sog_ms = msg['sog_ms']
            self.cog_deg = msg['cog_deg']
            if msg['valid'] and msg['lat'] is not None:
                self.lat, self.lon = msg['lat'], msg['lon']

    def as_dict(self):
        return {'lat': self.lat, 'lon': self.lon, 'fix': self.fix if self.valid or self.fix else 0,
                'valid': self.valid, 'sats': self.sats, 'sog_ms': self.sog_ms, 'cog_deg': self.cog_deg}
