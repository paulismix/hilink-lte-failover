"""Minimal Huawei mode switch via libusb (ctypes): 12d1:1f01 (virtual CD) -> HiLink.

Usage: sudo python3 -I hw_switch.py [probe|bulk|feature]
  probe    open the device and report whether a kernel driver holds it (default, changes nothing)
  bulk     send the usb_modeswitch "HuaweiNewMode" message (the one that works on the E3372s)
  feature  legacy SET_FEATURE switch used by older Huawei sticks

Needs libusb (macOS: brew install libusb). Set LIBUSB_PATH to point at a different libusb build.
"""
import ctypes as C, ctypes.util, os, sys

lib = C.CDLL(os.environ.get("LIBUSB_PATH") or ctypes.util.find_library("usb-1.0") or "/opt/homebrew/lib/libusb-1.0.dylib")
lib.libusb_open_device_with_vid_pid.restype = C.c_void_p
lib.libusb_open_device_with_vid_pid.argtypes = [C.c_void_p, C.c_uint16, C.c_uint16]
for f in ("libusb_claim_interface", "libusb_detach_kernel_driver", "libusb_kernel_driver_active", "libusb_release_interface"):
    getattr(lib, f).argtypes = [C.c_void_p, C.c_int]
lib.libusb_bulk_transfer.argtypes = [C.c_void_p, C.c_ubyte, C.c_char_p, C.c_int, C.POINTER(C.c_int), C.c_uint]
lib.libusb_control_transfer.argtypes = [C.c_void_p, C.c_uint8, C.c_uint8, C.c_uint16, C.c_uint16, C.c_char_p, C.c_uint16, C.c_uint]
lib.libusb_error_name.restype = C.c_char_p
lib.libusb_close.argtypes = [C.c_void_p]
err = lambda r: lib.libusb_error_name(r).decode()

ctx = C.c_void_p()
assert lib.libusb_init(C.byref(ctx)) == 0
h = lib.libusb_open_device_with_vid_pid(ctx, 0x12D1, 0x1F01)
if not h:
    sys.exit("cannot open 12d1:1f01")
mode = sys.argv[1] if len(sys.argv) > 1 else "probe"
print("opened; kernel driver active:", lib.libusb_kernel_driver_active(h, 0))

if mode == "feature":
    # Legacy Huawei switch: SET_FEATURE(DEVICE_REMOTE_WAKEUP) on device
    r = lib.libusb_control_transfer(h, 0x00, 0x03, 1, 0, None, 0, 1000)
    print("SET_FEATURE:", r if r >= 0 else err(r))
elif mode == "bulk":
    r = lib.libusb_detach_kernel_driver(h, 0)
    print("detach:", r if r >= 0 else err(r))
    r = lib.libusb_claim_interface(h, 0)
    print("claim:", r if r >= 0 else err(r))
    if r == 0:
        # usb_modeswitch HuaweiNewMode message for 12d1:1f01
        msg = bytes.fromhex("55534243123456780000000000000011062000000101000100000000000000")
        n = C.c_int()
        r = lib.libusb_bulk_transfer(h, 0x01, msg, len(msg), C.byref(n), 1000)
        print("bulk out:", n.value if r == 0 else err(r))
lib.libusb_close(h)
