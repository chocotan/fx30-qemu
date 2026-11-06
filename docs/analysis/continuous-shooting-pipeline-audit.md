# FX30 QEMU：普通 still／连续拍摄管线静态审计

2026-11-02；有界静态委派；`flavor=null`。**当前 FX30 源码尚不能完成实际 still 成片，连续 still 成片也不能验收。** 本次固定了原件中的 start/end、capture-data-entry、连续计数、MPR 记录和异步 FSYS 写入边界；没有执行原 AP，没有生成媒体，所有运行验收状态仍为未验证。`cont_count_proc_normal` 等字符串只用于定位，下面的字段和调用边来自相应 FX30 原指令。

范围为用户指定的 FX30 `appFw.so`、`dataflowInfraFramework.so`、只读 CP `cpapp-b.bin` 和 `guest/ui`，以及用于闭合写盘边界的同目录 **FX30 `libmpr.so`**。A7C2 交付源码、地址清单只作复用方案对照；没有把 A7C2 字节、地址或运行结果当作 FX30 证据。只新增本文；未启动 VM、未连接设备、未写原固件、未提交／推送。未展开 interval、focus bracket、pixel shift 的完整路径。

## 先给主线的结论

1. **普通 still 的路径是 `4038` 启动 → `1017` 数据登记 → `mpr::Capture` 分配记录身份 → `1006` still-info → `mpr::RecordStill` → 原 MPR 异步 FSYS writer。** `Capture` 的返回与照片写完分属不同阶段。
2. **`1007` 才是已固定的连续计数通知。** 原 CP 构造 16B 通知，AP 取 `u32 +0x0c`，扩成 `u64` 交给计数回调。它与每帧 `1017` 在 AP 的队列中会合，不能把计数通知本身当作帧。
3. **本轮没有找到一个普通连拍的独立“repeat/continue ACK”。** 原件证明 start/end 意图保持、CP 对应状态、逐帧 data-entry、still-info、计数和分组结束；没有证据支持由 host 定时重复投成功完成包来代替它们。
4. **`2003:010e` 请求及其 32B completion 属于另一个 still 编码接口，已确认它的 AP 调用者为 HEIF 裁切与从电影内容取 still。** 不能把它直接当作普通 CMOS 连拍的编码工作入口。`2003:0201/8201` 仍是 `mc_avsc_enc_start`，更不能作为通用 ready。
5. **FX30目录内的imaging model源码会拒绝`4036/4038/4039`等未实现capture操作，但当前observer未编入／调用该模型；CMOS source也没有调用方。** 2026-11-04已核源码及built符号：当前实际启用的是旧`cp_release_service()`的403d回复，不含capture/inhibit生命周期，见[运行时接线核对](opengate-runtime-gap.md)。尚缺把原capture意图变成实际帧、编码字节、有效still-info/DMM描述符及其生命周期的设备模型。文件卡后端可复用，但单独Fsys读写不证明拍摄链已消费数据。

## 地址、样本与 E-imports／E-exports

AP/库地址均为 **ELF VA**，运行时加各模块 load bias；不是一概可直接使用的文件偏移。CP 使用 `CPVA = raw file offset + 0x108000`，下面 CP 地址均为 CPVA，按 Thumb 解码。CP 镜像大小为 17,220,776 B。

| Evidence | 本次实际检查 | 可以支持的结论 |
|---|---|---|
| E-imports-AP | `readelf -Ws appFw.so`：`mpr::Capture`、`mpr::RecordStill`、`mpr::EnableCapture/DisableCapture`、`Fsys_Open/Write/Read/Close`、Dataflow sender/receiver、OSAL allocate/source/send/receive/free；另有 `png_write_png/fwrite` | AP 存在真实库边界；PNG、普通 libc 或 Fsys 导入不证明某个快门操作产生了照片 |
| E-exports-AP | `.dynsym` 仅有 3 个 defined entries，其中两个无名称；唯一有名称的公开入口是 `Application_System_Init@0x16ef760` | 不能靠导出名枚举 still 状态机；本报告用字符串定位后核原指令 |
| E-exports-DF | `RequestConnect@0x32718`、`Connect@0x3299c`、`ConnectComp@0x32b44`、`Send@0x33114/0x33308`、`ReceiveASync@0x33964/0x33bec`、`DataflowInfraMsg::GetMsg@0x32070` | 标准 pin/消息传输存在；pin Get/Connect 成功与帧存在是不同判据 |
| E-imports-MPR | FX30 `libmpr.so` 导入 `Fsys_WriteDirectFileAsyncV2`、`Fsys_Write/WriteAndFlush/Open/Close` | 可以继续追到真实写盘 API，而非用 AP 的字符串推测 |
| E-exports-MPR | `mpr::Capture@0xe9fc0`、`RecordStill@0xe9624`、`SetStillRecParam@0xf1f10`、具名 stillrecord worker，见后文 | 普通 still 的分配、记录、异步完成可独立定位 |
| E-strings | `sequence/sequence_still_record.cpp@0x395f1d5`、具名方法 `@0x39605a8..0x3961ba0`；`NID_CAP_DATA_ENTRY_NOTIFY@0x398933c` | 定位锚点，单独不能证明这些函数可达或产品允许连拍 |

| 只读样本 | SHA-256 |
|---|---|
| `scratch/fx30-qemu-work/usr/lib/appFw.so` | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| `scratch/fx30-qemu-work/usr/lib/dataflowInfraFramework.so` | `5d6a9be3ba359cffb1a1894bb667071e0f0e2fe2749b6c5e36ce8364e57eae2a` |
| `scratch/fx30-qemu-work/menu-root/cp/cpapp-b.bin` | `2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247` |
| `scratch/fx30-qemu-work/usr/lib/libmpr.so` | `2ba4e927c2f9eef19802c46adbce8de3902536af300a9827b22356658924e9ce` |

## 原 AP 的普通 still 序列

`sequence_still_record::run` 入口为 **`appFw+0x2dc39bc`**。它是接收拍摄事件的长期工作序列，并不等于“按快门即调用一次此函数”。`+0x2dc3b98..3bb4` 在事件 deque 空时正常等待；`+0x2dc3bc0/3bc4` 分别取本地 event number 与 payload pointer。`+0x2dc3c48..3c64` 用 `rodata+0x395ed2c` 的 35 项 `s16` 跳转表分派。

| 本地 event number | 实际 handler | 含义／后续调用 |
|---:|---|---|
| 0 | `0x2db4774` | start-exposure 回调 |
| 1 | `0x2db4794` | end-exposure 回调；后续 access LED 不是文件完成证据 |
| 2 | `0x2dc396c` → `0x2dc2d68` | `cont_count_proc_normal`；仅在非 interval/pixel-shift/focus-bracket 分支调用 |
| 4 | `0x2db4818` | capable-still-rec 回调 |
| 6 | `0x2dbe568` | capture-start 处理 |
| **7** | **`0x2dbf284`** → **`0x2dbd568`** | cap-data-entry 分派 → 普通 `cap_data_entry_proc_normal` |
| **9** | **`0x2dc2810`** | still-info 处理，`+0x2dc29d8` 调 `0x2ddace4` → `0x2e78ee8` → 原 `mpr::RecordStill` |
| **10** | **`0x2dc1d88`** | still-write-finished，核对 media/unique ID 并推进等待记录 |
| **11** | **`0x2dbafd8`** | still-transfer-data-built；与 write-finished 分开 |

这些是 **AP 内部事件编号**，不能当作 OSAL wire opcode 投递。

原 capture 请求的实际 AP 调用者之一是 `sequence_touch_shutter_start` 路径：`+0x2dcc8c8..c8f8` 的日志同时保留 `s2_trigger`；`+0x2dcc960..c980` 从对象 `+0x1bc/+0x1d4/+0x1cc` 组出三 word 输入，调用 `0x2dd87a4`，后者进下面的原 `set_capture_start`。另有 **`sequence_un_spinal_still_capture::run@0x2dcd404`**：对象 `u8 +0x1c4` 选择 `+0x2dcd4a0` start 或 `+0x2dcd520` end。这证明原 start/end 路由存在；没有动态证据证明当前 FX30 键事件已经走完该路由，也不能把个人面部登记的另外一个 caller `+0x2b6ae3c` 当作普通快门。

### Start／end 与 drive 的 wire

以下 Camera/CamUserIf 包是 **原始 Camera 消息**，不是 `a0a0a0a0` 的 Dataflow 外包。多字节值均 little-endian；OSAL metadata source 独立于 body。

| 操作 | FX30 builder | 目的 SID | 长度／关键字段 |
|---|---|---|---|
| still-lock | `appFw+0x2e36278` | `0x90040193` | 16B；`u8 +0=5, u16 +2=4036, u32 +4=input[0], u8 +8=selector, u32 +12=input[2]` |
| still-unlock | `+0x2e360e0` | `0x90040193` | 16B，同类，code `4037` |
| **capture-start** | **`+0x2e35f5c`** | **`0x90040193`** | **16B**；`u8 +0=5, u8 +1=0, u16 +2=4038, u32 +4=input[0], u8 +8=selector, u8 +9=0, u32 +12=input[2]` |
| **capture-end** | **`+0x2e35dec`** | **`0x90040193`** | **16B**，code `4039`，其余同类；未赋值区域由原 `stp xzr,xzr` 置零 |
| **drive-mode 参数** | **`+0x2e3ec30`** | **`0x90030001`** | **16B**；`u8 +0=5, u16 +2=4008, u32 +4=input[0], u8 +8=wire drive mode, u8 +9=wire submode, u32 +12=frame/count 参数` |

`4038/4039` 的 `input[1]` 是 AP enum，builder 经 jump table 转成 wire selector；本轮逐项解表得到：**`{0,1,2,3,4,5} → {2,10,12,8,9,3}`**，两条消息相同。`+12` 只可称原输入第三 word，本轮未恢复完整业务名称；不能随意置成帧数。

drive-mode 的实参转换器是 **`+0x2e1b1e0`**。原跳转表 `+0x3978524` 证明 AP menu enum 0、1 分别进入：

- enum 0：wire `+8=0`，`u32 +12=1`。
- enum 1：wire `+8=1`，`u32 +12=0`。
- 两者都调用 **`+0x2e16044`** 写 `+9`；AP cont-shooting 子 enum `{0,1,2,3}` 转为 `{3,0,1,2}`。

这是单张／连续形态的静态编码证据；enum 0/1 的 UI 可选性、FX30 产品能力 gate、准确 fps、保持 S2 时的行为均未验证。共享固件保留 drive 字段及代码，不能自动推出 FX30 当前 profile 已允许用户连拍。

原 CP **`0x40b7c8`** 消费 start 请求：从 `+8` 取 selector；对外部 AP source 使用请求 `u32 +4` 作为关联值。`0x40ba02..40ba28` 依次保存 active、关联值和 source，再推进对象 `+0x268` 的状态；end handler **`0x40bbf0`** 在 `0x40bcce..40bcf4` 对应清 active、保存关联/source、推进状态。这并非立即回一条万能 success。start 内部还检查 `object+0x288` 的 inhibit 状态，并有拒绝／取消分支。

其中 **`CPVA 0xa39f2c`** 构造实际内部 **24B `300c`**：type=2，`+4=调用参数 r1, +8=参数 r0, +12=参数 r2`，source `90040193` → `90030001`；**`0xa39f9c`** 为 24B `300d`。这条 RelMsgReceiver→CamCore 控制边需要真实状态模型，当前 FX30 只实现部分 AF/AE/BW intent，没有 capture 工作消费。不能把发出 `300c` 当作已经取得像素。

### 已固定的通知和关键字段

主 imaging receiver **`appFw+0x2e2cd28`** 从 `0x80020002` 收包；它明确接受 `0x90030001`、`0x90040193` 等列举 source，读取原 Camera `u16 +2` 分派，最终在 `+0x2e2cefc` 原样 free。下面前三项均属于这条 imaging consumer，不属于 BBSub。

| 通知 | 原件 producer／consumer | wire 与实际字段 |
|---|---|---|
| capture-start | AP `+0x2e2ec18..2e2ed74`，code **`1000`** | consumer 检查 `u32 +8 == 0xf000`，读取 `u8 +16` capture-mode；此处没有把 transport rc=0 当业务成功。本轮未闭合此通知的 CP 完整构造器，不提供猜测长度模板 |
| **cap-data-entry** | **CP `0xa6be50..0xa6bec2`**；AP **`+0x2e2d25c..2e2d300`**，code **`1017`** | **36B**：`u8 +0=4, u8 +1=0, u16 +2=1017, u32 +4=producer arg0, u32 +8=arg1, +12..19=arg2 指向的8字节, +20..31=arg3 指向的12字节, u8 +32=stack arg4, u16 +34=stack arg5`。`+33` 未见显式赋值，不能把它宣称为已证零保留字节 |
| **cont-count** | **CP `0x42987a..0x429896`**；AP **`+0x2e2e9f4..2e2ea48`**，code **`1007`** | **16B**：type=4、code=1007，`u32 +4=r6`，`u32 +8=0xf000`，**`u32 +12=sb` 连续计数**。producer 此片段没有显式写 `+1`；consumer 取 `+12` 扩为 u64 交 callback。不能推广任意 status/source 为成功 |
| **still-info** | AP **`+0x2e2effc..2e2f194`**，code **`1006`** | consumer 通过两组 source 指针和描述符转换表构造 **0x74c B 的 AP payload**；保存原 `u32 +12`，为后续 RecordStill 准备图像信息。本轮没有恢复完整 CP producer、原 wire 总长度和所有嵌套描述符布局，不能注入零填充替代 |

`1017` 的 **已证明 AP 转换**为：原 `bytes[20..31] → callback[0..11]`（拍摄日期，接着送 `mpr::Capture`）；原 `u32 +8 → callback u32 +12`（序列保存到 `object+0xc40`）；原 `u8 +32 != 0 → callback u32 +16`。原 `+12..19`、`+34` 不在这个简化 callback 中，不能据此宣称它们无业务用途。`callback+16==0` 时 `+0x2dbf314..2dbf364` 会走一条 model `0x115` 的更新分支；本轮只固定布尔分支，不把它强命名成 Sony 的完整 continuation ABI。

CP 通知的标准发送边已经独立核实：**`0xa73df2`** 把目的设为 `0x80020002` 后进入 **`0x461138`**；**`0x461174..0x46118e`** 明确设置 metadata source **`0x90030001`**、复制真实包并发送。`1017` 的普通分支传 36B，`1007` 传 16B。`1017` 另有可选 caller queue 的 `0x42a980` 分支，不能把所有 producer 目的都硬编码成 AP。

### 每帧登记与连续计数如何会合

普通 `cap_data_entry_proc_normal@0x2dbd568`：

- `+0x2dbd598..2dbd5b0` 使当前 `*(object+0x4b0)` 所指计数记录的 **u64 +8** 增一。
- 将 callback 的日期和字段放入 `mpr_Capture` 输入，**`+0x2dbd604`** 调 `0x2ddaca4` → `0x2e5f1c0` → **`+0x2e5f3e4` 的原 `mpr::Capture@plt`**。
- `+0x2dbd610` 保存返回的记录身份，成功分支调用 `cap_data_entry_proc_update_writing_info@0x2db9ef8` 和自动回看信息处理；失败有独立 error 路径。
- `+0x2dbd668..2dbd6c0` 比较计数记录 `u64 +8/+16`，相等或记录 `u32 +0 == 3` 时调用 `mpr_GroupingEnd` wrapper **`0x2ddad24`**。这不是 JPEG 编码完成。

`cont_count_proc_normal@0x2dc2d68` 则在 **`+0x2dc2df8..2dc2e08`** 将初始为 `UINT64_MAX` 的记录 **u64 +16** 填成收到的连续计数，再与已登记的 **+8** 比较，必要时也执行分组收尾。这证明两条异步输入可先后到达；只投一个 count 或一个完成包不能替代 N 个实际 data-entry/still-info。

## MPR → 原 FSYS 的媒体文件路径

### Capture 分配身份，RecordStill 才接收图像

**`appFw+0x2e5f1c0`** 将日期、CaptureType、格式转换为原 `mpr::captureInParam`；其 type/version word 为 `0x18`，调用输出对象 type/version word 为 `0x19`。`+0x2e5f3ec..2e5f45c` 读回实际返回的媒体数量、media/unique ID、目录号及文件号列表，交回 sequence。不是自己造一个 host 文件名。

**FX30 `libmpr::Capture@0xe9fc0`** 的原 call sites：

| 地址 | 真实调用／用途 |
|---|---|
| `0xea050` | `GetStillRecParam`：当前媒体、格式、命名等前置 |
| `0xea094` | `StillRemain::GetStillRemainRecordInfo`：空间／可记录信息 |
| `0xea13c` | `ConvMediaId2SlotId`：媒体映射 |
| `0xea714` | `CreateFilePathInternal`：取得保存路径 |
| `0xeaec0` | `sidb::IssueUniqueId`：内容身份 |
| `0xeb254` 等 | `sidb::Update`／失败清理；不能绕过数据库配对 |

后续 **`still_info_proc@0x2dc2810`** 调 **`mpr_RecordStill` wrapper `0x2e78ee8`**。该 wrapper 对原 `recordStillInParam` 初始化 0x150 B、首 word=`0x1c`，从 AP 输入复制以下明确指针：

| 原 AP wrapper 输入 | 原 MPR 参数 |
|---|---|
| `u64 +0/+24` | JPEG slot0/slot1，位于原 MPR 参数 `+8/+16` |
| `u64 +8/+32` | RAW slot0/slot1，原 MPR 参数 `+24/+32` |
| `u64 +16/+40` | HEIF slot0/slot1，原 MPR 参数 `+40/+48` |
| `u64 +48` | GPS 信息，原 MPR 参数 `+56` |

对应指令 **`+0x2e78f8c..2e79068`**；原日志标签同时明确 `p_jpegInfo/p_rawInfo/p_heifInfo`。这些是 AP 能访问、且后续库会解析的地址，不是把 CP32 raw 地址直接塞进 AArch64 指针即可。首字段之外的部分 ID、私有 layout 和地址翻译本轮未完全展开。

**`libmpr::RecordStill@0xe9624`** 取之前 Capture 生成的记录队列，调用 `_check_error`；正常分支从 **`0xe99d0`** 进入，在 **`0xe99d8`** 调 **`stillrecord::_record_still@0xe6940`**。该函数通过 `stillutil::creater/libstill` 解析 JPEG/RAW/HEIF 输入、组 header／图像 extents、填实际路径，随后排入原 make-header/write sequencer。`RecordStill` 返回并不代表异步文件已落盘。

### 路径不是 host 随便指定的 JPG

`CreateFilePathInternal@0xe2b7c` 接收 StillType、原目录/文件 stem 与输出缓冲；`+0xe2c44..e2d4c` 按格式拼 `.JPG/.ARW/.HIF` 等扩展名；普通路径由 Capture 中的原 namer/记录参数提供。原样本含 `A:/DCIM/%03dXXXXX/YYYY%04d.JPG`、`MSDCF` 和扩展名；这些字符串本身不证明当前运行的盘符、目录和文件号。

同函数在**输入 stem 为空**的分支构造 `_:/DCIM/100MSDCF/` 加内部计数的 fallback，再拼扩展名（`+0xe2ba0..e2c20`）。不可将 fallback、debug 的 `DCF0%04d.JPG` 或文档示例写死成真实快门输出。当前 FX30 RM source 的映射明确为 **slot1 → `/nondev/rm3`，slot2 → `/nondev/rm2`**，以 `rm-file-device.c` 为准；实际 Fsys 盘符必须取当次原 `Fsys_Mount` 的返回值。

### 异步写入与完成

已固定写链：

```text
原 still-info 的有效图像描述符/字节
  → appFw still_info_proc +2dc2810
  → appFw mpr_RecordStill +2e78ee8
  → FX30 libmpr RecordStill +e9624
  → _record_still +e6940
  → make-header / writeAndTransferSequencer
  → _write_async_and_sidb_update +efd00
  → Fsys_WriteDirectFileAsyncV2@plt（call +f058c）
  → fsys_callbackfunc +e654c
  → write_finished execqueue
  → _write_finished +ef958
  → SetFsysWriteFinished +ef368
  → ArbitrateProcessingSequence +edca0
  → 原 MPR event/delegate → AP still_write_finished_proc +2dc1d88
```

`+0xf0584..f058c` 把原 FSYS request 对象放在 x0 后调用真实异步 API；上下文保留 `recordStillParam_t*`、目标媒体及实际路径。**`fsys_callbackfunc(void *context, int rc, const FSYSWRITEDIRECTFILERES *res)`** 将原 rc 和结果排到 write-finished 队列（`+0xe65a4..e65e0`），由 worker 更新完成计数与仲裁；不是直接在 send 后报完成。

AP **`+0x2dc1dd8`** 从完成 payload 的 `u32 +0/+4` 取 **media ID / unique ID**；**`+0x2dc1eb8..1ed8`** 与待写记录中的同一对键比较后才标记完成。`still_transfer_data_built_proc@0x2dbafd8` 是另一个回调，不能提升为写盘完成。MPR 仲裁在 `+0xee298` 调原 `SetIssueEvent`；本轮没有完全恢复该 finished event 的数字 EVTID 和所有 callback 字段，因此不提供伪造 OSAL 完成包。这里的原 MPR delegate 是库回调边界，不能误认成 `2003:8201`。

## Still、movie、HDMI 三条路径必须分开

| 路线 | FX30 证据 | 对普通连拍的意义 |
|---|---|---|
| **正常 CMOS still** | `4038/4039`，`1017/1006/1007`，上述 `Capture/RecordStill/FSYS` | 本次主线；仍需真正生产每帧图像及描述符 |
| **AP BB still encode** | `mc_still_enc_encode_frame@0x2df0f70`：96B **`2003:010e`** 发 `MCODEC_2=8057060a`，`+0x2df1518` 收 32B completion | 直接 caller wrapper `0x2dd1a24` 的上游为 `+0x2b97cdc` **edit_trimming_trim::encode_heif**、`+0x2d57d9c` **record_still_from_movie_content::encode_heif**；不是已证普通 still producer |
| **AVSC start** | `mc_avsc_enc_start@0x2df7f88`，48B `2003:0201` → `2003:8201/subtype3`，BBSub promise | 继承 [BB 审计](bb-ready-audit.md) 的结论；不得当通用 ready／still 完成 |
| **MPR movie codec** | FX30 `Codec::SendMsgToAvbbc@0x27e0f8`，48B，source `80c70047` → destination `8055001f` | 是另一套 `PayloadMpr`/`210`/`4e0` 管线；不等于普通 still 的 JpgInfo/FSYSDirect 路线 |
| **HDMI/pin** | Dataflow `1000` Connect 和 HDMI `2500` API；BB 审计中的 audioflag | 连接、输出状态和显示采样均不能作为照片编码／保存证据 |

`2003:010e` 请求中的确定字段：`+0 u16=2003, +2=010e, +4=96, +6=1, +8=u64 handle, +16=u64 unique_id, +24=u32 reply_queue`。`+28` 起有目标／格式／输入图像配置，不能以零填充视为有效 YUV。32B completion consumer 从 **`u64 +8`** 读 unique ID、**`u32 +16`** 读 error、成功时把 **`u64 +24`** 写到输出 `+8`（`+0x2df1534..2df1598`）；非零 error 经原转换传播。**尚未本轮闭合其 CP completion producer；该 AP wrapper 在返回后直接取结果字段，未在此处核 header opcode，故也不把推定的 `810e` 当成本轮已证明的 producer wire。**

## A7C2 复用范围与 FX30 差异

可以复用**明确的软件功能协议及验证结构**，不能原样移植 hash guard、全局地址或用 A7C2 成果证明 FX30 已消费。

| 组件 | 可复用部分 | FX30 本次核查／仍缺内容 |
|---|---|---|
| `functional-camera-bridge.[ch]` + ABI | `FCM1` magic `314d4346`、ABI1；16×4096B mailbox、512B header；request sequence/origin digest、READ/RELEASE/CANCEL、结果读回和所有权约束 | `guest/ui` 未见 `fcam_bridge` 调用或对应 capture profile 接线。需要由 FX30 原请求 adapter 绑定真实 source/destination/command/bytes |
| bridge 的帧 ABI | `FRAME_CAPTURE=17` 取得保留帧；`FRAME_STILL=18` 从**同一个 frame token** 编主图/缩略图等；`FRAME_RELEASE=19`；真实 frame generation、配置和字节关联 | 这是软件功能模型协议，不是 Sony ASIC wire。不得用独立 host 媒体文件替代原 AP/MPR 的工作 |
| `cmos-source.[ch]` | 帧尺寸、stride、填充和变化帧的基础实现 | FX30 已有同名模块，但全 `guest/ui` 搜索仅见定义／声明，**无 `cmos_source_init/fill` caller**。无曝光触发、DMM lease、原编码消费者连接；函数返回不代表固件消费 |
| `functional-mpr-codec` | 48B 原请求保留、异步生命周期、实际 ES/PI 写入读回、背压、原 receive/free 的证据方法 | **视频** adapter；source/destination 在 FX30 `+27e1c4..27e1dc` 已独立证实仍为 `80c70047/8055001f`，但地址、hash、buffer globals 必须重绑。普通 still 不能只靠接上它 |
| `functional-jpeg-codec` | typed frame attachment、实际编码、Main/Thm 完成后读取 capture output、原 mapper/句柄检查 | A7C2 绑定 `libSDS` 和 `82830752`，要求专用 SDK hash/原 Exec/Res。FX30 normal capture→SDK work producer、对应 SID/Exec/Res/descriptor 布局本轮未闭合，不能直接移入 |
| 原 Fsys／虚拟媒体 | FX30 `file-media-config.c`、`rm-file-device.c`、已有原 Fsys 读写测试结构 | 保留原 FSYS writer 与 callback；还须实际捕获 `Fsys_WriteDirectFileAsyncV2` 请求、内容写入、异步完成及卡文件读回。普通 `Fsys_Write` hook 不能完整观察这个 async API |

已独立取得的 **FX30 vs A7C2 MPR 地址**：A7C2 值来自既有 `functional-mpr-codec/source-pins.json`；FX30 值来自本次原 `libmpr.so` 导出／反汇编。

| 函数 | A7C2 ELF VA | **FX30 ELF VA** |
|---|---:|---:|
| CreateMessage | `27be38` | **`27ded8`** |
| GetExpEvt | `27bed0` | **`27df70`** |
| SendMsgToAvbbc | `27c058` | **`27e0f8`** |
| ConvertAvconEvent | `27d480` | **`27f4c0`** |
| EncOpen | `280bc8` | **`2829d0`** |
| GetEsAreaInfo | `282fb8` | **`284a5c`** |
| GetEncESBufferAreaInfo | `283050` | **`284af4`** |
| CallbackFromAvbbc | `283e74` | **`285968`** |

偏移差并不统一。A7C2 MPR hash `4fb6d886…` 与 FX30 `2ba4e927…` 也不同；直接照搬 `3b7d68/3b7f70/3b80b0` 等 A7C2 BSS 常量没有依据。本轮没有恢复 FX30 完整 ES/PI 全局表；它们属于后续 movie adapter 接线工作。

## 当前源码阻塞与主线动态验收边界

当前`guest/ui/device-models/imaging-device.c`顶部限定为boot/control subset。其`full_imaging_dispatch()`除4037特例仅处理403d/4040，4036/4038/4039落入未建模拒绝；`full_imaging_capture_begin()`只维护active/inhibit，不产帧。**2026-11-04接线复核：该源码没有编入当前observer，也没有外部调用，不能把源码拒绝策略写成当前VM实际拒绝行为。** 实际旧403d回复和原AP Avbbc接收线程的边界见[运行时接线核对](opengate-runtime-gap.md)。CMOS source同样未接，没有普通still JPEG/RAW/HEIF producer。

缺少的模型／接口是具体的：

| 缺项 | 必须消费和产生的内容 |
|---|---|
| **FX30 release/drive/capture 生命周期** | 原 `4008` drive 参数、`4036/4038/4039/4037`、内层 `300c/300d`，真实 inhibit/AF/AE、持键与结束、关联 token；只在实际进入对应阶段后发原 start/data/count 通知 |
| **CMOS→图像总线／DMM** | 每次曝光独立的帧 generation、尺寸/格式、实际帧字节、可验证且有生命周期的 DMA/DMM 区域；前一帧未释放时须背压 |
| **still 编码硬件与元数据 producer** | 从实际帧得到编码字节；生成 FX30 能解析的主图/缩略图及 JpgInfo/RawInfo/HifInfo、物理／逻辑地址关系和所有权；对应 `1006` 原 wire 及嵌套表尚未完整恢复 |
| **连续计数与回收** | `1017` 每帧登记、`1006` 每帧描述符、`1007` 计数与原 AP grouped deque 会合；在 `4039` 后 drain，避免重复图像、过早释放及静默丢帧 |
| **原 MPR/SIDB/FSYS 实际完成关联** | 原 Capture 返回的 media/unique ID → RecordStill → async write context → callback rc → AP write-finished 配对；保留真实失败、短写、空间不足与所有权 |

主线只需沿普通 still 路径动态核查：先观察原 AP 真的发送 `4038`；随后记录实际 source/长度/字节及 callback 的 `1017/1006/1007`，核对 Capture 返回的 ID、RecordStill 的有效图像地址和内容，再观察 **原 `Fsys_WriteDirectFileAsyncV2`** 的路径、输入 extents、原 callback rc 与 AP finished 的同一对 media/unique ID。连拍验收还需至少两张不同帧身份、分别写完且可独立解码的原输出，停止后 drain/释放成立。不得因 UI 显示、计数增加、一次编码返回、发送完成消息或 host 独立生成 JPG 而置 `capture_verified=true`。

本轮未核实 FX30 产品对 continuous drive 的最终 UI/能力 gate，未恢复完整 CP still-info/编码调度器和嵌套 ASIC layout，未确认数值 MPR finished EVTID，也未运行上述链。因此**当前只能交付静态边界和阻塞；不能宣称普通单张或连拍已经可用**。

## Evidence → finding → path 与复核

| Evidence | Finding（均为 `n/a_re`，静态） | 支持的 Path |
|---|---|---|
| E1：AP `2e35dec/2e35f5c/2e3ec30`；CP `40b7c8/40bbf0/a39f2c` | F1：capture start/end 与 drive 消息、意图状态及内部控制边可定位；高置信 | P1 原 AP 意图 → CP 状态 → 实际帧获取（尚缺模型） |
| E2：CP `a6be50/42987a/461138`；AP `2e2d25c/2e2e9f4/2e2effc` | F2：36B 1017、16B 1007、1006 consumer 与 metadata source；高置信；1006 完整 producer 未闭合 | P2 真实帧／编码描述符 → AP 每帧登记及连续计数 |
| E3：AP `2dc39bc/2dbd568/2dc2d68/2dc2810/2dc1d88` | F3：本地事件分派、两种计数会合、Capture/RecordStill/finished 分离；高置信 | P3 AP grouped still → MPR 原记录身份 → 实际写盘完成 |
| E4：FX30 MPR `e9fc0/e9624/e6940/efd00/f058c/e654c/ef958/ef368` | F4：SIDB/path 与 FSYS async write/回调链存在；高置信；执行／最终文件未验 | P3 的真实库／文件边界 |
| E5：AP `2df0f70/2b97cdc/2d57d9c`；BB 既有审计；MPR `27e0f8` | F5：HEIF 编辑 BB、AVSC、movie 与正常 still 分属不同路径；高置信 | 避免错误的 ready/codec 替代 |
| E6：当前 FX30 imaging/CMOS/file-media source；A7C2 bridge/codec/ABI/source-pins | F6：可复用软件协议和验证结构，FX30 帧／still producer 尚缺；source 层结论，非运行验收 | P1/P2 的后续实现边界 |

工具为本机 GNU readelf/objdump、Python pyelftools/Capstone。定位先做导入／导出和字符串筛选，再用 ADRP/ADD xref、BL caller、原 jump table 和 CP Thumb 指令交叉核查；无写入型反编译数据库。IDA skill 的相邻辅助索引缺失，读取了仓库内现有 precedent，未启动 IDA 服务。Timeline：身份/导入导出 → 原 AP 字符串及 caller → CP start/data/count 原指令 → 同 FX30 MPR 原 write callback → 对照当前 source/复用协议 → 单文件交付。

以下命令从项目顶层运行，仅输出静态证据：

```sh
readelf -Ws scratch/fx30-qemu-work/usr/lib/appFw.so | c++filt
readelf -Ws scratch/fx30-qemu-work/usr/lib/dataflowInfraFramework.so | c++filt
readelf -Ws scratch/fx30-qemu-work/usr/lib/libmpr.so | c++filt

aarch64-linux-gnu-objdump -d --start-address=0x2e35dec --stop-address=0x2e360e0 scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2e2d25c --stop-address=0x2e2d304 scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2dc3c48 --stop-address=0x2dc3e60 scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -dC --start-address=0xf052c --stop-address=0xf0594 scratch/fx30-qemu-work/usr/lib/libmpr.so
aarch64-linux-gnu-objdump -dC --start-address=0xe654c --stop-address=0xe65e4 scratch/fx30-qemu-work/usr/lib/libmpr.so

python3 - <<'PY'
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN
p = Path('scratch/fx30-qemu-work/menu-root/cp/cpapp-b.bin').read_bytes()
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)
for lo, hi in [(0x40b7c8, 0x40ba38), (0x40bbf0, 0x40bcf8),
               (0xa6be50, 0xa6bec4), (0x42987a, 0x42989a),
               (0x461138, 0x4611ba)]:
    for i in md.disasm(p[lo-0x108000:hi-0x108000], lo):
        print(f'{i.address:x}: {i.mnemonic:8} {i.op_str}')
PY
```

验证限于原样本摘要、指定窗口反汇编、请求长度/字段与跳转表解码、调用链及源代码交叉核查；没有构建、无 VM／原文件成片／独立解码结果。没有执行 ACK 注入或媒体生成，也没有修改任何源码。
