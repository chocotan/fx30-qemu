# FX30 HEVC30／25：共享查询与编码参数匹配

**原共享查询在普通HS4K的raw2／3上明确断言；接入HS24实参后，quality14仍会被原画质查询表拒绝。** 本轮只追`infra_wrapper_mpr::detail::convert2MovieMainParams@0x2e6b004`与其后MPR参数匹配，不重做11个生产者、remote或system-frequency，不改现有消费者源码，不运行VM、不提交、不生成媒体文件。

目标原`appFw.so`为`79,032,104` B，实算SHA-256 `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`。本轮同时读取原`usr/lib/libmpr.so`，SHA-256 `2ba4e927c2f9eef19802c46adbce8de3902536af300a9827b22356658924e9ce`，AArch64 ELF64。以下地址均为各自原ELF VA，本文不会把静态数据匹配称为编码硬件消费。

## 1. 已证普通入口及拒绝路径

E1：原函数入口`appFw+0x2e6b004`，函数名字符串`+0x39933b8`。`+0x2e6b014`将普通HS4K实参`w3`保存到**w22**；`+0x2e6b050`调用`is_sq_exposure_mode@0x2a4e424`。只有其返回false才经`+0x2e6b060`进入普通格式分派`+0x2e6bf88`。该层不能与原S&Q分支混用。

E2：普通格式表`+0x398d62c`为7个signed16 delta，基址`+0x2e6bfa8`，索引`filefmt-5`；**filefmt6→`+0x2e6c154`**。此时w22仍是HS原帧率。原`+0x2e6c154`的`cmp w22,#6; b.hi +0x2e6c19c`保持非法帧率guard。

E3：原HS rate表`+0x398d64c`的7B为**`53 53 0a 0a 51 00 00`**，signed8×4加`+0x2e6c174`：

| raw | 目标 | 实参／行为 |
|---:|---:|---|
| 0／1 | `0x2e6c2c0` | 取`[x29+0x98]`，原HS60／50画质 |
| 2／3 | `0x2e6c19c` | 原断言，业务行`0x1f24` |
| 4 | `0x2e6c2b8` | 取`[x29+0xa0]`，原HS24画质 |
| 5／6 | `0x2e6c174` | 取`[x29+0xa8]`，原HS120／100画质 |

F3→P3：最小rate接线是`+0x398d64e`两项**`0a 0a → 51 51`**，使新率使用原HS24实参，而不是改w22为4或借原S&Q帧率。

## 2. quality14拒绝及原支持叶

E4：原HS共享quality hook为`+0x2e6c178`，原4B **`00 10 00 51`**，即`sub w0,w0,#4`。随后执行原unsigned范围检查，并以`+0x398d654`的24B表、基址`+0x2e6c19c`选择叶。原quality14落**`+0x2e6c228`**断言，业务行`0x1f57`；仅改rate表不能接通140M。

E5：已由原指令核对的新率四组原叶／尾：

| 新quality | 入口 | 原查询结果 |
|---:|---:|---|
| 14 | 新小dispatcher先`x1=x29+0x80; w0=140`，转`0x2e6c2d0` | 原HS42210尾部，VideoParamComb=7 |
| 17 | `0x2e6c340` | 100 Mbps，VideoParamComb=5 |
| 24 | `0x2e6c358` | 50 Mbps，VideoParamComb=5 |
| 27 | `0x2e6c364` | 30 Mbps，VideoParamComb=5 |

HS422查询尾`+0x2e6c2d0`的24B原字节为`20cc1fb8004103f000402c913cfbff97000c40b9800200b9`。它先通过`str w0,[x1,#-4]!`构造Mbps键，再查原map`+0x968fb10`，回填DefStruct::VQuality并选择组合7。**进入这个尾之前必须完整设置x1，不能直接跳进中间或借S4K／AVC的组合叶。** 原420叶最后选择组合5。

F5→P5：在原hook新增只对**w22 raw2／3**生效的dispatcher；quality14按上述设置接原HS422尾，17／24／27到各自原叶，其它值到原quality断言；其它rate重放原`sub w0,w0,#4`并回原hook+4。保留原raw寄存器、rate guard、原quality表／guard／失败、S&Q及其它filefmt。

[质量报告](hevc30-quality-binary.md)的E7已记录同一查询点，本轮使用原objdump及表字节独立复核。A7C2权威`quality-chain/production_patch.py`与`consumer-patches/additional_patches.py`区分生产端和查询端，不能用11个MPR生产者已修证明此共享查询已经支持。

## 3. 主线实际失败与稳定补丁组件

主线提供原VM运行`20261104-030412-fx30-hevc30-native-select-retry`的失败：after14可高亮29.97p，但ENTER press后ui-log记录`assert infra_wrapper_mpr.cpp:7972 (0x1f24)`、函数`convert2MovieMainParams`，随后`AppFw stop_all_threads_timeout`，release未消费。**这是主线提供的实际运行证据，与E3原raw2拒绝点一致**；本工作代理未启动或操作该VM，也没有把它改记为成功。原失败由主线保全。

已交付独立 [fx30_hevc_matching.py](../../tools/fx30_hevc_matching.py) 和 [test_fx30_hevc_matching.py](../../runtime/analysis/test_fx30_hevc_matching.py)，不修改原11-producer／remote组件。接口：

```python
# original和统一layout由主线builder提供；无需菜单ID。
chunks, relatives = matching.prepare(original)
edits, retargets = matching.connect(original, layout)
evidence = matching.verify(original, candidate, layout)
```

`prepare`固定SHA及本层源preimage，返回**一个80B RX chunk、0条RELATIVE**。`connect`返回**3条编辑、0个retarget**：2B rate表、4B原hook分支、80B新代码。主线将chunk与其它组件统一追加后再connect及apply_existing；本组件不执行文件写入。

分派器保持原w22，只有raw2／3允许14／17／24／27；14设置完整x1／140并接原HS422尾；17／24／27重放原SUB后由原表进入原420叶；其它新率quality走原`0x2e6c228`失败。其它rate重放原SUB回`0x2e6c17c`，原range guard、原quality表、旧24p的14拒绝及16／17／23／24／27原行为保留。原SQ半部、其它filefmt和frame输出尾均逐字节保护，没有新增模型值、改旧帧率寄存器或修改libmpr。

验证包括：单独`_source(original)`全部断言通过；共享ELF追加／编辑器仅在主机内存接线并读回；新率8组合法query、raw0..9／u32非法值×quality0..32／非法值的有限A64分支求值；140尾的x1完整设置；原rate／quality guard、SQ、frame尾、原码率种子和新代码篡改拒绝；允许独立producer编辑。首轮14 passed（3.53s，无skip）；交回冻结复核再次为**14 passed（3.55s，无skip）**，单独`_source(original)`全部断言通过。证据返回`query_patch_verified=true`、`encoder_matching_verified=false`、`recording_verified=false`。没有运行原VM，组件通过不代表原失败已经运行复验通过。

按主线要求，之后只继续本文的libmpr静态报告，**不再修改matching组件或测试**。冻结SHA-256：`tools/fx30_hevc_matching.py = 4a3ced55fadf46d14f81f8b71099f7d3da78cf465c4f5120677ff12e4c13e507`；`runtime/analysis/test_fx30_hevc_matching.py = 5a140085360d441621d42ac7844a303ae856acc4de700f1f3f97a42adfdabb22`。

```sh
python3 -m pytest runtime/analysis/test_fx30_hevc_matching.py -q
```

## 4. 原码率数据与枚举命名空间

E6：原初始化`appFw+0x169395c..0x1693994`向构造器`+0x2e72980`传入26项、每项8B的种子范围**`+0x398d950..0x398da20`**，建立原map`+0x968fb10`。四项键值已直接读回，且与`libmpr::GetVQuality(unsigned short)@0xc9c04`原分支及`pconv::GetVideoBitrate@0x2c0d0c`原表相符：

| quality model | AP生产端VQuality／color | Mbps键 | 查询后DefStruct::VQuality | libmpr GetVideoBitrate原返回值 | VideoParamComb |
|---:|---|---:|---:|---:|---:|
| 14 | 15／1 | 140 | `0x25`（37） | 140000 | 7 |
| 17 | 13／0 | 100 | `0x0c`（12） | 100000 | 5 |
| 24 | 8／0 | 50 | `0x0e`（14） | 50000 | 5 |
| 27 | 5／0 | 30 | `0x29`（41） | 30000 | 5 |

**AP生产端码与DefStruct::VQuality不是同一编号。** 查询修复继续查原Mbps映射，未把生产端15／13／8／5直接写进libmpr的DefStruct字段。原140键及37值已存在，不新增或篡改码率map。

E7：`libmpr::g_videoParamComb@0x2cb138`每项24B。原组合5／7的六word分别为`(1,0x08700f00,1,0,1,0)`与`(1,0x08700f00,1,1,1,0)`；它们正是原HS420／HS422查询叶使用的组合。该表是参数类别描述，**不是八组fps×码率的实际CreateCh匹配表**。

E8：已由原指令和两个原跳转表独立核对rational及codec帧率转换：

| DefStruct::FrameRate | rational表`0x2e0a84`（基址`0x2c0e34`） | numer／denom | codec表`0x2e0a78`（基址`0x2c0d50`） | FramePerSec／两个u8输出／return |
|---:|---:|---|---:|---|
| 3 | `0x2c0e60` | 30000／1001 | `0x2c0d80` | `3,1,0; return1` |
| 2 | `0x2c0e58` | 25／1 | `0x2c0e08` | `2,1,1; return1` |

rational入口为`pconv::ConvertFrameRateToNumerAndDenom@0x2c0e14`，codec入口为`pconv::ConvertFrameRateForCodec@0x2c0d30`，二者原guard均为`u32(frame)<=11`。codec越界路径`0x2c0dd4`明确写`FramePerSec=0xff`、两个u8为0／0xff，并返回0。rational越界路径`0x2c0ea0`则**写30000／1001后打印`Conv ERROR!`**，因此只见numer／denom为29.97不能证明合法枚举输入。AP生产端15／13必须与这里DefStruct编号3／2分开。

原共享函数`+0x2e6ce50..0x2e6ceac`的frame输出尾在组件中保持字节不变；这些独立转换存在不能单独证明运行时整个上游传参已正确。

E9：另有导出原表`mpr::pconv::m_vpcSt@0x2e0bb0`，364B、13行×28B。行5为`(1,0x08700f00,3,1,0,1,0)`，行7为`(1,0x08700f00,3,1,1,1,0)`。其GOT槽为`0x2f9d90`，本轮针对该槽定位到原引用`0x118d48/0x118d54`与`0x11d588/0x11d598`。这些引用点未落在可用dynsym的带size函数范围，暂未建立完整消费者身份，**不将m_vpcSt或g_videoParamComb误称完整fps×bitrate编码匹配表**。

## 5. 编码匹配当前仍未闭合

已读的有界调用链：

- `libmpr::SetMovieRecParam@0xf0ff0`复制参数到原状态、设置后继处理并返回0；该返回本身不是编码器接受。
- `CheckMovieRecParam@0xcc4d4`保留invalid组合／VQuality／FrameRate等检查及其它录制条件；未在此函数找到八组完整HEVC通道tuple表，不能据此声明它们均可创建通道。
- `GetCodecInfoForCodec@0xcd40c`按原VideoParamComb类别及stream选择codec信息；不是fps×码率的完整匹配器。
- `Codec::EncOpen2@0x282dd4`构造消息`0x210 / command5`，拷贝`0x130` B并调用`SendMsgToAvbbc@0x27e0f8`。只证明原发送路径，未执行原接收端或编码硬件。
- `libInfraAvbbc.so`（SHA `87a2246084567abca0e43228b5289bc728839a13ab4251e92828ea4c463e3c26`）的`ExecCmd_SetEncParam_Multi@0xc832c`与`SetEncParamSpeedup@0xbdb08`主要从已有参数槽复制`0xe0/0x98` B后发送状态消息。本轮没有把这些复制／消息返回当作原编码参数表匹配。

**当前结论是“已精确修复共享query的已知拒绝，原rational／码率单项转换数据已存在；实际八组HS30／25编码参数匹配未证”。** 后续应沿AVBBC参数提供者／编码通道接收端核对完整tuple和拒绝原因，优先结合主线统一build后的真实消费栈。本轮按主线要求先交回稳定小组件，不为未定位的encoder matching扩patch。

未运行VM、未commit、未生成媒体；没有以成功ACK、主机媒体或独立生成文件替代原消费。

## 6. 复核命令

```sh
sha256sum scratch/fx30-qemu-work/usr/lib/appFw.so scratch/fx30-qemu-work/usr/lib/libmpr.so
aarch64-linux-gnu-objdump -d --start-address=0x2e6b004 --stop-address=0x2e6b084 scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2e6bf88 --stop-address=0x2e6c390 scratch/fx30-qemu-work/usr/lib/appFw.so
```

libmpr映射的只读内容校验已执行通过：固定libmpr SHA、四个DefStruct::VQuality原返回值、两张原帧率表的2／3目标均逐项断言；没有加载或调用该ELF。关键复核命令：

```sh
aarch64-linux-gnu-objdump -d --start-address=0x2c0d0c --stop-address=0x2c0ec4 scratch/fx30-qemu-work/usr/lib/libmpr.so
kuna decompile scratch/fx30-qemu-work/usr/lib/libmpr.so 0xc9c04 --addr --mode fast
kuna decompile scratch/fx30-qemu-work/usr/lib/libmpr.so 0xf0ff0 --addr --mode fast
kuna decompile scratch/fx30-qemu-work/usr/lib/libmpr.so 0x282dd4 --addr --mode fast
```

主线更正的实际文件格式观察点为**model399／getter `0x1de69f4`**；先前误用getter394得到1的旧日志作为错误观察点的否定结果保留，本文不以它证明真实filefmt。此更正来自主线运行调查，本工作代理未另外运行VM。

本轮只新增matching组件、对应测试及本文；组件交回冻结后只修改本文。现有`fx30_hevc_consumers.py`与主线其它组件保持原样。共享query补丁的host验证与实际编码匹配／成片证据分别报告。
