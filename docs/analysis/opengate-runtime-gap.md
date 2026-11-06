# FX30 Open Gate：现 guest／QEMU 的实际消费前置与运行缺口

本次为主线委派的只读核对，限定 `final/fx30-qemu` 的启动、guest 服务、DMM 和既有运行记录；只新增本文。用户已授权本机隔离 Open Gate 研究，但本 worker **未启动 VM、未连接设备、未改生产源码或固件、未提交**。不重复 sensor mode、CreateCh 表和编码资源调查；相关原件结论由 [sensor](opengate-sensor-binary.md)、[AP](opengate-ap-binary.md)、[codec](opengate-codec-binary.md) 报告负责。`flavor=null`；scope／timeline 在本文内。

**结论：当前启动的是原 AP 和原 AP 侧 `libInfraAvbbc.so` 服务，没有启动 raw CP 或 raw `AV-CAM.BIN` 的执行环境；也没有接通原 AP→virtual CMOS→编码 model→原 MPR/Fsys 成片链。** 特别需要修正 [continuous-shooting-pipeline-audit](continuous-shooting-pipeline-audit.md) 的运行层解读：`imaging-device.c` 的有限拒绝策略存在于源码，但 **当前 `build-ui.sh` 根本未把它编入 observer，observer 也没有调用它**。实际启用的是 `menu-observe.c` 内旧 `cp_release_service()`，只给 `403d` 返回 12B completion；不能据此认为 capture 生命周期、inhibit 状态或编码 owner 已实现。`capture_verified`、`recording_verified`、`opengate_verified` 均不得升级。

## 后续实际运行补充（2026-11-04）

本页下方的“REC输入未定位”是早期只读调查状态。[后续实际拍摄测试](../../report/2026-11-04-fx30-actual-capture/README.md)已从原件确认REC raw`0x1f0`→canonical`0x1c`，经现有App32工具提交两对按下／释放，并在原App线程观察到四条`KEY_RECV`。still也确认general0后完成S1/S2四个原事件。保存画面没有新增错误弹窗，观察窗口无新断言／崩溃；已知捕获／编码请求及媒体写入仍未观察到，原record-start业务ABI和准入条件尚未闭合。卡目录读取因串口交错拒绝，不能报告完整文件验证。

本轮只是启用既有输入probe和原队列工具，没有改变下方CP／CMOS／编码消费者未接线的事实；已恢复普通profile并正常QMP退出。具体原日志、截图、首次主机解析失败和其余限制见该次独立报告，不用旧否定结论覆盖新输入事实。

## 1. 实际启动了什么

以下路径从仓库根 `final/fx30-qemu/` 起算，行号对应本次读取快照。

| 层 | 已核证据 | 能支持／不能支持的结论 |
|---|---|---|
| QEMU | `runtime/analysis/fx30_qemu.py:188` 附近：`virt,secure=off,gic-version=2`、`cortex-a35`、`-smp`、`-nic none`；loader 仅加载 DTB、AP kernel、initrd，CPU0 入口为 AP kernel | 无 CP／avcam 专属 CPU、raw 镜像 loader、reset vector 或 RTOS 调度环境。不能把 AP SMP 数量当作 CP 启动 |
| guest init | `runtime/analysis/fx30_import.py:276` 的 `INIT_TEMPLATE`：`fx30.run=1` 时执行 `/simulation/session.sh`，其后为 shell | 此入口没有执行相机完整原 initrc 或 raw CP loader |
| guest module | `runtime/analysis/fx30_session.py:12` 的 `MODULES`／`OMITTED` | 加载 AP OSAL、stream、DMM、ICDT、graphics 等模块；`pci_ep_cp.ko`、`pcieatu.ko`、`pcie-if.ko` 明列 omitted，无 CP link 模型 |
| AP | `tools/stage-ui.py:155` 后的明确服务开关、`:171` preload、`:172` `bootin.elf 'target=qemu ' dmode=3` | 原 `bootin.elf → im.elf` 跑 AP 服务、UI；原库仍由派生 IMDB 选择。不能把 `target=qemu` 理解为原 CP 固件仿真 |
| raw 资产 | `fx30_import.py:349` 后把 nflasha3／8 解入 `/system`／`/cp` | `cpapp-b.bin`、`av-cam.bin` 在文件树中可用，仅证明被导入；本启动链无执行接线 |
| 板级外设 | `source/qemu-sony-native.patch:240` 后的 `sony_cxd_bus_stub`，read 恒为 `0xffffffff`、write 丢弃；另有 timer、GIC/UART alias、SPAcc shim | 这些不是 sensor／ISP／video codec 数据消费者；不能拿 status 位或 RAM readback 验收原硬件成像 |

当前 staged `ui-assets.json` 是 `fx30-hevc30-menu-model-v3-quality-route`，HEVC profile enabled、NTSC false、burst false；其 `capture_verified=false`、`recording_verified=false`。CPIO 清单为 766,575,104 B、SHA-256 `a4316283dd6c6dc75edb51f70805fdf19c49b043c70432f1e886f090c0bc3016`。本轮只读取清单，**未重新计算整个 CPIO 摘要或启动它**。

当前 `menu-root/simulation/session.sh` 与清单 SHA `7d6eaa7c4fd58eee3359eb80629f6f19b79a927fb74b30cc5e9adc65b8390836` 相符。脚本未设置 `MENU_PIPELINE_VIRT`、`MENU_PIPELINE_ENDPOINT`、`MENU_BB_READY_INJECT`、`MENU_INFRA_AVBBC` 或 `FX30_CAPTURE_INPUT_PROBE`。旧 echo／ready 路径虽仍在 observer 源码，当前默认脚本没有启用；后续实现也不能用它们补齐成像。

### AP 侧 Avbbc 服务确实运行，raw avcam 没有因此成立

已只读复核既有原 VM 记录 `runtime/analysis/menu-runs/20261104-033830-fx30-hevc-v3-pal-25p-140m/console.log`：

- 行 1434、1487、1488：`BEGIN/LOADED libInfraAvbbc.so`、`RESOLVED InfraAvbbc_Init`。
- 行 1534、1625 等：原 `libInfraAvbbc.so+0x13ff0c` 在线程中等待 `0x8055011e/0x8055011f/...`。
- **行 1789：`InfraAvbbcIf` 的 `0x8055001f` 接收等待，caller 为 `dataflowInfraFramework.so+0x3399c`。** 这是原 AP 侧 MPR codec 接口的实际接收线程；不能笼统说此 SID 无人注册。

`8055001f` 与 `8055011f` 是两个不同队列。AP 接收线程已启动不等于它收到 movie record-start，更不等于 CP codec 已消费数据。当前证据没有 raw `AV-CAM.BIN` 执行、帧输入、ES/PI 输出或 MPR 文件完成。

## 2. 原 movie record-start 由谁处理／拒绝：当前证据能到哪里

**没有证据支持“本次原 movie record-start 已送达并被某个已知 codec handler 拒绝”。** 现有 run-ui 没有 `RECORD` 选项；输入桥默认只允许六个导航键，`FX30_CAPTURE_INPUT_PROBE=1` 才增加 raw `0xa7`／`0x1f1`。它没有专门的 movie REC 输入映射。不能从别的相机或 QEMU GUI 上的 RECORD 按钮名字移植码值。

本轮读取两个已存在的探针日志，核对的是实际末端关键词而非目录名：

| 既有日志 | 实际记录 | 没有看到的后续 |
|---|---|---|
| `20261103-120505-fx30-shutter-probe/console.log` | 行 98370、98372：原 App callback 对 raw `0xa7` 的按下／释放返回 | 全文件筛选没有 `4036/4038/4039`，没有 `dest=8055001f`／`8057060a`，没有 movie-start 记录 |
| `20261103-120647-fx30-shutter-hold/console.log` | 行 124435 起：`1f1`、`a7`、`1f1` 的三对 callback 返回 | 同样没有上述 capture／codec 请求；当次也未记录 general mode getter，不能据此指定为 movie record-start 测试 |
| `20261104-033830-fx30-hevc-v3-pal-25p-140m/console.log` | 有 general=1 等原 video getter，且上述 Avbbc 接收线程存在 | 没有 capture raw 输入，没有 `dest=8055001f`／`8057060a` 发送日志；验收的是菜单 |

这些负结果是**所查日志中没有该证据**，不是函数不可达或原产品不支持的证明。`App callback returned`／邮箱被删除仅说明提交入口返回，不能提升为 AP 选择了录像序列。

分派责任应明确分开：

1. **输入端**：`fx30-input.c:95`、`:179` 的 allow-list 和 `fx30_input_submit()`；未知 movie REC raw 会被 `-EINVAL` 拒绝。当前没有证明这两个 capture raw 等同 movie REC。
2. **原 AP／MPR 层**：原 MPR codec 的已知目的为 `8055001f`，该 SID 有原 `InfraAvbbcIf` 接收线程。`menu-observe.c` 未实现对该 SID 的 movie 编码分派，尾部通常转原 `real_send_msg()`。本轮未闭合它的 **record-start 数字 command、request body、response body**，不可将 EncOpen/AVSC start 当成它。
3. **CP public 域**：`90030001`／`90040193` 等没有本地分支时，继续原 OSAL。按 [IPC 原件审计](ipc-routing-audit.md)，缺 PCIe public handler 的异步路径会打印 `No snd_msg registered. Skip snd...` 并 **返回 0，未消费消息**；不是一个真实 CP 的业务拒绝。当前模块清单没有这条 CP link。
4. **未接入的有限 imaging model**：若未来编入并调用 `full_imaging_dispatch()`，不支持的 capture command 返回 `-1021`、不接管请求；但这不是当前默认 VM 实际发生的拒绝者。

因此主线应保留 movie record-start 的 **opcode／完整 source／两端长度／实际 send 返回与 receiver 消费** 为明确缺口。当前已知 wire 列在下一节，未知处不补零猜测。

## 3. 已知命令及缺失消费者

下表 Camera opcode 使用 `0x` 十六进制；与 Dataflow MID／command namespace 不混用。原件 wire 事实引用已有 FX30 审计，本轮独立核当前接线。

| 操作 | source → destination | request／response | 当前实现与缺口 |
|---|---|---|---|
| HDMI audio format | 原动态 AP source → `92840747` | `200d:032d` **10B** → `200d:132d` **12B**；response metadata source=`92840747`，回原 source | `fx30_startup_adf_reply()` 校验 header、保存单字节 format、发送成功后提交 state；与录像帧、PCM ready、编码均无关 |
| release inhibit setter | 原 `80020002` → `90040193`（当前旧函数实际取请求 source 回包） | Camera `403d` **16B** → **12B** `{type1,cmd403d,token,status=f000}` | 当前编入的 `cp_release_service()` 接受 `size>=16`、type5/403d，直接回复；没有有限 model 的 reason/inhibit/capture 状态维护。**不能复用为 capture ready/gate** |
| 有限 imaging control（未编入） | `80020002` → `90040193` | `403d` 16→12B、`4040` 12→16B；`4037` 16B 无 AP reply | `imaging-device.c` 保存状态、reply lease/free，但非当前生产路径；保留 power-on inhibit，capture begin 仅管 active flag，不产帧 |
| still lock／start／end | `80020002` → `90040193` | `4036/4038/4039` **16B**；`4038/39` token +4、selector +8、原参数 +12 | 当前 observer 没有业务消费者；有限 model 即使接线也拒绝。不可把 403d completion 扩成这些请求的万能 ACK |
| drive | `80020002` → `90030001` | `4008` **16B**，mode +8、submode +9、第三参数 +12 | 无帧调度消费；原菜单 getter 改变不证明此参数已控制曝光 |
| CP 内部 capture controls | `90040193` → `90030001` | `300c/300d` 各 **24B** | 当前无 capture internal owner；已有 focus-control intent 也不消费 capture 帧 |
| 普通 still 通知 | `90030001` → `80020002` | `1017` **36B** data-entry；`1007` **16B** count；`1006` 完整 wire／嵌套描述符仍未知；`1000` 长度未闭合 | 当前无 producer。前两条不得代替帧或编码；1006 不得用零填充构造。完整 still 记录边界见 pipeline 审计 |
| MPR movie EncOpen | `80c70047` → **`8055001f`** | `PayloadMpr` 外层 **48B**；已知 `0210/command0` 单路 EncOpen 复制 `count×0x98`B，另有 command5 多路 ABI；**不能把 0x98 当整个 OSAL 包长** | AP receiver 存在；FX30 功能编码 adapter、实际 source frame／ES/PI consumer 未接入；完整 response／record-start command 不在本轮闭合 |
| AP AVSC start（独立于 MPR movie） | 原 BBSub 动态 queue → `8057060a`（MCODEC_2） | `2003:0201` **48B** → receiver 接受 `2003:8201/subtype3` **48B**；status +0x1c | [BB 审计](bb-ready-audit.md) 已固定 promise 武装／消费；当前没有该工作消费者，raw CP producer source/flags 未完全恢复。不得用 ready 解除菜单或录像等待 |
| HEIF edit／movie-to-still 编码 | 原动态 AP reply queue → `8057060a` | `2003:010e` **96B**；completion **32B**，unique ID +8、error +16、结果 +24；producer completion opcode/source 未完整闭合 | 不是普通 CMOS still／movie 帧生产路径；不能拿它的完成包充当 movie 成片 |
| movie record-start／frame／stop／drain | **待核具体原 AP→MPR→Avbbc 边界** | **record-start 数字 command 和响应长度未知，不能从 `0210/0` 或 `8201` 推定** | 源码没有功能 capture profile 或对应 adapter；已有探针日志未出现这项实际工作。此未知应交给主线原 AP/avcam 调查闭合 |

## 4. DMM 与 owner flow：已有的真实消费和未实现的像素租约

`guest/ui/dmm-service.[ch]` 已编入，`menu-observe.c:4280` 的 `dmm_send()` 接在 SID `9061003c`，op `20..23`，request 至少 40B、reply **40B**、response metadata source=`9061003c`，回原 request source。此模型只允许 unit `63a`／`70817`，8 个 slot 维护 generation、allocated、open_count，映射实际本机 guest backing。**这两个 unit 的显示／声音用途已有实现，不能泛化成 CMOS/codec buffer 分配。** 本轮不重做容量／资源预算。

另一个 `dmm-unit-config.c` 接在 SID `8102021f`：op **`18`**、unit `50b58`、request/reply **40B**，reply=`8018`，token 从 request+20 复制到 reply+6，配置大小写 reply+16。它校验 FX30 `/cp/DmmCfg.bin`，维护 reply lease／原 AP free；日志明确 `allocated_bytes=0 pixels_consumed=0`。这是一项容量查询，不是映射有效视频内存。

当前 owner-flow 能复用的部分：

- **HDMI format**：先在副本更新 → 分配 12B reply → 设置 metadata source → send 成功 → 提交 state → 释放原 request；send 失败释放本方 reply、保留原 request。此处没有统一“ready”。
- **DMM allocation**：wrapper 保存 slot state，产生 40B reply，发送失败回滚 slot state并释放本方 reply；成功后释放原 request。现有声音 copy/slice 会检查 handle、open_count 和实际字节；没有 CMOS frame token、codec 正在读取计数或视频 drain。
- **RM／Fsys**：`rm-file-device.c` 有单 owner PID、独立 regular-file backing 身份校验、请求队列、reply lease 及原 AP free 记录；不能绕过它直接造一个成片。既有日志行 2328 显式 `original_cp_task=0`，行 2347 等证明原 AP 已 free RM reply。
- **原 MPR 输出**：应继续让原 MPR/Fsys 创建路径、数据库、容器、索引并回报失败。`file-media-config.c` 选择原 file backend，并提供原 Fsys Mount/Open/Write/Flush 观察；它本身不编码、不生产帧。当前普通 `Fsys_Write` 还仅记录错误／短写，不能仅凭缺日志判断没有写入；它未拦截 still 的 `Fsys_WriteDirectFileAsyncV2`。

**未实现的视频 owner-flow** 至少应把同一 transaction 的原 command/source/raw bytes／关联 ID，与实际帧 generation、有效 backing、编码消费、ES/PI 区域和原 MPR 输出联系起来：

```text
原 AP 触发并进入原录制序列
  → 原请求由明确功能 owner 接管（失败仍由原 caller 持有）
  → virtual CMOS 实际填充保留帧，产生不可混用的 frame generation/token
  → 编码 model 验证并消费该帧，写入原 FX30 ES/PI backing
  → 原 Avbbc/MPR 接收对应业务完成并实际读取输出
  → 原 MPR/Fsys 写独立虚拟卡、stop 后 drain／flush／close
  → 确认 consumer 已释放后回收 frame／ES/PI／message leases
  → 从该卡读回原文件并独立解码，关联到原帧和请求
```

必须处理重复／过期 completion、队列背压、短写、编码失败、stop/CANCEL 以及失败后的 owner 保全。只发送 completion、伪 ready、修改 promise、主机录屏、host 独立生成媒体再复制到卡，均不能闭合这条链。

## 5. 可以直接复用的代码与本次有界实现判断

| 已存在组件 | 可复用内容 | 实际接线边界 |
|---|---|---|
| `fx30-input.c` | 原 callback 捕获、32B 输入结构、成对按下／释放、单 mailbox | movie REC raw／原动作选择还需 FX30 证据；默认 stage 未启用 capture probe |
| `fx30-startup-service.[ch]` | 精确 10→12B 配置与发送后提交模式 | 仅 HDMI audio format，不是 imaging startup service |
| `dmm-service.[ch]`／`dmm-unit-config.c` | 已有单位的真实 backing、handle／open_count、容量查询及回复生命周期 | video frame/codec allocator、frame lease 与 consumer 连接尚缺 |
| `rm-file-device.c`／`file-media-config.c` | 当前原 AP 已消费的 RM 状态、file backend、Fsys 路径及 flush/owner 机制 | 当前每次 session 复制空卡到 `/image_mmca`；本轮未核 host 导出整卡或录像文件的持久化链 |
| `device-models/cmos-source.[ch]` | 既有 source 的 init、frame_bytes、fill、stats 软件接口 | **未在 build-ui.sh 编译；全 guest/ui 无外部调用者**。能填 host/guest 内存不等于原 AP 消费 |
| `device-models/imaging-device.[ch]` | 原有限控制包校验、状态与 reply lease 结构 | **未编入／未调用**；不能与旧 cp_release 双 owner 同时挂接。capture_begin 没有生产帧的能力 |
| 原 `libInfraAvbbc.so`／MPR／Fsys | 已启动的原 AP 服务、原库 API 和实际 RM 挂载 | 下游硬件工作、FX30 专用 frame→codec adapter 未接；原 raw avcam 未执行 |

`tools/build-ui.sh:12` 的源集合没有 `imaging-device`、`cmos-source`、`functional-camera-bridge`、`functional-mpr-codec` 或 `functional-jpeg-codec`。当前 built `runtime/analysis/ui/menu-observe.so` 与清单同为 SHA `780c5716e1c16ea273a21dd4a749692d70bfd4f2789a6fe78906c3b23a38f779`；`readelf -Ws` 可见 `fx30_startup_adf_reply/dmm_service_reply/fx30_input_submit/native_rm_file_start`，未见 `full_imaging_dispatch/cmos_source/fcam_bridge/functional_mpr/functional_jpeg`。这补强了“目录内有代码但当前无消费者”的结论。

**本次有界工作不能把“原模式＋几条表项修改”交付成已完成 Open Gate 录像。** 运行层缺口与是否有 3:2 tuple 是独立的：当前连一个已经验收的普通 movie→virtual CMOS→编码→MPR 文件基线也没有。功能模拟授权允许主线新增明确的功能 profile，但仍需实际接入上述原 movie 请求、帧／编码／输出 owner，并通过原 VM 综合验收；不能从本只读调查估计为立即可成片。

可以有界推进的下一个实现验收点是：先固定 FX30 原 REC 输入和实际录制请求（数字 command、source、长度、返回／消费），再选择原 AP 侧 `8055001f` 后的明确软件功能 counterpart，落实 frame 和 ES/PI 的实际消费。此选择不要求完整执行 CP／avcam RTOS，但任何功能协议都要明确标注为软件模型，不提升成 Sony 物理 ASIC 格式／能力。sensor、codec 表和资源结论以并行调查为准。

## 6. Evidence → Finding → Path 与只读复核

| Evidence／source_ref | Finding（`severity=n/a_re`） | 状态／confidence／Path |
|---|---|---|
| E1：QEMU runner、import init、session module／stage 脚本 | F1：仅 AP 启动；raw CP／avcam 无执行接线 | source 已核／高；P1 AP kernel→guest session→原 AP 服务 |
| E2：`build-ui.sh`、observer dispatch、built ELF symbols；built SHA 见上 | F2：有限 imaging／CMOS 在目录中，但没有编译／调用；旧 403d reply 实际启用 | source＋artifact 已核／高；P1 的功能 owner 接线缺口 |
| E3：既有 `20261104-033830-.../console.log:1434/1487/1488/1789`；日志 content_hash=`n/a`，本轮只读摘取 | F3：原 AP `libInfraAvbbc`、8055001f receiver 在运行；没有据此证明 raw avcam | preserved VM evidence／高；P2 MPR→原 AP receiver，停止于硬件消费前 |
| E4：上述两份 shutter 日志的原 callback 返回与全文件限定筛选；content_hash=`n/a` | F4：只证明 capture raw 提交；原 movie record-start 实际处理／拒绝未定位 | 否定证据保留／高；P3 输入→原录制序列仍未闭合 |
| E5：DMM、RM、file-media、startup 源；E3 日志的 RM free | F5：已有控制／配置／文件后端可复用，但不存在帧→编码→原文件 ownerflow | source＋preserved VM evidence／高；P4 必须新增实际数据链 |
| E6：pipeline／BB／codec 原件报告，链接见正文；本轮未重做原件逆向 | F6：已知命令属于不同 ABI；movie record-start command／response 不可猜测 | 引用静态证据／中高；P2/P4 的待接原协议 |

Timeline：读取指定 pipeline audit 和 startup service → 定点核 observer／DMM → 核 QEMU loader、guest module 和 staging → 发现 imaging/CMOS 未编入并核 built 符号 → 读取既有 Avbbc／shutter 日志 → 核 staged profile 摘要 → 单文件报告。没有新增 VM／媒体／模型运行结果。

从项目顶层可做以下只读复核（日志是被忽略的本机证据，公开 checkout 未必包含）：

```sh
rg -n 'files=|imaging-device|cmos-source|functional' final/fx30-qemu/tools/build-ui.sh
rg -n 'full_imaging_dispatch|cmos_source_(init|fill)' final/fx30-qemu/guest/ui --glob '*.c' --glob '*.h'
readelf -Ws final/fx30-qemu/runtime/analysis/ui/menu-observe.so | rg 'fx30_startup_adf_reply|dmm_service_reply|full_imaging_dispatch|cmos_source|fcam_bridge|native_rm_file_start'
rg -n 'Guest\(|FX30_CAPTURE_INPUT_PROBE|MENU_BB_READY_INJECT|MENU_PIPELINE_VIRT|bootin.elf' final/fx30-qemu/tools/run-ui.py final/fx30-qemu/tools/stage-ui.py
rg -n 'LOADED libInfraAvbbc|RESOLVED InfraAvbbc|queue=0x8055001f|original_cp_task=0' final/fx30-qemu/runtime/analysis/menu-runs/20261104-033830-fx30-hevc-v3-pal-25p-140m/console.log
rg -n 'FX30_INPUT_CALLBACK_RETURNED.*raw=0x(a7|1f1)|dest=0x8055001f|dest=0x8057060a|code=0x403[689]' final/fx30-qemu/runtime/analysis/menu-runs/20261103-120647-fx30-shutter-hold/console.log
```

检查仅含定点源码／符号、manifest 对照、保留日志筛选。未运行模型自测／完整构建／VM，未核最新源变动后行为；未恢复原 movie record-start 的数字 ABI、FX30 frame/ES/PI 完整 ownerflow 或最终文件解码。不把已有菜单、RM 状态和配置成功写作成像成功。
