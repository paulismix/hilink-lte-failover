#!/usr/bin/env python3
"""Configure a Huawei HiLink dongle (E3372s-153, fw 22.286.53.01.161) through its web API.
Standard library only. Run with: python3 -I hilink.py <command> [args]

Commands:
  info                         model, firmware, IMEI
  status                       SIM, signal, connection, WAN IP
  dump                         save every readable endpoint to ../device-info/ (identifiers redacted;
                               raw copies go to ../device-info/private/, which git ignores)
  backup-mode                  never drop on idle, auto-connect, mobile data on (for a backup WAN)
  roaming on|off               allow auto-connect while roaming
  pin-unlock <PIN>             unlock the SIM with its PIN (one-off)
  pin-disable <PIN>            turn off the PIN request permanently (recommended for unattended backup)
  apn <name> <apn> [user pass] add an APN profile and make it the default
  subnet <x>                   move the dongle LAN to 192.168.<x>.0/24 (on a conflict with the router LAN)

The dongle address defaults to http://192.168.8.1; override it with HILINK_URL=http://192.168.9.1

Writes have not been tested on this firmware (no SIM was inserted while it was written).
Every command prints the dongle's raw reply: <response>OK</response> = success,
<error><code>...</code></error> = failure (codes are listed in README.md).
"""
import os
import re
import sys
import urllib.request
import http.cookiejar
from pathlib import Path
from xml.sax.saxutils import escape

BASE = os.environ.get("HILINK_URL", "http://192.168.8.1").rstrip("/")
jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def http(path, data=None, headers=None):
    req = urllib.request.Request(BASE + path, data=data, headers=headers or {})
    with opener.open(req, timeout=10) as r:
        return r.read().decode("utf-8", "replace"), dict(r.headers)


def tag(xml, name):
    m = re.search(rf"<{name}>(.*?)</{name}>", xml, re.S)
    return m.group(1) if m else ""


def token():
    """The CSRF token mechanism differs between HiLink firmware generations; try each in turn."""
    try:
        body, _ = http("/api/webserver/SesTokInfo")
        if tag(body, "TokInfo"):
            ses = tag(body, "SesInfo")
            if ses:
                opener.addheaders = [("Cookie", ses)]
            return tag(body, "TokInfo")
    except Exception:
        pass
    try:
        body, _ = http("/api/webserver/token")
        if tag(body, "token"):
            t = tag(body, "token")
            return t[-32:] if len(t) > 32 else t
    except Exception:
        pass
    try:
        body, _ = http("/html/home.html")
        m = re.search(r'name="csrf_token"\s+content="([^"]+)"', body)
        if m:
            return m.group(1)
    except Exception:
        pass
    return ""  # older firmware accepts POSTs without a token


def get(ep):
    return http("/api/" + ep)[0]


def post(ep, inner):
    xml = '<?xml version="1.0" encoding="UTF-8"?><request>' + inner + "</request>"
    hdr = {"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}
    t = token()
    if t:
        hdr["__RequestVerificationToken"] = t
    body, _ = http("/api/" + ep, xml.encode(), hdr)
    print(f"POST {ep}: {body.strip()}")
    return body


def x(**kw):
    return "".join(f"<{k}>{escape(str(v))}</{k}>" for k, v in kw.items())


SIM = {"0": "no SIM / invalid", "1": "OK", "255": "no SIM", "258": "PIN required", "259": "PUK required", "260": "PIN required"}
CONN = {"900": "connecting", "901": "connected", "902": "disconnected", "903": "disconnecting"}


def cmd_info():
    d = get("device/information")
    for k in ("DeviceName", "HardwareVersion", "SoftwareVersion", "Imei", "SerialNumber", "Classify", "workmode"):
        print(f"{k:16} {tag(d, k)}")


def cmd_status():
    s = get("monitoring/status")
    p = get("pin/status")
    print("SIM:      ", SIM.get(tag(p, "SimState"), tag(p, "SimState")))
    print("Connected:", CONN.get(tag(s, "ConnectionStatus"), tag(s, "ConnectionStatus")))
    print("Signal:   ", f"{tag(s, 'SignalIcon')}/{tag(s, 'maxsignal')}")
    print("Net type: ", tag(s, "CurrentNetworkTypeEx"), "(19=LTE, 101=none)")
    print("WAN IP:   ", tag(s, "WanIPAddress") or "-")
    try:
        sig = get("device/signal")
        print("RSRP/RSRQ/SINR:", tag(sig, "rsrp"), tag(sig, "rsrq"), tag(sig, "sinr"))
    except Exception:
        pass
    try:
        print("Operator: ", tag(get("net/current-plmn"), "FullName") or "-")
    except Exception:
        pass


# Values that identify the device, the SIM or the subscriber. Never commit them.
SENSITIVE = ("Imei", "Imsi", "Iccid", "Msisdn", "msisdn", "SerialNumber", "MacAddress1", "MacAddress2",
             "WanIPAddress", "WanIPv6Address", "cell_id", "pci", "sc", "Username", "Password")


def redact(xml):
    for k in SENSITIVE:
        xml = re.sub(rf"<{k}>[^<]+</{k}>", f"<{k}>REDACTED</{k}>", xml)
    return xml


def cmd_dump():
    out = Path(__file__).resolve().parent.parent / "device-info"
    raw = out / "private"
    raw.mkdir(parents=True, exist_ok=True)
    for ep in ("device/information", "device/signal", "monitoring/status", "pin/status", "net/current-plmn",
               "net/net-mode", "dialup/profiles", "dialup/connection", "dialup/mobile-dataswitch", "dhcp/settings"):
        try:
            body = get(ep)
            name = ep.replace("/", "_") + ".xml"
            (raw / name).write_text(body)
            (out / name).write_text(redact(body))
            print("saved", ep)
        except Exception as e:
            print("skip", ep, e)


def cmd_backup_mode():
    c = get("dialup/connection")
    roam = tag(c, "RoamAutoConnectEnable") or "0"
    post("dialup/connection", x(RoamAutoConnectEnable=roam, MaxIdelTime=0, ConnectMode=0,
                                MTU=tag(c, "MTU") or 1500, auto_dial_switch=1, pdp_always_on=0))
    post("dialup/mobile-dataswitch", x(dataswitch=1))


def cmd_roaming(v):
    c = get("dialup/connection")
    post("dialup/connection", x(RoamAutoConnectEnable=1 if v == "on" else 0, MaxIdelTime=tag(c, "MaxIdelTime") or 0,
                                ConnectMode=tag(c, "ConnectMode") or 0, MTU=tag(c, "MTU") or 1500,
                                auto_dial_switch=tag(c, "auto_dial_switch") or 1, pdp_always_on=0))


def cmd_pin(op, pin):
    post("pin/operate", x(OperateType=op, CurrentPin=pin, NewPin="", PukCode=""))


def cmd_apn(name, apn, user="", pw=""):
    prof = x(Index="", IsValid=1, Name=name, ApnIsStatic=1, ApnName=apn, DialupNum="*99#",
             Username=user, Password=pw, AuthMode=2 if user else 0, IpIsStatic="", IpAddress="",
             DnsIsStatic="", PrimaryDns="", SecondaryDns="", ReadOnly=0, iptype=2)
    post("dialup/profiles", x(Delete=0, SetDefault=0, Modify=1) + "<Profile>" + prof + "</Profile>")
    profiles = get("dialup/profiles")
    idx = ""
    for blk in re.findall(r"<Profile>(.*?)</Profile>", profiles, re.S):
        if tag(blk, "Name") == name:
            idx = tag(blk, "Index")
    if idx:
        post("dialup/profiles", x(Delete=0, SetDefault=idx, Modify=0))
    else:
        print("New profile not found in the list; set it as default by hand in the web UI http://192.168.8.1")


def cmd_subnet(octet):
    n = int(octet)
    if not 0 <= n <= 255 or n == 8:
        sys.exit("pick a different third octet than 8 (0-255)")
    net = f"192.168.{n}"
    post("dhcp/settings", x(DhcpIPAddress=f"{net}.1", DhcpLanNetmask="255.255.255.0", DhcpStatus=1,
                            DhcpStartIPAddress=f"{net}.100", DhcpEndIPAddress=f"{net}.200",
                            DhcpLeaseTime=86400, DnsStatus=1, PrimaryDns=f"{net}.1", SecondaryDns=f"{net}.1"))
    print(f"The dongle will restart on {net}.1. From now on run the script with HILINK_URL=http://{net}.1")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    c = a[0]
    if c == "info": cmd_info()
    elif c == "status": cmd_status()
    elif c == "dump": cmd_dump()
    elif c == "backup-mode": cmd_backup_mode()
    elif c == "roaming" and len(a) == 2: cmd_roaming(a[1])
    elif c == "pin-unlock" and len(a) == 2: cmd_pin(0, a[1])
    elif c == "pin-disable" and len(a) == 2: cmd_pin(2, a[1])
    elif c == "apn" and len(a) in (3, 5): cmd_apn(*a[1:])
    elif c == "subnet" and len(a) == 2: cmd_subnet(a[1])
    else: sys.exit(__doc__)
