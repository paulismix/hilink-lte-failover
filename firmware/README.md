# Dongle firmware

## Reference unit (read 2026-11-27)

| Item | Value |
|---|---|
| Model | Huawei E3372s-153 |
| Hardware | CL1E3372SM Ver.A |
| Firmware | **22.286.53.01.161** (HiLink) |
| WebUI | (not reported) |
| USB ID after plugging in | 12d1:1f01 (virtual CD, switch mode) |
| USB ID after the switch | 12d1:14dc (HiLink, Ethernet over USB, DHCP 192.168.8.0/24) |

Check your own unit with `python3 -I scripts/hilink.py info`.

## Recommendation: DO NOT FLASH

In HiLink mode the dongle behaves like a tiny router: the host only sees a USB Ethernet
card (CDC Ethernet / RNDIS) that gets an address over DHCP. Any router or firewall that
supports USB Ethernet / HiLink LTE dongles can use it as a WAN as is. No firmware change is needed.

There is **no firmware binary in this repository** on purpose:
- Huawei does not officially publish firmware for the E3372s. It is only available
  from unofficial sources (forums, file-sharing sites), and its integrity cannot be verified.
- Flashing the wrong firmware or WebUI can brick the dongle
  (recovery requires opening the case and shorting a test point to boot mode).

## Fallback (only if your router does not accept the dongle in HiLink mode)

The alternative is "stick" firmware (21.xxx series; the USB ID becomes 12d1:1506,
serial AT ports + NCM). The router then drives the modem directly over AT commands and the APN
is configured on the router instead of in the dongle. Downsides:
- some routers report "Invalid SIM State" or similar with the AT version of the E3372,
- the procedure needs Windows, the vendor update tool and an unlock code (computed from the IMEI),
- risk of bricking the dongle.

Do this only if the HiLink route demonstrably fails on your router, and get the firmware from a
source you trust. Before flashing, run `scripts/hilink.py dump` and keep the raw copy in
`../device-info/private/` (IMEI, original version). Never publish that folder.
