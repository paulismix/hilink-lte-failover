# Instructions for AI agents

The repo prepares a Huawei E3372s HiLink USB LTE dongle as a backup WAN for a router.
Read `README.md` first. It holds the procedure and the current state.

## Rules

- **Do not flash firmware** and do not download firmware binaries. The goal is a reliable backup line,
  not firmware experiments (see `firmware/README.md`).
- **Never commit device or subscriber identifiers**: IMEI, serial number, MAC address, IMSI, ICCID,
  phone number, WAN IP, cell ID, SIM PIN, APN credentials. Raw API dumps belong in `device-info/private/`
  (git-ignored). Files in `device-info/` must stay redacted. Router configs with real hostnames, IP
  plans or credentials belong in `local/` (git-ignored).
- Before any commit, run the check from the *Privacy* section of `README.md`.
- Keep the docs generic, not tied to one router vendor. Put vendor-specific configs in `local/`.
- Scripts use the Python standard library only (plus libusb through ctypes in `hw_switch.py`).
  Run them with `python3 -I`.
- The `hilink.py` write commands have not been verified on real hardware yet. Do not claim they work
  until a run shows `<response>OK</response>`, and record the result in `README.md`.

## Environment quirks (macOS)

- USB access and the dongle at 192.168.8.1 are only reachable outside a command sandbox.
- `hw_switch.py` needs `sudo` with a real TTY. The user has to run it in their own terminal.
  `sudo` through an agent's non-interactive shell will not prompt for the password.
- If the dongle was moved to another subnet, pass `HILINK_URL=http://192.168.<x>.1`.
