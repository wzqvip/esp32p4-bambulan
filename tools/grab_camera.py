#!/usr/bin/env python3
"""从打印机摄像头（局域网 TLS 6000 端口）抓一帧 JPEG，给 test/sim 当真实画面用。

用法：
    python tools/grab_camera.py [打印机序号，默认 1] [输出目录，默认 build-sim]

IP 和访问码从本地 sdkconfig 读（CONFIG_BBL_Pn_HOST / CONFIG_BBL_Pn_ACCESS_CODE），不会打印出来。
输出 camera.jpg；装了 ffmpeg 的话再转成模拟器读的 camera.rgb565（480x270，裁边铺满）。
注意打印机同时只允许一路视频连接，抓之前先让板子或 Bambu Studio 断开摄像头（设置里关掉摄像头即可）。
"""
import os
import re
import socket
import ssl
import struct
import subprocess
import sys

n = int(sys.argv[1]) if len(sys.argv) > 1 else 1
out = sys.argv[2] if len(sys.argv) > 2 else "build-sim"
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cfg = open(os.path.join(root, "sdkconfig"), encoding="utf-8").read()


def get(key):
    m = re.search(r'^CONFIG_%s="?([^"\r\n]*)"?' % key, cfg, re.M)
    if not m or not m.group(1):
        sys.exit("sdkconfig 里没有 CONFIG_%s" % key)
    return m.group(1)


host, code = get("BBL_P%d_HOST" % n), get("BBL_P%d_ACCESS_CODE" % n)
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
s = ctx.wrap_socket(socket.create_connection((host, 6000), timeout=10))
s.sendall(struct.pack("<IIII", 0x40, 0x3000, 0, 0) + b"bblp".ljust(32, b"\0") + code.encode().ljust(32, b"\0"))


def read(k):
    buf = b""
    while len(buf) < k:
        c = s.recv(k - len(buf))
        if not c:
            sys.exit("打印机关闭了连接（访问码错误，或摄像头被别的客户端占用）")
        buf += c
    return buf


for _ in range(3):  # 跳过开头几帧，等曝光稳定
    jpg = read(struct.unpack("<I", read(16)[:4])[0])
s.close()

os.makedirs(out, exist_ok=True)
jp = os.path.join(out, "camera.jpg")
open(jp, "wb").write(jpg)
print("wrote", jp, len(jpg), "bytes")
try:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", jp, "-vf",
                    "scale=480:270:force_original_aspect_ratio=increase,crop=480:270",
                    "-f", "rawvideo", "-pix_fmt", "rgb565le", os.path.join(out, "camera.rgb565")], check=True)
    print("wrote", os.path.join(out, "camera.rgb565"))
except (OSError, subprocess.CalledProcessError):
    print("没有 ffmpeg：请自己把 camera.jpg 转成 480x270 RGB565 小端的 camera.rgb565")
