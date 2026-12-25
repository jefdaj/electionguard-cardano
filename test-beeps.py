#!/usr/bin/env python3

# TODO try to make errors more errory
# TODO would just raising their volume work?

import io, math, shutil, struct, subprocess, sys, tempfile, wave
from pathlib import Path
from time import sleep

RATE = 44100

# Each sound is a list of (frequency_hz, duration_s). Frequency 0 means silence.
# Stick with high frequencies because internal PC speakers are bad at low ones.
SOUNDS = {
    "verification_ok": [(880, 0.07), (1320, 0.12)],
    "error": [(1800, 0.15), (0, 0.04), (1500, 0.25)],
    "error_long": [
        (1800, 0.15), (0, 0.04), (1500, 0.25),
        (1800, 0.15), (0, 0.04), (1500, 0.25),
        (1800, 0.15), (0, 0.04), (1500, 0.25),
    ],
    "verification_failed": [(1900, 0.08), (0, 0.02), (1650, 0.08), (0, 0.02), (1900, 0.08), (0, 0.02), (1200, 0.4)],
    "verification_failed_long": [
        (1900, 0.08), (0, 0.02), (1650, 0.08), (0, 0.02), (1900, 0.08), (0, 0.02), (1650, 0.4),
        (1900, 0.08), (0, 0.02), (1650, 0.08), (0, 0.02), (1900, 0.08), (0, 0.02), (1650, 0.4),
        (1900, 0.08), (0, 0.02), (1650, 0.08), (0, 0.02), (1900, 0.08), (0, 0.02), (1650, 0.4),
        (1900, 0.08), (0, 0.02), (1650, 0.08), (0, 0.02), (1900, 0.08), (0, 0.02), (1650, 0.4),
        (1900, 0.08), (0, 0.02), (1650, 0.08), (0, 0.02), (1900, 0.08), (0, 0.02), (1650, 0.4),
    ],
    "validation_ok": [(660, 0.06), (990, 0.06), (1320, 0.12)],
    "tx_posting": [(600, 0.04), (0, 0.02), (800, 0.04), (0, 0.02), (1200, 0.08)],
    "tx_confirmed": [(880, 0.08), (1108, 0.08), (1320, 0.08), (1760, 0.25)],
    "message_sent": [(1400, 0.03), (0, 0.02), (1800, 0.05)],
    "message_received": [(1047, 0.08), (0, 0.03), (784, 0.12)],
    "election_event": [(784, 0.07), (988, 0.07), (1175, 0.25)],
    "record_rejected": [(2000, 0.1), (0, 0.05), (2000, 0.1)],
}


_files = {}

def _tone(freq, dur, vol=0.35):
    n = int(RATE * dur)
    ramp = int(RATE * 0.005)  # 5 ms fade in/out to avoid clicks
    out = bytearray()
    for i in range(n):
        env = min(1.0, i / ramp, (n - i) / ramp)
        s = math.sin(2 * math.pi * freq * i / RATE) if freq else 0.0
        out += struct.pack('<h', int(vol * env * s * 32767))
    return bytes(out)

def _wav_bytes(name):
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        for freq, dur in SOUNDS[name]:
            w.writeframes(_tone(freq, dur))
    return buf.getvalue()

def _wav_path(name):
    if name not in _files:
        p = Path(tempfile.gettempdir()) / f'beep_{name}.wav'
        p.write_bytes(_wav_bytes(name))
        _files[name] = p
    return _files[name]

def _linux_player():
    for cmd in ('pw-play', 'paplay', 'aplay', 'play'):
        if shutil.which(cmd):
            return [cmd, '-q'] if cmd in ('aplay', 'play') else [cmd]
    return None

def play_sound(name):
    """Fire-and-forget playback. Never raises, so audio can't break the program."""
    print(name) # TODO remove
    try:
        if sys.platform == 'win32':
            import winsound
            winsound.PlaySound(_wav_bytes(name), winsound.SND_MEMORY)
            return
        if sys.platform == 'darwin' and shutil.which('afplay'):
            cmd = ['afplay']
        else:
            cmd = _linux_player()
        if cmd:
            subprocess.Popen(cmd + [str(_wav_path(name))],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            sys.stdout.write('\a')
            sys.stdout.flush()
    except Exception:
        pass

if __name__ == '__main__':
    # for name in SOUNDS.keys():
        # for n in range(3):
            # play_sound(name)
            # sleep(1)
        # sleep(2)

    # play_sound('message_sent')
    # sleep(3)
    # play_sound('tx_posting')
    # sleep(1)
    # for _ in range(5):
        # play_sound('ok')
        # sleep(0.2)
    # play_sound('verification_failed')

    play_sound('error_long')
    sleep(3)
    play_sound('verification_failed_long')

    play_sound('tx_posting')
    sleep(3)
    play_sound('tx_confirmed')
    sleep(3)

    for _ in range(3):
        play_sound('election_event')
        sleep(0.2)
    sleep(3)

    for _ in range(3):
        sleep(0.2)
        play_sound('verification_ok')
        sleep(0.2)
        play_sound('verification_ok')
        sleep(0.2)
        # play_sound('verification_failed_long')
        play_sound('error_long')
        sleep(0.2)
        play_sound('verification_ok')
