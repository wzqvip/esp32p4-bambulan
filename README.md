# esp32p4-bambulan：拓竹 A1 局域网状态 / 控制屏

用 ELECROW CrowPanel Advanced 7" ESP32-P4（1024×600 触摸屏，板载 ESP32-C6 做 Wi‑Fi）做的拓竹打印机无线屏。
通过局域网 MQTT（8883 端口，TLS）直连打印机，不经过拓竹云。

![概览](docs/screenshots/overview.png)

### 首页

| 上下滑一下翻一整行（这里是演示机器那一行） | 访问码错误 / 连接已满时 |
|---|---|
| ![](docs/screenshots/overview_demo_row.png) | ![](docs/screenshots/overview_auth_failed.png) |

### 单台详情与控制

| 打印中 | 停止前二次确认 |
|---|---|
| ![](docs/screenshots/detail_running.png) | ![](docs/screenshots/detail_confirm_stop.png) |

| 未开开发者模式（只读，命令被拒） | HMS 提示（点提示行看全部） |
|---|---|
| ![](docs/screenshots/detail_readonly.png) | ![](docs/screenshots/detail_hms.png) |

### 设置

| 显示 | 声音 | 时间 |
|---|---|---|
| ![](docs/screenshots/settings_display.png) | ![](docs/screenshots/settings_sound.png) | ![](docs/screenshots/settings_time.png) |

| Wi‑Fi | 打印机 | 屏幕键盘 |
|---|---|---|
| ![](docs/screenshots/settings_wifi.png) | ![](docs/screenshots/settings_printer.png) | ![](docs/screenshots/settings_edit.png) |

> 截图是在电脑上用同一份界面代码渲染的（`test/sim`），和板子上的画面一致。一号机的摄像头画面和左上角的模型预览图
> 是从真实打印机读的（`tools/grab_camera.py`、`tools/grab_cover.py`）；打印状态和打印机 IP / 序列号 / 访问码是模拟器里的假数据。

## 功能

**首页（概览）**

- 每张卡片一台打印机，一行两张；超过两台时上下滑一下翻一整行，右边缘有行指示点
  （翻页由 DMA2D 直接搬帧缓冲，不让 LVGL 每帧重画）
- 卡片内容：摄像头实时画面、状态、任务名、进度条、开始时间 / 剩余时间 / 预计完成时间、层数、
  喷嘴/热床温度、AMS 料位（当前料盘加框；有料盘但没设耗材类型显示“未知”）和外挂料盘
- 打印机名字优先用打印机自己在局域网 SSDP 广播里的名字（App 里起的名字），收不到时用设置里的名称
- 有 HMS 提示时卡片底部显示条数和最严重的一条

**连接**

- 局域网 MQTT（8883，TLS）直连打印机，不经过拓竹云；打印机开 LAN Only 也能用
- 断线自动重连；MQTT client_id 按本机 MAC 固定，重启后能顶掉打印机上残留的旧会话；
  每 5 分钟、或 90 秒没收到消息时请求一次全量状态
- 访问码错误、TLS 失败、连接已满（打印机局域网连接数有上限）分别提示
- SNTP 对时（阿里云 / pool.ntp.org），显示时钟和预计完成时间

**摄像头与预览图**

- 摄像头：直连打印机 6000 端口取 JPEG 流，P4 硬件 JPEG 解码 + PPA 缩放显示；
  没画面时显示大号进度和原因（被 Bambu Studio 占用、访问码错误、固件需要开发者模式等）
- 模型预览图：经 FTPS（990 端口）找到任务的 3mf，从开头顺着 ZIP 本地文件头读，读到 `Metadata/plate_N.png`
  就断开（一般十几 KB、不到 1 秒；打印机 FTP 不支持断点续传，以前要把十几 MB 的 3mf 整个读完，要两分钟）。
  显示在画面左上角，设置里可关。Bambuddy 等工具直接发 gcode（不是 3mf）时打印机上没有预览图，就不显示

**单台详情（点卡片进入）**

- 暂停 / 继续、停止（二次确认）、四档调速（静音 / 标准 / 运动 / 狂暴）
- 喷嘴和热床目标温度（±5 °C、关闭）、冷却风扇、灯光
- 显示打印机的命令回执；命令被拒时直接提示原因
- 自动识别打印机是否开启了开发者模式（`print.fun` / `flag3`），未开启时标记“只读”

**HMS / 报错解码**

- HMS 提示和 print_error 报错解码成中文：详情页显示等级、码和说明，点提示行弹窗列出全部，最严重的排前面
- 码表 `main/bambu/hms_table.c` 由 `tools/gen_hms_table.py` 从 ha-bambulab（MIT）打包的拓竹官方文本生成
  （只取 A1 适用条目，约 6300 条 HMS + 1700 条报错码，约 600 KB）；查不到时显示原码

**声音**

- 打印开始、完成、失败时播放提示音，经板载 I2S 功放输出；功放只在播放时打开，平时没有底噪
- 6 种声音（叮咚、上行三音、完成旋律、电子提示、柔和钟声、下行提示）运行时合成，不占 Flash 存音频；
  每个事件可单独选声音或关掉，音量可调，选中时试听一次

**设置页（概览左上角“设置”）**

- 显示：亮度、自动息屏（关背光或调暗到 10% / 30%，点一下唤醒）、打印时保持常亮、切页滑动动画、
  摄像头开关、模型预览开关、右下角 FPS / CPU 小字
- 声音：见上
- 时间：当前时间、网络对时状态、时区
- Wi‑Fi：SSID / 密码（屏幕键盘输入），保存后重启
- 打印机：每台的名称、IP、序列号、局域网访问码（序列号和访问码默认用圆点遮住，点旁边的“显示”看明文）；0~4 台**演示机器**（不联网的虚拟打印机，
  进度随时间走，控制命令在本地生效，用来展示界面）
- 关于：固件版本、运行时间、可用内存；重启、恢复默认
- 全部存在 NVS 里；menuconfig 的值只作为第一次开机的默认值

**调试**（menuconfig「调试」，默认全关）：串口打印渲染耗时/帧率、自动来回切页、摄像头调试模式。

## 硬件

| 项 | 说明 |
|---|---|
| 主控 | ESP32-P4（32 MB PSRAM，16 MB Flash） |
| 屏幕 | 7" 1024×600 IPS，EK79007，MIPI‑DSI 2 lane |
| 触摸 | GT911，I2C SDA=45 SCL=46，RST=40 INT=42 |
| 背光 | GPIO31 PWM |
| Wi‑Fi | 板载 ESP32‑C6，SDIO（esp_hosted + esp_wifi_remote） |

板子有几个硬件版本，**先看板子背面丝印**：

| 丝印 | 编译方式 |
|---|---|
| V1.2 及以上（默认） | `idf.py build` |
| V1.1 | `idf.py -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.defaults.v1_1" build` |
| V1.0 | `idf.py -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.defaults.v1_0" build` |

区别在 ESP32‑P4 芯片版本、C6 复位脚和 SDIO 线数，参数取自 ELECROW 官方例程。切换版本前先删掉 `sdkconfig`。

板载 C6 需要跑 esp_hosted 的 slave 固件。出厂固件一般已经带了；如果 Wi‑Fi 起不来，按 ELECROW 仓库里的
“Upgrade P4 to C6 firmware” 说明刷一次。

## 编译与烧录

需要 ESP-IDF **v5.5.x**（开发时用 v5.5.4 验证通过）。

```bash
idf.py set-target esp32p4
idf.py menuconfig        # 进入「拓竹屏配置 (Bambu screen)」填写下面的参数
idf.py build flash monitor
```

menuconfig 里要填：

- Wi‑Fi SSID / 密码
- 每台打印机的 **显示名称、IP、序列号、局域网访问码**
- 时区（默认 `CST-8`）、屏幕亮度
- 「校验打印机 TLS 证书」默认打开；一直显示“TLS 失败”时可以先关掉
- 「RGB565 交换字节」默认关闭；如果屏幕颜色明显不对再打开

这些值存在 `sdkconfig` 里，已经被 `.gitignore` 忽略，不会提交到仓库。

也可以不进 menuconfig：把 `sdkconfig.defaults.local.example` 复制成 `sdkconfig.defaults.local` 填好，
编译时会自动叠加（同样被 `.gitignore` 忽略）。改了它之后要删掉 `sdkconfig` 再编译。

序列号和访问码在打印机屏幕上看：设置 → WLAN/网络（访问码）、设置 → 设备信息（序列号）。
IP 建议在路由器里给打印机绑定成固定地址。

## 关于开发者模式（A1）

- 拓竹在 A1 固件 **01.05.00.00** 加入了“授权控制”和开发者模式。
- 低于这个版本（比如 01.04）：没有限制，局域网 MQTT 可以直接读状态和发控制命令，不用开任何东西。
- 01.05 及以上（比如 01.07）：不开开发者模式时，第三方只能读状态，暂停/停止/调温等命令会被打印机拒绝。
- 开启方法：打印机上 **设置 → WLAN/网络 → 打开“仅局域网（LAN‑only）”**，重启一次，同一菜单里才会出现 **开发者模式** 开关。
- 开 LAN‑only 后打印机会断开拓竹云，Bambu Handy 不能再用，也收不到云端固件推送。
- A1 的局域网访问码在开了 LAN‑only 后才显示；如果显示全是 0，关掉 LAN‑only 再打开一次。

屏幕会根据打印机上报的标志判断是否需要开发者模式，命令被拒时也会在详情页提示。

## 目录

```
main/
  main.c            启动流程
  board.c           屏幕 / 触摸 / 背光（EK79007 + GT911 + esp_lvgl_port）
  net.c             Wi‑Fi（经 C6）+ SNTP
  bambu/
    bambu_parse.c   MQTT 报文解析（增量合并，纯 C，可在电脑上测）
    bambu_cmd.c     控制命令拼装
    printer.c       每台打印机一个 MQTT/TLS 连接
    camera.c        摄像头取流（TLS 6000）+ 硬件 JPEG 解码 + PPA 缩放
    cover.c         模型预览图（FTPS 990，按需读取 3mf 里的 PNG）
    hms.c / hms_table.c HMS 与报错码中文解码（码表由 tools/gen_hms_table.py 生成）
    discover.c      监听 SSDP 广播，取打印机自己的名字
    demo.c          演示机器
  audio.c           提示音合成 + I2S 功放
  settings.c        设置（NVS）
  ui/ui.c           LVGL 界面：首页、详情
  ui/ui_settings.c  设置页、自动息屏
  ui/ui_slide.c     切页 / 翻行动画
  ui/fonts/         生成好的中文字体（Noto Sans SC，含 GB2312 一级常用字）
  certs/bambu_ca.pem 拓竹打印机 CA（来自 ha-bambulab，MIT）
test/host/          解析器单元测试：make -C test/host
test/sim/           在电脑上渲染界面截图（README 里的图就是它生成的）
tools/gen_fonts.py  重新生成字体（改了界面文字后运行）
tools/gen_hms_table.py 重新生成 HMS 码表
tools/grab_camera.py / grab_cover.py 从打印机抓摄像头一帧 / 当前任务的预览图，给模拟器截图用
```

## 在电脑上测试

```bash
# 报文解析和命令拼装
make -C test/host IDF_PATH=~/esp/esp-idf

# 渲染界面截图（需要 LVGL v9.2.2 源码）
cmake -S test/sim -B build-sim -DLVGL_DIR=/path/to/lvgl -DCJSON_DIR=$IDF_PATH/components/json/cJSON
cmake --build build-sim && (cd build-sim && ./sim)
```

想用真实画面：运行 `python tools/grab_camera.py 1 build-sim` 和 `python tools/grab_cover.py 1 build-sim`，
它们从本地 `sdkconfig` 读 IP / 序列号 / 访问码（不打印），分别存成模拟器读的 `camera.rgb565`（摄像头一帧）
和 `cover.argb`（当前任务的 plate 图）。

模拟器把每个画面写成 `*.ppm`，转成 PNG 后放进 `docs/screenshots/`。同时会检查每个页面静止 2 秒内的重画次数（应为 0）。
Windows 上用 MinGW gcc 编译时缺 `setenv` / `localtime_r`，可以用 `-include` 一个小头文件补上
（`setenv` 映射到 `_putenv_s`，并定义 `_POSIX_THREAD_SAFE_FUNCTIONS`）。

## 参考与许可

- 本项目 MIT 许可。
- 协议细节参考了 [ha-bambulab](https://github.com/greghesp/ha-bambulab)（MIT，CA 证书和测试数据也来自它）。
- 屏幕时序和引脚参考 ELECROW 官方例程。
- 字体：Noto Sans SC、Montserrat，均为 SIL Open Font License。
- 没有使用 xtouch（GPL）或 KSDIY‑F101（无许可证）的代码。

## 刷屏方式（实测定下来的，不要改）

这块屏（V1.0 板实测）对刷新方式很敏感，改错了整屏亮度会肉眼可见地闪：

- **必须**和 ELECROW 官方例程一致：LVGL 局部渲染（PARTIAL）+ 1 块 DPI 帧缓冲（`num_fbs = 1`）+ 不开 `avoid_tearing`，背光默认 100%。见 `main/board.c`。
- **不要**用 `direct_mode` + 2 块帧缓冲 + `avoid_tearing`（vsync 换缓冲）：录像测得整屏亮度抖动约 ±3%，背光开满也一样。
- **不要**加一直在跑的动画（呼吸灯、循环动效等），界面只在内容变化时局部刷新。定时刷新里给控件设值时要先比较，值没变就不要调 LVGL 的 set 函数（`lv_obj_set_style_*`、`lv_obj_align*` 即使值相同也会让该区域重画）。模拟器 `test/sim` 会检查静止 2 秒内的重画次数，应为 0。
- 右下角小字（设置里可关）：FPS 是最近 1 秒真正重画的帧数，界面不动时应为 0；1% low 是最近 256 帧中最慢 1% 的帧耗时换算的帧率；CPU 是两个核各自的占用。
- 内部 RAM 很紧：Wi‑Fi 走 esp_hosted（SDIO），它的收发缓冲必须在内部 RAM。两台打印机的 MQTT、摄像头、FTPS 都连上后，
  实测内部 RAM 一度只剩约 1.5 KB，SDIO 驱动申请缓冲失败就 assert 重启。所以预览图、摄像头、SSDP 发现这几个任务的栈
  用 `xTaskCreatePinnedToCoreWithCaps(..., MALLOC_CAP_SPIRAM)` 放在 PSRAM（最低还剩约 43 KB）。新加任务也照此处理。
- **不要**让 DPI 的 vsync 中断常开（挂 `on_refresh_done` 就会打开）：实测静止画面亮度抖动 1.5~3%。只在切页滑动的 250ms 里打开。
- 切页滑动（设置里可开）：LVGL 自带的整屏滑动每帧要重画两页所有控件，只有 18.6fps，瓶颈是 CPU 绘制和 PSRAM 带宽，不是等送屏。现在的做法是切页前把两页各拍成一张图，动画期间由 DMA2D 每个 vsync 按条带直接拷进帧缓冲，不经过 LVGL，实测约 56fps、没有撕裂（`board_slide`；PPA SRM 只有 34fps，作退路）。

