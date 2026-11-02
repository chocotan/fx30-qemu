# FX30：HDMI127 之后的启动诊断静态核查

分析日期：2026-11-02。范围：仅核查既有 `after-hdmi` 日志中的三个 logger 调用点及其直接前因；只新增本文，不启动 VM、不修改代码、不提交。授权来源为本次委派及后续进展补充；按单文件交付要求将 scope、证据、调用链和时间线合并在此，未新增 case 文件。

三个地址全部属于 **`libInfraBluetoothLowEnergy.so`**。日志中的 `line=4294966272` 是 logger `errorInfo(group=0, value=0xfffffc00)` 转发的 **OSAL 返回值 -1024**，不是源码行号。其直接原因是 BLE 初始化未完成后继续使用值为零的信号量；现有证据不支持优先扩大动态 ID 池或改 OSAL ABI。

**最新主线状态（用户补充）**：已用 NULL logger fallback 保留原状态且不改变业务返回，继续推进；随后 UPM `boot_type` 原断言已通过把 `seed-power-on` 移到 `insmod upm` 之前解决。原 App 已启动 `SeqThreadPool` / `SeqQueueCommon`，当前停点为 `10B cmd032d`，协议由另一项独立调查处理。因此下述 BLE 链是历史诊断，不能继续记作当前 UI 启动停点。最新推进情况来自主线反馈，本调查没有启动 VM 复核。

## 地址和实际操作

证据 E1：`runtime/analysis/menu-runs/20261102-213008-after-hdmi/console.log`，1342、1359、1366 行为三个记录；2876 行映射为：

```text
0000007f5ef5d000-0000007f5eff1000 r-x 0x0000000000000000 libInfraBluetoothLowEnergy.so
```

ELF 第一个 `PT_LOAD` 的文件偏移和 VA 都为零，因此该次运行 load bias 为 `0x7f5ef5d000`。以下 offset 均为原 ELF VA；caller 是返回地址，实际 `bl` 一般在前四字节。

| 日志 caller | module + offset | 所属函数 | 实际失败与证据 |
|---|---|---|---|
| `0x7f5efac138` | `libInfraBluetoothLowEnergy.so+0x4f138` | `InfraBluetoothLowEnergyCommon::RegEvtNotify(...) +0x90`，入口 `0x4f0a8` | `0x4f100` 调用 `osal_wai_sem_tmo(m_semNortifyList, -1)`；失败后 `0x4f120` 报源码行 418，`0x4f134` 调 `errorInfo(0, status)`。 |
| `0x7f5efae560` | `libInfraBluetoothLowEnergy.so+0x51560` | `InfraBluetoothLowEnergyCommon::pvtAllFreeCBList(...) +0x58`，入口 `0x51508` | `0x5152c` 调用 `osal_wai_sem_tmo(m_semCBList, -1)`；失败后 `0x5154c` 报源码行 4068，`0x5155c` 调 `errorInfo(0, status)`。 |
| `0x7f5efb050c` | `libInfraBluetoothLowEnergy.so+0x5350c` | `InfraBluetoothLowEnergyCommon::~InfraBluetoothLowEnergyCommon() +0x28`，入口 `0x534e4` | 析构函数 `0x53508` 调 `pvtAllFreeCBList`。其失败出口 `0x5156c` 尾跳 `pvtSendFatalErrorEvt`，后者 `0x4f3bc` 再等 `m_semNortifyList`，`0x4f3dc` 报源码行 2655，`0x4f400` 尾跳 `errorInfo`；保留的 LR 因而仍为析构函数 `+0x5350c`。 |

**第三个地址不能解释为析构函数直接调用 logger，也不能误配为动态 ID 释放失败。** 两层尾调用保留了析构函数的返回地址。

证据 E2：原库导入 `osal_wai_sem_tmo`、`osal_dynamic_id`、`osal_snd_sync_msg`、`osal_reg_sync_msg_queue_cb`，并导出上述完整 C++ 符号。GOT 重定位确认：

| GOT VA | 符号 VA | 含义 |
|---|---|---|
| `0xa4a88` | `0xc5db0` | `InfraBluetoothLowEnergyCommon::m_semNortifyList`，拼写依原符号 |
| `0xa4c70` | `0xc5d60` | `InfraBluetoothLowEnergyCommon::m_semCBList` |
| `0xa4d68` | `0xc6178` | `InfraBluetoothLowEnergyCommon::m_pBlog` |
| `0xa4dd0` | `0xc5d80` | `InfraBluetoothLowEnergyCommon::m_qidInfraBT` |

## 为什么信号量未初始化

证据 E3：`InfraBluetoothLowEnergyCommon` 构造函数在原库 `0x53840`。关键顺序如下：

1. `0x53b40`：`osal_dynamic_id(0x29, 0x1a0, &m_qidInfraBT)`，申请自己的动态同步回调队列。
2. `0x53b88`：为该队列注册同步 callback。
3. `0x53c24..0x53c48`：构造 300 字节请求，`u32 +0=0`，`u32 +12=m_qidInfraBT`，并调用 `pvtSendInfraBTMsg` 向 **`0x819e0580`** 注册通知。
4. 只有传输返回 0 且请求 `u32 +4` 业务返回为 0 时，才在 **`0x53c8c`** 调 `alloc_sem_id()`。
5. `alloc_sem_id()`（`0x53704`）按 `osal_dynamic_id(0x31, 0x1a0, &id)` 分配四个信号量：notify、client DB attributes、server info、callback list。

日志 1320 行先命中 `pvtSendInfraBTMsg+0xd0` 的源码行 2595；原 `0x4f534` 是 `osal_snd_sync_msg(0x819e0580, msg)`，`0x4f53c` 的失败分支才会报告这一行。1330 行又命中构造函数源码行 251，对应 `0x53c50..0x53c84` 的通知注册失败处理。**该路径根本没有到达信号量分配步骤。**

失败清理在 `0x53bbc..0x53bdc` 销毁并清空 `m_pBlog`；外层对象继续 `RegEvtNotify` 和随后析构，于是同时出现零信号量和 NULL logger 的连锁错误。日志 1335 行的 `free_dynamic_msgq_id: QID[1a0e04b] M=0 C=0 S=1 A=0` 属于该次失败清理，不能据此反推为最初的池耗尽。

证据 E4：原 `libosal_uipc.so::osal_wai_sem_tmo` 在 `0x4858`，超时参数 `-1` 可通过 `0x4864..0x487c` 检查；`0x488c..0x4890` 检查 `id & 0x7fff`，零 ID 到 `0x49b0`，通常在 `0x49d0` 返回 `-1024`。这与以上构造失败顺序及三个实测状态一致。全局 debug 配置可选择在非法 ID 时陷阱，不能以当前返回路径推断所有 profile 都无陷阱。

本次没有直接读取失败时的信号量全局内存；零值结论由 BSS 初值、构造分支和原 OSAL 返回路径共同支撑。未观察到明确的信号量分配失败记录，不应把它归因于动态 ID 池容量。

## 更早的 Bluetooth 输入依赖

证据 E5：`libInfraBluetooth.so` 更早在日志 1112 行报告源码行 3616、1123 行报告 627、1128 行报告 203：

- 原 `0xe944` 调 `sony_sec_get_pairing_info(...)`，返回非零后 `0xe9c0` 报行 3616。
- `InfraBluetooth::initialize()` 在 `0x12970` 调上述包装；失败分支 `0x12990` 报行 627，随后返回。
- `InfraBluetooth::Init()` 在 `0x12b64` 调 `initialize()`；失败分支報行 203。
- 真正注册 **`0x819e0580`** 的是 `register_cb()` 的 `0xc510..0xc538`，但它位于 `initialize()` 的 **`0x129f8`**，配对信息失败导致这一步被跳过。

证据 E6：`libInfraBluetoothCore.so` 的原 `sony_sec_get_pairing_info`（`0x2b658`）通过共同 dispatcher 发送 `op=0x11`、`length=0x23b` 到 `0x81a1058b`。592 字节消息的输出结构位于 `+8`，`u16 +584` 为返回状态；成功时 `0x29908..0x2991c` 将 571 字节结构复制回调用者。

原文件处理器入口 `0x1feac`，dispatcher 的 `0x22a6c` 直接调用它。该处理器先选择 `/tmp_bt/bt_conf.cnf`，不存在时回落 `/setting/bt_conf.cnf`，然后 `0x1ff60` `fopen(path,"r")`。失败分支在 `0x1ff8c` 报源码行 **1600**，最终返回 **`0xd1`**。日志 1086 行恰好命中 `libInfraBluetoothCore.so+0x1ff90`（行 1600 返回地址），堆栈还保留 `/setting/bt_conf.cnf` 字符串；这是比后续 semaphore 错误更早的明确输入缺失证据。检查时 staged root 的 `setting/` 为空；它是当前 staging 状态，运行时路径失败仍以该日志和原分支为准。

成功读取路径先清空 30 条、每条 19 字节的记录；EOF 时将条数写入输出结构 **`u8 +570`**（`0x2021c`），置返回值 0（`0x20220`），再复制整个 571 字节结构（`0x20294..0x202a0`）。因此可读空文件代表正常的零配对数据库，不需要假设真实相机的配对地址或密钥。

## 最小建议和保留边界

**建议优先级已下降：主线已经继续运行，不应为消除历史 BT 日志中断 `10B cmd032d` 调查。** 如果后续仍需要让原 Bluetooth 注册自然完成，最小输入补齐是在隔离 guest 的 staging/init 中预置一个可读的合成 `/setting/bt_conf.cnf`，最小候选为空文件，由原处理器产生“零配对设备”的实际输出。更后的 `wrapper_mgt_init_bt_config`（`0x1f6d0`）读取 backup `0x01a1000f`；若值为 0 会立即正常返回，非零分支可能重建配置并写 backup，下一轮如实记录其行为即可。本文未创建该文件，也没有改备份值。

如果主线将来选择独立功能服务替代缺失输入，边界应落在 `0x81a1058b / op 0x11 / length 571`：验证消息大小和 op，输出 30 条空记录及 count=0，设置 `u16 +584=0`，保留原消息分配、释放和同步返回语义。它模拟的是明确的“无已配对设备”状态；未知 op 应保留原失败，不能把所有 `0x819e0580` 请求统改成功。已有原处理器可消费文件时，优先补文件。

下一轮若专门验证此依赖，只需检查：原配对信息调用返回 0，原 `0x819e0580` 注册发生，BLE 构造中的通知注册先完成，再实际到达四次 `0x31 / owner 0x1a0` 分配；最后原 `RegEvtNotify` 返回 0。logger fallback 本身只改善诊断健壮性，不能作为这些消费判据。

本调查没有补做官方镜像 `GetVersion` 或其他启动依赖扫描。主线已越过 UPM 初始化，当前最小下一项为已有代理负责的 `10B cmd032d` 请求/回复契约；本文没有新证据支持再加入通用版本或电源成功应答。

## 证据、结论与调用路径

| Finding | Evidence | 置信度 / 状态 | 位置与影响 |
|---|---|---|---|
| F1：三个 caller 均为 BLE 库 | E1、E2 | 高 / 静态及历史运行记录确认 | 上述三个 ELF offset；此前不能按线程名归属 appFw。 |
| F2：-1024 来自未完成初始化后的 semaphore 使用 | E2、E3、E4 | 高 / 静态分支及历史状态吻合，未读全局内存 | BLE 通知注册先失败，信号量分配尚未执行。 |
| F3：Bluetooth 配对配置不可打开，使同步 endpoint 注册被跳过 | E5、E6 | 高 / 原分支与历史日志对应 | 首个明确输入缺失为 `bt_conf.cnf`；补空数据库仍待 VM 消费验证。 |
| F4：当前主线已推进至 10B | 本次用户进展补充 | 主线报告 / 本调查未独立复测 | 历史 BT 日志不能当作当前 blocker。 |

以上为逆向功能调查，severity 为 `n/a_re`，未作安全漏洞定级。P1，`path_type=callflow`：配置文件打不开 → pairing info 返回 `0xd1` → `InfraBluetooth::initialize()` 提前返回 → `0x819e0580` callback 未注册 → BLE 通知注册同步发送失败 → 未执行 BLE semaphore 分配并清空 logger → 外层注册/清理使用无效 semaphore → 保留 `-1024` 的 NULL logger fallback。此路径解释历史错误，未证明完整 BLE 硬件初始化或 UI 恢复。

历史时间线：约 142.6 s 观察到原 core 的配置打开错误；约 143.5 s 原 Bluetooth 初始化返回失败；163.1 s HDMI127 后 BLE 请求与其清理错误显露；随后主线加入 logger fallback、调整 power seed 顺序，已越过这些停点。后三项仅为用户反馈，不伪装成本调查的新运行证据。

## 静态复核方法与样本

下列命令以项目根目录 `/home/choco/Downloads/20261009sony7c2` 为 cwd；只读原 ELF。工具为本机 `readelf`、`aarch64-linux-gnu-objdump`、Python 3，未使用 IDA 数据库、未修改原 ELF。技能辅助索引 `field-journal/precedent-reverse.md`、`tool-index.md` 在此 checkout 不存在，使用上述已确认可用的 CLI 完成有限静态核查。

```bash
rg -n 'FX30_LOGGER_ERROR|BT_ERROR_PLACE|libInfraBluetoothLowEnergy.so' final/fx30-qemu/runtime/analysis/menu-runs/20261102-213008-after-hdmi/console.log
readelf -lW scratch/fx30-qemu-work/usr/lib/libInfraBluetoothLowEnergy.so
readelf -rW scratch/fx30-qemu-work/usr/lib/libInfraBluetoothLowEnergy.so | c++filt
readelf -Ws scratch/fx30-qemu-work/usr/lib/libInfraBluetoothLowEnergy.so | c++filt
aarch64-linux-gnu-objdump -dC --start-address=0x4f0a8 --stop-address=0x4f200 scratch/fx30-qemu-work/usr/lib/libInfraBluetoothLowEnergy.so
aarch64-linux-gnu-objdump -dC --start-address=0x51508 --stop-address=0x515e0 scratch/fx30-qemu-work/usr/lib/libInfraBluetoothLowEnergy.so
aarch64-linux-gnu-objdump -dC --start-address=0x5333c --stop-address=0x53ce0 scratch/fx30-qemu-work/usr/lib/libInfraBluetoothLowEnergy.so
aarch64-linux-gnu-objdump -dC --start-address=0x4858 --stop-address=0x4a70 scratch/fx30-qemu-work/usr/lib/libosal_uipc.so
aarch64-linux-gnu-objdump -dC --start-address=0x128e4 --stop-address=0x12bb8 scratch/fx30-qemu-work/usr/lib/libInfraBluetooth.so
aarch64-linux-gnu-objdump -dC --start-address=0x1feac --stop-address=0x202c0 scratch/fx30-qemu-work/usr/lib/libInfraBluetoothCore.so
```

| 原样本，均位于 `scratch/fx30-qemu-work/usr/lib/` | SHA-256 |
|---|---|
| `libInfraBluetoothLowEnergy.so` | `2d3d72bd08e1dd2bbff9d6af82af74d5d892f56faf103a6dbcf33be22609966a` |
| `libInfraBluetooth.so` | `e49bb8fbb723eef65d4b4e54788c39f57b1cd7ca72285bc02a726ada2ca8ef93` |
| `libInfraBluetoothCore.so` | `fcfb4a0086220c53a002394d268c3fb423f6cbf925beaca8ec34a409b3de566b` |
| `libosal_uipc.so` | `09ebf5980237fc473077dc844763dcb00cba423f431646e3be7c0ca49ea70ff3` |

E1 日志可由上述相对路径及行号复查，content hash 未另存（现有主线 run 产物）；E2–E6 原 ELF 使用上表摘要识别。只核查调用点、相关构造/清理和 pairing handler；没有进行全固件扫描、重构业务、VM 测试或拍摄验收。
