from lakerover_mission import gps
from lakerover_mission.nav import (Mission, Params, bearing_deg, haversine_m, wrap180)


def nm(body):
    c = 0
    for ch in body:
        c ^= ord(ch)
    return '$%s*%02X' % (body, c)


def test_nmea_parse():
    gga = nm('GPGGA,123519,0504.500,N,10056.100,E,1,08,0.9,10.0,M,0.0,M,,')
    rmc = nm('GPRMC,123519,A,0504.500,N,10056.100,E,2.0,90.0,141226,,,A')
    s = gps.GpsState()
    s.update(gps.parse(gga))
    s.update(gps.parse(rmc))
    assert abs(s.lat - (5 + 4.5 / 60)) < 1e-9 and abs(s.lon - (100 + 56.1 / 60)) < 1e-9
    assert s.sats == 8 and s.valid and abs(s.sog_ms - 2 * 0.514444) < 1e-6 and s.cog_deg == 90.0
    assert gps.parse(gga[:-1] + '0') is None            # bad checksum
    assert gps.parse('garbage') is None


def test_geo_helpers():
    assert abs(haversine_m(0, 0, 0, 1) - 111195) < 200
    assert abs(bearing_deg(0, 0, 1, 0) - 0) < 1e-6
    assert abs(bearing_deg(0, 0, 0, 1) - 90) < 1e-6
    assert wrap180(190) == -170 and wrap180(-190) == 170


TELE = {'state': 'AUTO', 'reel': 'UP', 'ph': 7.1, 'twater': 29.0, 'flow': 1.2}


def g(lat, lon, cog=0.0, sog=1.0, valid=True):
    return {'lat': lat, 'lon': lon, 'cog_deg': cog, 'sog_ms': sog, 'valid': valid}


CLEAR = {'level': 'CLEAR', 'clearer': 'L', 'age_s': 0.1}


def test_idle_and_pause_produce_no_motion():
    m = Mission([(0.001, 0, 'A')])
    assert m.step(0, TELE, g(0, 0), CLEAR)[:2] == (0.0, 0.0)
    m.start(0)
    thr, st, acts, status = m.step(1, dict(TELE, state='MANUAL'), g(0, 0), CLEAR)
    assert (thr, st) == (0.0, 0.0) and status.startswith('PAUSED')
    thr, st, acts, status = m.step(2, None, g(0, 0), CLEAR)
    assert (thr, st) == (0.0, 0.0) and 'NO_TELEMETRY' in status


def test_no_fix_stops():
    m = Mission([(0.001, 0, 'A')])
    m.start(0)
    assert m.step(1, TELE, g(0, 0, valid=False), CLEAR)[:2] == (0.0, 0.0)


def test_navigation_steers_towards_waypoint():
    m = Mission([(0.001, 0.0, 'A')])           # due north
    m.start(0)
    m.step(0.1, TELE, g(0, 0, cog=0), CLEAR)   # moving, goes NAVIGATE
    thr, st, _, status = m.step(0.2, TELE, g(0, 0, cog=0), CLEAR)
    assert thr > 0 and abs(st) < 0.05          # straight
    thr, st, _, _ = m.step(0.3, TELE, g(0, 0, cog=270), CLEAR)   # heading west, target north -> turn right
    assert st > 0.9
    thr, st, _, _ = m.step(0.4, TELE, g(0, 0, cog=90), CLEAR)    # heading east -> turn left
    assert st < -0.9


def test_acquire_course_then_abort():
    m = Mission([(0.001, 0, 'A')])
    m.start(0)
    thr, st, _, status = m.step(1, TELE, g(0, 0, sog=0.0, cog=None), CLEAR)
    assert thr == Params.acquire_thr and st == 0 and status == 'ACQUIRING_COURSE'
    thr, st, _, status = m.step(Params.acquire_s + 1, TELE, g(0, 0, sog=0.0, cog=None), CLEAR)
    assert (thr, st) == (0.0, 0.0) and m.state == 'ABORT'


def test_obstacle_stop_then_avoid_then_resume():
    m = Mission([(0.01, 0, 'A')])
    m.start(0)
    m.step(0.1, TELE, g(0, 0), CLEAR)
    stop = {'level': 'STOP', 'clearer': 'R', 'age_s': 0.1}
    thr, st, _, status = m.step(0.2, TELE, g(0, 0), stop)
    assert thr == 0 and m.state == 'AVOID'
    thr, st, _, status = m.step(0.3, TELE, g(0, 0), stop)
    assert st > 0 and thr == 0                 # turning right (clearer side) in place
    m.step(0.4, TELE, g(0, 0), CLEAR)
    m.step(0.4 + Params.avoid_clear_s + 0.1, TELE, g(0, 0), CLEAR)
    assert m.state == 'ACQUIRE_HEADING'


def test_stale_perception_is_treated_as_stop():
    m = Mission([(0.01, 0, 'A')])
    m.start(0)
    old = {'level': 'CLEAR', 'clearer': 'L', 'age_s': 5.0}
    thr, st, _, _ = m.step(0.1, TELE, g(0, 0), old)
    assert thr == 0 and m.state == 'AVOID'
    m2 = Mission([(0.01, 0, 'A')])
    m2.start(0)
    assert m2.step(0.1, TELE, g(0, 0), None)[0] == 0


def test_full_sampling_sequence():
    m = Mission([(0.0, 0.00001, 'A')])         # ~1 m away -> arrives at once
    m.start(0)
    thr, st, acts, status = m.step(1, TELE, g(0, 0), CLEAR)
    assert status.startswith('ARRIVED') and m.state == 'SAMPLE_DEPLOY'
    _, _, acts, _ = m.step(2, TELE, g(0, 0), CLEAR)
    assert acts == ['reel:D']
    _, _, acts, _ = m.step(3, TELE, g(0, 0), CLEAR)
    assert acts == []                          # command sent only once
    m.step(4, dict(TELE, reel='DOWN'), g(0, 0), CLEAR)
    assert m.state == 'SAMPLE_PUMP'
    _, _, acts, _ = m.step(5, dict(TELE, reel='DOWN'), g(0, 0), CLEAR)
    assert acts == ['pump:1:20']
    m.step(5 + Params.pump_s + 2, dict(TELE, reel='DOWN'), g(0, 0), CLEAR)
    assert m.state == 'SAMPLE_RETRACT' and len(m.samples) == 1 and m.samples[0]['ph'] == 7.1
    _, _, acts, _ = m.step(40, dict(TELE, reel='MOVING_U'), g(0, 0), CLEAR)
    assert acts == ['reel:U'] and m.state == 'SAMPLE_RETRACT'
    m.step(41, dict(TELE, reel='UP'), g(0, 0), CLEAR)
    assert m.state == 'DONE'


def test_deploy_timeout_records_error_and_retracts_and_hose_not_up_aborts():
    m = Mission([(0.0, 0.00001, 'A'), (0.0, 0.01, 'B')])
    m.start(0)
    m.step(1, TELE, g(0, 0), CLEAR)
    m.step(2, TELE, g(0, 0), CLEAR)
    m.step(2 + Params.deploy_timeout_s + 1, TELE, g(0, 0), CLEAR)
    assert m.state == 'SAMPLE_RETRACT' and m.samples[0]['error'] == 'deploy_timeout'
    m.step(100, dict(TELE, reel='MOVING_U'), g(0, 0), CLEAR)
    m.step(100 + Params.retract_timeout_s + 1, dict(TELE, reel='FAULT'), g(0, 0), CLEAR)
    assert m.state == 'ABORT'                   # never drives with hose possibly down


def test_pause_does_not_consume_timeouts():
    m = Mission([(0.0, 0.00001, 'A')])
    m.start(0)
    m.step(1, TELE, g(0, 0), CLEAR)             # -> SAMPLE_DEPLOY
    m.step(2, TELE, g(0, 0), CLEAR)
    for t in range(3, 60):                      # paused (MANUAL) for ~57 s
        m.step(t, dict(TELE, state='MANUAL'), g(0, 0), CLEAR)
    m.step(60, TELE, g(0, 0), CLEAR)
    assert m.state == 'SAMPLE_DEPLOY'           # no timeout triggered by the pause
