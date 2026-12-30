# Qcar 语音动作接入指南（中文）

适用项目：`examples/sunfounder_llm`（原始 `cloud-llm-demo` 迁移版）
对应清单：`VOICE_ACTIONS.md`  
当前验证板：`<board-ip>`

> 说明：这是原始 LLM Demo 的语音动作文档。当前示例已把原来的 `python/qcar` 和
> `src/sunfounder/sunfounder_llm/qcar_body/car.py` 迁移到 `src/sunfounder/sunfounder_llm/qcar_hardware` 和
> `src/sunfounder/sunfounder_llm/qcar_body`；文中出现的旧文件名用于对照原始项目结构，动作和命令
> 本身在当前示例中仍然适用。

> 这是给研发和测试看的接入说明。产品面向英文客户，**语音命令和车端语音回复都是英文**；本文中的中文仅用于解释。

## 1. 当前语音链路

```text
英文语音
  → 板载麦克风（hw:0,2，App 启动时自动配置）
  → OpenAI STT
  → VoiceSession
  → voice_intents.parse_voice_command()   # 生成 Intent ID + slots
  → VoiceActions.execute()                # 本地确定性动作
  → RobotBody / Qcar / STM32
  → voice_io.Speaker（Edge TTS）播报结果
```

- 能识别为本地 intent 的语音 **不会发给云端 LLM**；只有普通聊天才走 CloudLLM。
- 音频采集路由由 App 自己设置：`src/sunfounder/sunfounder_llm/audio_setup.py` 在启动时以及每次采集前配置声卡采集控制；**不需要修改主机的 `/usr/share/alsa/ucm2` 或添加 systemd 服务**。
- 播放使用出厂 `LineOut`；当前扬声器 TTS 音量约为 5%（`HARDWARE_VOLUME = 8`），麦克风采集增益未降低。
- App Lab 启动项需设置为 `user:cloud-llm-demo`（见第 6 节）。

## 2. 统一数据格式

解析结果示例：

```json
{
  "intent": "motion.turn_left",
  "slots": {"power": 30, "angle_deg": 90}
}
```

常用 slots：

| slot | 含义 | 示例 |
|---|---|---|
| `power` | 速度百分比，0–100；默认使用当前速度（初始 50） | `at 30 percent` |
| `duration_s` | 运动持续时间，秒 | `for 1 second` |
| `distance_cm` | 开环距离估算，厘米 | `50 cm`、`half a metre` |
| `angle_deg` | 转向角度，度 | `90 degrees` |
| `enabled` | 保护功能开关 | `enable/disable front guard` |
| `color` | LED 颜色名 | `red`、`blue` |
| `period_ms` | 闪烁周期，毫秒 | `fast blink` → 250 |
| `brightness` / `delta` | 绝对亮度或 ±亮度步进 | `brightness 50%`、`brighter` |
| `distance_cm` / `threshold` | 保护距离 / 灰度阈值 | `alarm distance 30 cm`、`cliff threshold 5` |
| `pan` / `tilt` | 云台绝对角度，负数表示右/下 | `pan 30 degrees tilt 10 degrees` |
| `text` | 要朗读的文本 | `say hello` |

运动默认值：

- 默认速度 50%。前进速度按 `600 mm/s × power / 100` 估算；转向角速度在 50% 时为 1700 mrad/s，随速度提高，上限 2500 mrad/s。
- 无编码器/IMU，角度和距离都是**开环估算**，实际值受地面和电量影响。
- 运动命令指定 `duration_s` 或 `distance_cm` 时到点自动停止；两者都没有时**持续运动**，直到 `motion.stop` / `motion.estop` / 本地安全保护。
- 高速、长距离或连续的前进/后退/弧线运动需要口头确认；详见第 3.6 节。

## 3. 已支持的动作

### 3.1 运动与安全

| Intent ID | 英文说法示例 | 行为 | 备注 |
|---|---|---|---|
| `motion.forward` | `go forward`、`forward for 1 second`、`forward half a metre`、`forward at 30 percent` | `drive(v, 0)` | 无时长/距离则持续运动；可能需要确认 |
| `motion.backward` | `back up`、`back up 50 cm`、`reverse for 2 seconds` | 倒车 | 规则同前进 |
| `motion.turn_left` | `turn left`、`turn left 90 degrees`、`turn left 90 degrees at 30 percent` | 原地左转 | 默认约 1 秒；有角度时按时长换算 |
| `motion.turn_right` | `turn right`、`right turn`、`turn right 90 degrees` | 原地右转 | 同上 |
| `motion.arc_left` | `curve left`、`arc left for 2 seconds` | 前进同时左转 | 无时长/距离则持续；高风险组合需要确认 |
| `motion.arc_right` | `curve right`、`arc right 50 cm` | 前进同时右转 | 同上 |
| `motion.stop` | `stop`、`halt`、`stop the car`、`cancel action` | 停止当前运动并结束语音模式 | 保持原有行为 |
| `motion.estop` | `emergency stop`、`estop`、`e-stop` | 立即停车并锁存 MCU E-STOP | 语音模式保持监听，可继续清除 |
| `motion.clear_estop` | `clear e-stop`、`reset emergency stop` | 解除 E-STOP | **必须回答 `confirm`/`yes`** |
| `motion.set_speed` | `faster`、`slower`、`speed 30%`、`full speed` | 调整后续运动的默认速度 | 默认 50%；`full speed`=100% |
| `motion.front_guard` | `enable front guard`、`front guard 20 cm`、`disable front guard` | 开关前向超声波保护 / 设置保护距离 | 关闭保护需确认；默认 30 cm、开启 |
| `motion.wheel_pwm` | `set left wheel pwm 100 ...` | **未实现** | 需要直接标定轮 PWM，已跳过 |

运动安全：

- 默认开启 MCU 前向保护（30 cm）、App 侧灰度悬崖检测（阈值 5）。
- 超声波、灰度、E-STOP、MCU watchdog 仍是本地兜底。
- 无电池禁止驱动可配置：`REQUIRE_BATTERY = False`（当前，为便于台架测试）。
- 连续运动期间电机心跳由 App 的 20 Hz 循环保持；`system.stop_all` 会终止持续运动。

### 3.2 灯光

| Intent ID | 英文说法示例 | 行为 |
|---|---|---|
| `led.test` | `test the led`、`test the leds`、`run an LED self-test` | 执行 MCU 灯带自检（红/绿/蓝/白），并先停止运动 |
| `led.on` | `lights on`、`turn on the LEDs` | 清除手动灯光覆盖，恢复跟随对话状态的灯光 |
| `led.off` | `lights off`、`turn the lights off` | 关闭灯带；状态切换不会自动重新点亮 |
| `led.color` | `red light`、`make the LEDs green`、`turn on the lights blue` | 设置颜色并保持 |
| `led.blink` | `blink red`、`fast blink`、`slow blink`、`make the lights flash blue slowly` | 闪烁；快=250 ms，慢=1000 ms |
| `led.brightness` | `brighter`、`dimmer`、`brightness 50%` | 相对 ±10 或绝对 0–100，重新应用当前颜色 |

注意：手动颜色/闪烁/关灯会覆盖对话状态 LED；说 `lights on` 可以恢复状态色。颜色名支持 red、green、blue、white、yellow、purple/violet、orange、pink、cyan、warm white。

### 3.3 云台

| Intent ID | 英文说法示例 | 行为 |
|---|---|---|
| `gimbal.pan_left` / `gimbal.pan_right` | `pan left`、`pan right 30 degrees` | 相对平移，默认 15° |
| `gimbal.tilt_up` / `gimbal.tilt_down` | `tilt up`、`tilt up 10 degrees`、`look down` | 相对俯仰，默认 10° |
| `gimbal.center` | `center camera`、`look straight ahead` | 云台回中 |
| `gimbal.set_pose` | `pan 30 degrees tilt 10 degrees`、`gimbal left 30 degrees up 10 degrees` | 设置绝对角度；pan 正=左、tilt 正=上 |
| `gimbal.scan` | `look around`、`scan left and right`、`scan the room` | ±30° 正弦扫视约 6 秒 |

- 云台范围受 Qcar 限制：pan −90°…90°，tilt −55°…90°。
- 手动云台命令会短时保持（约 8 秒），之后恢复正常倾听/说话动作。
- 说 `look around` 时只做云台扫视；本 App 没有摄像头/VLM，不会返回视觉结果。

### 3.4 传感器与保护

| Intent ID | 英文说法示例 | 行为 |
|---|---|---|
| `sonar.read` | `how far ahead`、`measure the distance`、`what is ahead` | 返回缓存的前向距离 |
| `sonar.alarm_set` | `alarm distance 30 cm`、`set the front guard distance to 20 cm` | 设置前向保护距离，不改变开启状态 |
| `gray.read` | `read the grayscale`、`read the floor` | 返回左/中/右灰度 |
| `cliff.toggle` | `cliff protection on/off`、`disable cliff protection` | 开关悬崖保护；关闭需确认 |
| `cliff.threshold` | `cliff threshold 5` | 设置悬崖灰度阈值（0–1023） |

灰度自动校准（`calibrate the floor`）和巡线阈值没有实现，运行时不会假装执行。

### 3.5 系统与音频

| Intent ID | 英文说法示例 | 行为 |
|---|---|---|
| `system.status` | `status`、`are you online`、`what mode are you in` | 在线、模式、电池、急停、保护状态 |
| `battery.report` | `battery level`、`is the battery charged` | 电压 / `no_battery`；不估算精确续航 |
| `system.help` | `help`、`what can you do` | 返回支持功能摘要，并说明哪些不可用 |
| `system.stop_all` | `stop all actions`、`stop everything` | 停止运动/云台扫视/手动云台保持；**保持语音监听**，不解除 E-STOP |
| `voice.wake` | `hey qcar`、`wake up` | 仅做唤醒确认；没有持续关键词监听 |
| `audio.speak` | `say hello`、`say good morning` | 直接朗读文本（不经过 LLM） |
| `audio.mute` / `audio.unmute` | `mute` / `unmute` | 当前语音会话内静音/恢复 TTS；新会话默认恢复朗读 |
| `voice.end` | `goodbye`、`stop listening`、`end voice` | 结束语音模式 |

### 3.6 二次确认

以下情况会先返回一句英文确认提示：

- `clear e-stop`（解除急停）
- `disable front guard`
- `disable cliff protection`
- 高速（显式速度 >70%，或设置的全速）、长距离（>5 秒或 >300 cm）或**连续**的前进/后退/弧线

确认方式：

- 下一句说 `confirm` 或 `yes`：执行；
- 说 `cancel` / `no`：取消；
- 说其他命令：取消当前待确认，改为处理新命令。

> `stop` 仍保持原行为：停车并结束语音模式；如果只想停车并继续语音控制，请说 `stop all actions`。

## 4. 已跳过 / 运行时回复不可用的功能

以下功能没有合并进本 App，解析到对应请求时会返回英文的“不可用”说明，而不是交给 LLM 假装执行：

- 视觉：`vision.report`、`vision.find`、`vision.describe`
- 摄像头：`camera.snapshot`
- 避障/跟随模式：`mode.vision_avoid`、`mode.auto_avoid`、`mode.face_follow`、`mode.hand_follow`、`mode.line_follow`、`mode.guard_patrol`、`mode.gesture_led`、`mode.dance`、`mode.artbot`
- 手跟随目标距离：`sonar.target_distance`
- 巡线阈值：`line.threshold`
- 左右轮 PWM 直接标定：`motion.wheel_pwm`
- 悬崖阈值自动校准
- 持续唤醒词/打断（barge-in）

原因：这些功能需要合并其他 demo App、摄像头/视觉服务、或额外标定/硬件；本次优先保证单 App 内可本地安全执行的能力。

## 5. 代码接入位置与新增动作步骤

| 文件 | 作用 |
|---|---|
| `src/sunfounder/sunfounder_llm/voice_intents.py` | 英文语句 → Intent ID + slots；可用/不可用意图的识别 |
| `src/sunfounder/sunfounder_llm/voice_actions.py` | Intent ID → 动作处理器；`ActionResult`；二次确认规则 |
| `src/sunfounder/sunfounder_llm/qcar_body/car.py` | 运动/安全/灯光/云台/传感器的具体执行与状态保持 |
| `src/sunfounder/sunfounder_llm/voice_session.py` | 语音会话：识别、确认状态、执行、回执、TTS 与状态机 |
| `src/sunfounder/sunfounder_llm/voice_io.py` | STT、Edge TTS、扬声器音量（当前 `HARDWARE_VOLUME = 8`） |
| `src/sunfounder/sunfounder_llm/audio_setup.py` | 启动时/采集前配置声卡麦克风路由 |
| `src/sunfounder/sunfounder_llm/app.py` | 初始化、WebUI/Socket.IO、音频/语音/车身组装 |
| `firmware/qcar_llm/sketch.ino` | MCU 实时控制：电机、舵机、超声波、灰度、灯带、看门狗（独立固件，不在 Brick 发布包中） |
| `tests/test_voice_session.py`、`tests/test_voice_actions.py` | 解析、动作和确认流程测试 |

新增一个语音动作的推荐流程：

1. 在 `voice_intents.py` 中增加清晰、可完整匹配的英文短语和正则，返回 `{"intent": "...", "slots": {...}}`；不要用过于宽泛的匹配抢走普通聊天。
2. 在 `robot_body.py` 中增加带锁的执行方法：
   - 瞬时动作直接调用 Qcar API；
   - 持续动作接入 `_command` / `tick()` 的 20 Hz 循环，并检查离线、E-STOP、悬崖等安全条件；
   - 需要保持的状态（LED、云台、速度）放在 `RobotBody` 里。
3. 在 `voice_actions.py` 的 `_handlers` 注册处理器，返回 `ActionResult(text, ok, end, speak, mute, force_speak, wait_event, wait_timeout)`。
4. 如果动作危险，在 `requires_confirmation()` 增加条件，并在 `confirmation_prompt()` 写提示。
5. 在 `tests/test_voice_session.py` 或 `tests/test_voice_actions.py` 增加解析、执行和拒绝路径测试。
6. 本地运行：

```powershell
python -m unittest discover -s tests -v
python -m compileall -q python tests
node --check src/sunfounder/sunfounder_llm/static/app.js
```

`ActionResult` 关键字段：

- `text`：英文回复内容；
- `end=True`：结束语音模式；
- `wait_event` / `wait_timeout`：阻塞式动作（例如转向）完成等待；
- `ok`：页面显示为成功还是错误；
- `mute` / `speak` / `force_speak`：控制 TTS 静音与朗读。

## 6. 部署与换到另一块 UNO Q

1. 导入或拷贝 `sunfounder_llm` 到新板的 App Lab；
2. 在板端 App 的 CloudLLM Brick Configuration 中设置 OpenAI `API_KEY`（本地仓库不保存密钥）；
3. 启动 App 一次；
4. 开启 **Run at startup**，或在板的终端执行：

```bash
arduino-app-cli properties set default user:sunfounder_llm
arduino-app-cli properties get default
```

- 不需要 SSH root、修改 UCM 文件或 systemd 音频服务；App 启动时自行配置麦克风采集路由。
- App Lab 的默认启动 App 是唯一需要的换板启动配置；产线可将这一步纳入镜像/安装脚本。
- TTS 音量在 `src/sunfounder/sunfounder_llm/voice_io.py` 的 `HARDWARE_VOLUME` 中调整（当前 8，约 5%）；不要降低 `src/sunfounder/sunfounder_llm/audio_setup.py` 的 `TX_DEC0 Volume = 124`，否则麦克风 VAD/识别会变差。
- 换板后，用 `arduino-app-cli properties get default` 确认当前默认启动 App。

## 7. 验证记录与限制

- 单元测试：**81 项通过**；Python 编译、JS 语法检查通过。
- 真机抽查（通过临时调试入口复用同一套 parser/executor，最终已移除调试入口）：
  - `test the led` → `LED self-test complete.`
  - `read the grayscale` → 左/中/右灰度
  - `how far ahead` → 约 121 cm
  - `status` → online / MANUAL / 电池 / guard / cliff
  - `pan right 20 degrees`、`center camera`、`green light`、`blink blue slowly`、`leds on`、`front guard 25 cm`、`cliff threshold 5`、`stop all` 均返回预期结果
  - TTS 日志：`[tts] ALSA DAC=8`（约 5%）
- 限制：
  - 合成 TTS → 扬声器 → 麦克风回环的转写不稳定（VAD 能触发，但转写结果可能为空），所以还需要用**真人语音**做最终验收。
  - 没有编码器/IMU，距离和角度均为开环估算；连续运动必须依靠 `stop`、前向保护和悬崖保护。
  - 本 App 不包含摄像头/VLM；“看看周围/前面有什么”等只会回复视觉不可用；`look around` 只是云台扫视。

## 8. 推荐验收命令

启动语音后依次尝试：

```text
test the led
red light
blink blue slowly
lights on
pan left
tilt up 10 degrees
center camera
how far ahead
read the grayscale
status
help
```

运动测试（先在空旷地面）：

```text
go forward for 1 second
back up 50 cm
turn left 90 degrees
stop
```

高速/连续测试：

```text
go forward
confirm
stop all actions
```

（`go forward` 会先要求确认；`stop` 结束语音模式，`stop all actions` 停止运动但保持监听。）
