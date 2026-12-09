"""
TUF Light Sync (ACPI version) - for TUF laptops like the FA506IC whose keyboard
light is controlled through the ASUS system driver instead of USB.

Run this from a Command Prompt opened as ADMINISTRATOR.

Usage:
  python tuf_sync_acpi.py test       (cycles red, green, blue to check it works)
  python tuf_sync_acpi.py screen     (keyboard follows screen colours)
  python tuf_sync_acpi.py music      (keyboard reacts to audio)
  python tuf_sync_acpi.py both       (screen colours pulsing with audio)
Options:
  --cmd 0xB4   first command byte (default 0xB4; if test shows nothing, try --cmd 0 or --cmd 1)
Press Ctrl+C to stop.

Install once:  pip install mss numpy soundcard
"""
import argparse
import colorsys
import ctypes
import msvcrt
import struct
import sys
import time
from ctypes import wintypes

import numpy as np

FPS = 12
DEVS = 0x53564544            # "DEVS" method
DEVID_TUF_RGB = 0x00100056   # keyboard RGB device id
IOCTL_ATK = 0x0022240C


# ---------------------------------------------------------------- keyboard
class Keyboard:
    def __init__(self, cmd=0xB4):
        if sys.platform != "win32":
            sys.exit("This version only works on Windows.")
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                    ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                                    wintypes.HANDLE]
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p,
                                        wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                        ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
        k32.DeviceIoControl.restype = wintypes.BOOL
        self.k32 = k32
        self.h = k32.CreateFileW(r"\\.\ATKACPI", 0xC0000000, 3, None, 3, 0x80, None)
        if self.h in (None, ctypes.c_void_p(-1).value, 0xFFFFFFFFFFFFFFFF):
            err = ctypes.get_last_error()
            sys.exit(f"Could not open the ASUS system driver (error {err}).\n"
                     "- Run Command Prompt as Administrator\n"
                     "- Make sure 'ASUS System Control Interface' is installed "
                     "(Device Manager > System devices)")
        self.cmd = cmd
        self.last = None
        self.reported = False

    def _call(self, method, args):
        buf = struct.pack("<II", method, len(args)) + args
        inb = ctypes.create_string_buffer(buf, len(buf))
        out = ctypes.create_string_buffer(16)
        ret = wintypes.DWORD(0)
        ok = self.k32.DeviceIoControl(self.h, IOCTL_ATK, inb, len(buf), out, 16,
                                      ctypes.byref(ret), None)
        return ok, out.raw

    def set_color(self, r, g, b, force=False):
        c = (int(r), int(g), int(b))
        if c == self.last and not force:
            return
        self.last = c
        # [cmd, mode(0=static), R, G, B, speed, 0, 0]
        params = bytes([self.cmd, 0, c[0], c[1], c[2], 0xEB, 0, 0])
        args = struct.pack("<I", DEVID_TUF_RGB) + params
        ok, out = self._call(DEVS, args)
        if not self.reported:
            self.reported = True
            print(f"(driver call ok={bool(ok)}, reply={out[:4].hex()})")

    def close(self):
        try:
            self.k32.CloseHandle(self.h)
        except Exception:
            pass


# ---------------------------------------------------------------- screen
class ScreenColor:
    def __init__(self):
        import mss
        self.sct = mss.mss()
        self.mon = self.sct.monitors[1]

    def get(self):
        img = np.asarray(self.sct.grab(self.mon))[::24, ::24]  # BGRA, sampled
        b, g, r = img[..., 0].mean(), img[..., 1].mean(), img[..., 2].mean()
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        s = min(1.0, s * 1.4)
        v = min(1.0, v * 1.3)
        return np.array(colorsys.hsv_to_rgb(h, s, v)) * 255


# ---------------------------------------------------------------- audio
class AudioLevels:
    def __init__(self):
        import soundcard as sc
        speaker = sc.default_speaker()
        mic = sc.get_microphone(id=str(speaker.name), include_loopback=True)
        self.rate = 44100
        self.rec = mic.recorder(samplerate=self.rate, channels=2)
        self.rec.__enter__()
        self.peak = np.array([1e-3, 1e-3, 1e-3])

    def get(self):
        """Returns bass, mid, treble each in 0..1."""
        data = self.rec.record(numframes=2048).mean(axis=1)
        spec = np.abs(np.fft.rfft(data * np.hanning(len(data))))
        freqs = np.fft.rfftfreq(len(data), 1 / self.rate)
        bands = np.array([
            spec[(freqs >= 20) & (freqs < 250)].mean(),
            spec[(freqs >= 250) & (freqs < 2000)].mean(),
            spec[(freqs >= 2000) & (freqs < 12000)].mean(),
        ])
        self.peak = np.maximum(bands, self.peak * 0.995)
        return np.clip(bands / self.peak, 0, 1)

    def close(self):
        try:
            self.rec.__exit__(None, None, None)
        except Exception:
            pass


# ---------------------------------------------------------------- main
def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["test", "screen", "music", "both"])
    p.add_argument("--cmd", default="0xB4", help="first command byte, e.g. 0xB4, 0 or 1")
    p.add_argument("--brightness", type=float, default=1.0,
                   help="colour brightness multiplier, e.g. 1.5 (brighter) or 0.6 (dimmer)")
    a = p.parse_args()
    brightness = max(0.0, a.brightness)

    kb = Keyboard(int(a.cmd, 0))

    if a.mode == "test":
        for name, col in (("red", (255, 0, 0)), ("green", (0, 255, 0)),
                          ("blue", (0, 0, 255)), ("white", (255, 255, 255))):
            print("Setting", name)
            kb.set_color(*col, force=True)
            time.sleep(1.5)
        kb.close()
        return

    screen = ScreenColor() if a.mode in ("screen", "both") else None
    audio = AudioLevels() if a.mode in ("music", "both") else None

    smooth = np.zeros(3)
    interval = 1 / FPS
    last_send = 0
    print(f"Running in '{a.mode}' mode. Press + / - to change brightness, Ctrl+C to stop.")
    try:
        while True:
            while msvcrt.kbhit():
                ch = msvcrt.getwch()
                if ch in "+=":
                    brightness = min(4.0, brightness + 0.1)
                    print(f"Brightness x{brightness:.1f}")
                elif ch in "-_":
                    brightness = max(0.1, brightness - 0.1)
                    print(f"Brightness x{brightness:.1f}")
            if a.mode == "screen":
                target = screen.get()
            elif a.mode == "music":
                target = audio.get() * 255
            else:
                lv = audio.get()
                level = 0.35 + 0.65 * min(1.0, float(lv.mean()) * 1.5)
                target = screen.get() * level

            alpha = 0.5 if a.mode != "screen" else 0.35
            smooth = smooth * (1 - alpha) + np.asarray(target) * alpha

            now = time.time()
            if now - last_send >= interval:
                kb.set_color(*np.clip(smooth * brightness, 0, 255))
                last_send = now
            if a.mode == "screen":
                time.sleep(0.02)
    except KeyboardInterrupt:
        pass
    finally:
        if audio:
            audio.close()
        kb.close()
        print("Stopped.")


if __name__ == "__main__":
    main()
