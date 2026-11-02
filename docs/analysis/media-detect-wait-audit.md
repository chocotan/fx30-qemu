# FX30 MediaDetect 同步 callback 等待调查

主线最终更新：本报告定位的音频ABI、声表/DMM资源已实现并由原VM消费，原拍摄页和MENU已验收。媒体拓扑按FX30实际首槽RM3适配，初始通知由同一slot生成。见[最终报告](../../report/2026-11-02-fx30-qemu-bringup/README.md)。下文是当时静态调查的证据和未实施范围，保留原文。

分析日期：2026-11-02。范围：本机样本静态分析及既有日志只读审计；没有启动或连接 VM，没有改源码、业务状态、配置或虚拟卡，没有提交。按用户指定交付本文件；报告采用普通逆向证据结构。

**当前确定根因是 FX30 音频 CP 命令没有进入仍按 A7C2 wire ID 路由的模型，导致三个原 sequence pool task 等不到回复。** `221545-media-gate-stacks` 的真实 FP 链为 `libstdc++ +0xb3610 → appFw+0x2b63270 → +0x2b6770c → +0x2b68010 → +0x2bd73c8 → +0x2f74b84`；两个 IMD worker 均已在 `ThreadBase::Main+0x9c` 即 `+0xd050 → MWF::ObjSignal::GetSignal` 正常 idle，排除本轮媒体初始化/时间门。不能把2048B栈窗口中残留的历史 LR 当作当前调用链。

原 `sequence_boot::run_i` 已执行完 change_mode，随后 await 四个先前提交的任务。当前三个 pool worker 分别向 `0x92840747` 发 FX30 音频命令 `0x32e/0x33d/0x325`，日志紧接着明确记录 `No snd_msg registered ... 0x747`，再无限等待各自 reply queue。现有 audio-device 路由的是 A7C2 的 `0x330/0x33f/0x327`，没有处理这三条 FX30 请求。下文给出原完成协议、原 continuation 发布者及最小适配范围。

MediaDetect 的 `+0xcf74` startup gate 语义及旧 `220057-hdmi-audio-pin` 的真实阻塞作为历史证据保留。filebackend 的 RM 表、订阅及 initial notify 已被原 AP 消费；本轮 root cause 不在 Fsys，也没有依据强写 worker 标志或补发 ready。

## 样本与证据边界

样本位于项目根目录下 `scratch/fx30-qemu-work/usr/lib/`，均为 AArch64 ELF shared object。动态符号可用。用户说明 MediaDetect 与 A7C2 字节相同，本轮核对 FX30 的完整 SHA-256；没有把此结论外推到 MediaCommon/Fsys。

| 样本 | SHA-256 |
|---|---|
| `libInfraMediaDetect.so` | `4c1dbb303cf9d2d762723e0eb2266309c83aefe7d50f050fc8baa3964e4ea70d` |
| `libInfraMediaCommon.so` | `1ddec7e4d903eaca7cdc7901936b99a9bf97bc52f67259cd3ebb3ee60620b40b` |
| `appFw.so` | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |

工具：Kuna 1.892、LLVM objdump 23.1.1、GNU readelf、Python 3 有界地址计算。Kuna 伪代码中的类型、变量名和复合常量只作辅助；下面的分支、字段偏移、调用地址均以反汇编及 ELF relocation 核对。

`E-imports`：MediaDetect 导入 pthread mutex/cond init、lock、unlock、wait、timedwait、broadcast、signal；导入 MWF ObjThread、EventReceiver/Sender、ObjSignal、EventWrapper；导入 osal dynamic ID、注册 callback、收发及释放消息；导入 mcmn driver callback/reject 和 Backup 读取接口。这是原线程、原消息和原媒体配置链，没有发现必须改 AP 业务字段才能进入的接口要求。`E-exports`：`InfraMediaDetect::CallbackPoint`、ThreadBase 的 `SendMessage/Main/StartThread`、RM 的 `ThreadInit/CallbackPointFromFront/ParseInternalMessage` 均有动态符号；Default 与 RM 的 vtable relocation 能独立确认虚调用目标。

日志中存在 `OBS` 实时输出与后续原始日志回放，不能把重复出现的相同行算成多次独立实验。本文引用第一份完整现场。运行目录名用于区分样本，未据此推定每条消息的墙钟时间。

## `+0xcf74` 的条件、mutex 和发布者

`+0xcf38` 是 `InfraMediaDetectThreadBase::SendMessage(MWF::ObjMsg*)`。关键汇编为：

```text
cf48  x20 = this + 0x78
cf54  x22 = this + 0xa8
cf5c  pthread_mutex_lock(x20)
cf60  ldr w0, [this, #0x74]
cf64  cbnz w0, cf94
cf68  x1 = x20
cf6c  x0 = x22
cf70  pthread_cond_wait(x0, x1)
cf74  cbz w0, cf60
cf94  pthread_mutex_unlock(x20)
cfb0  tail-call InfraMediaDetectThreadBase::ParseMessage(this, message)
```

等价逻辑如下，字段名为本报告说明用途而起：

```c
/* 描述原二进制控制流；不是修改方案。 */
lock(this + 0x78);
while (*(uint32_t *)(this + 0x74) == 0) {
    int rc = cond_wait(this + 0xa8, this + 0x78);
    if (rc != 0) {
        original_error_log(6);
        break;
    }
}
unlock(this + 0x78);
ParseMessage(this, message);
```

| 对象字段 | 含义及原操作 |
|---|---|
| `this+0x74`，u32 | 构造函数 `+0xd27c` 清零；`Main+0x68` 即 `+0xd01c` 写 1；`StopThread+0x58` 即 `+0xc78c` 清零 |
| `this+0x78` | 保护启动标志的 mutex，构造函数 `+0xd288` 原 `pthread_mutex_init` |
| `this+0xa8` | 启动完成 cond，构造函数 `+0xd290` 原 `pthread_cond_init` |
| `this+0x18` | 原 MWF ObjThread 指针，`StartThread+0x88` 即 `+0xc6c0` 保存 |

**真正的发布者是目标 worker 自己。** `ThreadBase::Main()` 在 `+0xcff8..0xd004` 通过 `vtable+0x40` 调用 `ThreadInit()`；它返回后才在 `+0xd014` 取 mutex、`+0xd01c` 写标志 1、`+0xd024` 对 `this+0xa8` broadcast、`+0xd02c` 解锁，然后进入 MWF EventReceiver/ObjSignal 消息循环。

Default 的 `vtable+0x40` relocation 是 `ThreadBase::ThreadInit` `+0xc3e8`，只有一条 `ret`；RM 对应的是 `InfraMediaDetectThreadRM::ThreadInit` `+0xe8f4`。因此不能把 RM 的首次通知依赖归给 Default。

**mutex owner 的证据限度：** `+0xcf74` 是 cond_wait 的保存返回地址，说明已进入条件等待，不能据此说 mutex 被某个其他线程永久占有。cond_wait 等待时会释放传入 mutex。现有记录没有直接转储 mutex 的完整对象，故不报告其 glibc `__owner` 的具体数值。本文确证的是哪个 worker 对象、哪个条件标志、哪个原方法负责发布；不是凭 futex 地址猜锁持有者。

## `+0x9bf4` 是什么请求，为什么走到 RM

`+0x98c0` 为 `InfraMediaDetect::CallbackPoint(void*, int, void*, unsigned)`。它按请求 header 的 `mediaId@+8` 在配置表查找记录，再按 `api & 0xffff` 选择 worker：

| API 范围 | 配置记录中的 worker 指针 |
|---|---|
| `0x1000..0x1005`，及 `0x4000` | `record+8` |
| `0x2000..0x2002` | `record+0x10` |
| `0x3000..0x3004` | `record+0x18` |

`+0x9be0..0x9bf0` 在 API bit16 置位时调用目标 worker 的 `vtable+0x28`，即 ThreadBase `SendMessage`；`+0x9bf4` 是返回后写回业务返回码 `header+0xc` 的位置。API bit17 走另一个虚入口 `vtable+0x30`。

原 AP `appFw+0x2e5006c` 构造的请求为：

```text
api = 0x00011000
version = 1
payload_size = 0x10
mediaId = 调用者传入的 mediaId
destination = 0x00af816f
总长度 = 0x28
```

`appFw+0x2e50100` 发送，`+0x2e50104` 读返回码；其后出现字符串 `StartInOut`。`+0x2dd9c0c` 调用该方法，返回地址为用户给出的 `+0x2dd9c10`；`+0x2d0d844` 又调用这层 wrapper，返回地址为 `+0x2d0d848`。给定栈链与原 `StartInOut` 调用完全吻合。

worker 路由不是凭 host `slot` 直接决定。原 `InfraMediaDetect::StartThreads` `+0x9df4` 向 `0x80cf016d` 读取媒体清单和逐项配置，若媒体配置字节 `+0xa2/+0xa3/+0xa4` 任一非零，便让该媒体的 in/out 和 temp worker 指向 RM；否则回退 Default。旧现场的保存寄存器又直接确认选中的对象就是已注册 Front callback 的 RM 对象，见下一节。

## IMD-RM 在初始化内等谁

RM 构造函数 `+0x10390` 完成如下原顺序：初始化对象及原 mutex/cond → 分配两个 `0xaf` OSAL ID → `Init()` → `osal_reg_msg_queue_cb(..., CallbackPointFromFront, this)` → `SetOsalIdForMediaNotify()` → `StartThread("IMD-RM")`。

| RM 字段 | 用途 |
|---|---|
| `+0x100`，u32 | 发向 Front RM 的同步查询 reply queue |
| `+0xf0`，u32 | Front 初始/变更通知接收 queue |
| `+0x2a0`，byte | 原 PrintInfo 称 `m_firstEvent` |
| `+0x2a8`，pointer | 初始化期间缓存的 MWF ObjMsg 数组 |
| `+0x2b0`，u32 | 缓存数组元素数 |
| `+0x2b8` | 首次通知 mutex |
| `+0x2e8` | 首次通知 cond |

`ThreadInit+0x48` `+0xe93c` 先检查 `m_firstEvent`，若为零，则调用 gettimeofday，构造约 10 秒的 realtime deadline，`+0xe9d0` 调用 `pthread_cond_timedwait(this+0x2e8, this+0x2b8, deadline)`。

正常生产者为 **Front RM provider**：

1. 原 `GetRMConfigInfo` `+0xfd4c` 发 opcode9，payload `0x70`，共 `0x88` 字节。
2. 原 `SetOsalIdForMediaNotify` `+0xfe08` 发 opcode3，将 `this+0xf0` 通知 ID 交给 provider。两个操作通过 `+0xf1e4` 原 helper 发往 `0x80d9016e`。
3. provider 向该通知 ID 发送原 Front media state 消息，原 `CallbackPointFromFront` `+0xe6dc` 包装为 `ObjMsg(0xffff, 0x80000001)`，内部操作 ID `0x80000005`。
4. 若尚无首次事件，callback 在 `+0xe80c..0xe870` 缓存一条消息，写 `m_firstEvent=1`，signal `this+0x2e8`；若已初始化，则交原异步事件入口处理。最后原 `osal_free_msg` 释放 Front 消息。
5. `ThreadInit` 在 `+0xe970..0xec8c` 消费缓存，经原 `ParseMessage/ParseInternalMessage/Update` 建立媒体状态，返回。
6. `Main` 才发布 `this+0x74=1` 和 startup broadcast，放行 AP 的同步 `StartInOut`。

原代码还有超时分支：`+0xe9d8` 比较 `ETIMEDOUT=0x6e`，随后构造三条内部 `0x80000006` 消息作为原 fallback。本次不把这个分支当成功通知，也未调查旧现场为什么仍处于 timedwait（没有该等待的 deadline、时钟和返回值序列）。**不能把“缺初始通知”扩写成已经证实“原代码永远没有超时”。**

## 两次保存现场的内容证据

### 旧现场：缺 RM owner，启动完成尚未发布

来源：[220057-hdmi-audio-pin/console.log](../../runtime/analysis/menu-runs/20261102-220057-hdmi-audio-pin/console.log)。

- 第 1905、2327、2336 行：`osal_stat_msgq(0x80d9016e)` 返回成功，但 `word1=0`，没有已注册 owner callback。
- 第 2335 行：原 MediaDetect 注册 Front callback，`arg=0x7f88021cb0`，callback 是 `libInfraMediaDetect+0xe6dc`。
- 第 11275 行：IMD-RM 的 futex 地址 `0x7f88021fc0 = this+0x310 = (this+0x2e8)+0x28`，符合其首次通知 cond 的 futex word，而非 startup cond。
- 第 11594 行起：SeqQueueCommon futex `0x7f88021d80 = this+0xd0 = (this+0xa8)+0x28`；保存栈 LR `0x7f72cb7f74`，减映射基址 `0x7f72cab000` 得 `+0xcf74`，下一帧 `0x7f72cb4bf4` 得 `+0x9bf4`。
- 保存栈中的 `this=0x7f88021cb0`、mutex `0x7f88021d28=this+0x78`、cond `0x7f88021d58=this+0xa8` 与上述反汇编一致。

这里外层 AP 在 startup cond 等 RM；RM 在另一个 cond 等首次 Front 状态。两者都不是 Fsys_Mount 的内部锁。

### file-media：首次消息已消费，原 StartInOut 已返回

来源：[220558-file-media/console.log](../../runtime/analysis/menu-runs/20261102-220558-file-media/console.log)。

| 日志行 | 实际内容与含义 |
|---|---|
| 2325–2326 | `FULL_RM_FILE_STARTED/BOUND`，真实注册 `callback_count=1` |
| 2734 | `0x80d9016e` stat 的 `word1=1` |
| 2736–2740 | MediaDetect 原 opcode9，共 136B，reply queue `0x80af618a`，原 tid251 释放回复，rc0 |
| 2748 | 原通知 callback 为 `+0xe6dc`，`arg=0x7f88021d90`，通知 ID `0x80af618b` |
| 2751–2756 | 原 opcode3 订阅；向 `0x80af618b` 发 7B `02000002000200`；原 tid237 释放通知，rc0；原 tid251 释放订阅回复，rc0 |
| 10326–10327 | tid356 原 `0x11000`、media `0x1000`、40B 消息，`service_error=0`，原 free 返回0 |
| 11877–11878 | Default 和 RM 均仍在运行；RM futex `0x7f88022128=this+0x398`，已不是旧首次通知 cond 内的 `this+0x310` |
| 12189–12230 | SeqQueueCommon 现场已变为下面的 appFw sequence 队列等待 |

7B 消息被原 callback 释放，证明它执行到缓存/转发分支之后。单独 free 并不证明后续所有媒体状态均正确；与原 `StartInOut` 成功返回、保存栈改变合看，足以证明这份现场越过了 startup wait。

file-media 的 appFw 映射基址第 12888 行为 `0x7f6231d000`。SeqQueueCommon 保存帧的返回地址与偏移为：

```text
0x7f64e80270 -> appFw+0x2b63270
0x7f64e8470c -> appFw+0x2b6770c
0x7f64e85010 -> appFw+0x2b68010
0x7f64ef43c8 -> appFw+0x2bd73c8
```

`appFw+0x2b631d8` 从 sequence 自身队列取事件，`+0x2b63254..0x2b63270` 比较 `self+0xb8` 与 `self+0xd8`，相等时以 `self+0xf8` mutex、`self+0x128` condition_variable 等待。现场 `self=0x7fa4164f60`，cond 为 `0x7fa4165088`，futex 为 `0x7fa41650b0`；正好与第 12189 行一致。

该方法有四个事件参数，计数初始值4。调用点 `+0x2b67708` 的现场参数为 `w1=1,w2=3,w3=2,w4=0`；函数对这四种事件做完成计数，对 `0x2000` 有独立退出分支。不能把这里的 `0x2000` 与 CP 任意 ready 包等同。

`+0x2b676e0` 先调用 `+0x2de1e54` wrapper（它调用 `+0x2ec1968`），周围原字符串是 `Send change_mode` / `Success change_mode`；等待返回后的 `+0x2b6770c` 才准备 `Send adf_sys_set_path` 日志。后续定点调查已确认：这里 await 的四项是更早提交的 pool task，不是 change_mode 自己的 future。具体任务及缺失音频 producer 见下节。

**Fsys 证据限度：** 搜索该 file-media 日志未见 `FSYS_FILE_TRACE op=Mount`。但当前 [file-media-config.c](../../guest/ui/file-media-config.c) 第 34–41 行在原 `Fsys_Mount` **返回后**才记录这条 trace；单凭 trace 缺失不能排除另一个线程进入原 Mount 后阻塞。用户提供的“没有 Fsys_Mount 调用”作为主线观察保留，本次不把它提升为自己已获取入口探针的事实。

## initial drive selection 与 slot0/1

原 `ParseInternalMessage` `+0x1091c` 对 Front `0x80000005` 消息要求首字节2、至少7B。状态字节的解释有直接汇编/原调试字符串支撑：

| 字节 | 含义 |
|---|---|
| `raw[3]` bit0/1/2 | RM1/RM2/RM3 enable |
| `raw[4/5/6]` bit0 | 对应 RM hold |
| `raw[4/5/6]` bit1 | 对应 RM port_state |
| `raw[4/5/6]` 高4位 | 对应 RM RemoveCnt |

所以 `02 00 00 02 00 02 00` 明确宣告 RM2 enable=1、RM2 port_state=1、hold=0，其余 RM 未启用。**该消息不会先等 AP 选择 drive 才 signal `m_firstEvent`；signal 发生在解析这些业务状态之前。** 原 `Update+0xfb48` 之后才用每个媒体的 `rmdataMask` 与这些 RM 状态匹配。

原 `StartInOut+0xf92c` 设置原 `MediaInfo` 中的通知订阅；后续原 `NotifyInOutEventByMediaInfo+0xf8d8` → `ThreadBase::NotifyInOutEvent+0xd40c`，向 AP 指定 notify ID 发送 `api=0x00081001` 的异步媒体 in/out 事件。它与 RM→MediaDetect 的 7B 原始 Front 通知、以及 worker 内部 startup cond，是三种不同通知。

对现有 [rm-file-device.c](../../guest/ui/rm-file-device.c) 的只读审计确认一个独立问题：

- 第 169–173 行允许 `MENU_RM_FILE_SLOT=0/1`，默认1；opcode9 第109行以 `state.slot` 选择一条拓扑记录。
- 第123行的 7B initial notify 固定为 RM2，完全不使用 `state.slot`。
- 第210行启动日志也固定打印 `virtual_rm=2`。

因此默认 slot1 的 opcode9 和首次通知在 RM 编号上相符；**选择 slot0 时，opcode9 宣告 RM1，而 initial notify 仍宣告 RM2，确定不一致。** 这是应修的虚拟设备拓扑建模问题，不是修改 AP 业务字段。若父任务确实需要 slot0，最小修正应让 initial notify 的 enable bit、port_state 字节和诊断 RM 编号从同一 `state.slot` 派生，保留 backing 验证及原消息所有权/释放检查。本文仅建议，没有改源码。

不能据此宣称 FX30 必须 slot0，或改成 slot0 就能解除当前 sequence 等待。还需原 MediaConfig `0x42/0x43/0x44` 对媒体 ID 的映射、原 `rmdataMask` 与实际目标配置一并核实；现有 `media=0x1000` 配置路径出现 `/nondev/rm3`，也不能只凭路径名反推物理 RM 编号。**slot 不一致不会阻止首次通知 callback 置 `m_firstEvent`，故不能解释默认 slot1 下的旧 startup gate。**

## 新现场：四个 task 的 await 与缺失音频 producer

来源：[221545-media-gate-stacks/console.log](../../runtime/analysis/menu-runs/20261102-221545-media-gate-stacks/console.log)。下列链从 `/proc/.../syscall` 给出的 FP 所在栈起点读取 `[saved FP, saved LR]`，仅沿合法递增的 FP 继续；没有扫描整个2048B窗口寻找“像代码地址”的字。

| 线程 | 实际 FP 链的核心部分 | 结论 |
|---|---|---|
| IMD-Default，第11983行起 | `0x7f6e57e810 → 0x7f6e57e8e0 → 0x7f6e57e930`；LR依次 `MWF+0x3b778 → MediaDetect+0xd050 → MWF+0x3b8c4` | 已结束 ThreadInit，ObjSignal 正常空闲等待 |
| IMD-RM，第12254行起 | `0x7f6d57e810 → 0x7f6d57e8e0 → 0x7f6d57e930`；同样 `MWF+0x3b778 → MediaDetect+0xd050 → MWF+0x3b8c4` | 同上；没有等待 `+0x2a0` 或10秒初始化 deadline |
| SeqQueueCommon，第12693行起 | `libstdc+++0xb3610 → appFw+2b63270 → 2b6770c → 2b68010 → 2bd73c8 → 2f74b84` | 真正阻塞在 i_sequence await |
| SeqThreadPool0，第12557行起 | `libstdc+++0xb3610 → appFw+2dcb850 → 2f74b84` | 调度队列正常 idle；没有从历史栈字判断它仍运行 license task |

`appFw+0x2b67fcc` 是 `sequence_boot::run()`，`+0x2b6800c` 调用 `run_i @ +0x2b63554`。`run_i` 的 `+0x2b67708` 调用 `i_sequence::await @ +0x2b631d8`，原字符串直接给出 `result_t model::i_sequence::await(Args ...) [with Args={unsigned int,unsigned int,unsigned int,unsigned int}]`，没有必要把它解释为 std::future 的内部锁。

### 四个 token 与原完成发布者

原 `+0x2b62ec0` 构造成员函数 delegate，从 sequence 的可用 token 队列分配 token，通过 `+0x2dcb43c` 提交原 pool，并绑定 continuation。ELF relocation `0x4702548 → 0x2b63178` 确认该 continuation 的实际地址。

| 本现场 token | 成员任务入口 | 原任务名 | 当前直接可见阻塞 |
|---|---|---|---|
| 0 | `+0x2b61b98` | `license_get_i` | pool0 已 idle；未取得该 token 的独立发布日志，不外推所有 license 后续状态 |
| 1 | `+0x2b5f780` | `adf_set_volume_i` | tid353，等待音频 CP `0x32e` 回复 |
| 2 | `+0x2b6172c` | `regist_beep_signals_i` | tid354，等待音频 CP `0x33d` 声表地址回复 |
| 3 | `+0x2b5fea4` | `adf_get_func_i` | tid355，等待音频 CP `0x325` 能力回复 |

注册顺序为0、1、2、3；await 参数顺序为1、3、2、0。四任务是此前并行提交的工作，不是 change_mode 新建的四个 future。

真正发布完成 token 的原函数是 **`+0x2b63178`**：取 `self+0xf8` mutex，向 `self+0xa8` deque 推入 token，解锁，`condition_variable::notify_one(self+0x128)`。await 在 `+0x2b6326c` 等同一个 cond。底层音频请求返回、原成员任务完成后，原调度 continuation 才能进入此函数。手工向队列推0/1/2/3会跳过实际任务，不是修复。

### 原 AP 发了什么，哪一层没有回

以下为新日志第一份实时记录，后续重复回放不另计实验：

| 原 AP 请求 | 日志位置 | 原始字节 | 真实等待 |
|---|---|---|---|
| volume `0x32e`，10B | 10824–10829 | `0d202e030a0001800800` | tid353，reply queue `0x81cf61c8` |
| system sound address `0x33d`，8B | 10831–10836 | `0d203d0308000180` | tid354，reply queue `0x81cf61c9` |
| capabilities `0x325`，8B | 10889–10894 | `0d20250308000180` | tid355，reply queue `0x81cf61ca` |

三者 destination 都是 **`0x92840747`**、frame `0x200d`、flags `0x8001`。每一条 send 之后都有内核 `No snd_msg registered. Skip snd to 0x747`，随后 `RCV_SITE ... appFw.so+0x2de74a0`、`timeout=4294967295`。保存的 syscall 也确认三个线程仍在各自队列收消息。不是仅凭“未搜到回复”判断 producer 缺失。

现有 [menu-observe.c](../../guest/ui/menu-observe.c) 第4836–4853行已进入 `MENU_AUDIO_BOOT_CONFIG` 分支，记录 `FULL_AUDIO_INPUT` 后调用 `full_audio_dispatch_capabilities(..., FULL_AUDIO_BOOT, FULL_AUDIO_CAPS_INPUTLESS, ...)`。但 [audio-device.c](../../guest/ui/device-models/audio-device.c) 第67行起只接收旧表 `0x330/0x33f/0x329/0x32c/0x32a/0x327`；新三条 `0x32e/0x33d/0x325` 都直接 return0，继续落到不存在的真实 CP queue owner，故最终无限等待。这是可定位的命令路由缺口。

### 原回复协议与数据消费要求

原发送/接收 helper 为 `appFw+0x2de7244`，在 `+0x2de749c` 用无限 timeout 接收，之后按每条调用传入的长度复制并原 free。各原解码函数与现有同类模型对照如下：

| 语义 | FX30 request / 原解码入口 | 对应现有模型命令 | FX30 completion / 长度 | 原 AP 消费 |
|---|---|---|---|---|
| master volume | `0x32e`，`+0x2ded2f0` | A7C2 `0x330` | `0x132e` / 12B | status u32@+8；原 UI 0..15 转 wire 16..1，本现场 wire8；须模型保存音量并做 driver readback |
| system sound address | `0x33d`，`+0x2deebb0` | A7C2 `0x33f` | `0x133d` / 24B | status@+8；phys64@+16；随后原 beep 注册流程用实际声表切片 |
| audio capability | `0x325`，`+0x2dec914` | A7C2 `0x327` | `0x1325` / 28B | status@+8；16B flags@+12，原代码据字段更新能力模型；不能只回成功头 |

回复 frame 仍为 `0x200d`、size 为实际长度、flags `0x8001`。原 `convert_bb_err_code @ +0x2de4710` 明确接受 `0x580000` 为成功；应保留模型真实状态/error，不为了放行强填成功。completion ID 必须按原 wire command 形成，而不能归一化后误发 A7C2 ID。现有消息 source、独立回复分配、lease、原 free 判据均须保留。

原后续声表流程也已定点，不宜只补前三条后再遇相同路由问题：

| FX30 原命令 | 原 wrapper/encoder | 大小 | 现模型同语义命令 | 注意 |
|---|---|---|---|---|
| `sys_set_table=0x327` | `2dd0f24 → 2deea60` | request40B / reply12B，completion `0x1327` | A7C2 `0x329` | **与现 A7C2 get_func=0x327 冲突** |
| `sys_set_volume=0x32a` | `2dd0f64 → 2deeb38` | request10B / reply12B，completion `0x132a` | A7C2 `0x32c` | **与现 A7C2 system_path=0x32a 冲突** |

因此不能给共享 dispatcher 无条件追加“命令减2”的别名。需要在 FX30 接线范围内明确区分 wire ID 与模型内部语义，并保留原 wire completion。上述映射仅对已查证项成立，不能推定整张 CP 表统一减2。

### 声表 owner 的资源前置缺口

现有 [sound-table.c](../../guest/ui/device-models/sound-table.c) 的 `full_sound_ready()` 要求：canonical `/log/qemu/system-sound-owner.json`；cmdline 恰有一次 `memrsv=0x00020000@0x41d000000:uc` 和 `fullsystem.sound-owner=1`；原 `/cp/SysSound.bin` 与专属 `/dev/mem` 只读映射逐字节/摘要一致。当前沿用的常量为 bytes `0x10340`、SHA-256 `5d94c660c48afde364fbb936105abdaf5c35f8bf8fc0bfd6945cd12146f6824a`。

**新日志第44行的实际 kernel cmdline 缺上述专属 reservation 和 enable token。** 因此即使改正 `0x33d` 路由，原有 ready 校验仍会拒绝。指定 scratch 树下 `/cp/SysSound.bin` 也不存在；这只是 host 样本路径事实，不据此声称已检查 guest 所有挂载。主线应从 FX30 已验证的声表资产准备 owner/保留内存/元数据，再让原 AP 查询并注册实际声表；不要复制 A7C2 私有资产、旧摘要或空指针来绕过校验。本文没有运行或写入该资源。

## 最小有证处置顺序

1. 当前媒体初始化已排除：保留已消费的 RM provider 和原 filebackend，不改 `mcmn_param` 业务字段，不调整 IMD startup/firstEvent 标志。slot0 对照无 Fsys 变化的主线观察与本结论不冲突。
2. 在 FX30 音频接线范围内适配已经定点的 master volume、sound address、capability、sound table、system volume wire ID；复用现有实际状态消费/owner/readback/lease，不做共享无条件别名，不篡改请求字段。原完成必须投递到请求 source 指定的 reply queue。
3. 并行补齐声表 owner 资源前置：实际资产及其内容身份、专属虚拟内存 reservation、原 owner 初始化与元数据。文件、内存及 provider 都实际就绪后再应答地址查询。capability 使用明确的虚拟输入设备配置产生实际字段。
4. 由主线统一验证：三条原回复被原 AP 释放 → 三个 task 真正返回 → 原 `+0x2b63178` continuation 发布 token → 原 await 退出 → 开始原 `adf_sys_set_path`。后续 MPR/声表注册有新的真实失败则保留，不把此次静态定位记成已通过整机验收。

本次没有执行业务字段覆写、手工改 `+0x74`/`m_firstEvent`、替换原 callback、fakeReady 或主动 Fsys mount；没有把通知 free 当成 mount、成片或硬件模拟完成。

## Evidence → Finding → Path

| Evidence | source_ref | repro_command | content_hash |
|---|---|---|---|
| E-imports / E-exports | MediaDetect ELF `.dynsym/.rela.dyn` | 下方 readelf 命令 | 上表 MediaDetect SHA-256 |
| E-wait | MediaDetect `cf38..cfb4`、`cfb4..d030` | 下方 objdump/Kuna 命令 | 同上 |
| E-first-event | MediaDetect `e6dc..ece0`、`fd4c`、`fe08` | 下方 Kuna 命令 | 同上 |
| E-old | hdmi-audio-pin 日志 1905、2335、11275、11594 起 | 下方 rg 及保存栈读取 | n/a：现场日志含回放、非本轮冻结副本 |
| E-file-media | file-media 日志 2325、2734–2756、10326–10327、11878、12189 起 | 下方 rg 及保存栈读取 | n/a：现场日志含回放、非本轮冻结副本 |
| E-sequence | appFw `2b631d8..2b63320`、`2b676e0..2b6770c` | 下方 objdump 命令 | 上表 appFw SHA-256 |
| E-slot | rm-file-device.c 109、123、169–173、210；MediaDetect `1091c`、`fb48` | 下方 source rg 与 Kuna 命令 | n/a：活跃工作树，只读观察时的行号 |
| E-fp-current | media-gate-stacks 日志11983、12254、12557、12693起，沿保存FP重建 | 逐帧读取 `[FP,LR]`，按同次 maps 减基址 | n/a：主线已有现场，本轮只读 |
| E-audio-current | 同日志10824–10894，三个请求、内核拒绝与无限收取 | 下方 audio 日志 rg | n/a：含回放的活跃日志 |
| E-audio-abi | appFw `2ded2f0/2deebb0/2dec914/2de4710/2deea60/2deeb38/2b63178` | 下方 Kuna 命令 | 上表 appFw SHA-256 |
| E-audio-model | audio-device.c67起、menu-observe.c4836起、sound-table.c31起；新日志44行cmdline | source rg及cmdline读取 | n/a：活跃源码及现有日志 |

| Finding | severity | evidence_ids | confidence / location / status |
|---|---|---|---|
| F1：同步 callback 等 worker 初始化完成 | n/a_re | E-wait、E-first-event | 高；MediaDetect cf74；已确认 |
| F2：旧目标为 RM，缺 Front owner/首次通知 | n/a_re | E-old、E-first-event | 高；RM this=0x7f88021cb0；旧现场确认，超时为何尚未退出未调查 |
| F3：file-media 已越过原 startup wait | n/a_re | E-file-media、E-wait、E-sequence | 高；新 SeqQueueCommon 栈；已确认 |
| F4：slot0 的 config/initial notify 不一致 | n/a_re | E-slot | 高；RM 模型109/123行；确认缺陷，未修改/运行验证 |
| F5：await 等先前四任务；三个音频回复缺失 | n/a_re | E-sequence、E-fp-current、E-audio-current、E-audio-abi | 高；`0x92840747`，原 continuation `2b63178`；已定点，未实现 |
| F6：FX30/A7C2 音频命令路由不匹配且有编号冲突 | n/a_re | E-audio-abi、E-audio-model | 高；audio-device.c67起；已定位，未修改 |
| F7：现有声表 owner 的 cmdline 前置缺失 | n/a_re | E-audio-model | 高；新日志44行、sound-table.c；确认缺口，资产/owner由主线准备 |

`P1 path_type=callflow`：原 AP StartInOut → local OSAL callback → MediaDetect CallbackPoint → 按原配置选 RM → SendMessage startup cond → RM ThreadInit 首次 Front cond → 原 Front callback 缓存通知/signal → 原 ParseInternalMessage/Update → Main 发布 startup broadcast → 原 AP 请求返回/free。E-wait、E-first-event、E-old、E-file-media 支撑 F1–F3。

`P2 path_type=callflow`：原 RM 设备 config/订阅 → 原 Front 7B state → 原 RM mask 匹配 → 原 StartInOut 通知订阅 → 原 `0x81001` in/out event → 后续媒体处理。E-slot、原 `f92c/f8d8/d40c` 支撑通知分层；最后的 Fsys mount 消费不在本次通过项中。

`P3 path_type=callflow`：原 run_i 先提交四任务 → 三任务发送FX30音频命令 → A7C2命令路由未接住 → 真实CP owner不存在、内核拒绝 → 三个原reply queue无限等待 → 原成员任务未返回 → 原continuation无法发布token → 原await停在 `2b63270`。E-fp-current、E-audio-current、E-audio-abi、E-audio-model支撑F5/F6；F7是修正路由后已知的下一资源前置。

## 可重复的只读命令

从项目根目录运行：

```bash
sha256sum scratch/fx30-qemu-work/usr/lib/libInfraMediaDetect.so scratch/fx30-qemu-work/usr/lib/libInfraMediaCommon.so scratch/fx30-qemu-work/usr/lib/appFw.so
readelf -W -s scratch/fx30-qemu-work/usr/lib/libInfraMediaDetect.so
readelf -W -r scratch/fx30-qemu-work/usr/lib/libInfraMediaDetect.so
llvm-objdump -d --demangle --start-address=0xcf38 --stop-address=0xd030 scratch/fx30-qemu-work/usr/lib/libInfraMediaDetect.so
kuna decompile scratch/fx30-qemu-work/usr/lib/libInfraMediaDetect.so 0xcfb4 --addr
kuna decompile scratch/fx30-qemu-work/usr/lib/libInfraMediaDetect.so 0xe8f4 --addr
kuna decompile scratch/fx30-qemu-work/usr/lib/libInfraMediaDetect.so 0xe6dc --addr
kuna decompile scratch/fx30-qemu-work/usr/lib/libInfraMediaDetect.so 0xfd4c --addr
kuna decompile scratch/fx30-qemu-work/usr/lib/libInfraMediaDetect.so 0xfe08 --addr
kuna decompile scratch/fx30-qemu-work/usr/lib/libInfraMediaDetect.so 0x1091c --addr
kuna decompile scratch/fx30-qemu-work/usr/lib/libInfraMediaDetect.so 0xfb48 --addr
llvm-objdump -d --demangle --start-address=0x2e5006c --stop-address=0x2e501b0 scratch/fx30-qemu-work/usr/lib/appFw.so
llvm-objdump -d --demangle --start-address=0x2b631d8 --stop-address=0x2b63340 scratch/fx30-qemu-work/usr/lib/appFw.so
llvm-objdump -d --demangle --start-address=0x2b6767c --stop-address=0x2b67730 scratch/fx30-qemu-work/usr/lib/appFw.so
kuna read scratch/fx30-qemu-work/usr/lib/appFw.so 0x391cd40 --bytes 192
rg -n 'RM_STAT|REG_ASYNC.*libInfraMediaDetect|IMD-RM|SeqQueueCommon|FX30_STACK' final/fx30-qemu/runtime/analysis/menu-runs/20261102-220057-hdmi-audio-pin/console.log
rg -n 'FULL_RM_FILE_|FULL_MEDIA_MOUNT_FREE|IMD-RM|SeqQueueCommon|FSYS_FILE_TRACE op=Mount' final/fx30-qemu/runtime/analysis/menu-runs/20261102-220558-file-media/console.log
rg -n 'state.slot|initial\[7\]|virtual_rm' final/fx30-qemu/guest/ui/rm-file-device.c
```

新增定位的只读复现命令：

```bash
kuna decompile scratch/fx30-qemu-work/usr/lib/appFw.so 0x2b63554 --addr --max-fn-memory 512
kuna decompile scratch/fx30-qemu-work/usr/lib/appFw.so 0x2b631d8 --addr --max-fn-memory 512
kuna decompile scratch/fx30-qemu-work/usr/lib/appFw.so 0x2b63178 --addr --max-fn-memory 512
kuna decompile scratch/fx30-qemu-work/usr/lib/appFw.so 0x2b5f780 --addr --max-fn-memory 512
kuna decompile scratch/fx30-qemu-work/usr/lib/appFw.so 0x2b6172c --addr --max-fn-memory 512
kuna decompile scratch/fx30-qemu-work/usr/lib/appFw.so 0x2b5fea4 --addr --max-fn-memory 512
kuna decompile scratch/fx30-qemu-work/usr/lib/appFw.so 0x2ded2f0 --addr --max-fn-memory 512
kuna decompile scratch/fx30-qemu-work/usr/lib/appFw.so 0x2deebb0 --addr --max-fn-memory 512
kuna decompile scratch/fx30-qemu-work/usr/lib/appFw.so 0x2dec914 --addr --max-fn-memory 512
kuna decompile scratch/fx30-qemu-work/usr/lib/appFw.so 0x2deea60 --addr --max-fn-memory 512
kuna decompile scratch/fx30-qemu-work/usr/lib/appFw.so 0x2deeb38 --addr --max-fn-memory 512
rg -n 'SND_MSG_OTHER tid=(353|354|355)|RCV_SITE tid=(353|354|355)|No snd_msg registered.*0x747|Kernel command line' final/fx30-qemu/runtime/analysis/menu-runs/20261102-221545-media-gate-stacks/console.log
```

验证范围为静态反汇编/反编译互证、ELF relocation、沿真实 FP 链重建的 old/new saved maps/stack、原请求回收记录，以及三个音频请求的实际内核拒绝/接收等待。已完成本轮真实 await 及当前缺失 producer 定点；未修改源码或运行修复，未重跑 VM，未验证 Fsys mount/拍摄/录像输出。
