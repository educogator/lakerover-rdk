import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'firmware', 'pico2'))
for pkg in ('lakerover_bridge', 'lakerover_perception', 'lakerover_mission'):
    sys.path.insert(0, os.path.join(ROOT, 'src', pkg))
