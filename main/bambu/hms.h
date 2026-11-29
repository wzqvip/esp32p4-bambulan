// 拓竹 HMS / print_error 码查中文说明（码表 hms_table.c 由 tools/gen_hms_table.py 生成）
#pragma once

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    BBL_HMS_FATAL = 1,     // 致命
    BBL_HMS_SERIOUS = 2,   // 严重
    BBL_HMS_COMMON = 3,    // 一般
    BBL_HMS_INFO = 4,      // 提示
} bbl_hms_level_t;

// 查 HMS 说明（attr/code 即报文 print.hms[] 里的两个数），查不到返回 NULL
const char *bbl_hms_text(uint32_t attr, uint32_t code);
// 查 print_error 说明，查不到返回 NULL
const char *bbl_error_text(uint32_t err);
// HMS_0300_0100_0001_0001 这种写法（不带 HMS_ 前缀），buf 至少 20 字节
void bbl_hms_code_str(char *buf, size_t n, uint32_t attr, uint32_t code);
// 等级：code 的高 16 位
int bbl_hms_level(uint32_t code);
const char *bbl_hms_level_name(int level);
// 拓竹用来报进度的“提示”（如首层检查中），不算故障
int bbl_hms_is_status(uint32_t attr, uint32_t code);

#ifdef __cplusplus
}
#endif
