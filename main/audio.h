// 提示音：板载 I2S 功放 + 喇叭（ELECROW 例程：I2S1，BCLK 22 / WS 21 / DOUT 23，功放使能 GPIO30）。
// 声音都是运行时合成的短旋律（不带音频文件），音量和开关来自设置。
#pragma once

#include <stdbool.h>

typedef enum {
    SOUND_NONE = 0,
    SOUND_CHIME,      // 叮咚
    SOUND_RISE,       // 上行三音（开始）
    SOUND_FANFARE,    // 完成旋律
    SOUND_BEEP,       // 电子提示
    SOUND_BELL,       // 柔和钟声
    SOUND_FALL,       // 下行提示（失败）
    SOUND_COUNT,
} sound_t;

/** 选项文字（给下拉框用），顺序同 sound_t，用 \n 分隔 */
extern const char *const SOUND_OPTIONS;

/** 在 app_main 里调用（中断分配在 core 0） */
void audio_init(void);
/** 播放（不阻塞，排队）。force 为 true 时忽略“声音开关”（设置页试听用），仍按当前音量 */
void audio_play(sound_t s, bool force);

typedef enum { AUDIO_EVT_START, AUDIO_EVT_FINISH, AUDIO_EVT_FAIL } audio_evt_t;
/** 打印事件：按设置里为该事件选的声音播放 */
void audio_event(audio_evt_t e);
