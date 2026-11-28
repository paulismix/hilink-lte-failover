# HiLink LTE Failover: Huawei E3372s as a backup WAN

<p align="center"><img src="docs/e3372s.jpg" alt="Huawei E3372s USB LTE dongle" width="320"></p>

Tools and notes for turning a Huawei **E3372s** USB LTE dongle (HiLink firmware) into an
unattended backup internet line for a router or firewall: switch it out of "virtual CD"
mode, configure it through its web API (PIN, APN, no idle disconnect, LAN subnet) and plug it
into the router as a DHCP WAN with failover.

Tested on an E3372s-153 with HiLink firmware 22.286.53.01.161, prepared on macOS.
The scripts use the Python standard library only (plus libusb for the mode switch).

## Contents

| Path | What |
|---|---|
| `README.md` | this procedure |
| `AGENTS.md` | instructions for AI coding agents working in this repo |
| `LICENSE` | MIT license |
| `scripts/hw_switch.py` | switches the dongle from "virtual CD" (12d1:1f01) to HiLink (12d1:14dc) via libusb |
| `scripts/hilink.py` | reads and configures the dongle via its API (status, PIN, APN, idle timeout, subnet) |
| `device-info/*.xml` | API snapshot of the reference unit, identifiers redacted |
| `firmware/README.md` | firmware version, why not to flash, fallback option |
| `docs/e3372s.jpg` | photo of the dongle |

## Requirements

- Python 3.8+
- For `hw_switch.py` only: libusb (`brew install libusb` on macOS; `apt install libusb-1.0-0` on Linux).
  On Linux you can use `usb_modeswitch` instead, which usually handles the dongle automatically.
- A data SIM card. Without one the dongle reports `SimState 255` and never connects.

## What the reference unit looked like

- It sat in "virtual CD" mode (12d1:1f01) on the Mac. After the switch it appeared as a USB Ethernet
  card (`HUAWEI_MOBILE`, e.g. `en10`) with IP 192.168.8.100; web UI/API at http://192.168.8.1.
- `MaxIdelTime=600` (the API's spelling): the dongle drops the data connection after 10 minutes of inactivity.
  This must be turned off for a backup line.
- `RoamAutoConnectEnable=0`: does not connect while roaming (fine with a domestic SIM).

## Procedure

### 1) Prepare the dongle on a computer

1. Insert the **SIM** (gold contacts down, under the dongle lid) and plug the dongle in.
2. If no `HUAWEI_MOBILE` network interface appears, run the mode switch (needs root and an interactive terminal):
   ```
   sudo python3 -I scripts/hw_switch.py bulk
   ```
   Expected output ends with `bulk out: 31`; after ~10 s the dongle appears as a network card.
3. Check the state:
   ```
   python3 -I scripts/hilink.py status
   ```
   The SIM must be `OK` or `PIN required`.
4. PIN: for an unattended backup it is best to turn the PIN off permanently (replace `1234` with your PIN):
   ```
   python3 -I scripts/hilink.py pin-disable 1234
   ```
5. APN, if the dongle doesn't pick one automatically. Ask your carrier; many use simply `internet`:
   ```
   python3 -I scripts/hilink.py apn "Carrier" internet
   ```
6. Backup mode (no idle disconnect, auto-connect, mobile data on):
   ```
   python3 -I scripts/hilink.py backup-mode
   ```
7. Check again with `status`: `Connected: connected`, a WAN IP present, signal ≥ 2/5.
   Test (macOS, use your interface name): `curl --interface en10 https://ifconfig.me`
8. **Address conflict:** if your router LAN (or another network) already uses 192.168.8.0/24:
   ```
   python3 -I scripts/hilink.py subnet 9
   ```
   The dongle moves to 192.168.9.1. Run later commands with `HILINK_URL=http://192.168.9.1`.

All settings are stored in the dongle, so it keeps them after you move it to the router.

### 2) Router / firewall

The dongle is a DHCP client device to the router, the same as a cable modem. Generic steps:

1. Make sure the router supports USB LTE / HiLink (CDC Ethernet or RNDIS) dongles. On many devices
   this has to be enabled first, and the dongle shows up as its own WAN interface (often `wwan`, `usb0` or `lte`).
2. Back up the router configuration.
3. Plug the dongle into the router's USB port and wait ~30 s.
4. Set the new interface to **DHCP** and give it a **worse priority** than the primary WAN
   (a higher route distance / metric, or the backup member of a failover/SD-WAN group).
5. Add a **health check** (ping to e.g. 1.1.1.1 and 8.8.8.8) that moves traffic to the dongle when the
   primary fails and back when it recovers.
6. Make sure the LAN-to-internet firewall rule and NAT also cover the new interface.
7. Failover test: unplug the primary WAN. Traffic should move to the dongle within seconds and return
   once the primary is back.

### Alternatives (if the router does not take the dongle)

- Put the dongle into a cheap USB-LTE router / power adapter that exposes Ethernet, and connect it to the
  router as an ordinary second WAN (DHCP). Most reliable, with no dependency on USB driver support.
- Stick firmware (see `firmware/README.md`), risky.
- A dedicated LTE modem or extender supported by your router's vendor.

## Notes

- On macOS the scripts need to reach the local network and USB. If `hilink.py` reports
  `No route to host`, allow your terminal / Python under *System Settings → Privacy & Security → Local Network*.
- The `hilink.py` writes (pin/apn/backup-mode/roaming/subnet) **have not been tested** on this firmware yet
  (there was no SIM in the dongle when they were written). The script prints the dongle's raw reply:
  `<response>OK</response>` = OK. Common errors: `100002` = not supported, `100003` = no permission,
  `125002` = invalid token (retry), `103002` = wrong PIN.
- If the API does not respond, the same settings can be changed in the web UI at http://192.168.8.1.

## Privacy

`hilink.py dump` writes a redacted copy to `device-info/` (IMEI, serial number, MAC, IMSI, ICCID,
phone number, WAN IP and cell ID replaced with `REDACTED`) and the raw replies to `device-info/private/`.
`private/` and `local/` are listed in `.gitignore`. Before every commit, check that no real identifiers
slipped through:

```
git grep -nE '[0-9]{15}|([0-9A-F]{2}:){5}[0-9A-F]{2}'
```

## Sources

- usb_modeswitch device database (Huawei 12d1:1f01 "HuaweiNewMode") – https://www.draisberghof.de/usb_modeswitch/

## License

[MIT](LICENSE). Use at your own risk: changing modem settings or firmware can make the dongle unusable.
