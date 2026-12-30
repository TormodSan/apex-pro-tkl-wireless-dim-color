#!/usr/bin/env python3
"""Read/set idle dimming and a fixed color on the Apex Pro TKL Wireless Gen 3 (2024).

Unofficial, derived from Nordic firmware 3.24.1. Use at your own risk.
Close SteelSeries GG and OpenGG first. Requires: pip install hidapi

  python apex_idle_dim.py                      read only
  python apex_idle_dim.py --timeout 0          turn idle dimming off
  python apex_idle_dim.py --timeout 300000     dim after 5 minutes
  python apex_idle_dim.py --timeout 0 --save   also store it permanently
  python apex_idle_dim.py --color ff0000       turn on a fixed color (RRGGBB)
  python apex_idle_dim.py --color off          back to the profile's pattern

--color turns on a mode that is lost when the keyboard is powered off; --save only
stores the color. The USB cable is preferred, otherwise the wireless receiver is used.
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


def timeout_ms(text):
    value = int(text)
    if not 0 <= value <= 0xFFFFFFFF:
        raise argparse.ArgumentTypeError("timeout must be between 0 and 4294967295 ms")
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


def request(h, *payload, wait=1.5):
    """Send a command; return (reply or None, other reports received)."""
    # Release temporary RGB control (no reply), otherwise replies may be missing.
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
    for _ in range(3):  # every command used here is safe to repeat
        reply, seen = request(h, *payload)
        if reply:
            return reply
        other += seen
    diagnose(h, payload[0], other)
    raise SystemExit(1)


def show(h):
    r = cmd(h, 0xA0)
    timeout = struct.unpack_from("<I", r, 3)[0]
    print(f"Brightness {r[1]} | Dim level {r[2]} | Timeout {timeout} ms{' (off)' if timeout == 0 else ''}")
    return timeout


def color(text):
    if text.lower() == "off":
        return "off"
    value = text.lstrip("#")
    if len(value) != 6 or any(c not in "0123456789abcdefABCDEF" for c in value):
        raise argparse.ArgumentTypeError("give the color as RRGGBB, e.g. ff0000, or off")
    return bytes.fromhex(value)


def set_win_color(h, rgb):
    """In this mode the firmware always paints the Windows key with its 'locked' color."""
    enabled = cmd(h, 0xA0)[19]
    # Bytes 22-24 color, 25 switch (unchanged), 26 apply; all other fields stay as they are.
    r = cmd(h, 0x20, *bytes(21), *rgb, enabled, 1)
    if any(r[1:6]) or cmd(h, 0xA0)[16:19] != rgb:
        raise SystemExit(f"Windows key color was not applied: {r[:8].hex()}")


def set_color(h, value):
    """Firmware mode 3D: mask bit 0 = all keys in the color set by 3E."""
    old = cmd(h, 0xBD)
    print(f"Mode before: {'on' if old[1] else 'off'}, feature mask {old[2] & 0x3F:02x}")
    if value == "off":
        set_win_color(h, b"\xff\xff\xff")  # factory default
        r = cmd(h, 0x3D, 0, old[2] & 0x3F)
    else:
        r = cmd(h, 0x3E, *value)
        if r[1] != 0:
            raise SystemExit(f"Color rejected: {r[:4].hex()}")
        set_win_color(h, value)
        r = cmd(h, 0x3D, 1, 0x01)
    if r[1] != 0:
        raise SystemExit(f"Mode rejected: {r[:4].hex()}")
    new, rgb = cmd(h, 0xBD), cmd(h, 0xBE)
    if bool(new[1]) != (value != "off") or (value != "off" and rgb[1:4] != value):
        raise SystemExit("Values read back do not match")
    print(f"Fixed color: {'#' + rgb[1:4].hex() if new[1] else 'off'}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-t", "--timeout", type=timeout_ms, metavar="MS",
                   help="dim after MS milliseconds, 0 = off; read only if omitted")
    p.add_argument("timeout_pos", nargs="?", type=timeout_ms, metavar="MS", help="short form of --timeout MS")
    p.add_argument("--color", type=color, metavar="RRGGBB", help="fixed color for all keys, or off")
    p.add_argument("--list", action="store_true", help="only list SteelSeries devices")
    p.add_argument("--save", action="store_true", help="store permanently")
    a = p.parse_args()
    if a.timeout is not None and a.timeout_pos is not None:
        p.error("give the timeout only once")
    if a.timeout is None:
        a.timeout = a.timeout_pos
    if a.save and a.timeout is None and a.color is None:
        p.error("--save needs --timeout or --color")

    import hid
    if a.list:
        list_devices(hid)
        return
    h = hid.device()
    h.open_path(find_device(hid))
    try:
        show(h)
        if a.timeout is not None:
            # Only the timeout flag (last byte) is set, everything else stays unchanged.
            r = cmd(h, 0x20, 0, 0, 0, 0, *struct.pack("<I", a.timeout), 1)
            if any(r[1:6]):
                raise SystemExit(f"The keyboard rejected the value: {r[:8].hex()}")
            if show(h) != a.timeout:
                raise SystemExit("Value read back does not match, nothing stored")
        if a.color is not None:
            set_color(h, a.color)
        if a.save:
            r = cmd(h, 0x11, 5)
            if r[1] != 0:
                raise SystemExit(f"Saving failed: {r[:4].hex()}")
            print("Stored permanently")
    finally:
        h.close()


if __name__ == "__main__":
    main()
