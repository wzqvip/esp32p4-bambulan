#!/usr/bin/env python3
"""从打印机读当前任务的模型预览图（3mf 里的 Metadata/plate_N.png），给 test/sim 当真实预览图用。

用法：
    python tools/grab_cover.py [打印机序号，默认 1] [输出目录，默认 build-sim]

和板子上的做法一样：先经 MQTT 取当前任务名，再经 FTPS（990）从 3mf 开头顺着读，读到 plate 图就断开。
IP / 序列号 / 访问码从本地 sdkconfig 读，不会打印出来。
输出 cover.png；装了 ffmpeg 的话再转成模拟器读的 cover.argb（128x128，BGRA，和板子一样等比缩放）。
"""
import ftplib
import json
import os
import re
import socket
import ssl
import struct
import subprocess
import sys
import time
import zlib

n = int(sys.argv[1]) if len(sys.argv) > 1 else 1
out = sys.argv[2] if len(sys.argv) > 2 else "build-sim"
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cfg = open(os.path.join(root, "sdkconfig"), encoding="utf-8").read()


def get(key):
    m = re.search(r'^CONFIG_%s="?([^"\r\n]*)"?' % key, cfg, re.M)
    if not m or not m.group(1):
        sys.exit("sdkconfig 里没有 CONFIG_%s" % key)
    return m.group(1)


host, sn, code = get("BBL_P%d_HOST" % n), get("BBL_P%d_SERIAL" % n), get("BBL_P%d_ACCESS_CODE" % n)


def tls_ctx():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


# ---- MQTT：发 pushall，取 subtask_name / gcode_file ----
def mqtt_status():
    def s_(b):
        return struct.pack(">H", len(b)) + b

    def pkt(t, body):
        n, ln = len(body), b""
        while True:
            d, n = n % 128, n // 128
            ln += bytes([d | (128 if n else 0)])
            if not n:
                break
        return bytes([t]) + ln + body

    s = tls_ctx().wrap_socket(socket.create_connection((host, 8883), 10))
    s.sendall(pkt(0x10, s_(b"MQTT") + b"\x04\xc2" + struct.pack(">H", 30) + s_(b"grab_cover%d" % int(time.time()))
                  + s_(b"bblp") + s_(code.encode())))
    s.recv(4)
    s.sendall(pkt(0x82, b"\x00\x01" + s_(("device/%s/report" % sn).encode()) + b"\x00"))
    s.sendall(pkt(0x30, s_(("device/%s/request" % sn).encode()) + b'{"pushing":{"sequence_id":"0","command":"pushall"}}'))
    s.settimeout(2)
    buf, end = b"", time.time() + 15
    while time.time() < end:
        try:
            buf += s.recv(65536)
        except socket.timeout:
            continue
        while len(buf) > 2:
            mul, ln, i = 1, 0, 1
            while i < len(buf):
                b = buf[i]
                ln += (b & 127) * mul
                mul *= 128
                i += 1
                if not b & 128:
                    break
            if len(buf) < i + ln:
                break
            t, body, buf = buf[0], buf[i:i + ln], buf[i + ln:]
            if t >> 4 != 3:
                continue
            tl = struct.unpack(">H", body[:2])[0]
            try:
                p = json.loads(body[2 + tl:]).get("print", {})
            except ValueError:
                continue
            if "subtask_name" in p:
                s.close()
                return p.get("subtask_name", ""), p.get("gcode_file", "")
    sys.exit("没收到打印机状态")


# ---- FTPS（隐式 TLS，数据连接复用会话） ----
class FTPS(ftplib.FTP_TLS):
    def connect(self, host, port):
        self.host, self.port = host, port
        self.sock = self.context.wrap_socket(socket.create_connection((host, port), 10))
        self.af = self.sock.family
        self.file = self.sock.makefile("r", encoding=self.encoding)
        self.welcome = self.getresp()
        return self.welcome

    def ntransfercmd(self, cmd, rest=None):
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        return self.context.wrap_socket(conn, session=self.sock.session), size


class Found(Exception):
    pass


def scan(buf, want):
    """顺着 ZIP 本地文件头找 want，找到返回 (method, data)，还没读到返回 None"""
    i = 0
    while i + 30 <= len(buf):
        if buf[i:i + 4] != b"PK\x03\x04":
            raise SystemExit("3mf 开头不是 ZIP 本地文件头，脚本没法顺着读")
        method, comp = struct.unpack("<H", buf[i + 8:i + 10])[0], struct.unpack("<I", buf[i + 18:i + 22])[0]
        flags = struct.unpack("<H", buf[i + 6:i + 8])[0]
        nl, xl = struct.unpack("<HH", buf[i + 26:i + 30])
        name = buf[i + 30:i + 30 + nl].decode("utf-8", "replace")
        data = i + 30 + nl + xl
        nxt = None
        if flags & 8 and comp == 0:   # 大小在数据描述符里：找 PK 07 08 且压缩大小等于距离的那个
            k = data
            while True:
                k = buf.find(b"PK\x07\x08", k)
                if k < 0 or k + 16 > len(buf):
                    return None
                if struct.unpack("<I", buf[k + 8:k + 12])[0] == k - data:
                    break
                k += 1
            comp, nxt = k - data, k + 16
        if name == want:
            return (method, buf[data:data + comp]) if data + comp <= len(buf) else None
        i = nxt if nxt else data + comp
    return None


subtask, gcode_file = mqtt_status()
m = re.search(r"plate_(\d+)", gcode_file)
want = "Metadata/plate_%s.png" % (m.group(1) if m else "1")
cands = []
if gcode_file.lower().endswith(".3mf"):
    base = gcode_file.rsplit("/", 1)[-1]
    cands += ["/cache/" + base, "/" + gcode_file.lstrip("/")]
if subtask:
    cands += ["/cache/%s.3mf" % subtask, "/cache/%s.gcode.3mf" % subtask, "/%s.3mf" % subtask, "/%s.gcode.3mf" % subtask]

f = FTPS(context=tls_ctx(), encoding="utf-8")
f.connect(host, 990)
f.login("bblp", code)
f.prot_p()
path = None
for c in cands:
    try:
        f.size(c)
        path = c
        break
    except ftplib.error_perm:
        pass
if not path:
    sys.exit("打印机上找不到当前任务的 3mf（例如 Bambuddy 直接发 gcode 时就没有预览图）")

data = bytearray()
result = None


def on_data(chunk):
    global result
    data.extend(chunk)
    result = scan(bytes(data), want)
    if result:
        raise Found()


try:
    f.retrbinary("RETR " + path, on_data)
except Found:
    pass
f.close()
if not result:
    sys.exit("3mf 里没有 " + want)
method, png = result
if method == 8:
    png = zlib.decompress(png, -15)

os.makedirs(out, exist_ok=True)
pp = os.path.join(out, "cover.png")
open(pp, "wb").write(png)
print("wrote", pp, len(png), "bytes (%s)" % want)
try:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", pp, "-vf",
                    "scale=128:128:force_original_aspect_ratio=decrease,pad=128:128:(ow-iw)/2:(oh-ih)/2:color=black@0,format=bgra",
                    "-f", "rawvideo", "-pix_fmt", "bgra", os.path.join(out, "cover.argb")], check=True)
    print("wrote", os.path.join(out, "cover.argb"))
except (OSError, subprocess.CalledProcessError):
    print("没有 ffmpeg：请自己把 cover.png 转成 128x128 BGRA 的 cover.argb")
