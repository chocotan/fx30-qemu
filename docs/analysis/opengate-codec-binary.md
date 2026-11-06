# FX30 Open Gate 编码链、真实 picture 表与 DMM backing

日期：2026-11-04。`flavor = null`。**结论：原 FX30 普通录像的 CreateCh 表没有 3:2 tuple；但 FX30 高分辨率 HEVC 类 3 已有实际 DMM 容量记录，不能套用 A7C2 的“缺 backing”结论。** 最小候选是保留 FX30 原 CP 已记录的 full-height 3:2 内容，新增独立的普通 movie tuple，同步主路 EncOpen、CreateCh row、二级 config 和 YC canvas/target；尺寸与帧率必须由实际读出契约决定，不能由通用 6K/8K 模板反推。

授权范围：用户指定的离线只读调查；不接真机、不运行 VM、不执行 Sony ELF、不修改原资产或主线。交付只有本文、只读 inspector 和其测试；scratch 保存只读提取副本及本机解析证据。主线负责原 UI、实现与集成。`capture_verified=false`。

## 1. 输入身份与证据层级

| 原件 | 大小（B） | SHA-256 |
|---|---:|---|
| `usr/lib/appFw.so` | 79,032,104 | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| `usr/lib/libmpr.so` | 3,517,008 | `2ba4e927c2f9eef19802c46adbce8de3902536af300a9827b22356658924e9ce` |
| 原 FAT12 `AV-CAM.BIN` | 13,338,064 | `35a17d2db0131a1c2a83f29a11722b69924ea70eae801ff69d343cecddded8a3` |
| `fw/0800_appli/setting/DmmCfg.bin` | 66,284 | `0855ee746568af6f64ba178803feae5739c71b1079048c96cd77b53e7f66dc74` |

路径相对 `scratch/fx30-qemu-work/`。av-cam 从原 `fw/0700_part_image/dev/nflasha3` 的 FAT12 根目录按 cluster chain 读取，提取副本为 `derived/opengate-codec/av-cam.bin`（0444）；与现有 `menu-root/system/av-cam.bin` 摘要相等。inspector **每次直接读取原分区的 AV-CAM.BIN 到内存**，不依赖可变 staged 文件，也不挂载或提取落盘。

AP/MPR 地址为 ELF VA，av-cam 下文地址均为 **raw 文件偏移**，其 VA=`0xffffffc001000000 + raw`。原 raw 头指针 `0xffffffc001000058` 独立支持该基址。libmpr RX VA=file offset；RW 不可照用这一等式。原 libmpr 有 `memcpy/mmap/malloc` 等动态导入；AV 无 ELF IAT，使用原指针、表和 AArch64 load/store/call 指令建立等价证据。

| 层级 | 本轮结果 |
|---|---|
| 源二进制 | 原消息、689 行匹配器、316 项 HEVC 二级配置、资源 unit→extent→容量、输入 canvas 对齐已读回 |
| Host | 原字节断言、FAT12 读取、全表扫描与显式候选算术；不执行目标机器码 |
| 原 VM 实际消费 | 未运行；未知 |
| 连续帧／编码／保存／独立解码 | 未执行；未知，不能用 ACK 或独立媒体替代 |

## 2. 普通 EncOpen 到 CreateCh：已闭合段与精确缺口

### 2.1 普通 MPR 主路

已按原 dynsym、反编译和 objdump 交叉核对：

```text
appFw 普通 SetMovieRecParam 生产者／共享查询（主线已有调查）
 → libmpr::EnqueueExecEncOpen @ 0xd6698
 → ExecEncOpen @ 0xd18d8
 → SetEncOpenParam @ 0xd13f8
 → Codec::EncOpen @ 0x2829d0
 → CreateMessage(0x210, command=0, …, size=0x98)
 → SendMsgToAvbbc @ 0x27e0f8
```

`ExecEncOpen` 的普通单路分支先清零 0x98 B，调用 `SetEncOpenParam`，再以 `count=1/view=0` 调 `Codec::EncOpen`。其另一分支有 `SetEncOpenParam2/EncOpen2`，属于不同的两路 ABI；**不能用 EncOpen2 的消息复制或 delivery streaming 枚举证明普通录像支持**。本轮不采用主线已排除的 `appFw+0x2de7500` 为普通录像证据。

主线负责 [normal MPR 清单及独立 inspector/test](../../report/2026-11-04-fx30-opengate/mpr-geometry.md) 的维护；本脚本只固定 MPR 原件身份，不重复维护 13 项组合解析。主线给出并与本轮原字节交叉相符的事实是：`g_videoParamComb@0x2cb138` 有13项×24 B，`{codec:u32,width:u16,height:u16,aspect:u32,color:u32,bitdepth:u32,gop:u32}`，原尺寸只有3840×2160、1920×1080、7680×4320、1280×720、4096×2160，均非3:2。不能仅改 still aspect 来改变这张主路视频表。

`SetEncOpenParam` 需实际传递的字段：

| EncOpen 字段 | 宽度 | 原消费者／来源 |
|---|---|---|
| `+0x68/+0x6a` picture H/V | u16/u16 | 由 `g_videoParamComb+4/+6` 写出；AV 日志消费者 `0x89d2c/0x89d58` 确认相同偏移 |
| `+0x80/+0x81` | u8/u8 | `pconv::ConvertFrameRateForCodec@0x2c0d30` 输出；不是 av-cam 内部 coding-rate enum 的同一编号 |
| `+0x82` picture quality | u8 | `ConvertPictureQualityDefStructToMpr@0xd0758`，再经 `ConvertMprPictureQualityToAvif@0x2823cc`（仅0xbc特殊映射为0x39） |
| `+0x83` ES aspect | u8 | `GetVideoAspect@0xd0d1c → ConvertVideoAspectForAspectRatio@0xd0800`，不是 still menu raw |
| `+0x94/+0x95` chroma / bit length | u8/u8 | `GetChromaFormat/GetVideoBitLen`，必须与原 tuple 及输入像素布局一致 |
| ES 与 InfoTable 地址／容量 | 多组 | 原消息 `+0/+8, +0x30/+0x38…`；不是按画面面积盲目扩大元数据 ring |

### 2.2 AVBBC／MC 消息桥和 MPcode 未闭合部分

作为原发送 ABI 的独立旁证，本轮读取 `libInfraAvbbc.so`（SHA `87a2246084567abca0e43228b5289bc728839a13ab4251e92828ea4c463e3c26`）的 `ExecCmd_MC_EncOpen::ExecCmd@0x12b030`：取参数控制槽0x1001，保留 parameter address/size，转换 `cid=5, mid=0x520`，以0x38 B消息发往 `0x805700f9`。`ExecCmd_SetEncParam_Multi@0xc832c` 则只复制已有槽的0xe0 B并发送状态消息；**后者不是普通0x98 B tuple的接受证明**。

AV 内可定位 `CdSeqCtrlEnc::SendEncOpenCommand@raw0x86e68`，其构造的 avsc open 参数仍使用 picture `+0x68/+0x6a`、framePerSec `+0x80`、quality `+0x82`、chroma/bitlen `+0x94/+0x95`；`raw0x89d2c..0x89ef0` 可复核字段日志。普通源被转换为内部资源参数后，下段已闭合：

```text
imola resource wrapper raw0x227d34（复制0x98 B资源描述）
 → raw0x22800c → raw0x21c924
 → 普通 movie：raw0x21d3ac → raw0x224490 全 tuple 匹配
 → row+0x28 config ID → raw0x22477c 二级 config 查找
 → raw0x21c40c DMM 分配 → CreateCh 参数地址/容量回填
 → raw0x21c924 调 raw0x268c98（ImolaCreateCh 下级实现）
```

**尚未闭合的是用户所称 MPcode 的完整桥：没有找到可据此命名为 `MPcode` 的原符号，且 `0x210/command0 → MC0x520 → sfmc → resource_video_enc_open_param_t` 的逐字段转换/订阅绑定未全部完成。** 尤其普通 wire FramePerSec 3 与内部 coding-rate 2 都可表示29.97，但不能直接把数字3送入内部 matcher（在那里3是25）。这不是“已全链支持”的报告；后续必须在该桥输出实际资源参数并核对下表字段，不能靠 ACK 跳过。

内部资源参数（传给 raw0x224490 的 `x1`）与 CreateCh row 的真实比较：

| resource 描述偏移 | row 偏移 | 比较语义／原代码 |
|---|---:|---|
| `+0x18` u32 | `+0` | stream/file format；raw0x2245d0 |
| `+0x24` u32 | `+8` | coding-frame-rate；raw0x2245e0 |
| `+0x20` u32 | `+0xc` | scan；raw0x2245f0 |
| `+0x38` u32 | `+0x10` | quality；raw0x224600 |
| `+0x78/+0x7c` u32 | `+0x14/+0x18` | chroma、video-bit-length；raw0x224610/20 |
| `+8/+0xa` u16 | `+0x7e/+0x80` | exact picture width/height；raw0x224630/40 |
| `+0x1c` u32 | `+4` | input-rate bound 分支；不是简单另一张fps等值表 |
| `+0x88/+0x8c` u32 | `+0x24/+0x40…` | usecase 等附加条件；匹配器仍检查这些条件 |

`raw0x2246d4` 明确比较循环上限 **0x2b1=689**，失败返回 `0xffffffff`。不是只比较宽高或总像素率。

### 2.3 Still/HEIF 分支隔离

`raw0x21c924` 根据 `raw0x27ae08(format)` 分派：该原函数精确判定 **`(format & ~1) == 22`**，即still format22/23；普通路径到 `0x21d3ac`，still到 `0x21d1b4`。本轮对全689行断言其format仅为`{4:123,14:222,17:40,19:58,20:150,21:36,24:60}`，**无22/23，全部走普通表分支**。后者直接读取资源宽高、使用另一份0x100 B模板和独立配置构造（`0x22493c`），可绕过普通689行picture匹配。**该宽高旁路不能作为3:2连续video tuple。** 本文所有“无3:2”结论限定普通CreateCh表和已扫描HEVC二级表；不外推HEIF不存在或无法编码。

## 3. 实际 movie picture sizes 与二级 config

普通表：raw **`0x392758`**，步长 **0x90**，**689行**。全表扫描没有任何 `width*2 == height*3` 的行。

| format raw | picture sizes（去重，像素） |
|---:|---|
| 4 AVC_MP4 | 1280×720、1920×1080、3840×2160、7680×4320 |
| 14 HEVC_MP4 | 1920×1080、3840×2160、5760×3240、7680×4320 |
| 24 | 1920×1080、3840×2160、4096×2160 |
| 20 | 480×270、640×360、1280×720、1920×1080、2048×1080 |
| 17 | 1280×720、1920×1080、2560×1440、3840×2160 |
| 21 | 1920×1080、3840×2160 |
| 19 | 480×252、480×270、1280×674、1280×720、1920×1012、1920×1080、2560×1440、3840×2160 |

14号HEVC表有222行，其中6K16:9九行、8K16:9二十二行。这些是**共享 codec 配置资产**，不证明 FX30 appFw 模型会生成相应组合，更不证明 sensor 或硬件通道接受。MPR 也有8K组合，不能因此宣布FX30已有8K。

HEVC二级表为 **raw `0x3c20e8`，每项0x100 B，316项**；随后format25 sentinel位于`0x3d5ce8`。已扫描316项，亦无3:2。原 `0x22477c` 按 `config+0x20` ID 关联，并非根据行序天然一一对应。**全222个format14行均找到唯一同ID二级config，format和picture尺寸一致**；测试固定此全量关联，而非只检查四个示例。

最接近的42010、progressive单路模板：

| row | row raw | 原 picture | coding rate | quality | config index/raw | ID | 原 VUI |
|---:|---:|---|---:|---:|---|---:|---|
| 401 | `0x3a08e8` | 3840×2160 | 2 | 26 | 28 / `0x3c3ce8` | `0x18e0c` | 240000/8008=30000/1001 |
| 468 | `0x3a2e98` | 5760×3240 | 2 | 15 | 95 / `0x3c7fe8` | `0x18aec` | 240000/8008=30000/1001 |
| 469 | `0x3a2f28` | 5760×3240 | 3 | 15 | 96 / `0x3c80e8` | `0x18aed` | 240000/9600=25/1 |
| 470 | `0x3a2fb8` | 5760×3240 | 5 | 15 | 97 / `0x3c81e8` | `0x18b50` | 240000/10010=24000/1001 |

内部帧率名指针表 `raw0x330350` 独立确认 `2→29_97,3→25_00,4→24_00,5→23_98`。三个模板是可选参照，**不预选 fps**；不能把23.976或29.97写成精确24/30。

必须联动审查的字段（以row468/config95为参照，非可直接应用补丁）：

| 字段 | raw偏移 | 原值／作用 |
|---|---:|---|
| row picture u16/u16 | `0x3a2f16/+2` | 5760/3240；被`0x21d480/0x21d4a8`复制到CreateCh `+8/+0xa` |
| row/config ID u32 | `0x3a2ec0` / `0x3c8008` | 同为0x18aec；新增独立tuple需唯一身份与完整消费者，不能随机改ID |
| config picture u16/u16 | `0x3c7fec/+2` | config `+4/+6` |
| config width/height u32 | `0x3c801c/+4` | config `+0x34/+0x38` |
| config 内嵌CreateCh picture u16/u16 | `0x3c8072/+2` | config `+0x8a/+0x8c`；全316项与上述两组尺寸一致，不能漏改此副本 |
| config `+0x4c` u32 | `0x3c8034` | 8640=5760×3/2；被`0x2247f0`读到运行期；**其真实buffer语义未闭合，不能直接当InputBufferWidth** |
| VUI tick u16 / scale u32 | `0x3c80b6` / `0x3c80b8` | 8008 / 240000；原logger `0x21f4d4/0x21f50c`再次确认宽度 |
| DPB／RC／level／SPS | 整份二级config及CreateCh ABI | 必须保留并重新核算，不是只改宽高、tick/scale即可 |

## 4. FX30 DMM：类3已有backing，但容量不等于可用

`raw0x21c40c` 对普通HEVC按picture area和numeric rate分类。原代码面积上限33,177,600、pixel-rate上限995,328,000/s；面积超过8,847,360进入高分辨率类3（普通HEVC分支），但输入rate使用 `max(explicit input rate, raw0x279838(coding_rate))` 的特殊0/−1处理，不能直接用容器rational替代现场numeric值。

资源表 raw **`0x3926b8`**，每类16 B，顺序 `{CD,LD,Multi,ES}`：类2=`{0x486,0x474,0x477,0x47a}`，类3=`{0,0x473,0x476,0x479}`。2CORE路径的CD另从raw`0x32b6c0`取`{0x470,0x471,0x46f}`。**row401的`row+0x78=0, +0x7a=1`选0x470；row468/469/470的`+0x78=2, +0x7a=1`实际选0x46f**：原row复制到CreateCh `+2/+5`，`0x21d55c/60`再传入allocator的override index/enable。这一原字段差异已加入测试。不能把class3表内CD=0当成无缓冲，也不能只看到2CORE表第一项就默认0x470。**本报告6192×4128类3候选若从row468/469/470派生，保留index2，须接`unit0x46f→extent0x5c5`，容量`0x4c0000`（4.75 MiB）；3096×2064类2候选若从row401派生，则保留index0，接`unit0x470→extent0x5c6`，容量`0x260000`（2.375 MiB）。** 这是指定模板的静态映射，DPB/压缩CD需求与实际分配仍须验证。

FX30原DmmCfg的直接记录：

| 资源 | unit→extent（unit raw） | extent record raw | capacity | MiB | attr |
|---|---|---:|---:|---:|---:|
| 6K模板2CORE CD | `0x46f→0x5c5`（`0xf698`） | `0xdc00` | `0x4c0000` | 4.75 | `0x10000` |
| 4K模板2CORE CD | `0x470→0x5c6`（`0xf6a8`） | `0xdc78` | `0x260000` | 2.375 | `0x10000` |
| 另一路2CORE CD | `0x471→0x5c7`（`0xf6b8`） | `0xdc8c` | `0x260000` | 2.375 | `0x10000` |
| 类3 LD | `0x473→0x5c9`（`0xf6d8`） | `0x6838` | `0x7fd8000` | 127.84375 | `0x10f` |
| 类3 Multi | `0x476→0x5cc`（`0xf708`） | `0x684c` | `0x2408000` | 36.03125 | `0x10f` |
| 类3 ES | `0x479→0x5cf`（`0xf738`） | `0x6ce8` | `0x1229e800` | 290.61914 | `0x10f` |
| 类2 CD | `0x486→0x5df`（`0xf7d8`） | `0x6fb8` | `0x6020000` | 96.125 | `0x10f` |
| 类2 LD | `0x474→0x5ca`（`0xf6e8`） | `0x6d9c` | `0x3070000` | 48.4375 | `0x10f` |
| 类2 Multi | `0x477→0x5cd`（`0xf718`） | `0x6d74` | `0xd90000` | 13.5625 | `0x10f` |
| 类2 ES | `0x47a→0x5d0`（`0xf748`） | `0x6eb4` | `0x8449c00` | 132.28809 | `0x10f` |

unit为16 B记录；表中extent为20 B `{0,0xf,extent,capacity,attr}`，完整记录唯一且由inspector逐字节核验。公共unit0x485→extent0x5de在另一类 `{0,7,extent,…}` 记录中有0x200000容量；它不是video frame pool。

**类3 LD/Multi/ES均有独立容量记录，与A7C2缺记录的现象不同。** 但这些记录不提供当前RAM保留区、并发互斥、压缩CD布局或DPB帧数证明；不得相加当作可自由使用的整块RAM。

分配器调用为 `raw0x22b8a4(manager, SID=0x61003c, unit_type, flags, out)`。SID不是字节数。`raw0x21d5a8..0x21d614` 把地址/容量组交CreateCh：CD→`+0x18/+0x20`，LD→`+0x28/+0x30`，ES→`+0x48/+0x50`，Multi→`+0x38/+0x40`。分配失败后有打印错误但继续构造的路径；必须核实每组非零容量、实际backing、owner及close/free。仅返回1或进入ImolaCreateCh日志不算成功。

## 5. Full-height 3:2 的最小候选与输入布局阻塞

[独立sensor调查](opengate-sensor-binary.md)已在FX30原CP主帧记录中定位 `0xa000/0xa100=6192×4128`，并有同源半尺寸3096×2064。**这提供两个FX30尺寸候选的来源，不证明连续读出速率、有效区域或实际像素。** 按用户补充，优先最小的**3096×2064全FOV连续录像候选**，6192×4128保留为原全尺寸对照；全FOV仍须由源模式、ISP active rectangle和实际内容证明，不能只凭3:2比例。两者fps均未选择。

FX30自己的输入消费者 `raw0x2202d0..0x2204d8` 和限制表 `raw0x3ed09c` 已独立复核：

| InputFormat | row bytes | canvas width对齐 | 3096原宽 / 最小padded宽 | 6192原宽 / 最小padded宽 |
|---:|---|---:|---|---|
| 4 | `2W` | 8 | 通过 / 3096 | 通过 / 6192 |
| 5 | `5W/2` | 32 | **失败 / 3104** | **失败 / 6208** |
| 13 | `5W/4` | 64 | **失败 / 3136** | **失败 / 6208** |
| 14 | `6W/4` | 32 | **失败 / 3104** | **失败 / 6208** |

这不是套用A7C2规则：本轮读取FX30原表四项分别为`(4,2,1,8),(5,5,2,32),(13,5,4,64),(14,6,4,32)`；原指令使用除法/余数检查canvas width。

该函数的输入描述 `x20+0xe0` 为canvas width；`+0xe4/+0xe6` 为offset，`+0xe8/+0xea` 为target width/height。输出 `x19+0x24` 是InputBufferWidth，`+0x28` 是InputFormat；`+0xc/+0x10`是目标宽高，非零offset开启crop标记。**不能把visible picture、canvas和输出target混为一个宽高对。** 0 offset下的padded canvas能否在原SPS中只编码6192可见像素，本轮没有证明。

建议主线只实施一个隔离的普通movie试验profile，优先3096×2064；不存在可直接发布的physical安全patch。两档的**独立host比较**为：

| 原源picture | pixel area | numeric24 / 25 / 30的pixel-rate | 普通HEVC资源类 | 其它有界rate例子 |
|---|---:|---|---:|---|
| 3096×2064 | 6,390,144 | 153,363,456 / 159,753,600 / 191,704,320 | 2 | numeric50/60/100/120均通过通用上限，仍类2；不证明源或encoder支持这些速率 |
| 6192×4128 | 25,560,576 | 613,453,824 / 639,014,400 / 766,817,280 | 3 | numeric50起超过995,328,000，当前原分配器拒绝 |

原 `raw0x279838` 在0..14内查 `raw0x330290` 的15个u32，内容为`[60,50,30,25,24,24,120,240,100,200,400,480,1000,10,10]`；越界返回0。上表按原numeric rate，而不是直接用29.97/23.976的rational做资源判定，假定没有更快explicit input rate，普通HEVC/usecase1，不借still或AVC-intra override。两档均小于原面积上限33,177,600。

对应缓冲候选：3096用类2 LD/Multi/ES=`0x474/0x477/0x47a`，容量48.4375/13.5625/132.28809 MiB；6192用类3=`0x473/0x476/0x479`，容量127.84375/36.03125/290.61914 MiB。CD依所复制模板另选：4K row401→0x470=2.375 MiB，6K row468等→0x46f=4.75 MiB；未证明缩小picture后仍应保留或切换该CD策略。format5单帧行宽×canvas-height模型分别为`3104*5/2*2064=16,016,640 B`、`6208*5/2*4128=64,066,560 B`；它们**不是**LD/Multi/DPB布局证明，不能将小于某个extent当作持续分配成功。

最小接线清单如下：

1. **源帧契约**：等待CP原模式到有效图像的width/height/rate证据；保持3:2完整内容，不能通过上下裁切变成16:9。3096×2064与6192×4128都有本轮FX30源记录，先以较低面积的3096候选推进。先让显式虚拟CMOS提供真实逐帧内容，实际帧率由该契约和时序决定。
2. **AP/MPR主路**：新增隔离的3:2普通录像组合或显式功能profile的尺寸扩展；接原`SetEncOpenParam` picture、ES aspect、rate、quality、chroma/bitlen及其查询/metadata消费者。不要全局覆写原combo5/7使所有4K行为改变，也不要借HEIF接口。
3. **MPcode桥**：在原MC/sfmc→resource转换处核对上表所有实际字段；闭合wire enum到内部rate enum、stream14、quality、scan、usecase与picture。不增加空ACK或绕过unsupported-format失败。
4. **最小codec模板**：若沿现有HS主路保持42010/progressive/单路，3096可参照现有4K row401/config28的结构，6192可参照row468/469/470；按实际rate另择完整模板，不强定29.97或复制未对应的VUI。新增独立CreateCh tuple及二级config，同步三组config几何、ID、VUI、RC/level/DPB和SPS，而不是把既有16:9行直接改坏。316/689的终止规则和表搬迁消费者也须由builder处理。
5. **输入布局**：对format5，3096×2064的最小算术canvas为3104×2064，6192×4128为6208×4128；保留各自原visible/target，建立真实plane、stride及padding内容。必须验证原consumer和SPS conformance window。若原ASIC形式无法证明，只能在明确的功能硬件模型中定义该布局，不能标作Sony物理格式兼容。format4的8对齐较宽松，但不能将其8-bit分支偷偷用于10-bit tuple。
6. **缓冲**：先使用FX30类3原unit映射调查分配，无证据不盲目扩大。LD、Multi、ES背后确有记录；compressed CD/DPB/ref、source/YC pool、ES/VBV、RAM保留与并发均逐项验算。`2W×H`或packed420等host算式只是单帧存储模型，不能证明Multi/LD/DPB兼容。
7. **原成片链**：原AP触发→虚拟CMOS帧→实际encoder模型消费→原MPR/Fsys写虚拟SD→读回独立解码；核对SPS coded/visible size、时间基、帧数和每帧内容连续性。当前所有实际消费/成片标志保持false。

本轮不选择6144×4096或A7C2传感器模式。两档各自的pixel-rate通过不证明源读出速率、目标对齐或连续编码能力。主线可运行脚本的显式`--candidate/--rate`做条件核算；默认报告同时列出两档**源尺寸的host对照**，没有将任何fps选成实际capture模式。

## 6. Evidence → Finding → Path

| E-id | source_ref / raw excerpt | 复核 | content_hash |
|---|---|---|---|
| E1 | 原nflasha3 FAT12 `AV-CAM.BIN` 与四原件身份 | inspector默认运行；FAT header/chain/成员SHA全部检查 | §1样本SHA |
| E2 | libmpr普通`d18d8→d13f8→2829d0`与0x98消息字段；MC0x520发送ABI | 下方kuna/objdump；原dynsym、原指令 | §1 MPR；InfraAvbbc SHA见§2.2 |
| E3 | `224490` loop bound689、`392758`行、`22477c`→`3c20e8` config及sentinel | inspector原指令和全表断言 | §1 AV |
| E4 | `21c40c`→unit；DmmCfg unit/extent/capacity唯一记录 | inspector逐项固定原记录 | §1 AV/DMM |
| E5 | `2202d0..2204d8`及`3ed09c`限制表 | inspector四项InputFormat原字节与对齐原指令 | §1 AV |
| E6 | FX30 CP6192×4128 full-height主帧记录 | 独立[sensor报告](opengate-sensor-binary.md)；本worker只引用，不重做CP | CP SHA见该报告 |

| F-id | 结论 | evidence_ids | confidence/status |
|---|---|---|---|
| F1 | 普通689行与HEVC316项无现成3:2；6K/8K通用资产不等于FX30支持 | E1/E3 | high，源扫描确认 |
| F2 | 类3 LD/Multi/ES已有backing；真实分配/容量足够仍未知 | E1/E4 | high，静态确认 |
| F3 | 6192不能原样作format5 canvas；需分离visible/canvas/target | E5/E6 | high，原规则确认；padding接受为candidate |
| F4 | 普通EncOpen及AV CreateCh两端已定位，MPcode完整字段转换尚未闭合 | E2/E3 | high，部分callflow确认 |

P1（callflow，F4）：普通AP→MPR主路→0x210/0→AVBBC/MC消息；**停止点为完整MPcode/sfmc/resource逐字段桥**。原AV resource wrapper→普通689行匹配→二级config→分配→ImolaCreateCh另段静态闭合（E2/E3/E4），没有宣称这两段在实际运行中已经接通。

P2（solve，F1/F2/F3）：FX30原full-height模式证据→单独3:2 movie profile→同步三组config与输入canvas/target→类3分配核实→原成片内容验收。当前只完成源定位与host检查，profile实现和最后两步由主线负责，未执行。

Timeline：先固定原件与提前事实落档→全689/316扫描得无3:2→独立发现FX30类3容量记录→核对普通/still分派与0x98主路→从FX30原输入表确认6192对齐阻塞→交付只读检查与条件候选。

## 7. 复现与验证边界

从项目根执行，只读stdout输出JSON，不创建文件：

```sh
python3 -B final/fx30-qemu/tools/inspect-fx30-opengate-codec.py
```

需要评估某个**显式假设**时，width/height/rate必须一起给出。例如以下只验证host算术，不选择或证明该fps：

```sh
python3 -B final/fx30-qemu/tools/inspect-fx30-opengate-codec.py \
  --candidate 6192 4128 --rate 24000 1001
```

可指定其他原件位置 `--work-dir /path/to/fx30-qemu-work`。SHA不匹配、FAT错误、未知表结构及非法候选均失败退出。没有patch、媒体、写盘、网络、QEMU或设备调用。`python -O`亦保留验证（显式ValueError，不依赖assert）。

原反汇编与反编译复核：

```sh
kuna decompile scratch/fx30-qemu-work/usr/lib/libmpr.so 0xd18d8 --addr --mode fast
kuna decompile scratch/fx30-qemu-work/usr/lib/libmpr.so 0xd13f8 --addr --mode fast
kuna decompile scratch/fx30-qemu-work/usr/lib/libmpr.so 0x2829d0 --addr --mode fast
# raw副本只存scratch；此命令只读取它。
aarch64-linux-gnu-objdump -D -b binary -m aarch64 \
  --start-address=0x224490 --stop-address=0x22493c \
  scratch/fx30-qemu-work/derived/opengate-codec/av-cam.bin
kuna decompile scratch/fx30-qemu-work/derived/opengate-codec/av-cam.bin \
  0xffffffc00121c40c --addr --mode fast --raw-image \
  --target AARCH64:LE:64:v8A --base 0xffffffc001000000
```

方法参考[A7C2 OpenGate报告](../../../a7c2-re/report/2026-10-19-cmos-input-path/OPENGATE-6K-DIRECT.md)和其verify_hevc_6k.py的row→config→DMM→输入布局核验顺序。**没有继承A7C2的sensor、容量或地址**。技能附属tool-index最初相对路径缺失，后从现有router目录取得precedent/证据契约；本轮实际使用系统Python、kuna与AArch64 objdump，无安装或配置修改。

本轮集中验证通过：**5 tests + 5 subtests passed（0.12s）**，覆盖原资产完整读取、689行movie/still分类、222个HEVC唯一config关联、实际CD selector、双源尺寸padding/class、rate上限、非法geometry/rate、FAT坏签名与循环拒绝。另以`python -BO`执行默认inspector通过，3096/6192的显式29.97条件核算通过；无skip。

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest \
  final/fx30-qemu/runtime/analysis/test_fx30_opengate_codec.py -q
```

实际VM/分配/编码/成片均未验收，MPcode完整转换仍未闭合，因此本轮**不生成安全patch，不加假UI**。原始解析输出仅存本机scratch，不加入公开资产清单。
