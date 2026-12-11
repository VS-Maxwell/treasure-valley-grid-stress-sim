"""Activate an existing Unreal or basin preview window on an X11 desktop."""
import ctypes as ct
import subprocess
import sys

window = int(sys.argv[1], 0)
title = subprocess.check_output(["xprop", "-id", hex(window), "_NET_WM_NAME"], text=True)
if not any(name in title for name in ("ForgeGameShell", "Unreal Editor", "Snake River", "Weiser")):
    raise SystemExit("Choose an existing basin or Unreal window")

class Data(ct.Union):
    _fields_ = [("longs", ct.c_long * 5)]

class Message(ct.Structure):
    _fields_ = [("type", ct.c_int), ("serial", ct.c_ulong), ("send_event", ct.c_int),
                ("display", ct.c_void_p), ("window", ct.c_ulong), ("message_type", ct.c_ulong),
                ("format", ct.c_int), ("data", Data)]

class Event(ct.Union):
    _fields_ = [("message", Message), ("padding", ct.c_long * 24)]

lib = ct.CDLL("libX11.so.6")
def function(name, result, *args):
    fn = getattr(lib, name)
    fn.restype, fn.argtypes = result, args
    return fn
display = function("XOpenDisplay", ct.c_void_p, ct.c_char_p)(None)
if not display:
    raise SystemExit("Display unavailable")
root = function("XDefaultRootWindow", ct.c_ulong, ct.c_void_p)(display)
atom = function("XInternAtom", ct.c_ulong, ct.c_void_p, ct.c_char_p, ct.c_int)(display, b"_NET_ACTIVE_WINDOW", 0)
event = Event()
event.message = Message(33, 0, 1, display, window, atom, 32, Data())
event.message.data.longs[0] = 2
function("XSendEvent", ct.c_int, ct.c_void_p, ct.c_ulong, ct.c_int, ct.c_long,
         ct.POINTER(Event))(display, root, 0, (1 << 20) | (1 << 19), ct.byref(event))
function("XSync", ct.c_int, ct.c_void_p, ct.c_int)(display, 0)
function("XCloseDisplay", ct.c_int, ct.c_void_p)(display)
