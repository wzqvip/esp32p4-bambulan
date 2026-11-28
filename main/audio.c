// 提示音：运行时合成（正弦 + 少量泛音，带起音和指数衰减，像钟/木琴那样的“叮”），
// 在单独的任务里渲染到缓冲再写给 I2S。功放只在播放时打开，平时关掉免得底噪。
#include "audio.h"

#include <math.h>
#include <string.h>

#include "settings.h"

const char *const SOUND_OPTIONS = "无\n叮咚\n上行三音\n完成旋律\n电子提示\n柔和钟声\n下行提示";

typedef struct {
    float freq;      // Hz，0 结束
    uint16_t at_ms;  // 起始时间
    uint16_t len_ms; // 衰减时长（约到 -40dB）
} note_t;

// 音名频率
#define C5 523.25f
#define D5 587.33f
#define E5 659.25f
#define G5 783.99f
#define A5 880.00f
#define B5 987.77f
#define C6 1046.50f
#define E6 1318.51f
#define G6 1567.98f
#define G4 392.00f
#define E4 329.63f
#define C4 261.63f

static const note_t s_chime[] = {{E6, 0, 600}, {C6, 220, 900}, {0}};
static const note_t s_rise[] = {{C5, 0, 350}, {E5, 140, 350}, {G5, 280, 700}, {0}};
static const note_t s_fanfare[] = {{C5, 0, 300}, {E5, 130, 300}, {G5, 260, 300}, {C6, 390, 500}, {G5, 620, 250}, {C6, 760, 1100}, {0}};
static const note_t s_beep[] = {{A5 * 2, 0, 90}, {A5 * 2, 160, 90}, {0}};
static const note_t s_bell[] = {{G5, 0, 1500}, {B5 * 2, 0, 700}, {0}};
static const note_t s_fall[] = {{G4, 0, 380}, {E4, 180, 380}, {C4, 360, 900}, {0}};

static const note_t *const s_sounds[SOUND_COUNT] = {NULL, s_chime, s_rise, s_fanfare, s_beep, s_bell, s_fall};
static const bool s_square[SOUND_COUNT] = {[SOUND_BEEP] = true};

#define RATE 16000

// 把一个声音渲染成单声道 16 位 PCM。返回采样数。
static int render(sound_t s, int volume, int16_t *out, int cap)
{
    const note_t *n = s_sounds[s];
    if (!n) return 0;
    int total = 0;
    for (const note_t *p = n; p->freq > 0; p++) {
        int end = (p->at_ms + p->len_ms) * RATE / 1000;
        if (end > total) total = end;
    }
    total += RATE / 50;   // 尾巴留 20ms 静音
    if (total > cap) total = cap;
    // 先按固定比例渲染，再按峰值归一化到目标音量（音量用平方曲线，接近人耳感受）
    float peak = 1;
    for (int i = 0; i < total; i++) {
        float t = (float)i / RATE, v = 0;
        for (const note_t *p = n; p->freq > 0; p++) {
            float tt = t - p->at_ms / 1000.0f;
            if (tt < 0) continue;
            float len = p->len_ms / 1000.0f;
            if (tt > len * 1.2f) continue;
            float env = expf(-4.6f * tt / len);            // len 时约 -40dB
            if (tt < 0.004f) env *= tt / 0.004f;            // 4ms 起音，免得“啪”一声
            float ph = 2.0f * (float)M_PI * p->freq * tt;
            float w;
            if (s_square[s]) w = (sinf(ph) + sinf(3 * ph) / 3 + sinf(5 * ph) / 5) * 0.8f;   // 柔一点的方波
            else w = sinf(ph) + 0.28f * sinf(2 * ph) * expf(-8 * tt) + 0.12f * sinf(3 * ph) * expf(-12 * tt);
            v += env * w;
        }
        float x = v * 4000.0f;
        if (x > 32767) x = 32767;
        if (x < -32768) x = -32768;
        out[i] = (int16_t)x;
        if (fabsf(x) > peak) peak = fabsf(x);
    }
    float target = 0.9f * 32767.0f * (volume / 100.0f) * (volume / 100.0f);
    float g = target / peak;
    for (int i = 0; i < total; i++) out[i] = (int16_t)(out[i] * g);
    // 收尾 5ms 淡出
    for (int i = 0; i < RATE / 200 && i < total; i++) out[total - 1 - i] = out[total - 1 - i] * i / (RATE / 200);
    return total;
}

void audio_event(audio_evt_t e)
{
    const settings_t *st = settings_get();
    uint8_t s = e == AUDIO_EVT_START ? st->snd_start : e == AUDIO_EVT_FINISH ? st->snd_finish : st->snd_fail;
    if (s > SOUND_NONE && s < SOUND_COUNT) audio_play((sound_t)s, false);
}

#ifdef ESP_PLATFORM
#include "driver/gpio.h"
#include "driver/i2s_std.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "sdkconfig.h"

static const char *TAG = "audio";
static i2s_chan_handle_t s_tx;
static QueueHandle_t s_q;

typedef struct {
    sound_t s;
    bool force;
} req_t;

// bool 型 Kconfig 选 n 时 sdkconfig.h 里不定义这个宏
#ifdef CONFIG_BBL_AUDIO_PA_ACTIVE_HIGH
#define PA_ON_LEVEL 1
#else
#define PA_ON_LEVEL 0
#endif

static void pa_enable(bool on)
{
#if CONFIG_BBL_AUDIO_PA_GPIO >= 0
    gpio_set_level(CONFIG_BBL_AUDIO_PA_GPIO, on ? PA_ON_LEVEL : !PA_ON_LEVEL);
#endif
}

static void audio_task(void *arg)
{
    const int cap = RATE * 3;   // 最长 3 秒
    int16_t *mono = heap_caps_malloc(cap * sizeof(int16_t), MALLOC_CAP_SPIRAM);
    int16_t *st = heap_caps_malloc(512 * 2 * sizeof(int16_t), MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA);
    if (!mono || !st) {
        ESP_LOGE(TAG, "no memory");
        vTaskDelete(NULL);
    }
    req_t r;
    for (;;) {
        if (xQueueReceive(s_q, &r, portMAX_DELAY) != pdTRUE) continue;
        const settings_t *set = settings_get();
        if (!r.force && !set->sound_on) continue;
        int n = render(r.s, set->volume, mono, cap);
        if (n <= 0) continue;
        pa_enable(true);
        vTaskDelay(pdMS_TO_TICKS(10));   // 功放上电稳定
        for (int i = 0; i < n; i += 512) {
            int k = n - i < 512 ? n - i : 512;
            for (int j = 0; j < k; j++) st[2 * j] = st[2 * j + 1] = mono[i + j];
            size_t w;
            i2s_channel_write(s_tx, st, k * 2 * sizeof(int16_t), &w, portMAX_DELAY);
        }
        // 再写一段静音把 DMA 里的尾巴推出去，然后关功放
        memset(st, 0, 512 * 2 * sizeof(int16_t));
        for (int i = 0; i < 4; i++) {
            size_t w;
            i2s_channel_write(s_tx, st, 512 * 2 * sizeof(int16_t), &w, portMAX_DELAY);
        }
        if (uxQueueMessagesWaiting(s_q) == 0) pa_enable(false);
    }
}

void audio_init(void)
{
#if CONFIG_BBL_AUDIO_PA_GPIO >= 0
    gpio_config_t io = {.pin_bit_mask = 1ULL << CONFIG_BBL_AUDIO_PA_GPIO, .mode = GPIO_MODE_OUTPUT};
    gpio_config(&io);
#endif
    pa_enable(false);
    i2s_chan_config_t cc = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_AUTO, I2S_ROLE_MASTER);
    cc.auto_clear = true;   // 没数据时输出静音
    if (i2s_new_channel(&cc, &s_tx, NULL) != ESP_OK) {
        ESP_LOGE(TAG, "i2s channel failed");
        return;
    }
    i2s_std_config_t sc = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(RATE),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = {
            .mclk = I2S_GPIO_UNUSED,
            .bclk = CONFIG_BBL_AUDIO_BCLK_GPIO,
            .ws = CONFIG_BBL_AUDIO_WS_GPIO,
            .dout = CONFIG_BBL_AUDIO_DOUT_GPIO,
            .din = I2S_GPIO_UNUSED,
        },
    };
    if (i2s_channel_init_std_mode(s_tx, &sc) != ESP_OK || i2s_channel_enable(s_tx) != ESP_OK) {
        ESP_LOGE(TAG, "i2s init failed");
        s_tx = NULL;
        return;
    }
    s_q = xQueueCreate(4, sizeof(req_t));
    xTaskCreatePinnedToCore(audio_task, "audio", 4096, NULL, 3, NULL, 0);
    ESP_LOGI(TAG, "ready (I2S BCLK %d WS %d DOUT %d, PA %d)", CONFIG_BBL_AUDIO_BCLK_GPIO, CONFIG_BBL_AUDIO_WS_GPIO,
             CONFIG_BBL_AUDIO_DOUT_GPIO, CONFIG_BBL_AUDIO_PA_GPIO);
}

void audio_play(sound_t s, bool force)
{
    if (!s_q || s <= SOUND_NONE || s >= SOUND_COUNT) return;
    req_t r = {s, force};
    xQueueSend(s_q, &r, 0);
}
#else
// 模拟器：渲染一遍（检查不崩），不出声
void audio_init(void) {}
void audio_play(sound_t s, bool force)
{
    static int16_t buf[RATE * 3];
    if (s > SOUND_NONE && s < SOUND_COUNT) render(s, settings_get()->volume, buf, RATE * 3);
}
#endif
