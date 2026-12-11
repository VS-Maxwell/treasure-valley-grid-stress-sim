"""Write a PNG of one live TreasureValleySimulator or ForgeGameShell X11 window to stdout.

Run inside its graphical session: python3 capture_x11_game.py 0xWINDOW > game.png
Uses a temporary automatic XComposite redirection released on process exit.
"""
import argparse
import ctypes as c
import struct
import sys
import zlib


def function(library, name, result, *arguments):
    fn = getattr(library, name)
    fn.restype = result
    fn.argtypes = arguments
    return fn


class XImage(c.Structure):
    _fields_ = (
        [(name, c.c_int) for name in ("width", "height", "xoffset", "format")]
        + [("data", c.c_void_p)]
        + [(name, c.c_int) for name in (
            "byte_order", "bitmap_unit", "bitmap_bit_order", "bitmap_pad",
            "depth", "bytes_per_line", "bits_per_pixel")]
    )


def capture(window):
    x11 = c.CDLL("libX11.so.6")
    composite = c.CDLL("libXcomposite.so.1")
    display_type, xid, uint = c.c_void_p, c.c_ulong, c.c_uint
    display = function(x11, "XOpenDisplay", display_type, c.c_char_p)(None)
    if not display:
        raise RuntimeError("Cannot open the X11 display")
    try:
        title = c.c_char_p()
        fetch = function(x11, "XFetchName", c.c_int, display_type, xid, c.POINTER(c.c_char_p))
        if not fetch(display, window, c.byref(title)) or not title.value:
            raise ValueError("The specified window has no title")
        title_text = title.value.decode("utf-8", errors="replace")
        function(x11, "XFree", c.c_int, c.c_void_p)(title)
        titles = ("TreasureValleySimulator", "ForgeGameShell")
        if not any(title_text == name or title_text.startswith(name + " (") for name in titles):
            raise ValueError("The specified window is not the simulator game")
        function(composite, "XCompositeRedirectWindow", None, display_type, xid, c.c_int)(
            display, window, 0)
        pixmap = function(composite, "XCompositeNameWindowPixmap", xid, display_type, xid)(
            display, window)
        root, x, y = xid(), c.c_int(), c.c_int()
        width, height, border, depth = uint(), uint(), uint(), uint()
        geometry = function(x11, "XGetGeometry", c.c_int, display_type, xid, c.POINTER(xid),
                            c.POINTER(c.c_int), c.POINTER(c.c_int), *([c.POINTER(uint)] * 4))
        if not geometry(display, pixmap, *map(c.byref, (root, x, y, width, height, border, depth))):
            raise RuntimeError("Cannot read game window geometry")
        if not (0 < width.value <= 4096 and 0 < height.value <= 2160 and depth.value == 24):
            raise ValueError("Expected a 24-bit game window, at most 4096 by 2160")
        get_image = function(x11, "XGetImage", c.POINTER(XImage), display_type, xid,
                             c.c_int, c.c_int, uint, uint, xid, c.c_int)
        pointer = get_image(display, pixmap, 0, 0, width, height, xid(-1), 2)
        if not pointer:
            raise RuntimeError("The game pixmap returned no image")
        image = pointer.contents
        if image.bits_per_pixel != 32 or image.byte_order != 0:
            raise ValueError("Expected little-endian 32-bit BGRX pixels")
        rows = bytearray()
        for i in range(image.height):
            source = c.string_at(image.data + i * image.bytes_per_line, 4 * image.width)
            rgb = bytearray(3 * image.width)
            rgb[0::3], rgb[1::3], rgb[2::3] = source[2::4], source[1::4], source[0::4]
            rows.append(0)
            rows.extend(rgb)
        header = struct.pack(">2I5B", image.width, image.height, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
    finally:
        function(x11, "XCloseDisplay", c.c_int, display_type)(display)


def chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("window", type=lambda value: int(value, 0))
    sys.stdout.buffer.write(capture(parser.parse_args().window))
