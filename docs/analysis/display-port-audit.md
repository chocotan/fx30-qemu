# ILME-FX30 6.01 显示移植静态审计

本次可确认：FX30 保留了 A7C2 显示路径的主要动态接口，原软件 GPE、LZ77 解码和 headless OSD 消费状态机可以继续作为移植基础。不能直接加载 A7C2 observer：代码地址、GOT/vtable 地址均有变化，且 FX30 FrameBuffer 的内嵌记录、on/off 指针与锁字段相对 A7C2 提前了 8 字节。已交付 [fx30_obj_layout.json](../../tools/fx30_obj_layout.json)，包含 **21 个经过静态定位的 libObj 地址对应关系**，适合主会话替换 `guest/ui/` 中的相关常量。

**验收状态：仅完成静态调查。没有启动 VM、没有编译/运行本次移植、没有拍摄页/菜单真实截图，没有提交或推送。** 地址和 ABI 证据不能替代原 AP 实际出图；整体显示恢复仍未验收。

## 范围与样本

Scope：用户授权本机有界静态调查，输入为 `scratch/fx30-qemu-work/usr/lib/` 下的 FX30 6.01 原库及现有 A7C2 显示源码；只写本报告和地址 JSON。没有修改原库，没有设备/网络交互。报告采用普通固件逆向结构（flavor=null）。

地址全部为 **ELF 虚拟地址 VA**，运行时须加对应库的 load bias。不要当作文件偏移。FX30 libObj 的第二个 LOAD 从文件 `0x240aa8` 映射至 VA `0x250aa8`；appFw 第二个 LOAD 从文件 `0x3d13d38` 映射至 VA `0x3d23d38`。这两处相差 `0x10000`，GOT/vtable 尤其容易混用。

| 文件 | 字节数 | SHA256 |
|---|---:|---|
| FX30 libObj.so | 2876600 | `b8c1cd83c697bc849534f11cd96a898ce2fc72b4b16256de155c07b307a455c6` |
| FX30 appFw.so | 79032104 | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| FX30 libgpe.so | 106480 | `f0fb3f7b3d920b9da60c40061f14610e4835ca2f4624562c13445d7cf1042b43` |
| A7C2 对照 libObj.so | 2997608 | `c0897d72a40bf0a161fa7f89e9a34eef4d19e0506c7817a5c11a6f53897cdbbc` |
| A7C2 对照 appFw.so | 99960744 | `2ea02f7ecbc5bb917316fe8ef4ce5ffd87eb66efaae78ba2ce11420552df539b` |
| A7C2 对照 libgpe.so | 106520 | `80fc6236379933f80c2689aa002e0cf39483da8d45e876705d2a427cd1a2a7d1` |

A7C2 二进制对照来自 `final/a7c2-qemu/runtime/analysis/menu-root/usr/lib/`。调查比较了 [a7c2-qemu 源码](../../../a7c2-qemu/runtime/analysis/menu-observe.c) 与 [权威源码](../../../a7c2-re/report/2026-10-17-qemu-native-camera/runtime/analysis/menu-observe.c)：`headless-osd.c/.h`、`gpe-raster.c`、`gpe-sprite.c`、`headless-osd-export.c`、`ramfb-viewer.c` 相同；两份 menu-observe 的差异涉及 pin peer 观测与接收 hook，不改变本报告调查的显示地址。调查中主会话另从 A7C2 commit `c0e7e72` 提取较小 observer 至 [guest/ui](../../guest/ui/)；本报告没有修改该目录，也没有把其正在变化的行号当作稳定证据。

工具为本机 `/usr/bin/aarch64-linux-gnu-readelf`、`/usr/bin/aarch64-linux-gnu-objdump`、Python/pyelftools。没有全量反汇编 appFw；appFw 只读取 ELF 元数据、动态符号和重定位。

## 核心 hook 核对

下表将已导出的接口与内部定位分开。`D` 表示动态定义；`I` 表示 libObj/appFw 中为 UND 导入；`S` 表示由 RTTI、重定位或定向反汇编定位的内部实现，**不是可直接 dlsym 的动态导出**。函数名相同确认了接口入口，未公开结构仍以后文指令证据为准。

### UI 与 bitmap 接口

| # | 精确动态符号或内部入口 | FX30 所属库与 VA | A7C2 VA | 判定 |
|---|---|---|---|---|
| 1 | `Application_System_Init` | appFw `0x16ef760`，264 B | `0x1796918` | D；替换计算 appfw_base 的锚点 |
| 2 | `uxengine_init2` | libObj `0x15b19c`，252 B | `0x160e04` | D；appFw 通过 GOT 导入 |
| 3 | `uxengine_init` | libObj `0x15b198`，4 B | `0x160e00` | D；不能与 init2 混用 |
| 4 | `_ZN2ux6wgtsys12WidgetSystem10notifyDrawEv` | libObj `0x177204`，132 B | `0x17da9c` | D |
| 5 | `_ZN2ux6gfxeng14GraphicsEngine15drawFramebufferEv` | libObj `0x16ea20`，212 B | `0x174dbc` | D；headless base 锚点 |
| 6 | `_ZN2ux6wgtsys12WidgetSystem15sys_getInstanceEv` | libObj `0x1749c0` | `0x17b1f4` | D |
| 7 | `_ZN2ux6gfxeng14GraphicsEngine15sys_getInstanceEv` | libObj `0x16d7a0` | `0x173a50` | D |
| 8 | `GRM_screenGetOnBitmap` | libObj `0xf3784`，44 B | `0xf8e94` | D；OSD observer base 锚点 |
| 9 | `GRM_bitmapGetSize` | libObj `0xfb52c` | `0x100c3c` | D；capture size API |
| 10 | `GRM_bitmapGetPhysicalAddress` | libObj `0xfb5a0` | `0x100cb0` | D |
| 11 | `GRM_bitmapReadLockBits` | libObj `0xfb5c8` | `0x100cd8` | D |
| 12 | `GRM_bitmapReadUnlockBits` | libObj `0xfb5dc` | `0x100cec` | D |
| 13 | `GRM_bitmapRelease` | libObj `0xfb62c` | `0x100d3c` | D |
| 14 | `GRM_bitmapGetRowPixelCount` | libObj `0xfb79c` | `0x100eac` | D |
| 15 | AddRef 包装入口，位于上述 Release 前 20 B | libObj `0xfb618` | `0x100d28` | S；同形包装调用内部 `0xeee80`，不能假设存在 `GRM_bitmapAddRef` 导出 |
| 16 | `Lz77Decoder::decodeImpl()` | libObj `0x154c50` | `0x15a8b8` | S；由 LZ77 RTTI/vtable 及 `/dev/ldec` 代码确认 |
| 17 | `stella::MemoryStream` 的 `vptr+0x58` getter | libObj `0x12e300` | `0x133cc8` | S；8 B 与 A7C2 完全一致 |
| 18 | image write-lock 包装 | libObj `0x12b420` | `0x130de8` | S；24 B 完全一致 |
| 19 | image write-unlock 包装 | libObj `0x12b438` | `0x130e00` | S；12 B 完全一致 |
| 20 | observer 所称 `grm_fin` 内部入口 | libObj `0xfefbc` | `0x104404` | S；首 16 B 一致，定向反汇编确认为 teardown 路径 |

`create_screen` **不在 FX30 appFw 动态符号表**；`ExternalOSDIF` 的成员方法也不在这三个目标库的动态定义表。不能用“没有动态导出”推论其实现不存在。A7C2 的 `create_screen=0x17cdb00`、view vtable slot `0x58dbf38` 均不适用于 FX30，本次依主线选择跳过 appFw 固定地址探针，**没有定位 FX30 create_screen/vtable**。保留原 AP 自己创建页面的流程，不能将跳过 sentinel 解释为页面已创建。

### GPE 与 dataflow hook

| # | 精确符号 | FX30 VA | FX30 GOT 槽 | 判定 |
|---|---|---|---|---|
| 21 | `_ZN5mpgpe13GpermFillRectENS_3GpeENS_7IntCoreEPjRKNS_13FillRectParamE` | libgpe `0xa430` | libObj `0x2632e8` | D/I；保留原 Gperm 排队入口 |
| 22 | `_ZN5mpgpe12GpermBitBlitENS_3GpeENS_7IntCoreEPjRKNS_12BitBlitParamE` | libgpe `0xa514` | libObj `0x263180` | D/I |
| 23 | `_ZNK5mpgpe5Gperm4InitEv` | libgpe `0x9ae8` | libgpe `0x29520` | D；软件 backend 初始化 hook |
| 24 | `_ZN5mpgpe14InitializeDrawENS_3GpeE` | libgpe `0xc1d0` | libgpe `0x29650` | D；替代硬件 FIFO 初始化 |
| 25 | `_ZN5mpgpe8FillRectENS_3GpeENS_7IntCoreEjjRKNS_13FillRectParamE` | libgpe `0xc30c` | libgpe `0x29660` | D；worker 内 CPU fill |
| 26 | `_ZN5mpgpe7BitBlitENS_3GpeENS_7IntCoreEjjRKNS_12BitBlitParamE` | libgpe `0xcf2c` | libgpe `0x29158` | D；worker 内 CPU copy/sprite |
| 27 | `_ZN5mpgpe5FlushENS_3GpeENS_7IntCoreEjjRKNS_10FlushParamE` | libgpe `0xc760` | libgpe `0x29108` | D；顺序完成与原回调 |
| 28 | `_ZN5mpgpe7message12SendDrawCompEjPKvm` | libgpe `0xd888` | libgpe `0x29470` | D；原完成消息接口 |
| 29 | `_ZN27C_DataflowInfra_StdData_OSD25SetEntry_OsdImageSizeInfoEP34C_DataflowInfra_Entry_OsdImageSize` | dataflowInfraFramework `0x352e8` | libObj `0x263c20` | libObj 为 I；实际 provider 为原 dataflowInfraFramework.so |
| 30 | `_ZN16DataflowInfraPin4SendEjjj` | dataflowInfraFramework `0x33114` | libObj `0x264420` | libObj 为 I；保留原 pin send |

另有 `_ZN16DataflowInfraPin4SendEjjjmj` 重载（provider `0x33308`），不能误用它代替 observer 的 `Ejjj` 签名。libgpe 的 `GetLogicalAddress` 是 UND，FX30 libObj 导出地址为 `0x101e38`；因此必须保留 libObj 全局可见性。

软件 GPE 的五个 GOT 写入位置与 A7C2 对照为：

| 含义 | A7C2 libgpe GOT | FX30 libgpe GOT |
|---|---|---|
| InitializeDraw | `0x29670` | `0x29650` |
| FillRect worker | `0x29680` | `0x29660` |
| BitBlit worker | `0x29160` | `0x29158` |
| Gperm::Init | `0x29540` | `0x29520` |
| Flush worker | `0x29110` | `0x29108` |

不能保留 `real_gpe_fill-0xa758`：FX30 应减 `0xa430`，或用 `dladdr`/ELF 元数据取得 base。Gperm API 的结构长度有直接指令证据：`0xa4bc` 令 memcpy 长度为 `0x38`（FillRect），`0xa5b8` 为 `0x90`（BitBlit）；Fill worker `0xc6dc` 使用 callback-info `param+0x28`，Flush worker `0xc7b8` 使用 `param+8`。`Gperm::Main` 在 `0x9c2c/0x9c60/0x9cb4` 通过 PLT 调用 FillRect/BitBlit/Flush，故替换 worker GOT 能保留原队列、序号和执行次序。

这支持复用现有软件实现的结构子集。RGBA4444、straight alpha、source-over 和 nearest stretch 仍是显式软件功能模型，**没有证明 Sony 物理 GPE 的像素等价性**。原实现对非空 deferred BitBlit callback、未知格式/变换仍应拒绝；不能用无条件成功替代 CPU 写像素。

## libObj 内部地址与 FrameBuffer 结构

### 可供批量替换的 21 项地址

[JSON](../../tools/fx30_obj_layout.json) 是纯 `old_hex → FX30_hex` 对象，只含 libObj 地址，**不包含 appFw/libgpe 地址，也不包含对象字段偏移**。

| A7C2 | FX30 | 定位依据 |
|---|---|---|
| `0x2ebde0` | `0x2ce528` | manager getter `0xf2ac0` 读 GOT `0x262a48`，RELATIVE addend=`0x2ce528` |
| `0x2ebe68` | `0x2ce5b0` | VDT submit `0xfab04..0xfab10`：ADRP `0x2ce000` + LDR `0x5b0` |
| `0x100224` | `0xfab14` | 上述 osal_wai_sem_tmo 的返回地址 |
| `0x1027ac` | `0xfd364` | Semaphore::lock 的 osal_wai_sem_tmo 返回地址 |
| `0x26d210` | `0x252670` | `N3grm3bmp10BitmapImplE` 的 RTTI/vtable 链 |
| `0x104404` | `0xfefbc` | fin 首 16 B 唯一匹配，且后续销毁 manager/资源 |
| `0x104414` | `0xfefcc` | fin 的 +16 续跳地址 |
| `0x100d28` | `0xfb618` | AddRef 包装；与 Release 邻接关系及调用形状 |
| `0x100cd8` | `0xfb5c8` | 动态导出 GRM_bitmapReadLockBits |
| `0x100cec` | `0xfb5dc` | 动态导出 GRM_bitmapReadUnlockBits |
| `0x100d3c` | `0xfb62c` | 动态导出 GRM_bitmapRelease |
| `0x100cb0` | `0xfb5a0` | 动态导出 GRM_bitmapGetPhysicalAddress |
| `0x100eac` | `0xfb79c` | 动态导出 GRM_bitmapGetRowPixelCount |
| `0x100c3c` | `0xfb52c` | 动态导出 GRM_bitmapGetSize |
| `0x15a8b8` | `0x154c50` | Lz77Decoder RTTI + decode vtable 槽 |
| `0x277900` | `0x25ccc0` | decode 槽 RELATIVE addend=`0x154c50` |
| `0x133cc8` | `0x12e300` | MemoryStream RTTI，vptr `0x2587e8` 的 +0x58 槽，8 B 一致 |
| `0x130de8` | `0x12b420` | LZ 原函数 call target；24 B 一致 |
| `0x130e00` | `0x12b438` | LZ 原函数 call target；12 B 一致 |
| `0x174dbc` | `0x16ea20` | drawFramebuffer 动态导出 |
| `0xf8e94` | `0xf3784` | GRM_screenGetOnBitmap 动态导出 |

fin 的四条可搬移指令仍为 `a9bd7bfd 52880000 910003fd a90153f3`，即 `stp x29,x30,[sp,#-48]!; mov w0,#0x4000; mov x29,sp; stp x19,x20,[sp,#16]`。原 trampoline 可复用，但入口/续跳地址都必须替换，并保留字节核验、cache flush 和 worker join。

### 必须单独修改的字段

FX30 `0xf2b88` 分配 FrameBuffer 大小 `0x98`。`0xf3424` 构造函数在 `this+0x78`、`this+0x88` 构造两个 semaphore；`0xfd2ac` 将 SID 写在 semaphore 对象 `+8`。`0xf31ac..0xf31c4` 明确把两个 on/off 记录指针初始化为 `this+0x18/0x38`，存入 `this+0x60/0x68`。因此下面的字段变化具有指令证据，不能只依赖库地址替换：

| 对象/字段 | A7C2 observer 读取 | FX30 读取 |
|---|---|---|
| manager 中 FrameBuffer 指针 | `manager+8` | `manager+8` |
| 当前 width/height/format | `fb+8/+10/+12` | 同左 |
| on/off 指针槽 | `fb+0x68/+0x70` | `fb+0x60/+0x68` |
| 两个内嵌记录的 identity 候选 | `fb+0x20/+0x40` | `fb+0x18/+0x38` |
| 记录内 bitmap/id/physical | `on+0/+0x10/+0x18` | 同左 |
| 第一把 semaphore 的 SID | `fb+0x88` | `fb+0x80` |
| capture 所需排他 semaphore 的 SID | `fb+0x98` | `fb+0x90` |
| dirty 标志（诊断） | `fb+0x78` | `fb+0x58` |

`0xf3370/0xf337c` 分别从 `[fb+0x60]` 的 `+0/+0x10` 取 on bitmap/ID；`0xf33f4..0xf33f8` 成对交换 `fb+0x60/+0x68`。record 中 physical 的写入在 `0xf3198..0xf31a0`，即 record `+0x18`。

至少修改 `headless-osd.c` 的 `identity()`、`hosd_capture_frame()` 及 observer 中 `record_frame_buffers()`、`record_frame_sync()` 的对应字段。不要对整个 `guest/ui/` 全局把 `0x98→0x90` 或 `0x68→0x60`，这些小常量还可能表示无关对象/指令参数。

原 capture 的安全顺序可保留：FrameBuffer 排他 semaphore → identity/vptr → AddRef → bitmap ReadLock → raster mutex → 验 geometry/physical/size → 拷贝真实像素 → 按逆序释放。FX30 的 `640×480`、format=1、row=640 与 physical 范围尚未通过运行观察确认，原检查应保留，失败时不能 ACK。

### LZ77 描述符与输出 API

`N2ux4core11Lz77DecoderE` 的 FX30 RTTI=`0x25cc80`，vptr=`0x25cca8`，decode slot=`0x25ccc0`，addend=`0x154c50`。`N6stella12MemoryStreamE` 的 vptr=`0x2587e8`，getter slot=`0x258840`，addend=`0x12e300`。

FX30 `decodeImpl` 仍从 object `+8` 取 stream、`+0x10` 取 image；`0x154d2c` 读 format `+0x18`，`0x154da0/0x154da8` 读 width/height `+0x1c/+0x1e`，`0x154dbc` 读 input length `+0x20`。stream virtual getter 仍是 `vptr+0x58`，getter 两条指令为 `ldr x0,[x0,#16]; ret`。输出 write-lock `0x12b420` 传 mode=2、timeout=0，然后跳 image vtable `+0x48`；unlock `0x12b438` 跳 vtable `+0x50`。这些结构可沿用现有 `software_lz_decode()`。

将 decoder 槽的 mprotect 页从 `0x277000` 改为包含 `0x25ccc0` 的 `0x25c000`。仅替换 slot 和 expected target、漏改保护页，会使 hook 安装失败。`QEMU_SOFTWARE_LZ77` 只决定 wrapper 内是否运行软件 decoder；wrapper 本身由 `MENU_OSD_OBSERVE` 的安装路径挂入。

## ExternalOSDIF / LIRO 最小消费路径

`N3grm13ExternalOSDIFE` 名字在 FX30 libObj VA `0x1df4c0`，RTTI=`0x2527f8`，vptr=`0x252af0`。下列内部方法名由各分支传给 assert 的原始签名字符串确认，不属于动态导出：

| # | 内部方法 | FX30 VA | 内容证据 |
|---|---|---|---|
| 31 | `grm::ExternalOSDIF::handleExternalMsg(void*)` | `0xf22f8` | 比较 `0x6003/0x6005`，字符串 `0x1dfec8` |
| 32 | `grm::ExternalOSDIF::handleGRMProxyMsg(void*)` | `0xf2578` | 处理 proxy 类型 1，字符串 `0x1dff00` |
| 33 | `grm::ExternalOSDIF::handleInternalMsg(void*)` | `0xf27e0` | 分流内部类型 1/2，字符串 `0x1dff38` |
| 34 | `grm::ExternalOSDIF::handleMsg(DataflowInfraMsg*)` | `0xf2828` | `0xf2918` 指向签名字符串 `0x1dff70`；从 source ID 分发三个上述 handler |

`0xf2944` 是 vtable 中的接收循环入口，调用 `DataflowInfraReceiver::ReceiveASync`，再于 `0xf2a28` 调用 `0xf2828`。不能把这个无 message 参数的接收循环当作 `handleMsg(this, message)` 调用。两者在收尾复核时已作区分。

AP descriptor 提交实现在 `0xf2640`。关键指令为：

- `0xf2660` 准备 12 B；`0xf2694` 写 `0x1003` 到 fix 的 `+8`，通过 `0xf25fc` 送 `0x8280074d`。这是 headless 的 `0x1002` fix 与后继命令配对路径。
- `0xf26cc` 准备 36 B descriptor；其 `+8` 为 bitmap ID，`+0x10` 为 target，`+0x14/+0x16` 为 width/height，`+0x18..+0x1e` 为矩形字段；`0xf2760..0xf2768` 发到 `0x8280084d`。
- 无新像素分支 `0xf2778` 将 fix 的后继改为 `0x1005`，`0xf27a4` 准备 8 B，`0xf27c8..0xf27d0` 发到 `0x8280084e`。
- constructors `0xf1d0c/0xf1d98/0xf1e24` 分别写 `0x1005/0x1002/0x1003`，source 为 `0x8288076c`；外部 ACK dispatcher `0xf22f8` 仍期望 `0x6003/0x6005`。

因此最小 callflow（P1）为：原 AP/UX → 原 Gperm 队列 → 软件 Fill/Blit/Flush 真正修改 bitmap → 原 FrameBuffer 交换 → 原 ExternalOSDIF 的 fix/descriptor/update → 现有 headless 单消费者 → 持锁复制实际 bitmap、校验并持久化 HOSDAP02 → 发送原 ACK → 导出/ramfb 消费。

现有 `headless-osd.c` 只在完成原 envelope 配对、捕获像素、保存并读回校验后 ACK；metadata-only 更新复用上次验证像素并保留 pixel_source_seq。继续保留这一行为。**不能**用 tap 自动回复 display SID、空 ACK 或独立生成图片替代该链。

本次没有证明 FX30 GUI 侧 80/96/16 B metadata 的所有生产者布局，也没有验证实际会选择上述传统 AP descriptor 分支还是另一 dataflow 分支。遇到未支持 envelope 应保留原错误和失败证据，不能扩大成功判定。

Linux `liro.ko` 与 headless 不能同时消费同一队列。现有 `hosd_claim()` 会检查 `/proc/modules` 中没有 `liro`，检查 `0x8280074d/0x8280084d/0x8280084e` 无其他 client，并创建每次启动独占 claim。继续使用该路径；`device-models/liro-observe.c` 仅是原启动参数观察器，**不是**显示消费者或 LIRO 替代驱动。本次未分析或承诺移植完整 LIRO/CP/panel。

## 必要环境与最小依赖

### 环境/装载条件

以下是在 **已完成地址和结构替换之后** 的 guest 环境约定，不是本次运行记录：

```sh
export QEMU_SOFTWARE_GPE=1
export QEMU_GPE_RGBA4444=1
export MENU_HEADLESS_OSD=1
export MENU_OSD_OBSERVE=1
export QEMU_SOFTWARE_LZ77=1
export MENU_OBSERVE_DISABLE_UX2_HOOK=1
```

前两个变量在原源码中按“存在”开启，`MENU_HEADLESS_OSD` 则严格要求字符串 `1`。`MENU_OSD_OBSERVE=1` 同时装 OSD/resource/LZ hook，必须替换其 GOT 和 decode 保护页。最后一个变量用于禁用 A7C2 写死 `appfw+0x165fe30` 的 UX2 文本探针；若主线已经删除该探针，此开关无额外作用。

`MENU_FRAME_OBSERVE=1` 仅在 FX30 GOT 接线且清理旧诊断读取后再开。它是观测开关，headless 启动并不要求它。`MENU_UX_NOTIFY_DRAW` 依附 create_screen sentinel，不是最小必要条件。不要设置 `MENU_OBSERVE_SELFTEST`，否则真实显示逻辑会被关闭。

FX30 当前启动保留 `/etc/ld.so.preload` 的 `libMWF.so → libObj.so` 顺序。加入新 observer 时要保证它能拦到 app 的 dlopen/dlsym，并显式解析已经预加载的 libObj 导出。原 observer 只在拦截 `dlopen("libObj.so")` 时填 `real_draw_framebuffer` 等指针；**仅在系统 preload 中已有 libObj 并不保证这个 dlopen 回调会发生**。建议在 App init 绑定阶段从 libObj handle 或合适的全局 lookup 解析 draw/notify 并安装 OSD hook，仍在启动 worker 前解析完所有 API。保留原 loader 中清除 RTLD_DEEPBIND 的兼容逻辑。

headless 要求可用的 OSAL receive/size/source/free/allocate/set_source/send/stat API、pthread create/join/mutex、`/proc/self/mem`、允许目标保留内存映射的 `/dev/mem`、可写 guest 临时文件目录，以及三个目标队列的独占性。FX30 官方 kemco 确实保留 `0x410000000` 起始的工作空间，但**实际 bitmap 物理地址是否落入软件代码接受的 `[0x410000000,0x500000000)` 仍需运行读到 descriptor 后验证**。

### 最小复用组件

| 层 | 复用内容 | 必要依赖/边界 |
|---|---|---|
| observer 接线 | 主线已提取的 `guest/ui/menu-observe.c` | 保留原符号服务、调度/loader 兼容；只替换本报告定位的显示常量并跳过 appFw 固定探针 |
| CPU raster | `gpe-raster.c`, `gpe-sprite.c` | `gpe-copy.h`, `gpe-sprite.h`；mmap、真实 framebuffer、共同 raster mutex |
| 资源解压 | `sony-lz77.c/.h` 与 observer 的软件 LZ wrapper | 原 FX30 资源，stream/output 的真实对象；不能只让 `/dev/ldec` 返回成功 |
| AP 消费 | `headless-osd.c/.h` | 原 OSAL 队列、native bitmap lease API、原状态机和校验保存 |
| 无窗口证据导出 | `headless-osd-export.c` | libc + HOSDAP02 结构；只导出已经保存的原 AP 像素容器 |
| 实际窗口 | `ramfb-viewer.c` | HOSDAP02；fw_cfg MMIO `0x09020000`；专属 `0x41e100000` scanout 保留区；QEMU ramfb |

这里的“最小”指新增/移植显示路径。保留整个小 observer 时，其符号服务等仍有编译期引用，不能把 `--no-undefined` 构建误简化成只链接上述 6 个 `.c`。原完整 build-observers.sh 还有大量 imaging/media 模块；本任务没有要求把它们复制成 FX30 新实现。继续复用主线已提取的构建闭包即可。

运行库最少保留 FX30 原 `libMWF.so`、`libObj.so`、`libgpe.so`、`dataflowInfraFramework.so` 及其原依赖/OSAL。libObj 的 DT_NEEDED 直接含 `libpng.so.16`、`libInfraUsbCmn.so`、`libsencore.so`、`libUsbControl.so`、`libBackupManager.so`、`libInfraMediaCommon.so`、libgcc/libc；libgpe 还需要原 pthread/stdC++/m/dl/rt。不要借 A7C2 二进制满足这些 FX30 依赖。

资源继续用 FX30 `/usr/share/app/global.xdb`、`image_00/01/02_{32,43,169}.uxc`、`fontlist.dat` 和原字体；这些文件在提取树可见。中文字体另见官方 `/tmp/images/` 的两份 `.ltt`，沿用当前 guest 对其映射。`TEXTRM_FONT_LIST` 是 libObj 中可见的配置键，但本次没有静态确定所有启动分支给它的实际值，不能把猜测路径写成已验证条件。

`ramfb-viewer` 的 `reserved()` 仅接受内核 cmdline 中一次精确 token `memrsv=0x00500000@0x41e100000:uc` 或 `memrsv=0x00900000@0x41e100000:uc`。它自身不会创建保留区；FX30 Guest 已有 `-device ramfb` 只是显示设备配置，不能证明已配置 scanout 或有像素。无窗口阶段可先用现有 exporter 输出真实容器，再独立解码；窗口与 QMP screenshot 必须最终由这个相同像素来源供给。

## GOT 与旧探针的接入注意点

| FX30 写入对象 | 槽/页 | 接入要求 |
|---|---|---|
| appFw notifyDraw / drawFramebuffer | `0x47d0de0` / `0x47d1048` | 跨 `0x47d0000/0x47d1000` 两页，不能只 mprotect 第一页 |
| appFw uxengine_init2 | `0x47d1350` | 使用符号/GOT 路径；跳过 A7C2 固定 PLT 文本地址 |
| libObj OSD SetEntry / Pin::Send | `0x263c20` / `0x264420` | 跨 `0x263000/0x264000` 两页 |
| libObj wait / signal | `0x263198` / `0x264438` | 与上列同一双页范围 |
| libObj resource open / fopen | `0x263468` / `0x263f80` | 原 errno/返回值转发保持 |
| libObj LZ decode slot | `0x25ccc0`，expected `base+0x154c50` | 独立保护页 `0x25c000` |
| libgpe 五个 worker 槽 | 见前表 | 全部在 `0x29000` 一页；仍检查原指针/重定位 |

主线可继续用 pyelftools 从原 ELF 的 `R_AARCH64_JUMP_SLOT` 生成 GOT 表。上述页边界是 FX30 的实际结果，避免只替换地址而遗漏 mprotect 范围。

还需屏蔽或另行定位的旧读取包括 `record_frame_call()` 的 `appfw+0x5c1efe4/0x5c1efe0`，以及 `record_frame_sync()` 的 `libObj+0x2ec900` native table。后者 **本次未定位 FX30 对应地址**，不在 JSON。它们是诊断，不是出图依赖；即使 create_screen 等安装函数被禁用，draw wrapper 仍可能直接访问这些旧字段。不要用 `MENU_FRAME_OBSERVE` 误触这类残留读取。

## Evidence → Finding → Path

| Evidence | source_ref | 复现方法 | content_hash |
|---|---|---|---|
| E1 | 三个 FX30 原库 `.dynsym/.rela.plt` | `readelf --dyn-syms -W`、`readelf -rW`，按上表精确符号筛选 | 样本表 SHA256 |
| E2 | libObj manager、FrameBuffer、semaphore | objdump `0xf2ac0..0xf34d8`、`0xfd2ac..0xfd3a0`；核 `0x262a48` RELATIVE | libObj SHA256 |
| E3 | libObj bitmap/LZ RTTI + `.rela.dyn` | 比对类型名、vtable 方法槽；objdump `0x154c50`、`0x12e300`、`0x12b420` | libObj SHA256 |
| E4 | fin 包装/续跳 | 两个 libObj 首 16 B 比对，FX30 objdump `0xfefbc..0xff0e8` | 两个 libObj SHA256 |
| E5 | ExternalOSDIF | objdump `0xf1cd0..0xf29a0`；核消息构造、目标、长度、ACK dispatcher | libObj SHA256 |
| E6 | 原 Gperm 队列到 worker | objdump `0x9ba4..0x9d0c`、`0xa430..0xa5f0`、`0xc30c..0xc800` | libgpe SHA256 |
| E7 | A7C2 已有显示实现 | 上文源码链接；读取 hook 安装与 worker/capture/export 代码 | 对照菜单源码 `56c8158267f1281e5ee13f0a8f653d20f2189769d7f5df4c65efa08ff20ede1f` |

| Finding | severity | evidence_ids | confidence | location | status |
|---|---|---|---|---|---|
| F1：主接口存在，可复用既有显示逻辑 | n/a_re | E1,E3,E5,E6,E7 | 高：静态接口/指令 | 三原库及 guest/ui | 静态确认；运行待验 |
| F2：FrameBuffer 字段比旧 consumer 提前 8 B | n/a_re | E2,E7 | 高：初始化/交换/锁指令 | headless identity/capture | 必须改字段 |
| F3：LZ 描述符/输出包装仍兼容，需换入口/槽/页 | n/a_re | E3,E7 | 高：RTTI/字段/字节 | software_lz_decode / install_osd | 21 项映射已交付 |
| F4：旧 appFw/原生 table 诊断地址仍不可用 | n/a_re | E1,E7 | 高：源常量与新库范围 | frame diagnostics | 应禁用；create_screen 未定位 |
| F5：真实拍摄页、菜单及截图尚未验收 | n/a_re | 本次 scope | 确定 | 整体显示 | 未启动 VM、未提交 |

P1（path_type=callflow）：E1/E6 原 UI/Gperm → 软件 raster（实际写内存）→ E2 FrameBuffer swap → E5 AP fix/descriptor → E3 native bitmap lease → E7 headless 保存/校验/ACK → exporter 或 ramfb 独立消费。P2（path_type=solve）：替换 JSON 地址和有据字段 → 生成 FX30 GOT → 禁用旧诊断 → 编译主线小 observer → 由主会话一次综合运行验证 AP 像素/菜单/拍摄页/真实截图；本次停在静态交付。

调查过程：读取项目约定/既有实现；核三库符号与 GOT；定向核 LZ/FrameBuffer/ExternalOSDIF；先交付地址表，再补齐结构/装载条件与报告。曾有一次静态自检对 bitmap RTTI **字符串地址**写了错误预期而失败，改为从 RTTI 读出类型名 `N3grm3bmp10BitmapImplE` 校验后通过；实际名称地址为 `0x1dedc8`，地址 JSON 无需因此更改。

## 可重复的静态检查

在项目根目录运行；下面只读取 ELF/JSON，不启动 VM、不改库。

```sh
aarch64-linux-gnu-readelf --dyn-syms -W scratch/fx30-qemu-work/usr/lib/libObj.so \
  | rg 'uxengine_init2|drawFramebuffer|notifyDraw|GRM_screenGetOnBitmap|GRM_bitmap(Read|Get|Release)'
aarch64-linux-gnu-readelf -rW scratch/fx30-qemu-work/usr/lib/libObj.so \
  | rg '25ccc0|252668|252650|262a48|SetEntry_OsdImageSize|DataflowInfraPin4Send'
aarch64-linux-gnu-objdump -d --start-address=0xf30b4 --stop-address=0xf3490 \
  scratch/fx30-qemu-work/usr/lib/libObj.so
aarch64-linux-gnu-objdump -d --start-address=0x154c50 --stop-address=0x154dfc \
  scratch/fx30-qemu-work/usr/lib/libObj.so
```

```python
from pathlib import Path
from elftools.elf.elffile import ELFFile
import json

root = Path.cwd()
old = (root / 'final/a7c2-qemu/runtime/analysis/menu-root/usr/lib/libObj.so').read_bytes()
path = root / 'scratch/fx30-qemu-work/usr/lib/libObj.so'
new = path.read_bytes()
mapping = json.loads((root / 'final/fx30-qemu/tools/fx30_obj_layout.json').read_text())
assert len(mapping) == 21
with path.open('rb') as stream:
    elf = ELFFile(stream)
    loads = [s for s in elf.iter_segments() if s['p_type'] == 'PT_LOAD']
    rel = {}
    for section in elf.iter_sections():
        if section['sh_type'] == 'SHT_RELA':
            for item in section.iter_relocations():
                if item['r_info_type'] == 1027:
                    rel[item['r_offset']] = item['r_addend']
    def read_va(va, count):
        for seg in loads:
            if seg['p_vaddr'] <= va and va + count <= seg['p_vaddr'] + seg['p_filesz']:
                offset = va - seg['p_vaddr'] + seg['p_offset']
                return new[offset:offset + count]
        raise AssertionError(hex(va))
    for value in mapping.values():
        va = int(value, 16)
        assert any(s['p_vaddr'] <= va < s['p_vaddr'] + s['p_memsz'] for s in loads)
    assert rel[0x25ccc0] == 0x154c50
    assert rel[0x252668] == 0x252648
    assert read_va(rel[0x252650], 64).split(b'\0')[0] == b'N3grm3bmp10BitmapImplE'
    assert rel[0x262a48] == 0x2ce528
    for before, after, count in [(0x104404, 0xfefbc, 16), (0x133cc8, 0x12e300, 8),
                                 (0x130de8, 0x12b420, 24), (0x130e00, 0x12b438, 12)]:
        assert old[before:before + count] == read_va(after, count)
print('STATIC_MAPPING_CHECK_PASS entries=21 exact_functions=4')
```

本次同等静态断言已通过。没有为文档/地址表运行 VM 或全项目回归，也没有把源码自测当作 FX30 实际显示证据。下一步直接集成主线小 observer，无需重写 observer；整体目标仍以原 AP 的拍摄页面、可操作菜单和同源真实截图为验收条件。
