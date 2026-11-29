#include "hms.h"

#include <stdio.h>

extern const uint32_t bbl_hms_n, bbl_err_n;
extern const uint64_t bbl_hms_code[];
extern const uint16_t bbl_hms_msg[];
extern const uint32_t bbl_err_code[];
extern const uint16_t bbl_err_msg[];
extern const uint32_t bbl_str_off[];
extern const char bbl_str_pool[];

const char *bbl_hms_text(uint32_t attr, uint32_t code)
{
    uint64_t key = ((uint64_t)attr << 32) | code;
    uint32_t lo = 0, hi = bbl_hms_n;
    while (lo < hi) {
        uint32_t mid = (lo + hi) / 2;
        if (bbl_hms_code[mid] < key) lo = mid + 1;
        else hi = mid;
    }
    if (lo < bbl_hms_n && bbl_hms_code[lo] == key) return bbl_str_pool + bbl_str_off[bbl_hms_msg[lo]];
    return NULL;
}

const char *bbl_error_text(uint32_t err)
{
    uint32_t lo = 0, hi = bbl_err_n;
    while (lo < hi) {
        uint32_t mid = (lo + hi) / 2;
        if (bbl_err_code[mid] < err) lo = mid + 1;
        else hi = mid;
    }
    if (lo < bbl_err_n && bbl_err_code[lo] == err) return bbl_str_pool + bbl_str_off[bbl_err_msg[lo]];
    return NULL;
}

void bbl_hms_code_str(char *buf, size_t n, uint32_t attr, uint32_t code)
{
    snprintf(buf, n, "%04X_%04X_%04X_%04X", (unsigned)(attr >> 16), (unsigned)(attr & 0xFFFF),
             (unsigned)(code >> 16), (unsigned)(code & 0xFFFF));
}

int bbl_hms_level(uint32_t code)
{
    return (int)(code >> 16);
}

const char *bbl_hms_level_name(int level)
{
    switch (level) {
    case BBL_HMS_FATAL: return "致命";
    case BBL_HMS_SERIOUS: return "严重";
    case BBL_HMS_COMMON: return "一般";
    case BBL_HMS_INFO: return "提示";
    default: return "未知";
    }
}

int bbl_hms_is_status(uint32_t attr, uint32_t code)
{
    return attr == 0x0C000300u && code == 0x0003000Bu;   // 正在检查首层，请稍候
}
