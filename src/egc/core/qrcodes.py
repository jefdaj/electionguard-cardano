import io
import json
import os
import qrcode
import subprocess
from typing import Any
import sys
import cv2 # TODO remove
import time
from pprint import pprint
from pathlib import Path
import logging
from pyzbar import pyzbar
from pyzbar.pyzbar import ZBarSymbol
from PIL import Image
from .utils import make_log_call


LOG = logging.getLogger(__name__)
LOG_CALL = make_log_call(log_fn=LOG.debug)


def is_linux_dark_mode() -> bool:
    # TODO what does it look like inside the Nix Docker container?
    LOG_CALL()

    # GNOME / GTK (most common)
    try:
        out = subprocess.check_output(
            ['gsettings', 'get', 'org.gnome.desktop.interface', 'color-scheme'],
            stderr=subprocess.DEVNULL, text=True
        ).strip().strip("'")
        if out in ('prefer-dark', 'prefer-light'):
            return out == 'prefer-dark'
        if out == 'default':
            return False
    except Exception:
        pass

    # KDE Plasma
    # TODO test this
    try:
        out = subprocess.check_output(
            ['kreadconfig5', '--group', 'General', '--key', 'ColorScheme'],
            stderr=subprocess.DEVNULL, text=True
        ).strip()
        return 'dark' in out.lower()
    except Exception:
        pass

    # Fallback: COLORFGBG env var (set by some terminals, e.g. rxvt)
    # Format is "fg;bg" — bg < 8 usually means dark
    # TODO test this
    colorfgbg = os.environ.get('COLORFGBG', '')
    if colorfgbg:
        try:
            return int(colorfgbg.split(';')[-1]) < 8
        except ValueError:
            pass

    return True # assume dark if unknown


def make_qr_code(obj: Any) -> qrcode.QRCode:
    # Should by followed by qr.make() or qr.make_image()
    # TODO also prefix with qrcode: ?
    LOG_CALL()
    if isinstance(obj, str):
        qr_str = ''.join(l.strip() for l in obj.splitlines())
        assert qr_str.startswith('egc:')
    else:
        if not hasattr(obj, 'to_qr_str'):
            raise Exception(f'{type(obj)} obj has no to_qr_str method')
        qr_str = obj.to_qr_str()
    qr = qrcode.QRCode(
        version = None,
        error_correction = qrcode.constants.ERROR_CORRECT_H,
        box_size = 10, # TODO what's this?
        border = 4, # TODO does this help? supposedly fixes some opencv issues
        # TODO if this isn't enough, consider swapping out cv2 -> pyzbar
    )
    qr.add_data(qr_str)
    return qr


def print_qrcode(obj: Any) -> None:
    "Print a QR code with wrapped text below."
    LOG_CALL()
    qr = make_qr_code(obj)
    qr.make(fit=True)
    # save to a buffer so we can get width
    buf = io.StringIO()
    qr.print_ascii(out=buf, invert=is_linux_dark_mode())
    qr_lines = buf.getvalue().splitlines()
    qr_width = len(qr_lines[0]) - (2 * qr.border)
    # print code with wrapped text below
    print('\n'.join(qr_lines[:-1]))
    txt = b''.join(d.data for d in qr.data_list).decode('utf-8')
    lines_printed = 0
    while True:
        start = lines_printed * qr_width
        end = start + qr_width
        print(' ' * qr.border + txt[start:end] + ' ' * qr.border)
        lines_printed += 1
        if end > len(txt):
            break
    print()


# TODO image in fn name
# TODO enforce a particular format? (png maybe)
def save_qrcode(obj: Any, path: Path):
    LOG_CALL()
    qr = make_qr_code(obj)
    img = qr.make_image(fit=True)
    img.save(path)


def decode_qr_str(qr_str, decode_cls):
    LOG_CALL()
    return decode_cls.from_qr_str(qr_str)


# TODO remove? works most of the time but occasionally fails to decode
# def load_qrcode(png_path: Path, decode_cls):
#     img = cv2.imread(png_path) # TODO str?
#     qr_str, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
#     LOG.info(f'qr_str: {qr_str}')
#     return decode_qr_str(qr_str, decode_cls)


def load_qrcode(png_path: Path, decode_cls):
    LOG_CALL()
    # alternate version without cv2:
    # results = pyzbar.decode(Image.open(png_path), symbols=[ZBarSymbol.QRCODE])
    img = cv2.imread(str(png_path), cv2.IMREAD_GRAYSCALE)
    results = pyzbar.decode(img, symbols=[ZBarSymbol.QRCODE])
    qr_str = results[0].data.decode() if results else ""
    LOG.info(f"qr_str: {qr_str}")
    return decode_qr_str(qr_str, decode_cls)


# TODO remove? works, but presumably fails on some qrcodes because uses cv2
# def scan_qrcode(decode_cls=None, video_device=0, timeout=0):
#     "Scan a QR Code and optionally decode it using from_qr_str."
#     cap = cv2.VideoCapture(video_device)
#     if not cap.isOpened():
#         raise Exception(f"Cannot open video device {video_device!r}")
#     cap.set(cv2.CAP_PROP_AUTOFOCUS, 1) # enable autofocus
#     det = cv2.QRCodeDetector()
#     start = time.time()
#     try:
#         while True:
#             ok, frame = cap.read()
#             if not ok:
#                 time.sleep(0.1) # TODO remove?
#                 continue
#             qr_str, _, _ = det.detectAndDecode(frame)
#             if qr_str:
#                 if decode_cls is None:
#                     return qr_str
#                 else:
#                     return decode_qr_str(qr_str, decode_cls)
#             if timeout and time.time() - start > timeout:
#                 raise TimeoutError
#     finally:
#         cap.release()

import os
import time
from pathlib import Path

import cv2
from pyzbar import pyzbar
from pyzbar.pyzbar import ZBarSymbol

SEEN: set[str] = set()


def scan_qrcode(decode_cls=None, video_device=0, timeout=0, frame_skip=5,
                debug_dir=None, save_every=30):
    "Scan a QR Code and optionally decode it using from_qr_str."
    cap = cv2.VideoCapture(video_device, cv2.CAP_V4L2)
    if not cap.isOpened():
        raise Exception(f"Cannot open video device {video_device!r}")
    LOG.debug(f'opened video device {video_device} successfully')
    cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)

    debug_path = None
    if debug_dir:
        debug_path = Path(debug_dir)
        debug_path.mkdir(parents=True, exist_ok=True)

    LOG.debug('scanning for qrcode...')
    start = time.time()
    i = 0
    try:
        # Discard the first frames; cameras are often dark while auto-exposure settles
        for _ in range(10):
            cap.read()

        while True:
            if timeout and time.time() - start > timeout:
                raise TimeoutError

            ok, frame = cap.read()
            if not ok:
                time.sleep(0.1)
                continue

            i += 1
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            if debug_path and i % save_every == 0:
                sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()
                LOG.debug(f"frame {i}: size={gray.shape[1]}x{gray.shape[0]} "
                      f"mean={gray.mean():.1f} sharpness={sharpness:.1f}")
                # cv2.imwrite(str(debug_path / f"frame_{i:06d}.png"), gray)
                cv2.imwrite(str(debug_path / f"latest.png"), gray)

            if i % frame_skip == 0:
                # LOG.debug(f'looking for qrcode in frame {i}')
                results = pyzbar.decode(gray, symbols=[ZBarSymbol.QRCODE])
                if results:
                    qr_str = results[0].data.decode()
                    if qr_str in SEEN:
                        continue
                    else:
                        SEEN.add(qr_str)
                    LOG.debug(f'qr_str: {qr_str}')
                    if debug_path:
                        cv2.imwrite(str(debug_path / f"latest.png"), gray)
                        LOG.debug(f"decoded at frame {i}: {qr_str[:80]}")
                    if decode_cls is None:
                        decoded = qr_str
                    decoded =  decode_qr_str(qr_str, decode_cls)
                    # LOG.debug(f'decoded: {decoded}')
                    pprint(decoded)
                    return decoded
    finally:
        cap.release()
