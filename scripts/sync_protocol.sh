#!/bin/bash
# Keep the X5-side protocol module identical to the firmware one.
set -e
cd "$(dirname "$0")/.."
cp firmware/pico2/proto.py src/lakerover_bridge/lakerover_bridge/protocol.py
echo "synced protocol.py"
