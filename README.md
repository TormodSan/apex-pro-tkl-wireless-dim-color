# Apex Pro TKL Wireless Gen 3: idle dimming and fixed color

A small Python script for the SteelSeries Apex Pro TKL Wireless Gen 3 (2024) that works without SteelSeries GG:

- change how long the keyboard waits before dimming its lighting, or turn dimming off
- change the brightness while typing and the brightness after dimming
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
python apex_idle_dim.py --brightness 8       # brightness while typing (0-10)
python apex_idle_dim.py --dim-level 4        # brightness after the timeout (0-10)
python apex_idle_dim.py --color ff0000       # fixed color
python apex_idle_dim.py --color off          # back to the profile's pattern
python apex_idle_dim.py --list               # list SteelSeries devices
```

Options can be combined. Only the values you give are changed, for example:

```
python apex_idle_dim.py --brightness 10 --dim-level 4 --timeout 300000 --color ff0000 --save
```

On Windows, use `py` instead of `python` if needed.

## Autostart on Windows

This applies the fixed color every time you log in. Run it in PowerShell (no admin rights needed) from
the folder that contains the script, and put your color in the first line:

```powershell
$color = "2222ff"
New-Item -ItemType Directory -Force "$env:USERPROFILE\Tools" | Out-Null
Copy-Item .\apex_idle_dim.py "$env:USERPROFILE\Tools\"
$s = (New-Object -ComObject WScript.Shell).CreateShortcut("$([Environment]::GetFolderPath('Startup'))\Keyboard color.lnk")
$s.TargetPath = (Get-Command pyw.exe).Source
$s.Arguments = "`"$env:USERPROFILE\Tools\apex_idle_dim.py`" --color $color"
$s.Save()
```

`pyw` runs the script without a console window. To test it, press `Win+R`, enter `shell:startup` and
double-click `Keyboard color`. To change the color, run the block again with a new value. To remove the
autostart, delete the shortcut from that folder.

## Notes

- The fixed color cannot be stored on the keyboard. Run the script again after the keyboard was powered
  off or the profile was changed. To apply it automatically, see
  [Autostart on Windows](#autostart-on-windows).
- Changing other settings can clear the fixed color, so give `--color` in the same call.
- If the dim level is equal to or higher than the brightness, no dimming is visible.
- SteelSeries GG and other RGB programs can overwrite the color while they are running.
- `--save` stores all current lighting settings on the keyboard, not just the one you changed.

### Upgrading from the first version

The first version set the color through the keyboard's lock mode. Over the wireless receiver this
blocked the Windows keys. Run the new version once with `--color ff0000 --save` (any color) to reset
the lock settings to their factory defaults and store them.

## Test status

- Fixed color, with the Windows keys still working: confirmed on real hardware
- `--timeout`, including the dimming after the set time: confirmed on real hardware
- `--brightness`, `--dim-level` and `--save`: confirmed on real hardware
- Setting the color through the Windows startup shortcut: confirmed on real hardware

## Protocol

Opcodes over the USB cable; add `0x40` when using the receiver.

| Opcode | Meaning |
|---|---|
| `A0` / `20` | read / set lighting settings (brightness, dim level, timeout in ms as uint32 LE, and more) |
| `21` | set live colors per key: count, then key code, R, G, B for each key (feature report, not acknowledged) |
| `22` | release live colors |
| `BD` / `3D` | read / set lock mode: on/off, feature mask (only used to reset it) |
| `11 05` | store settings in flash |

The transport details (interface, reports, `+0x40` rule) are documented by
[OpenGG](https://github.com/GUHPY/OpenGG).

## License

[MIT](LICENSE)
