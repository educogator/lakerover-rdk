import numpy as np
from lakerover_perception import fusion


def scene(h=352, w=640, base=6.0):
    d = np.full((h, w), base, dtype=np.float32)
    return d


def test_depth_to_m_units():
    a = np.array([[1000, 2000]], dtype=np.uint16)
    assert np.allclose(fusion.depth_to_m(a, '16UC1'), [[1.0, 2.0]])
    b = np.array([[1.0, 2.0]], dtype=np.float32)
    assert np.allclose(fusion.depth_to_m(b, '32FC1', 0.5), [[0.5, 1.0]])


def test_clear_and_blocked_centre():
    d = scene()
    rep = fusion.build_report(d, [], (640, 352))
    assert rep['level'] == 'CLEAR' and rep['nearest_m'] == 6.0
    d[150:300, 250:390] = 1.0                   # obstacle in centre sector
    rep = fusion.build_report(d, [], (640, 352))
    assert rep['level'] == 'STOP' and rep['sectors_m'][1] == 1.0
    d[150:300, 250:390] = 2.5
    assert fusion.build_report(d, [], (640, 352))['level'] == 'SLOW'


def test_side_obstacle_does_not_stop_but_picks_clearer_side():
    d = scene()
    d[150:300, 0:150] = 1.0                      # left sector close
    rep = fusion.build_report(d, [], (640, 352))
    assert rep['level'] == 'CLEAR' and rep['clearer'] == 'R'


def test_invalid_pixels_ignored_and_unknown_is_clear_but_none():
    d = np.zeros((352, 640), dtype=np.float32)   # all invalid
    rep = fusion.build_report(d, [], (640, 352))
    assert rep['nearest_m'] is None and rep['sectors_m'] == [None, None, None]
    d[:] = np.nan
    assert fusion.build_report(d, [], (640, 352))['nearest_m'] is None


def test_detection_distance_with_scaling():
    d = scene()
    d[100:200, 300:400] = 2.0
    det = [{'cls': 'bottle', 'conf': 0.87, 'box': (300, 100, 100, 100)}]
    rep = fusion.build_report(d, det, (640, 352))
    assert rep['detections'][0]['dist_m'] == 2.0 and rep['detections'][0]['cx'] == round(350 / 640, 3)
    # detector at half resolution -> boxes scaled to depth image
    det2 = [{'cls': 'bottle', 'conf': 0.5, 'box': (150, 50, 50, 50)}]
    rep = fusion.build_report(d, det2, (320, 176))
    assert rep['detections'][0]['dist_m'] == 2.0
