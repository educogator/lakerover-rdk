#!/bin/bash
# Quick pre-flight on the RDK X5.
source /opt/tros/humble/setup.bash 2>/dev/null
echo "image: $(cat /etc/version 2>/dev/null)"
for p in tros-humble-mipi-cam tros-humble-hobot-stereonet tros-humble-dnn-node-example; do
  echo "$p: $(apt list --installed 2>/dev/null | grep "^$p/" | awk '{print $2}')"
done
ls -l /dev/ttyS1 /dev/ttyUSB* /dev/ttyACM* 2>/dev/null
groups | grep -q dialout && echo "user in dialout: yes" || echo "user in dialout: NO (sudo usermod -aG dialout \$USER, then re-login)"
python3 -c "import serial, numpy; print('pyserial', serial.VERSION, 'numpy', numpy.__version__)"
command -v hrut_somstatus >/dev/null && hrut_somstatus | head -20 || echo "hrut_somstatus not found"
