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

- The fixed color cannot be stored on the keyboard. Run the script again after the keyboard was powered
  off or the profile was changed. To apply it automatically, run the script when you log in.
- SteelSeries GG and other RGB programs can overwrite the color while they are running.
- `--save` stores all current lighting settings on the keyboard, not just the one you changed.

### Upgrading from the first version

The first version set the color through the keyboard's lock mode. Over the wireless receiver this
blocked the Windows keys. Run the new version once with `--color ff0000 --save` (any color) to reset
the lock settings to their factory defaults and store them.

## Test status

- Fixed color, with the Windows keys still working: confirmed on real hardware
- Timeout: a changed value was read back from real hardware; the dimming itself has not been confirmed yet
- `--save`: only tested against a simulated keyboard so far

## Protocol

Opcodes over the USB cable; add `0x40` when using the receiver.

| Opcode | Meaning |
|---|---|
| `A0` / `20` | read / set lighting settings (including the timeout in ms, uint32 LE) |
| `21` | set live colors per key: count, then key code, R, G, B for each key (feature report, not acknowledged) |
| `22` | release live colors |
| `BD` / `3D` | read / set lock mode: on/off, feature mask (only used to reset it) |
| `11 05` | store settings in flash |

The transport details (interface, reports, `+0x40` rule) are documented by
[OpenGG](https://github.com/GUHPY/OpenGG).

## License

[MIT](LICENSE)
