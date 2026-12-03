# MonsterFan

A lightweight PyQt6 fan control utility for **Monster Abra A5 V13.4** and other **TongFang (Uniwill)** laptops running CachyOS / Arch Linux.

Since there is no official Linux control center for Monster laptops, I initially tried the Tuxedo drivers and ran into two issues: the background `tccd` daemon kept overriding my fan speed, and writing duty cycles directly locked the older TongFang EC at `100%` boost. After checking the driver source code, I found that `W_UW_MODE` (EC register `0x0751`) via `/dev/tuxedo_io` exposes real hardware fan steps, so I built a simple GUI around it.

## Compatibility

This tool does **not** work on every Monster laptop. Monster uses both Clevo and TongFang (Uniwill) barebones across different models. This app only supports **TongFang / Uniwill** hardware (such as Abra A5 V13.x or equivalent TUXEDO / XMG / Schenker models).

You can check if your laptop is supported with two commands:

```bash
ls /dev/tuxedo_io
lsmod | grep uniwill_wmi
```

If both return output, it should work. Clevo-based models (`clevo_wmi`) use a different ioctl interface and are not supported here.

## Features

- **Hardware-stepped control:** BIOS Auto, Silent (`0%` fan off), manual levels `K1–K7`, and `MAX 100%`.
- **Thermal safety guards:** In Silent (`0%`) mode, fans wake up to `K2` at `68 °C` (and turn back off at `58 °C`). At `92 °C` or above, fans are forced to `100%` regardless of the active profile.
- **Custom fan curve:** Adjustable temperature-to-step curve using `coretemp` (CPU) and `nvidia-smi` (GPU).
- **Rootless & tray support:** Installs a `udev` rule so no `sudo` password is needed after setup, and minimizes cleanly to the system tray.

## Installation (Arch / CachyOS)

Make sure `tuxedo-drivers-dkms` (or `clevo-drivers-dkms-git`) is installed first. If `tccd.service` is running in the background, disable it so it doesn't overwrite your fan settings:


```bash
sudo systemctl disable --now tccd.service
```


Clone the repo and run the installer:


```bash
git clone https://github.com/ziyapasaa/monster-fan.git
cd monster-fan
chmod +x install.sh && ./install.sh

```

Launch **MonsterFan** from your application menu or run `monster-fan` in a terminal.

## Note

This tool communicates directly with your laptop's Embedded Controller (EC); use at your own risk. Keeping "Return to BIOS Auto on exit" enabled is recommended.
