# FX30：BB ready 接收路径与当前 ADF→HDMI audio Connect 阻塞

分析日期：2026-11-02。**当前不要注入 `2003:8201` ready。** ADF→HDMI audio pin 的互惠状态已接线，原 AP 实际收取 56B completion。主线随后纠正了最初的媒体停点判断：扫描整段栈看到了历史 LR；沿实际 FP 链，`IMD-Default` 和 `IMD-RM` 都已进入 `ThreadBase::Main+0x9c` 的正常消息等待。真实 `SeqQueueCommon` 链为 `libstdc+++0xb3610 → appFw+0x2b63270 → +0x2b6770c → +0x2b68010 → +0x2bd73c8`。证据为 `runtime/analysis/menu-runs/20261102-221545-media-gate-stacks/console.log`。file-media 的 RM 表和订阅通知被原 AP 消费，越过旧媒体startup门后进入音频任务await；最终保留该原媒体前置，继续修正FX30音频ABI、DMM/ICDT及RM3拓扑。下文 E9 保留当时的错误候选及来源，不再作为当前媒体阻塞证据。本静态委派没有启动 VM 独立复验；下文 Connect 拒绝也是旧 plane-options 日志的历史阻塞。

最终状态更新：主线已在同次原固件运行中验证拍摄页与MENU，未发送本报告的BB候选ready。见[最终验收](../../report/2026-11-02-fx30-qemu-bringup/README.md)。下文保留静态调查时的阶段与证据边界。

BB 事件消费者确实存在，但它是 `mc_avsc_enc_start` 的完成路径；现有静态和运行证据均不支持把“保存 plane 配置”直接等同于该命令完成，或认为 BB ready 是当前最后阻塞。

范围/授权：本次委派的有界静态调查、只读既有日志，网络关闭；仅新增本文，不改源码、不运行 VM、不提交、不访问设备。报告采用 `flavor=null`。scope、证据及时间线合并在本文，遵守用户单文件交付要求。使用已安装 GNU binutils、Python Capstone/pyelftools；IDA skill 辅助索引在预期相邻层级缺失，未启动 IDA 服务。所有 AP 地址为 ELF VA offset，运行时须加相应模块 load bias；CP 地址以 `CPVA = raw + 0x108000`、Thumb 解码。

## 已移交主线的 ADF→HDMI audio 连接契约

以下为本次核查并移交的连接契约；主线随后反馈原 AP 已收取 completion 继续。原连接与本次独立读取的旧日志一致：

| 项 | 值 |
|---|---|
| 原请求目的 | `0x9058003f`，ADF owner |
| 原请求 metadata source / 外包 `u32 +0` reply ID | 均为 `0x81cf61ca`；每次必须从原请求读取，不写死 |
| S，源 pin 全键 | `{5,2,0,0x9058003f}`；当前 registry slot 9 |
| P，peer pin 全键 | `{5,1,0,0x909a015a}`；HDMI audio，当前 registry slot 1 |
| 原包大小 / 内层 header | 64B；`u16 +24 {0x1000,0x0001,40,2}` |
| S/P 所在位置 | `u32[4] +32` / `u32[4] +48` |
| 最终 AP completion | **56B**，内层 `{0x1000,0x8001,32,2}`，S 放 `+32`，`u32 +48=status=0`，`u32 +52=0` |
| 最终 completion metadata source | **`0x9058003f`**，不是 HDMI SID、BB 命令 SID或原动态队列 |
| 最终 completion 目的 | 原请求 `u32 +0`，并核对其与原 metadata source 一致 |

原请求实际字节，`+20` 的四字节为本次原包的 opaque 字段，不是 status：

```text
ca61cf81a0a0a0a0010040001800000040000000283338300010010028000200
0500000002000000000000003f0058900500000001000000000000005a019a90
```

复用 `pin_registry_connect_step(full_adf_registry(), full_hdmi_pin_registry(), S, P, step)`，四步的实际状态/双向 peer 记录为：

| step | source.state / peer.state | 实际变化 |
|---|---|---|
| 初始 | `1 / 1` | 两个 owner 已由各自 PinGet 创建，相关回复已实际释放，无 pending/fault/live lease |
| 1 | `2 / 1` | source 保存 P；source.pending=1 |
| 2 | `2 / 0` | peer 保存 S；peer 接受连接 |
| 3 | `0 / 0` | source 消费并核对 peer completion，完成 source handler |
| 4 | `0 / 0` | 最终 AP completion 成功排队、原请求释放后清 source.pending |

这是有限功能模型中真实保存的连接元数据；不能称为 CP RTOS、PCM、时钟或音频样本已运行。仅投 56B 状态 0 而不更新双向 peer/状态，不能满足本连接的消费判据。只允许这对完整键，保留其他连接的原拒绝策略。双方现有 PinGet/lease/pending 判据应保留，**不移植 A7C2 第十条连接、前十步全部完成等顺序门槛**。

### 三个连接消息的 wire

公共外包：`u32 +4=0xa0a0a0a0`，`u16 +8=1`，`u16 +10=总长度`，`u32 +12=24`，`u32 +16=总长度`。下列模型模板将 `+0` 和 `+20` 置零，与 A7C2 已有 frame builder 一致；**OSAL metadata source 必须另外设置，不能用写 buffer+0 代替 `osal_set_msg_src`**。原请求的 opaque +20 不应成为连接键或 status。

| 阶段 | 大小 | 内层 `{MID,code,len,kind}` | metadata source → destination | body |
|---|---|---|---|---|
| peer request | 64 | `{1000,0100,40,1}` | `9058003f → 909a015a` | S 后接 P |
| peer completion | 72 | `{1000,8100,48,1}` | `909a015a → 9058003f` | S、P，随后 `u32 +64=0`、`u32 +68=0` |
| AP completion | 56 | `{1000,8001,32,2}` | `9058003f → 原 reply ID` | S，随后 `u32 +48=0`、`u32 +52=0` |

精确功能模板：

```text
peer request, 64B:
00000000a0a0a0a0010040001800000040000000000000000010000128000100
0500000002000000000000003f0058900500000001000000000000005a019a90

peer completion, 72B:
00000000a0a0a0a0010048001800000048000000000000000010008130000100
0500000002000000000000003f0058900500000001000000000000005a019a90
0000000000000000

AP completion, 56B:
00000000a0a0a0a0010038001800000038000000000000000010018020000200
0500000002000000000000003f0058900000000000000000
```

最小接线点在 ADF Get-only dispatcher 前面，不能让 64B 请求再次落入 `pin_registry_dispatch()` 的 48B 检查。HDMI API `0x2500` 和 HDMIPIN Dataflow 使用同一 SID，但仍由各自服务负责；新增连接不应接管 HDMI 配置 API。

若两端由同进程的明确功能 owner 消费，peer 两条消息可按现有 connection 模型在本地构造、核对并推进相应状态；日志必须如实写为功能消费，不能宣称原 CP 已处理。最终 56B 必须使用原 OSAL allocate/set-source/send、向原 AP 队列排队；send 失败释放自己持有的回复，保留失败和原请求所有权。send 成功后原 AP 接收/释放该回复才是 AP 消费完成证据；服务成功排队不能提前记为 `ap_consumed`。途中失败保留已发生的状态和错误，不把 partial Connect 改记成功或静默重置。

### HDMI audioflag：建议保留，已有 FX30 原件证据

**应该在有效的 peer completion 后保留 `full_hdmi_audio_pin_connected_one()` 所代表的副作用。** 本次读取时的 FX30 `hdmi-device.[ch]` 没有这个 helper/字段，不能只从 A7C2 连接文件复制调用然后留下未定义符号。主线可最小移入共享 HDMI 状态的 `known/value/writes/owner_pid` 记录及原 helper 的防重入/失败保护；读取共享状态确认写 1 一次，关联这次有效连接。不要写 AP 全局、CP RAM 或做“所有 HDMI ready”。

FX30 原代码已核：

1. `CPVA 0x21c244..0x21c24a` 先调用 base `0x623760`。base 构造标准 72B peer `1000:8100` completion；成功状态在 `0x623840..0x62389e` 写入，S/P 顺序与上表一致。
2. 返回后 `0x21c24c..0x21c264` 从连接参数取完整 type，比较 **5**，成功进入 `0x21c46a`。
3. `0x21c46a..0x21c482` 构造同一 Generic tag 对象（tag vptr=`0x00c6bbd8`），`u8 +4=1`，调用 HDMI 状态 dispatcher **`0x6c2f00`**。
4. `0x6c2f06..0x6c2f0c` 通过当前状态的 vtable **`+0x34`** 调业务 hook；返回 NULL 表示没有后继状态，不是 protocol status。
5. 已定位 FX30 实际写入 leaf **`CPVA 0x6c4158..0x6c416a`**：从参数取 `u8 +4`，经 singleton 指针槽 **`0x013256ac`** 取对象，将值写入对象 **`+0x60`**，返回 0。

这是对 FX30 实际原指令的核查；A7C2 仅用于寻找相似基本块。地址差异不能按常数差整体迁移：

| 含义 | A7C2 raw | FX30 raw / CPVA |
|---|---|---|
| base 调用前的相应逻辑片段 | `1295a2` | `114226 / 21c226` |
| audio Generic hook 调用指令 | `1297fe` | **`114482 / 21c482`** |
| HDMI audio marker leaf | `623a74` | **`5bc158 / 6c4158`** |
| marker singleton pointer slot | A7C2 为 `01791f04` | FX30 为 **`013256ac`** |

本次未恢复 FX30 所有状态 vtable 的运行时选择，也未执行原 CP；不能把“leaf 存在”提升为已验证所有硬件状态。功能模型明确选择连接成立时记录 audioflag=1，与本成功连接分支一致。**这个 marker 不在最终 AP completion 里，AP 的 wire wait 不要求另发 marker 消息。** 因此它应作为模型内部连接副作用，无需新的 ACK/ready、event6/event8、音频格式发布、PCM buffer、时钟或 MMIO。A7C2 功能连接的做法是在验证 peer completion 后、source handler/最终 AP completion 前更新共享 HDMI marker；原 CP base 内部先发送 peer completion 再执行此 hook，原 RTOS 的精确调度先后未在本地功能模型重演。

## BB ready：精确接收路径，留作后续条件事件

### 接收者和全局位置

| 项 | FX30 offset / 当前日志值 | 证据 |
|---|---|---|
| IWrapperBB 主线程入口 | `appFw+0x2df6300` | 初始化 `+2de889c..2de88ac` 创建 |
| 主线程 receive 返回地址 | **`+0x2df6344`** | `+2df633c` 读 queue，`+2df6340` 调 `osal_rcv_msg_tmo` |
| 主队列 global | **`u32 appFw+0x9688088`** / `0x81cf618e` | 原指令及日志一致 |
| IWrapperBBSub 入口 | **`+0x2de70d4`** | 初始化 `+2de897c..2de8998` 创建 |
| BB 事件真正接收 queue global | **`u32 appFw+0x9688084`** / **`0x81cf618f`** | `+2de7100` 取 queue，`+2de7118` 调 receiver helper |
| Dataflow receive helper | **`+0x2e10e28`** | 以 48B 输出缓冲调用 `ReceiveASync`，随后 `GetMsg` |
| 实际 OSAL receive 返回地址 | **`dataflowInfraFramework.so+0x3399c`** | 多个线程共用；必须同时核线程或调用链 |
| 事件消费者 | **`appFw+0x2de7178..0x2de71cc`** | 检查 code/subtype，存结果并 set-value |
| 结果 global | **`u32 appFw+0x9688064`** | `+2de7194..2de719c` |
| promise 对象 | **`appFw+0x9688068`**，占 24B | `+2df8178..2df81ac` 换入新 promise |
| promise set-value helper | **`+0x2de6fe4`** | call-once、ready futex 通知、重复 fulfil 抛错 |

**`+0x2df6344` 是错误的 BB ready 注入目标识别点。** 主线程在 `+2df6574` 先比较 MID=`0x200d`；对于 `0x2003`，经 `+2df6d70` 打日志回到 `+2df65b4`，MID 不匹配分支只走未支持路径和释放。此处没有向 sub queue 转发这类事件。另一个特例是 source 等于主 queue 时进入线程停止握手，不是 ready。

### 接收条件及字节

sub 线程在 48B 零初始化缓冲中读取消息：

```text
u16 +0x00 == 0x2003
u16 +0x02 == 0x8201
u16 +0x0a == 3
u32 +0x1c -> appFw+0x9688064
```

`+0x2de7188` 是 `ldrh`，subtype 必须按 **u16** 编码。接收分支没有检查 flags、source 身份或以 `+0x1c` 的值决定是否 fulfil；即使非零也会写结果并通知。状态 0 后续由 `+0x2df82c0..2df82c8` 经 `+0x2de49b0` 转换后交给原调用者，不能把任意值称为 success。

最小 **receiver 可接受模板** 为 48B，flags=0、其余保留字段为零：

```text
03 20 01 82 30 00 00 00 00 00 03 00 00 00 00 00
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
```

这份字节证明接收契约，**不代表已恢复 FX30 CP 物理 producer 的全部 flags/reserved**。raw 48B 的 `+4` 不等于 Dataflow magic，原 `ReceiveASync` 在 `+339bc..33a88` 将它作为 raw 模式 2；`GetMsg` 的 `+32170..32190` 复制 raw 内容，所以不需要额外 24B Dataflow 外包。不能把这48B事件和上述Connect64/72/56B外包混用。

source 需区分：原 `mc_avsc_enc_start` 的请求在 `+2df8184..2df81c4` 明确送往 **`0x8057060a`**（AP SID 名称表 `+2ec0798` 对应 `MCODEC_2`）；因此若功能服务表示此命令的 counterpart，应使用该服务 SID。当前分支不验证 source，A7C2 对照代码使用 `0x92840747` 也可通过此接收检查；**这不能证明该值是 FX30 AVSC 的物理事件 producer**。本次未定位 FX30 CP `2003:8201` 完成发送器，不把两者混称为已证明的物理 source。当前实现不应发送此事件。

### promise/future 的实际字段与武装条件

`appFw+0x2df7f88` 的函数名字符串为 `mc_avsc_enc_start`。它在 `+2df7ff0..2df805c` 构造 `MID=2003/code=0201/len48/flags1` 的 encoder-start 请求（本路径请求 subtype `u16 +a=1`）；在 **`+2df8174`** 调 `+2bcca94` 建新 promise，**`+2df8188..2df81ac`** 将其三 word 换入 global，然后才以 sub queue 作 request source/reply ID发送到 `8057060a`。这是发送 fulfil 前必须观察到的原生武装动作。

| promise / shared state 字段 | 原代码行为 |
|---|---|
| promise+0，即 `appFw+9688068` | 指向 shared state；consumer `+2de71b0` 取出作为 set-value 参数 |
| promise+8，即 `+9688070` | shared state 的引用控制块 |
| promise+16，即 `+9688078` | `_Result<void>` 的待移交指针；不是 u32 业务状态 |
| shared state+0x10 | ready futex/status；`+2de70a0..70b8` 原子设置并 notify |
| shared state+0x14 | future-retrieved 标记；`+2de71dc` 原子置位；重复 get-future 抛 `future_error(1)` |
| shared state+0x18 | call-once 控制字；`+2de707c..7084` |

`+2df8298..2df82b0` 获取/等待 future，`+2bcc8d8` 对 ready futex 循环等待；`+2df82bc..82c8` 才读独立 `+9688064` 业务状态。即这里是 **void promise 唤醒 + 另存的 u32 结果**，不能把 `+9688078` 当 status 或写它来解锁。

consumer `+2de71cc` 调 `+2de6fe4` 时 ignore-failure 参数为 0。重复 fulfil 到 `+2de70c8..70d0` 抛 **`future_error(2)`**；promise 尚未初始化也不允许发送。仅看到 sub receive 等待、queue 已建立或 plane 保存成功，均不证明 promise 已武装。只读 promise pointer/ready 值可作辅助诊断，主线不要直接改写全局。

动态取得 queue 的建议顺序：

1. 若已有正确模块映射，可只读 `*(u32 *)(appFw_bias+0x9688084)`，并与 IWrapperBBSub receive 实参核对。
2. 更稳健地在原 `DataflowInfraReceiver::ReceiveASync` 调用入口识别 caller **`appFw+0x2e10e74`**，并确认其上层 helper 是 `+2e10e28`、使用方为 `+2de7118`；AArch64 `x1/w1` 为 queue 参数。
3. 若只 hook `osal_rcv_msg_tmo`，这里直接 caller 是 **`dataflowInfraFramework.so+0x3399c`**。该点有多名消费者，要同时匹配 `IWrapperBBSub` 的 tid/线程名，或保留调用链 `appFw+2e10e74 → appFw+2de711c`。当前日志中为 tid321/queue618f。不能对所有 `+3399c` 自动注入，也不能从队列族猜 `main+1`。
4. 即使队列取得成功，仍须先观察上述 encoder-start request/新 promise；功能设备真正消费对应工作后才对当次 request 发一次完成。AP 后续成功返回与创建屏幕须另验。

A7C2 对照仅取当前 `guest/ui/menu-observe.c:3724` 附近注释/实现，未重新对其原件反汇编：

| 含义 | A7C2 对照 offset | FX30 实际 offset |
|---|---|---|
| sub dispatcher 入口 | `34e65f8` | `2de70d4` |
| receiver helper | `3510fa4` | `2e10e28` |
| queue global | `910fa1c` | **`9688084`** |
| result global | `910f9fc` | **`9688064`** |
| set-value helper | `34e6508` | `2de6fe4` |

## Evidence → finding → path 与验证

| Evidence | source_ref / 复核方式 | Finding、状态和置信度 |
|---|---|---|
| E1 | plane-options `console.log` 行13386–13387、41024–41025；`rg -n 'PIN_CONTROL_REQUEST|FULL_ADF_UNSUPPORTED'` | F1 `n/a_re`，高，历史日志已确认：64B Connect 被 Get-only owner 拒绝；未证明 ready 是当前 blocker |
| E2 | 原 FX30 `dataflowInfraFramework.so+32718..32c3c`，`objdump -dC` | F2 `n/a_re`，高，静态已核：RequestConnect/Connect/ConnectComp 的内层 code、大小、S/P、status 与 source 角色见上表 |
| E3 | A7C2 `device-models/adf-hdmi-audio-connection.c:138`；FX30 `pin-registry-core.c:129` | F3 `n/a_re`，功能方案：四步双向 peer 状态及实际 56B completion，可复用传输模式；A7C2 顺序 gate 不适用 FX30 |
| E4 | FX30 CPVA `21c226..21c28a`、`21c46a..21c486`、`623760..6238a4`、`6c2f00..6c2f28`、`6c4158..6c416a`；下方 Capstone 命令 | F4 `n/a_re`，高，静态已核：有效音频连接触发 Generic value=1，状态 vtable+34 的 leaf 写 HDMI singleton+60；原运行状态选择/CP执行未验 |
| E5 | 原 FX30 appFw `2de70d4..2de71d8`、`2df6300..2df6584`、`2df6d64..2df6dbc`；`objdump -d` | F5 `n/a_re`，高，静态已核：BB event 属 sub queue9688084，主 queue9688088 无转发 |
| E6 | 原 FX30 appFw `2df7f88..2df82c8`、`2de6fe4..2de70d0`、`2bcca94..2bccb2c`；`objdump -d` | F6 `n/a_re`，高，静态已核：encoder-start 新建 void promise；重复 fulfil 抛错；plane持久化不等于武装 |
| E7 | console 行2930–2933、11292–11293；`rg -n '2df6344|queue=0x81cf618f|IWrapperBB'` | F7 `n/a_re`，高，历史日志已确认：main tid320/618e，sub tid321/618f。运行中 future 字段未读取 |
| E-imports | `readelf -Ws appFw.so` 与 `dataflowInfraFramework.so`；导入 OSAL allocate/send/receive/source/free、pthread_once、future_error/futex；后者导出 DataflowInfraPin 三个连接函数、ReceiveASync/GetMsg | F8 `n/a_re`，静态身份锚点：原传输/未来量路径存在；并非依赖空 ACK或全局写入 |
| E9 | 本次主线最新反馈（`source_type=manual`，`content_hash=n/a`；新 VM 日志/栈文件路径未随反馈提供，本调查未重跑）：互惠连接完成，原AP收56B后继续；只读栈为本文开头 MediaDetect/local callback 链 | F9 `n/a_re`，历史候选，已由主线实际 FP 链否定：媒体工作线程正常 idle；该栈扫描不能证明 media/file backend 阻塞。Connect 实际收包与其余 BB 静态结论仍单独保留 |

P1，`path_type=callflow`：原 AP发64B Connect(E1) → 只有 PinGet 的 ADF owner 拒绝(E1/F1) → 新的有限功能连接应实际记录 S/P 双向关系(E3) → peer完成72B(E2/E4) → HDMI音频标记写1(E4) → source完成并发56B回原动态队列(E2/E3) → 原AP接收/释放；本次静态调查未自行实现或运行这条链；主线随后反馈已完成原AP接收56B并继续（E9），实际实现与完整消费日志以主线为准。

P2，`path_type=callflow`：原 mc_avsc_enc_start 建 promise并发2003:0201(E6) → MCODEC_2对应工作实际完成 → sub queue接收2003:8201/subtype3(E5) → result+9688064与void promise fulfil(E5/E6) → 原future等待返回并读结果(E6)。当前无该运行链证据，故不注入、不称UI已恢复。

本轮时间线：先核主/sub原接收指令与既有线程日志；再查到 AVSC promise武装和encoder语义，否定plane保存即ready的假设；独立读取日志发现64B Connect拒绝，与主线新证据一致；随后转核FX30原Connect线格式、CP HDMI audio业务hook和marker leaf；最后只写本文；随后按主线反馈追加 Connect已消费及 MediaDetect当前栈（E9）。没有新增VM记录。

执行的验证为原字节反汇编、源/消息字段对照和host内存字节断言：捕获原Connect确为64B、内层1000:0001/40/2、完整S/P相符；三个构造模板尺寸64/72/56B及opcode正确；48B候选BB模板的subtype和status偏移正确。没有新增可执行脚本或测试文件，没有跑无关构建/回归。原请求+20中的运行opaque保留在证据，未伪造为已解字段。

## 从项目顶层复核

```sh
readelf -Ws scratch/fx30-qemu-work/usr/lib/appFw.so
readelf -Ws scratch/fx30-qemu-work/usr/lib/dataflowInfraFramework.so
aarch64-linux-gnu-objdump -dC --start-address=0x32718 --stop-address=0x32c40 scratch/fx30-qemu-work/usr/lib/dataflowInfraFramework.so
aarch64-linux-gnu-objdump -d --start-address=0x2de6fe4 --stop-address=0x2de720c scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2df7f88 --stop-address=0x2df82cc scratch/fx30-qemu-work/usr/lib/appFw.so
rg -n '2df6344|queue=0x81cf618f|IWrapperBB|PIN_CONTROL_REQUEST|FULL_ADF_UNSUPPORTED' final/fx30-qemu/runtime/analysis/menu-runs/20261102-215039-plane-options/console.log
python3 - <<'PY'
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN
p = Path('scratch/fx30-qemu-work/menu-root/cp/cpapp-b.bin').read_bytes()
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)
for lo, hi in [(0x21c226,0x21c28a), (0x21c46a,0x21c486),
               (0x623760,0x6238a4), (0x6238ee,0x623982),
               (0x6c2f00,0x6c2f2a), (0x6c4158,0x6c416c)]:
    for i in md.disasm(p[lo-0x108000:hi-0x108000], lo):
        print(f'{i.address:x}: {i.mnemonic:8} {i.op_str}')
PY
```

| 样本/证据 | SHA-256 |
|---|---|
| FX30 `scratch/fx30-qemu-work/usr/lib/appFw.so` | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| FX30 `scratch/fx30-qemu-work/usr/lib/dataflowInfraFramework.so` | `5d6a9be3ba359cffb1a1894bb667071e0f0e2fe2749b6c5e36ce8364e57eae2a` |
| FX30 `scratch/fx30-qemu-work/menu-root/cp/cpapp-b.bin` | `2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247` |
| 原 plane-options `console.log`（本次读取时） | `030656761132f2cacd0e1182d337b99294204d63c86b9130765151e8211d4876` |

主线已报告连接实现及原AP消费56B（E9）；本调查尚未独立核查其新日志、marker运行读回、MediaDetect具体原因、原UI建屏/绘制，以及原CP完整AVSC完成的source/flags。未运行VM、未改固件或源码、未提交、未发送ready；本报告不提升任何拍摄/显示验收状态。
