#!/usr/bin/env python3
"""生成 main/bambu/hms_table.c：拓竹 HMS / print_error 码 → 中文说明（只取 A1 适用的条目）。

数据来自 ha-bambulab（MIT）打包的拓竹官方错误文本：
  https://github.com/greghesp/ha-bambulab/tree/main/custom_components/bambu_lab/pybambu/hms_error_text
用法：python3 tools/gen_hms_table.py [hms_zh_cn.json.gz]   （不给文件就从 GitHub 下载）
"""
import gzip, io, json, os, sys, urllib.request

URL = ("https://raw.githubusercontent.com/greghesp/ha-bambulab/main/"
       "custom_components/bambu_lab/pybambu/hms_error_text/hms_zh_cn.json.gz")
MODEL = "A1"
OUT = os.path.join(os.path.dirname(__file__), "..", "main", "bambu", "hms_table.c")

# 字库（ui_font_cn_20）里没有的字换成有的
REPL = {"“": "「", "”": "」", "；": "，", "黏": "粘", "瑕疵": "缺陷", "瑕": "缺", "℃": "°C", "\r": "", "\n": " "}


def load(path):
    raw = open(path, "rb").read() if path else urllib.request.urlopen(URL, timeout=60).read()
    return json.load(io.TextIOWrapper(gzip.GzipFile(fileobj=io.BytesIO(raw)), encoding="utf-8"))


def pick(entry):
    for msg, models in entry.items():
        if MODEL in models:
            return msg
    for msg, models in entry.items():
        if not models:
            return msg
    return None


def clean(s):
    for a, b in REPL.items():
        s = s.replace(a, b)
    return s.strip()


def c_str(s):
    s = s.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + s + '\\0"'


def main():
    d = load(sys.argv[1] if len(sys.argv) > 1 else None)
    tables = {}
    for typ in ("device_hms", "device_error"):
        t = {}
        for code, entry in d[typ].items():
            m = pick(entry)
            if m and clean(m):
                t[int(code, 16)] = clean(m)
        tables[typ] = sorted(t.items())

    pool, offs, index = [], [], {}
    pos = 0
    for typ in tables:
        for _, m in tables[typ]:
            if m not in index:
                index[m] = len(offs)
                offs.append(pos)
                pool.append(m)
                pos += len(m.encode("utf-8")) + 1

    L = ["// 自动生成，勿手改：python3 tools/gen_hms_table.py",
         "// 拓竹 HMS / print_error 中文说明（%s 适用条目），数据来自 ha-bambulab（MIT）打包的拓竹官方文本" % MODEL,
         "#include <stdint.h>", "#include <stddef.h>", "",
         "const uint32_t bbl_hms_n = %d;" % len(tables["device_hms"]),
         "const uint32_t bbl_err_n = %d;" % len(tables["device_error"]), ""]
    L.append("const uint64_t bbl_hms_code[] = {")
    L += ["    0x%016XULL," % c for c, _ in tables["device_hms"]]
    L.append("};")
    L.append("const uint16_t bbl_hms_msg[] = {")
    for i in range(0, len(tables["device_hms"]), 16):
        L.append("    " + ", ".join(str(index[m]) for _, m in tables["device_hms"][i:i + 16]) + ",")
    L.append("};")
    L.append("const uint32_t bbl_err_code[] = {")
    L += ["    0x%08XU," % c for c, _ in tables["device_error"]]
    L.append("};")
    L.append("const uint16_t bbl_err_msg[] = {")
    for i in range(0, len(tables["device_error"]), 16):
        L.append("    " + ", ".join(str(index[m]) for _, m in tables["device_error"][i:i + 16]) + ",")
    L.append("};")
    L.append("const uint32_t bbl_str_off[] = {")
    for i in range(0, len(offs), 12):
        L.append("    " + ", ".join(str(o) for o in offs[i:i + 12]) + ",")
    L.append("};")
    L.append("const char bbl_str_pool[] =")
    L += ["    %s" % c_str(m) for m in pool]
    L.append("    ;")
    assert len(offs) < 65536
    open(OUT, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("hms %d, error %d, strings %d (%d bytes) -> %s" % (
        len(tables["device_hms"]), len(tables["device_error"]), len(pool), pos, os.path.normpath(OUT)))


if __name__ == "__main__":
    main()
