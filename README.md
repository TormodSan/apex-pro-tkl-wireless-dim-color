# Apex Pro TKL Wireless Gen 3: idle dimming and fixed color

A small Python script for the SteelSeries Apex Pro TKL Wireless Gen 3 (2024) that works without SteelSeries GG:

- change how long the keyboard waits before dimming its lighting, or turn dimming off
- light all keys in one fixed color instead of the built-in rainbow pattern

Unofficial project, not affiliated with SteelSeries. The commands were found by analyzing
firmware 3.24.1. Use at your own risk.

## Requirements

- Keyboard connected by USB cable (`1038:1646`) or through the wireless receiver (`1038:1644`)
- Python 3 and `pip install hidapi`
- SteelSeries GG, OpenGG and other RGB programs closed
- Linux: access to the hidraw device (root or a udev rule)

The wired-only model (`1038:1642`) is not supported.

## Usage

```
python apex_idle_dim.py                      # read only
python apex_idle_dim.py --timeout 0          # turn dimming off
python apex_idle_dim.py --timeout 300000     # dim after 5 minutes (factory default: 60000)
python apex_idle_dim.py --timeout 0 --save   # store permanently
python apex_idle_dim.py --color ff0000       # fixed color
python apex_idle_dim.py --color off          # back to the profile's pattern
python apex_idle_dim.py --list               # list SteelSeries devices
```

On Windows, use `py` instead of `python` if needed.

## Notes

- The fixed color uses the keyboard's lock mode. The mode is lost when the keyboard is powered off;
  `--save` only stores the color. To apply it automatically, run the script when you log in.
- The key combination for the Windows key lock toggles the same mode. The script sets that mode to
  "color only", so the combination no longer locks the Windows key afterwards, even after `--color off`.
- `--color off` resets the color of the Windows key lock indicator to white, the factory default.
- With `--save`, all current lighting settings on the keyboard are stored, not just the one you changed.

## Test status

- Fixed color: seen working on real hardware
- Dimming timeout, `--save` and Windows key color: only tested against a simulated keyboard so far

## Protocol

Opcodes over the USB cable; add `0x40` when using the receiver.

| Opcode | Meaning |
|---|---|
| `A0` / `20` | read / set lighting settings (including the timeout in ms, uint32 LE) |
| `BD` / `3D` | read / set lock mode: on/off, feature mask (bit 0 = fixed color) |
| `BE` / `3E` | read / set fixed color (RGB) |
| `11 05` | store settings in flash |
| `22` | release temporary RGB control |

The transport details (interface, reports, `+0x40` rule) are documented by
[OpenGG](https://github.com/GUHPY/OpenGG).

## License

[MIT](LICENSE)
