"""ROS-free navigation + mission state machine.

Sign convention: steer > 0 turns RIGHT (clockwise). Matches the Pico mixer (L = thr + steer).
Heading source is GPS course-over-ground (COG), valid only while moving > min_sog_ms:
the rover has NO compass. Without COG it drives straight slowly to obtain one.
"""
import math

R_EARTH = 6371000.0


def haversine_m(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_EARTH * math.asin(math.sqrt(a))


def bearing_deg(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def wrap180(a):
    return (a + 180.0) % 360.0 - 180.0


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


class Params:
    arrive_m = 3.0
    cruise = 0.35            # throttle fraction while navigating
    kp_heading = 1.0         # steer = kp * err/90deg
    min_sog_ms = 0.3
    acquire_s = 6.0          # straight run to get a course
    acquire_thr = 0.25
    avoid_clear_s = 1.5
    avoid_turn_thr = 0.0
    avoid_turn_steer = 0.5
    perception_max_age_s = 1.0
    deploy_timeout_s = 25.0
    retract_timeout_s = 30.0
    pump_s = 20.0
    pump_settle_s = 1.0


class Mission:
    """Call step() at ~5-10 Hz. Returns (thr, steer, actions, status)."""

    def __init__(self, waypoints, params=None):
        self.p = params or Params()
        self.waypoints = list(waypoints)       # [(lat, lon, name)]
        self.idx = 0
        self.state = 'IDLE'
        self.samples = []                      # dicts, appended when a sample is taken
        self._t_state = 0.0
        self._avoid_clear_since = None
        self._avoid_dir = 'L'
        self._sent = set()
        self._last_now = None

    # ---- control -----------------------------------------------------------
    def start(self, now):
        if self.waypoints and self.state in ('IDLE', 'DONE', 'ABORT'):
            self.idx = 0
            self.samples = []
            self._go('ACQUIRE_HEADING', now)

    def abort(self, now):
        self._go('ABORT', now)

    def _go(self, state, now):
        self.state = state
        self._t_state = now
        self._sent = set()

    def _once(self, key, action, actions):
        if key not in self._sent:
            self._sent.add(key)
            actions.append(action)

    # ---- step --------------------------------------------------------------
    def step(self, now, tele, gps, perc):
        """tele: dict from Pico TLM (or None). gps: dict (lat, lon, cog_deg, sog_ms, valid) or None.
        perc: dict with level/clearer and 'age_s' (None = never) or None."""
        acts = []
        dt = 0.0 if self._last_now is None else max(0.0, now - self._last_now)
        self._last_now = now
        if self.state in ('IDLE', 'DONE', 'ABORT'):
            return 0.0, 0.0, acts, self.state
        if tele is None or tele.get('state') != 'AUTO':
            self._t_state += dt          # timers do not run while paused
            return 0.0, 0.0, acts, 'PAUSED(%s)' % (tele or {}).get('state', 'NO_TELEMETRY')

        wp = self.waypoints[self.idx]
        el = now - self._t_state

        # ---------------- sampling sequence (stationary) ----------------
        if self.state == 'SAMPLE_DEPLOY':
            self._once('d', 'reel:D', acts)
            if tele.get('reel') == 'DOWN':
                self._go('SAMPLE_PUMP', now)
            elif el > self.p.deploy_timeout_s:
                self.samples.append({'wp': wp[2], 'error': 'deploy_timeout', 't': now})
                self._go('SAMPLE_RETRACT', now)
            return 0.0, 0.0, acts, self.state
        if self.state == 'SAMPLE_PUMP':
            self._once('p', 'pump:1:%d' % int(self.p.pump_s), acts)
            if el >= self.p.pump_s + self.p.pump_settle_s:
                self.samples.append({
                    'wp': wp[2], 'lat': gps.get('lat') if gps else None, 'lon': gps.get('lon') if gps else None,
                    'ph': tele.get('ph'), 'twater': tele.get('twater'), 'flow': tele.get('flow'),
                    't': now})
                self._go('SAMPLE_RETRACT', now)
            return 0.0, 0.0, acts, self.state
        if self.state == 'SAMPLE_RETRACT':
            self._once('u', 'reel:U', acts)
            if tele.get('reel') == 'UP':
                self.idx += 1
                if self.idx >= len(self.waypoints):
                    self._go('DONE', now)
                else:
                    self._go('ACQUIRE_HEADING', now)
            elif el > self.p.retract_timeout_s:
                self._go('ABORT', now)       # hose not confirmed up: do NOT move
            return 0.0, 0.0, acts, self.state

        # ---------------- moving states ----------------
        if not gps or not gps.get('valid') or gps.get('lat') is None:
            return 0.0, 0.0, acts, 'NO_GPS_FIX'

        # obstacle info (stale or missing perception is treated as STOP)
        level = 'STOP'
        clearer = 'L'
        if perc and perc.get('age_s') is not None and perc['age_s'] <= self.p.perception_max_age_s:
            level = perc.get('level', 'STOP')
            clearer = perc.get('clearer', 'L')

        dist = haversine_m(gps['lat'], gps['lon'], wp[0], wp[1])
        if dist <= self.p.arrive_m:
            self._go('SAMPLE_DEPLOY', now)
            return 0.0, 0.0, acts, 'ARRIVED %s' % wp[2]

        if self.state == 'AVOID':
            if level == 'CLEAR':
                if self._avoid_clear_since is None:
                    self._avoid_clear_since = now
                if now - self._avoid_clear_since >= self.p.avoid_clear_s:
                    self._go('ACQUIRE_HEADING', now)
                    return 0.0, 0.0, acts, 'AVOID_DONE'
            else:
                self._avoid_clear_since = None
            steer = -self.p.avoid_turn_steer if self._avoid_dir == 'L' else self.p.avoid_turn_steer
            return self.p.avoid_turn_thr, steer, acts, 'AVOID(%s)' % self._avoid_dir

        if level == 'STOP':
            self._avoid_dir = clearer
            self._avoid_clear_since = None
            self._go('AVOID', now)
            return 0.0, 0.0, acts, 'AVOID_START'

        cog = gps.get('cog_deg')
        moving = gps.get('sog_ms', 0.0) >= self.p.min_sog_ms and cog is not None
        speed = self.p.cruise * (0.5 if level == 'SLOW' else 1.0)

        if not moving:
            if self.state == 'ACQUIRE_HEADING' and el > self.p.acquire_s:
                self._go('ABORT', now)   # could not get a course (GPS or thrust problem)
                return 0.0, 0.0, acts, 'ABORT_NO_COURSE'
            return self.p.acquire_thr, 0.0, acts, 'ACQUIRING_COURSE'

        if self.state == 'ACQUIRE_HEADING':
            self._go('NAVIGATE', now)
        err = wrap180(bearing_deg(gps['lat'], gps['lon'], wp[0], wp[1]) - cog)
        steer = clamp(self.p.kp_heading * err / 90.0, -1.0, 1.0)
        thr = speed * (1.0 - 0.7 * min(abs(err) / 90.0, 1.0))
        return thr, steer, acts, 'NAVIGATE wp=%s d=%.0fm err=%.0f' % (wp[2], dist, err)
