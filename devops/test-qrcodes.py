#!/usr/bin/env python3

import logging
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logging.getLogger('egc.core.qrcodes').setLevel(logging.DEBUG)

from pathlib import Path

import egc

# LOG = logging.getLogger(__name__)
# LOG.debug("Detailed diagnostic information")
# LOG.info("Normal status message")

debug_dir = Path('/tmp/qrcode_debug')
debug_dir.mkdir(exist_ok=True)

import sys

try:
    device_number = int(sys.argv[1])
except:
    device_number=0

egc.scan_qrcode(video_device=device_number, debug_dir=debug_dir)
