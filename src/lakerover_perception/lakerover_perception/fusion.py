"""ROS-free perception fusion: stereo depth + YOLO boxes -> obstacle report.

All distances are in metres. Depth image encodings handled:
  32FC1 / 64FC1 : already metres (or scaled by depth_scale)
  16UC1         : millimetres (x0.001)
Invalid / out-of-range pixels (0, NaN, inf, <min_m, >max_m) are ignored.
VERIFY the real encoding and units of the StereoNet depth topic on the board
(scripts/discover_topics.sh prints them) and set depth_scale if needed.
"""
import numpy as np

CLEAR, SLOW, STOP = 'CLEAR', 'SLOW', 'STOP'


def depth_to_m(raw, encoding='32FC1', depth_scale=1.0):
    a = np.asarray(raw)
    if encoding in ('16UC1', 'mono16'):
        out = a.astype(np.float32) * 0.001
    else:
        out = a.astype(np.float32)
    return out * float(depth_scale)


def _valid(d, min_m, max_m):
    return d[np.isfinite(d) & (d >= min_m) & (d <= max_m)]


def sector_distances(depth_m, roi=(0.35, 0.85), n=3, min_m=0.3, max_m=8.0, pct=10):
    """Nearest-ish distance (pct-th percentile) in n vertical sectors of a horizontal band.
    roi = (top, bottom) as fractions of image height. Returns list of floats or None per sector."""
    h, w = depth_m.shape[:2]
    y0, y1 = int(h * roi[0]), int(h * roi[1])
    band = depth_m[y0:y1, :]
    res = []
    for i in range(n):
        x0, x1 = int(w * i / n), int(w * (i + 1) / n)
        v = _valid(band[:, x0:x1], min_m, max_m)
        res.append(float(np.percentile(v, pct)) if v.size >= 50 else None)
    return res


def box_distance(depth_m, box, scale=(1.0, 1.0), min_m=0.3, max_m=8.0):
    """Median depth of the central 50 % of a (x, y, w, h) box given in detector image pixels.
    scale = (depth_width/det_width, depth_height/det_height)."""
    x, y, bw, bh = box
    sx, sy = scale
    cx0 = int((x + bw * 0.25) * sx)
    cx1 = int((x + bw * 0.75) * sx)
    cy0 = int((y + bh * 0.25) * sy)
    cy1 = int((y + bh * 0.75) * sy)
    h, w = depth_m.shape[:2]
    cx0, cx1 = max(0, cx0), min(w, max(cx1, cx0 + 1))
    cy0, cy1 = max(0, cy0), min(h, max(cy1, cy0 + 1))
    v = _valid(depth_m[cy0:cy1, cx0:cx1], min_m, max_m)
    return float(np.median(v)) if v.size >= 10 else None


def classify(sectors, stop_m=1.5, slow_m=3.0):
    """Level from the CENTRE sector (index 1 of 3); side sectors only used for avoidance."""
    c = sectors[len(sectors) // 2]
    if c is None:
        return CLEAR
    if c < stop_m:
        return STOP
    if c < slow_m:
        return SLOW
    return CLEAR


def clearer_side(sectors):
    """'L' or 'R': the side with more free distance (None counts as far)."""
    big = 99.0
    l = sectors[0] if sectors[0] is not None else big
    r = sectors[-1] if sectors[-1] is not None else big
    return 'L' if l >= r else 'R'


def build_report(depth_m, detections, det_size, stop_m=1.5, slow_m=3.0, depth_roi=(0.35, 0.85)):
    """detections: list of dicts {cls, conf, box:(x,y,w,h)} in detector pixels.
    det_size = (det_width, det_height)."""
    h, w = depth_m.shape[:2]
    scale = (w / float(det_size[0]), h / float(det_size[1]))
    sectors = sector_distances(depth_m, roi=depth_roi)
    dets = []
    for d in detections:
        dist = box_distance(depth_m, d['box'], scale)
        cx = d['box'][0] + d['box'][2] / 2.0
        dets.append({'cls': d.get('cls'), 'conf': round(float(d.get('conf', 0.0)), 2),
                     'dist_m': None if dist is None else round(dist, 2),
                     'cx': round(cx / det_size[0], 3)})
    nearest = [s for s in sectors if s is not None]
    return {
        'sectors_m': [None if s is None else round(s, 2) for s in sectors],
        'nearest_m': round(min(nearest), 2) if nearest else None,
        'level': classify(sectors, stop_m, slow_m),
        'clearer': clearer_side(sectors),
        'detections': dets,
    }
