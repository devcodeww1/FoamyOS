#!/usr/bin/env python3
"""Live viewer for a QEMU VNC display (e.g. the FoamyOS boot test).

Connects to QEMU's built-in VNC server (default 127.0.0.1:5901) and mirrors
the screen in a Tk window. No VNC client or extra packages are needed:
only Python's stdlib, tkinter and Pillow (used by the build anyway).

Usage:
    python3 scripts/view-qemu.py                 # live window
    python3 scripts/view-qemu.py --scale 2       # 2x larger window
    python3 scripts/view-qemu.py --snapshot out.png   # save one frame and exit

The view is read-only; use the QEMU window / scripts/test-iso-bios.sh for input.
"""

import argparse
import io
import queue
import socket
import struct
import sys
import threading
import time

# ---------------------------------------------------------------------------
# Minimal RFB (VNC) client: enough to receive raw framebuffer updates.
# ---------------------------------------------------------------------------

RAW = 0
DESKTOP_SIZE = -223  # pseudo-encoding, only advertised, never requested


class VNCError(RuntimeError):
    pass


class VNCClient:
    def __init__(self, host, port, timeout=10):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(None)
        self.f = self.sock.makefile("rb")
        self.width = 0
        self.height = 0
        self.name = ""
        self._handshake()

    # -- protocol helpers --------------------------------------------------
    def _read(self, n):
        data = self.f.read(n)
        if len(data) != n:
            raise VNCError("connection closed")
        return data

    def _handshake(self):
        version = self._read(12)
        if not version.startswith(b"RFB "):
            raise VNCError("not a VNC server: %r" % version)
        self.sock.sendall(b"RFB 003.008\n")

        n_types = self._read(1)[0]
        if n_types == 0:
            reason = self._read(struct.unpack(">I", self._read(4))[0])
            raise VNCError("server refused: %s" % reason.decode("utf-8", "replace"))
        types = self._read(n_types)
        if 1 not in types:
            raise VNCError("server requires authentication (types=%s)" % list(types))
        self.sock.sendall(b"\x01")  # security type: None
        self._read(4)  # SecurityResult (0 == OK)

        self.sock.sendall(b"\x01")  # ClientInit: shared

        w, h = struct.unpack(">HH", self._read(4))
        self.width, self.height = w, h
        self._read(16)  # server pixel format (ignored, we set our own)
        name_len = struct.unpack(">I", self._read(4))[0]
        self.name = self._read(name_len).decode("utf-8", "replace")

        # Ask for 32-bit true colour, little endian, BGRX byte order.
        pixel_format = struct.pack(
            ">BBBBHHHBBB3x",
            32,  # bits-per-pixel
            24,  # depth
            0,   # big-endian flag
            1,   # true colour
            255, 255, 255,
            16, 8, 0,
        )
        self.sock.sendall(b"\x00\x00\x00\x00" + pixel_format)
        # Raw encoding only.
        self.sock.sendall(struct.pack(">BBH", 2, 0, 1) + struct.pack(">i", RAW))

    def request_update(self, incremental):
        self.sock.sendall(
            struct.pack(">BBHHHH", 3, 1 if incremental else 0, 0, 0, self.width, self.height)
        )

    def read_frame(self):
        """Read one FramebufferUpdate and return a list of (x, y, w, h, data).

        ``data`` is raw BGRX (4 bytes/pixel) in the pixel format we requested.
        """
        while True:
            msg_type = self._read(1)[0]
            if msg_type == 0:  # FramebufferUpdate
                self._read(1)  # padding
                n_rects = struct.unpack(">H", self._read(2))[0]
                rects = []
                for _ in range(n_rects):
                    x, y, w, h = struct.unpack(">HHHH", self._read(8))
                    enc = struct.unpack(">i", self._read(4))[0]
                    if enc == RAW:
                        rects.append((x, y, w, h, self._read(w * h * 4)))
                    elif enc == DESKTOP_SIZE:
                        self.width, self.height = w, h
                    else:
                        raise VNCError("unsupported encoding %d" % enc)
                return rects
            if msg_type == 1:  # SetColormap
                self._read(3)
                n = struct.unpack(">H", self._read(2))[0]
                self._read(n * 6)
            elif msg_type in (2, 150):  # Bell
                pass
            elif msg_type == 3:  # ServerCutText
                self._read(3)
                n = struct.unpack(">I", self._read(4))[0]
                self._read(n)
            else:
                raise VNCError("unexpected server message %d" % msg_type)

    def close(self):
        # Shut the connection down first so the reader thread (blocked in
        # recv) wakes up; otherwise closing the buffered file waits on a lock.
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def to_image(framebuffer, size):
    from PIL import Image

    w, h = size
    return Image.frombytes("RGB", (w, h), framebuffer, "raw", "BGRX")


def viewer_loop(client, frames, stop):
    """Keep requesting incremental updates; publish composited frames."""
    w, h = client.width, client.height
    buf = bytearray(w * h * 4)
    try:
        client.request_update(incremental=0)
        while not stop.is_set():
            rects = client.read_frame()
            if (client.width, client.height) != (w, h):  # desktop resized
                w, h = client.width, client.height
                buf = bytearray(w * h * 4)
                client.request_update(incremental=0)
                continue
            stride = w * 4
            for x, y, rw, rh, data in rects:
                row = rw * 4
                for r in range(rh):
                    dst = (y + r) * stride + x * 4
                    buf[dst:dst + row] = data[r * row:(r + 1) * row]
            if frames.full():
                try:
                    frames.get_nowait()
                except queue.Empty:
                    pass
            frames.put((w, h, bytes(buf)))
            client.request_update(incremental=1)
    except (OSError, VNCError):
        if not stop.is_set():
            raise


def grab_frame(client):
    w, h = client.width, client.height
    buf = bytearray(w * h * 4)
    client.request_update(incremental=0)
    stride = w * 4
    for x, y, rw, rh, data in client.read_frame():
        row = rw * 4
        for r in range(rh):
            dst = (y + r) * stride + x * 4
            buf[dst:dst + row] = data[r * row:(r + 1) * row]
    return w, h, bytes(buf)


def snapshot(args):
    client = VNCClient(args.host, args.port)
    try:
        print("connected: %s (%dx%d) %r" % (args.host, client.width, client.height, client.name))
        for _ in range(args.frames):
            w, h, data = grab_frame(client)
            img = to_image(data, (w, h))
        out = args.snapshot
        img.save(out)
        print("saved %s (%dx%d)" % (out, w, h))
    finally:
        client.close()


def gui(args):
    import tkinter as tk
    from tkinter import font as tkfont

    client = VNCClient(args.host, args.port)
    frames = queue.Queue(maxsize=4)
    stop = threading.Event()

    root = tk.Tk()
    root.title("FoamyOS - QEMU (%s:%d)" % (args.host, args.port))
    root.configure(bg="black")
    root.geometry("%dx%d" % (client.width * args.scale, client.height * args.scale))

    label = tk.Label(root, bg="black", bd=0)
    label.pack(expand=True)
    photo = {"img": None}

    def poll():
        try:
            while True:
                w, h, data = frames.get_nowait()
                img = to_image(data, (w, h))
                if args.scale != 1:
                    img = img.resize((w * args.scale, h * args.scale), 0)
                buf = io.BytesIO()
                img.save(buf, format="PPM")
                photo["img"] = tk.PhotoImage(data=buf.getvalue())
                label.configure(image=photo["img"])
        except queue.Empty:
            pass
        if stop.is_set():
            root.destroy()
            return
        root.after(33, poll)

    def on_close():
        stop.set()
        try:
            client.close()
        except Exception:
            pass
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    thread = threading.Thread(target=viewer_loop, args=(client, frames, stop), daemon=True)
    thread.start()

    banner = tkfont.Font(size=10)
    tk.Label(root, text="live view - read only", bg="black", fg="#777777",
             font=banner).pack(side="bottom")

    print("connected: %s (%dx%d) %r" % (args.host, client.width, client.height, client.name))
    if args.duration:
        root.after(int(args.duration * 1000), on_close)
    root.after(33, poll)
    root.mainloop()
    stop.set()


def main():
    ap = argparse.ArgumentParser(description="Live viewer for a QEMU VNC display")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5901, help="VNC port (display :1 => 5901)")
    ap.add_argument("--scale", type=int, default=2, help="window zoom (default 2)")
    ap.add_argument("--snapshot", metavar="FILE", help="save frame(s) to FILE and exit")
    ap.add_argument("--frames", type=int, default=1, help="frames to collect in snapshot mode")
    ap.add_argument("--duration", type=float, default=0,
                    help="close the window automatically after N seconds (0 = stay open)")
    args = ap.parse_args()

    try:
        if args.snapshot:
            snapshot(args)
        else:
            gui(args)
    except (OSError, VNCError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        print("is QEMU running?  scripts/test-iso-bios.sh <iso> <seconds>", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
