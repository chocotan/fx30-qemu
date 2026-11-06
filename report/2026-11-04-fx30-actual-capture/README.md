# FX30：实际快门与REC测试

2026-11-04。本轮按用户要求**真正启动本机隔离QEMU并提交拍摄按键**，使用现有原AP／原UI环境，没有修改capture gate、编码或ready返回值，没有接真机／物理SD。

**观察结果：快门和REC都被原App接收；保存的画面没有新增错误弹窗，观察窗口没有新的断言、kernel panic或崩溃。没有观察到已知捕获开始／编码请求或新媒体文件写入。不能据此报告拍照、录像成功。**

## 实际执行

| 项目 | 拍照 | 录像 |
|---|---|---|
| 原getter | `general_shooting_mode=0` | `general=1` |
| 原界面 | J-FINE26M、AF-S | HD50p |
| 既有profile | `appfw-native-burst-menu-v7-seven-byte-speed`，未选择连拍，Drive=0 | `fx30-hevc30-menu-model-v3-quality-route`，本次保持默认HD50p，没有测试新增HS帧率 |
| 输入 | `1f1 down → a7 down → a7 up → 1f1 up`；半按保持到全按释放后 | 原REC `1f0`按下／释放两次 |
| 原App消费 | 四条`KEY_RECV`，status分别1/1/0/0，32B | 四条`KEY_RECV code=0x1f0`，status1/0/1/0，32B |
| 新断言／panic／崩溃 | 未观察到 | 未观察到 |
| 捕获／编码工作 | 未观察到已知4036/38/39或目标8055001f／8057060a发送记录 | 同左 |
| 正常退出 | QMP quit、进程返回0、自有PID已不存在 | 同左 |

拍照由已编译的capture input probe调用原callback，四次均有`FX30_INPUT_REQUEST ... result=0`和原`KEY_RECV`；没有将邮箱删除视为拍摄成功。录像使用现有`inject-key --app`提交原App32消息，原队列实际收到后仍需业务gate决定是否开始录像。

第二次REC是一次新的原STARTSTOP按键：若第一次已开始才代表停止。**本轮未确认进入录制，不能把它记为已验证stop/drain。**

## 原截图

以下是QMP从原UI实际显示内容取得的截图，不是照片或录制的视频帧。

| 全按并释放后的still页面 | 第一次REC后的movie页面 |
|---|---|
| ![原still快门后](still-after-shutter.png) | ![原movie REC后](movie-after-rec1.png) |

[REC前](movie-before-rec.png)与[第二次REC后](movie-after-rec2.png)可对照；本轮保存的movie图没有红色REC或递增录制计时，仍停留拍摄HUD。界面显示剩余0张／0分钟，原因没有闭合。本轮原Fsys已成功挂载A盘并返回有效空闲结构，不能仅凭显示值认定“卡确实满了”，也不能据此认定容量不是业务gate。

## 报错与归因

按键之后的观察窗口里实际有：

```text
[K]**UIPC ERROR** osal_snd_msg: No snd_msg registered. Skip snd to 0x8fc
[K]**UIPC ERROR** osal_snd_msg: No snd_msg registered. Skip snd to 0x86f
```

拍照窗口分别出现220／10次，录像窗口284／14次。**同样端点的缺服务错误在按键前已经存在**，本轮没有将它们归因成新快门／REC错误。`osal_rcv_msg_tmo`的`-1022`超时警告也保留在原控制台，不能单独把超时等同拍摄崩溃。

原Fsys在初始化时创建了`A:/PRIVATE/DATABASE/DATABASE.BIN`、`A:/PRIVATE/M4ROOT/MEDIAPRO.XML`等目录／元数据。本轮先前无效drive的GetFreeSpace错误之后，真实A盘查询返回0；初始化创建数据库不作为照片／视频保存证据。原日志的capture window在最终历史日志dump之前截止，避免把启动期错误重复算为按键新错。

实际结果更接近**按键进入App后没有走到已观察的捕获／编码工作**，而不是“按下立即崩溃”。原动作准入、剩余量／媒体状态、禁止条件及record-start调用链仍需继续定位；本轮没有虚构一个确定根因。

## 卡检查与失败保留

两轮都尝试通过只读FAT目录快照检查虚拟卡；持续串口日志与hex输出交错，严格长度／摘要校验没有通过。**卡目录未验证，全卡未导出，不能据此声称完整扫描后无JPG／MP4，也没有做文件读回解码。** 虚拟卡是guest内一次性文件，退出前未完成其持久化导出；原模板、日志与失败原因保留，不把它记为卡文件已保全或媒体已保存。

还保留了首次运行：原界面已进入still，但实验探针错误匹配`general=0`，而原字段是`general_shooting_mode=0`，导致在快门前中止。该次是**主机探针解析失败**，不是固件拒绝；修正探针并自检后才完成上述真实S1/S2测试，原失败没有覆盖。

## REC的原件证据与发送字段

本轮从FX30原`appFw.so`独立核对：

- `+0x2f9d388 = {0x1f0,0x1c}`，原canonical为`UIBIZ_KEY_TACT_STARTSTOP`；
- `+0x2f9956c = {0x1f0,0x1f0,0x7ffffffe}`，原App订阅；
- `+0x47d17c0 = {0x1c,0x1b000f,0x1b0011,0x1b0010}`，原按下／重复／释放动作表；
- 按下status1、repeat0；释放status0。原动作是`EVENT_INPUT_KEY_TACT_STARTSTOP_ON/OFF`。

在已确认movie模式的guest中实际执行了两遍：

```sh
/simulation/inject-key --app 0x005503e0 0x005503e0 0x1f0 0 1 0 1
/simulation/inject-key --app 0x005503e0 0x005503e0 0x1f0 0 0 0 1
```

所有原发送返回0，并在原App线程看到对应`KEY_RECV`；没有把send返回0当成record-start接受。此helper的释放previous_status为0，原动作选择已核不依赖该字段；没有直接调用未验证的sequence对象。

## 证据与收尾

[机器证据](evidence.json)保存profile、CPIO身份、原消息、窗口偏移、计数、原始日志摘要、正常退出与卡读取失败。私有完整运行目录位于：

```text
runtime/analysis/menu-runs/20261104-220903-actual-still-s1-s2-attempt/
runtime/analysis/menu-runs/20261104-221318-actual-still-s1-s2-confirmed/
runtime/analysis/menu-runs/20261104-222100-actual-movie-rec-startstop/
```

每轮保留`probe-source.py`、资源清单、`console.log`、原输入日志、诊断、截图和`result.json`，没有把完整日志或固件混入公开成果目录。只有首次探针失败触发必要重跑，没有重复运行完整198项或重新构建未改guest程序。

结束后已恢复既有HEVC菜单profile、关闭临时`FX30_CAPTURE_INPUT_PROBE`，原CP仍为固定原件，8字节CP实验没有部署。本轮没有代码修复或新的Git提交／推送。

`capture_verified=false`、`recording_verified=false`、`opengate_verified=false`。未验证原CP RTOS、持续CMOS／ISP帧、编码、Fsys flush/close、全卡导出或物理硬件。
