#!/usr/bin/env python3
"""Read/set idle dimming and a fixed color on the Apex Pro TKL Wireless Gen 3 (2024).

Unofficial, derived from Nordic firmware 3.24.1. Use at your own risk.
Close SteelSeries GG and OpenGG first. Requires: pip install hidapi

  python apex_idle_dim.py                      read only
  python apex_idle_dim.py --timeout 0          turn idle dimming off
  python apex_idle_dim.py --timeout 300000     dim after 5 minutes
  python apex_idle_dim.py --timeout 0 --save   also store it permanently
  python apex_idle_dim.py --brightness 8       brightness while typing (0-10)
  python apex_idle_dim.py --dim-level 4        brightness after the timeout (0-10)
  python apex_idle_dim.py --color ff0000       turn on a fixed color (RRGGBB)
  python apex_idle_dim.py --color off          back to the profile's pattern

The color cannot be stored permanently: run --color again after the keyboard was powered
off or the profile was changed. The USB cable is preferred, otherwise the receiver is used.
Factory default: 60000 ms. Short form: -t 0 or just 0.
"""
import argparse
import struct
import subprocess
import time

VID = 0x1038
# PID -> bit added to the opcode: cable is direct, the receiver forwards with 0x40 (rule from OpenGG)
TRANSPORTS = {0x1646: 0x00, 0x1644: 0x40}
tunnel = 0
# Key codes that have an LED, from the firmware's table
LEDS = [*range(0x04, 0x46), *range(0x49, 0x53), 0x64, *range(0x87, 0x8C), *range(0xE0, 0xE8), 0xF0, 0xFB]


def timeout_ms(text):
    value = int(text)
    if not 0 <= value <= 0xFFFFFFFF:
        raise argparse.ArgumentTypeError("timeout must be between 0 and 4294967295 ms")
    return value


def level(text):
    value = int(text)
    if not 0 <= value <= 10:
        raise argparse.ArgumentTypeError("value must be between 0 and 10")
    return value


def list_devices(hid):
    found = sorted(hid.enumerate(VID, 0), key=lambda d: (d["product_id"], d["interface_number"], d["usage_page"]))
    print("SteelSeries devices found:" if found else "No SteelSeries device (VID 1038) found.")
    for d in found:
        print(f"  PID {d['product_id']:04x} | Interface {d['interface_number']} | "
              f"Usage {d['usage_page']:04x}:{d['usage']:04x} | {d['product_string']}")


def find_device(hid):
    global tunnel
    for pid, bit in TRANSPORTS.items():
        devs = [d for d in hid.enumerate(VID, pid)
                if d["interface_number"] == 3 and d["usage_page"] == 0xFFC0 and d["usage"] == 1]
        if len(devs) == 1:
            tunnel = bit
            print("Connection:", "wireless receiver" if bit else "USB cable")
            return devs[0]["path"]
    print("Could not find exactly one keyboard (1038:1646) or receiver (1038:1644).")
    list_devices(hid)
    raise SystemExit(1)


def send(h, *payload):
    report = bytes([0, payload[0] | tunnel, *payload[1:]]).ljust(65, b"\0")
    if h.write(report) != len(report):
        raise SystemExit("HID report was not sent completely")


def request(h, *payload, wait=1.5, release=True):
    """Send a command; return (reply or None, other reports received)."""
    if release:
        # Release live colors (no reply), otherwise replies may be missing.
        send(h, 0x22)
        time.sleep(0.05)
    for _ in range(200):  # discard old reports
        if not h.read(65, 1):
            break
    send(h, *payload)
    other = []
    end = time.monotonic() + wait
    while time.monotonic() < end:
        reply = bytes(h.read(65, 100))
        if reply and reply[0] == payload[0] | tunnel:
            time.sleep(0.05)
            return reply, other
        if reply:
            other.append(reply[:8].hex(" "))
    return None, other


def running_tools():
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace").stdout
    except OSError:  # not Windows
        return []
    names = {line.split('","')[0].strip('"') for line in out.splitlines()}
    return sorted(n for n in names if any(t in n.lower() for t in ("steelseries", "opengg", "onergb", "openrgb", "signalrgb")))


def diagnose(h, opcode, other):
    print(f"No reply to command {opcode:02x}. Diagnostics:")
    print("  Running RGB/SteelSeries programs:", ", ".join(running_tools()) or "none found")
    print("  Other reports received:", " | ".join(other[:5]) or "none")
    for name, op in (("firmware", 0x90), ("battery", 0x92)):  # read-only commands
        reply, _ = request(h, op)
        print(f"  Test query {name} ({op:02x}):", reply[:16].hex(" ") if reply else "no reply")


def cmd(h, *payload):
    other = []
    for attempt in range(4):  # every command used here is safe to repeat
        # Try without releasing first so that a color already set is kept.
        reply, seen = request(h, *payload, release=attempt > 0)
        if reply:
            return reply
        other += seen
    diagnose(h, payload[0], other)
    raise SystemExit(1)


def show(h):
    r = cmd(h, 0xA0)
    timeout = struct.unpack_from("<I", r, 3)[0]
    print(f"Brightness {r[1]} | Dim level {r[2]} | Timeout {timeout} ms{' (off)' if timeout == 0 else ''}")
    return r[1], r[2], timeout


def set_lighting(h, brightness, dim_level, timeout):
    """Set only the given values; None leaves a value unchanged (flag byte 0)."""
    wanted = (brightness, dim_level, timeout)
    b, d, t = (v or 0 for v in wanted)
    fb, fd, ft = (int(v is not None) for v in wanted)
    r = cmd(h, 0x20, b, fb, d, fd, *struct.pack("<I", t), ft)
    if any(r[1:6]):
        raise SystemExit(f"The keyboard rejected the values: {r[:8].hex()}")
    if any(v is not None and v != now for v, now in zip(wanted, show(h))):
        raise SystemExit("Values read back do not match, nothing stored")


def color(text):
    if text.lower() == "off":
        return "off"
    value = text.lstrip("#")
    if len(value) != 6 or any(c not in "0123456789abcdefABCDEF" for c in value):
        raise argparse.ArgumentTypeError("give the color as RRGGBB, e.g. ff0000, or off")
    return bytes.fromhex(value)


def leave_lock_mode(h):
    """Earlier versions used the lock mode, which blocks the Windows keys over wireless."""
    old = cmd(h, 0xBD)
    if not old[2] & 0x01:
        return
    enabled = cmd(h, 0xA0)[19]
    # Factory defaults: locked Windows key color white, mode off, mask 02 (Windows key can be locked)
    r = cmd(h, 0x20, *bytes(21), 0xFF, 0xFF, 0xFF, enabled, 1)
    if any(r[1:6]):
        raise SystemExit(f"Reset rejected: {r[:8].hex()}")
    r = cmd(h, 0x3D, 0, 0x02)
    new = cmd(h, 0xBD)
    if r[1] != 0 or new[1] or new[2] & 0x3F != 0x02:
        raise SystemExit("Could not reset the lock mode")
    print("Lock mode reset to factory defaults")


def set_color(h, value):
    """Set the color per key (21) or release live colors (22); neither is acknowledged."""
    if value == "off":
        send(h, 0x22)
        time.sleep(0.05)
        print("Fixed color: off")
        return
    report = bytes([0, 0x21 | tunnel, len(LEDS)]) + b"".join(bytes([key]) + value for key in LEDS)
    report = report.ljust(642, b"\0")
    for _ in range(2):  # no acknowledgement, so send it twice to be safe
        if h.send_feature_report(report) != len(report):
            raise SystemExit("Color was not sent completely")
        time.sleep(0.1)
    print(f"Fixed color sent: #{value.hex()}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-t", "--timeout", type=timeout_ms, metavar="MS",
                   help="dim after MS milliseconds, 0 = off; read only if omitted")
    p.add_argument("timeout_pos", nargs="?", type=timeout_ms, metavar="MS", help="short form of --timeout MS")
    p.add_argument("--brightness", type=level, metavar="0-10", help="brightness while typing")
    p.add_argument("--dim-level", type=level, metavar="0-10", help="brightness after the timeout")
    p.add_argument("--color", type=color, metavar="RRGGBB", help="fixed color for all keys, or off")
    p.add_argument("--list", action="store_true", help="only list SteelSeries devices")
    p.add_argument("--save", action="store_true", help="store settings permanently, but not the color")
    a = p.parse_args()
    if a.timeout is not None and a.timeout_pos is not None:
        p.error("give the timeout only once")
    if a.timeout is None:
        a.timeout = a.timeout_pos
    change = any(v is not None for v in (a.brightness, a.dim_level, a.timeout))
    if a.save and not change and a.color is None:
        p.error("--save needs --brightness, --dim-level, --timeout or --color")

    import hid
    if a.list:
        list_devices(hid)
        return
    h = hid.device()
    h.open_path(find_device(hid))
    try:
        show(h)
        if change:
            set_lighting(h, a.brightness, a.dim_level, a.timeout)
        if a.color is not None:
            leave_lock_mode(h)
        if a.save:
            r = cmd(h, 0x11, 5)
            if r[1] != 0:
                raise SystemExit(f"Saving failed: {r[:4].hex()}")
            print("Settings stored permanently (without the fixed color)")
        if a.color is not None:
            set_color(h, a.color)  # last, other commands can clear the color
    finally:
        h.close()


if __name__ == "__main__":
    main()
