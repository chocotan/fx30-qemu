# FX30 HEVC30／25 下游消费者：静态证据与补丁组件

**原 FX30 已定义 HS4K 的 30p／25p 枚举，但允许表禁用这两值，普通录像参数的帧率及画质分派也都拒绝它们。远端当前值转换已经支持 30／25，远端 HS 支持列表则缺两项。不能原样移植 A7C2 补丁。**

本次在原只读调查基础上，按后续授权新增 `tools/fx30_hevc_consumers.py` 与 `runtime/analysis/test_fx30_hevc_consumers.py`。组件只返回内存中的 chunks／显式编辑，不写文件；没有启动 VM、改原件或固件、改其它主线代码或提交。不重复菜单 parent 调查，不声称 UI 选择或实际录像通过。原件 SHA-256 已多次实算为 `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`，大小 `79,032,104` B。

## 对照与解释边界

A7C2 权威参考为 `final/a7c2-re/report/2026-11-01-hevc30-ntsc-retest/` 的 `README.md`、`TECHNICAL.md`、`source/README.md` 和 `source/implementation/`。相关源码入口为：

- `patch_appfw.py`：普通录像 AP frame code 与原 HS24 画质来源。
- `development/consumer-patches/additional_patches.py`：其余 16 个参数生产者。
- `development/consumer-patches/system_frequency.py`：原格式 6 的系统频率转换。
- `development/consumer-patches/remote_frame_rate.py`：远端当前值与七项支持列表。

A7C2 原件 SHA 为 `2ea02f7ecbc5bb917316fe8ef4ce5ffd87eb66efaae78ba2ce11420552df539b`。其必要语义是：新增 HS30／25 允许值，保持 raw 2／3；转换为正确 AP frame code 15／13；选择正确的 HS 画质来源及码率组合；修齐系统频率、远端当前值及支持列表。仅显示菜单项不能证明成功。其 VM 验收限选择、往返与格式重入，实际编码及成片仍未验收。

主会话最终纠正的命名空间为：HS4K **model PID `0x39c`**，HS60／50 画质 **model `0x3a4`**，HS24 画质 **model `0x3a5`**；`PRM_name` 数组 `0x411b6e0` 中的 HS **`0xdc` 是 exclusion ID**，HS60／50／HS24 画质的 exclusion ID 分别为 **`0x7ff/0x800`**。两组编号不得混用。本文注册／setter相关的 PID 均指 model namespace。本轮复用既有 `fx30-static-init-disasm.txt` 核对了 model 注册。A7C2 的 PID1302、owner、UID、地址、输出码和补丁字节均不能直接套用。主会话说明当前 QEMU 默认为 general movie1、official seed 原 PAL50p，无需 still 桥；本轮未运行或修改该环境，以下结论不依赖另加 still 桥。

以下地址均为原 ELF VA／`appFw+offset`。RX PT_LOAD 为文件偏移 0、VA 0、长度 `0x3d1392d`，本文代码与只读表可按 VA 直接读取原文件。RW PT_LOAD 为文件偏移 `0x3d13d38`、VA `0x3d23d38`，**RW 文件偏移须减 `0x10000`**；BSS 地址仅是静态 getter 的返回地址，未读取运行时值。

## 1. 原 HS 枚举数值与允许集合

**30／25 的枚举数值已经存在，不需要重新发明枚举或重排原值；需要接通被禁用的值。**

E1：原名称数组通过 `.rela.dyn` 的 `0x41231c8..0x4123208` 指向如下名称。E2：原 HS 静态注册 `0x1650fc8..0x1651010` 给构造器 `0x295f5ec` 传入表 `0x37e5f98`，随后写入 PID `0x39c` 并注册；每项是 `{u32 raw,u32 allowed}`，构造器按 8B 步长建立键值映射。该表已逐项读回：

| raw | 原枚举名后缀 | 名称 VA | 原 allowed |
|---:|---|---:|---:|
| 0 | `REC_FRAME_RATE_60P` | `0x39e05cb` | 1 |
| 1 | `REC_FRAME_RATE_50P` | `0x39e060a` | 1 |
| 2 | `REC_FRAME_RATE_30P` | `0x39e0649` | **0** |
| 3 | `REC_FRAME_RATE_25P` | `0x39e0688` | **0** |
| 4 | `REC_FRAME_RATE_24P` | `0x39e06c7` | 1 |
| 5 | `REC_FRAME_RATE_120P` | `0x39e0706` | 1 |
| 6 | `REC_FRAME_RATE_100P` | `0x39e0746` | 1 |
| 7 | `REC_FRAME_RATE_24_00P` | `0x39e0786` | 0 |
| 8 | `REC_FRAME_RATE_INVALID` | `0x39e07c8` | 1 |

完整原值为 `[(0,1),(1,1),(2,0),(3,0),(4,1),(5,1),(6,1),(7,0),(8,1)]`。**INVALID 的 allowed=1 是原数据，不代表用户可选择 INVALID**，不可顺手清零或按普通帧率解释。对应 30／25 的 allowed word 在 `0x37e5fac`／`0x37e5fb4`；只改这两个 word 仍不足以覆盖菜单规则及消费者。

FX30 此枚举有 24.00P 槽和独立 INVALID 槽，不能把 A7C2 的七项范围检查、菜单所有者及表长度直接复制过来。

## 2. 已经接受原 HS 值的通用选择器

E3：`model::determine_movie_rec_frame_rate` 入口 **`0x2a4ef70`**，函数名字符串 `0x37feb98`。原指令先对格式减 5，通过 `0x37fd0f0` 的字节分派表选择参数；格式 6 的叶为：

```asm
0x2a4ef94: mov w0, w2
0x2a4ef98: ret
```

函数签名明确第二个帧率实参为 `setting_movie_rec_frame_rate_xavc_hs_4k_decl_type`。因此格式 6 原样返回 HS decl，**该层不因 raw 2／3 断言**；修改这层来把 30p 伪装成 24p 没有依据。格式范围外的原断言及格式 12 返回 INVALID8 保持其原语义。

## 3. 原普通录像参数：帧率及画质两处拒绝

E4：最初有界核对 `sequence_set_movie_rec_param` 对应模板实例，入口 **`0x2beab58`**；其完整函数名字符串为 `0x3934638`，包含 `mpr_SetMovieRecParam_in_t_builder<...sequence_set_movie_rec_param::scoped_read_model>::determine_frame_rate_and_movie_quality_and_yuv_color_space`。后续实现阶段只沿这一精确方法名及HS24 load／guard机器码扩展，逐一匹配了下文列出的11个实例；没有全函数反编译。

已证的 caller → getter → 数据来源：

| 原 callsite | getter | 原指令行为／来源 |
|---|---|---|
| `0x2beaba0` | `0x29349a0` | 返回 HS 普通录像 current 存储 `0x831dbb4`，随后读入 `w27` |
| `0x2bead6c` | `0x29349b4` | 在特殊格式读取路径返回相邻 HS decl `0x831dbb8`，同样读入 `w27` |
| `0x2beabb0` | `0x2934b08` | HS24 普通画质 current 存储 `0x831dcc8`，缓存到 `[x29+0xb4]` |
| `0x2beba98` | `0x2934f68` | 另一路的帧率来源 `0x831e168`；不能与上述普通 HS getter 混称同一字段 |

普通电影曝光 gate `0x2beaee0..0x2beaef0` 经 `0x2a4e33c` 进入 `0x2bee56c`。该格式分派用 `0x393272c`；格式 6 指向 **`0x2beb0c0`**，以原 `w27` 查 HS frame-code 表。后续普通 HS 画质由 **`0x2bee608`** 再按同一 `w27` 查表。这两张表原件都拒绝 raw 2／3：

| 消费 | 表／基址 | raw 0/1/2/3/4/5/6 的结果 |
|---|---|---|
| 普通 HS AP frame code | `0x3932620`，signed8×4 + `0x2beb0e0`；原字节 `00 1b 23 23 1d 1f 21` | `20,18,断言,断言,10,22,21` |
| 普通 HS 画质来源 | `0x393273c`，signed16×4 + `0x2bee628`；原字节 `da f6 da f6 6a f7 6a f7 10 f7 45 f7 45 f7` | `0x2bec190,0x2bec190,断言,断言,0x2bec268,0x2bec33c,0x2bec33c` |

第一张表 raw 2／3 均到 **`0x2beb16c`**，业务断言行 `0x271`；其 guard 仍为 `raw<=6`。合法叶通过 **`0x2beb0e4`** 写 `[x24+0x40]`。第二张表 raw 2／3 均到 **`0x2bec3d0`**，业务断言行 `0x479`；HS24 叶 **`0x2bec268`** 从 `[x29+0xb4]` 取已缓存的原 HS24 画质，再减16、检查范围、转换码率与色彩字段，最终写 `[x24+0x48/+0x4c]`。

F4 → P4：仅把 HS 模型 allowed 改成 true 后，普通录像参数仍存在确定的断言路径。最小语义修复是为 raw2／3 输出 AP frame code **15／13**，并明确接到本实例的原 **HS24 普通画质来源**；不能只消除第一处断言，也不能借 S4K 或 S&Q 画质。FX30 同一函数原有 **`0x2beba18`**（`mov w0,#15; b 0x2bebc64`）和 **`0x2bebdf4`**（`mov w0,#13; b 0x2bebc64`）证明 AP code15／13 的原叶及完整后继 store；该 store 写 `[x24+0x40]`，随后进入格式画质分派。相对当前 signed8 dispatch base `0x2beb0e0`，两叶 delta 分别为 **590／837**，超出 signed8，**不能把它们的低字节硬塞入原7B跳转表**。

供主线复用的更小候选是沿 A7C2 的直接值表语义：将 `0x3932620` 七个表字节改为 AP code **`14 12 0f 0d 0a 16 15`**，保留 `0x2beb0c0` 的 `w27<=6` guard 和 `0x2beb0d0` 的字节 load，将 `0x2beb0d4..0x2beb0dc` 原 `adr/add/br` 三指令换成 `b 0x2beb0e4; nop; nop`，从**本 HS 路径自己的 store `0x2beb0e4`**继续，原 `w27` 不变。对应12B候选指令字节为 `04 00 00 14 1f 20 03 d5 1f 20 03 d5`。这只是本实例的静态候选，本文没有写入二进制，也没有声称已覆盖其余模板。

画质表的最小可复用原叶是完整 **`0x2bec268`**，不能跳过它的 `ldr w0,[x29,#0xb4]`。`0x3932740/0x3932742`（raw2／3）原 signed16 delta 字节 **`6a f7 6a f7`** 可候选改为与 raw4 相同的 **`10 f7 10 f7`**；该 delta 为 `(0x2bec268-0x2bee628)/4=-2288`。原范围检查、画质减16、码率／色彩转换和断言均保留。画质组合是否适用于30／25仍须另外验证。

另有表 **`0x39326ac`** 的七个 signed16 delta 为 `[201,203,0,0,207,104,115]`，基址 `0x2bebac0`，raw2／3 也直接落该断言。它属于经 `0x2934f68` 读取的另一分支；**不要把它误标成上面普通 current HS 帧率表，也不要为普通 HS30 顺手扩大 S&Q**。

`infra_wrapper_mpr::detail::convert2MovieMainParams` 的另一个入口已由函数名字符串 `0x39933b8` 锚定到 **`0x2e6b004`**。其签名没有独立 HS4K30／25 画质实参，仍列 HS60／50、HS24、HS120／100 三组；本轮只检查邻近分派，没有完成其普通分支参数匹配证明。不能据此宣布 MPR／编码参数全链已经支持30／25。

## 4. 远端当前值已支持，HS 支持列表缺项

E5：`remote_presenter::set_recording_frame_rate_setting_movie` 入口 **`0x2319604`**，函数名字符串 `0x312e050`。格式字段快照 `[x19+0x341c]`，格式 12 会改读 `+0x3420`；原格式分派表 **`0x3122390`** 的字节为 `00 1d 26 2f 38 41 4a`。格式 6 指向 **`0x2319810`**，读取 HS 快照字段 **`+0x698`**，表指针来自 `[x29+0x110]`，数量 5。

### 支持列表

E6：初始化从原 **`0x3123648`** 拷贝 `0x50` B 到该 scratch，五条 16B 项为 `{raw:u32,owner:u32,menu_UID:u32,remote:u8,pad[3]}`：

| raw | owner | 菜单 UID | remote |
|---:|---:|---:|---:|
| 0 | `0x21` | `0x79` | 3 |
| 1 | `0x21` | `0x7a` | 4 |
| 4 | `0x21` | `0x7b` | 7 |
| 5 | `0x21` | `0x7c` | 1 |
| 6 | `0x21` | `0x7d` | 2 |

F6 → P6：HS 原列表没有 30／25。相邻 S4K 七项表 **`0x3123698`** 有 raw2→remote5、raw3→remote6，但 owner 是 **`0x22`**，UID 为 `0x81/0x82`，不可冒充 HS 的 UID。扩表应使用实际注册的 HS owner21 行及正确 UID，并同步数量、拷贝范围和 scratch／对象边界。

精确修改锚点：**`0x23196d4`** 形成原源表指针 `x21+0xb0`，**`0x23196dc`** 设置拷贝长度 `0x50`，**`0x2319820`** 设置 helper 项数5，**`0x2319824`** 调原 helper `0x231901c`。HS scratch 是 `[x29+0x110,x29+0x160)`；下一份已初始化列表从 **`x29+0x160`** 开始。**七项需要 `0x70` B，不能只把 memcpy 的0x50改成0x70**，否则会覆盖相邻列表，且后续初始化也可能反向覆盖新增项。应由主线安排独立足量空间及正确HS行，回到原 `0x2319824` helper／`0x23197bc` 通知公共路径。

原 helper **`0x231901c`** 检查 owner 支持 `0x22e8970`、UID 支持 `0x22e89dc`、抑制 `0x22e8a58` 和容量，再构造列表；这些原判断必须保留。原函数还会根据 PID `0x73` 对输出编码再次转换，不能只复制裸 remote byte 当作所有模式的最终编码。

### 当前值

E7：通知函数 **`0x23199b0`** 调 **`0x2301f38`**，其函数名字符串 `0x312e7f8` 为 `set_current_value_recording_frame_rate_setting_movie`。它按格式 6 同样读取 HS **`snapshot+0x698`**，调用共享 **`0x22e8490(raw,&out)`**。共享表 **`0x312208c`** 为 `00 05 07 09 0b 0d 0f 11`，基址 `0x22e84d4`：

| raw | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 初始 remote code | 3 | 4 | **5** | **6** | 7 | 1 | 2 | 22 |

raw2／3 分别进入 **`0x22e84f0`／`0x22e84f8`**，设置5／6，没有 HS 专用拒绝。共享函数保留 `raw<=7` guard、PID0x73 的后续转换及不可用返回。F7 → P7：**本样本这一当前值消费者已支持30／25，无需移植 A7C2 `remote_frame_rate.py` 的当前值重写。** 这不替代缺失的 HS 支持列表，亦不证明外部遥控连接已实测。

## 5. 系统频率：本轮负结果与未知

A7C2 实际故障点是 `extern_BKID_APP_EXTERN_SYSTEM_FREQUENCY`，格式6原表 raw2／3走断言，修复后映射 frequency3／4；还必须经过完整叶入口建立 x19／x8 返回对象，不能跳进中间 MOV。

**本 FX30 对应 callback／getter／频率表尚未证实；不能报告“已有支持”或照搬 A7C2 偏移／频率值。** 本轮有界查找结果：

- 本样本 `strings` 对 `SYSTEM_FREQUENCY`／`SYSTEMFREQUENCY`／`currentframerate` 未得到同名锚点；`model_extern.cpp` 和其它帧率外部导出函数名则存在。缺少名字不足以证明没有等价转换。
- 根据 A7C2 的 `ldr x0,[x29,#0x78] → BL constructor → mov w1,frequency` 邻近结构得到候选 `0x27d2d1c..0x27d3254`；局部复核的函数名为 **`model::model_api::detail::get_body_version_after_uud()`**，源文件 `model_api.cpp`，是版本／数据转换，**排除为系统频率证据**。没有把立即数1／3／4／7误认为帧率。
- 已补核 `model::to_vdf_frame_rate(setting_movie_rec_frame_rate_t)`，入口 **`0x2a4f9a8`**，函数名字符串 `0x37fd678`，引用指令 `0x2a4fa2c/0x2a4fa34`。表 **`0x37fd100`** 原字节 `3a 00 02 04 06 0a 0c 08`，以 `0x2a4f9c8` 为基址；raw0..7分别输出 **`[0,1,2,3,5,11,10,4]`**。raw2进入完整原叶 **`0x2a4f9d0: mov w0,#2; ret`**，raw3进入 **`0x2a4f9d8: mov w0,#3; ret`**，已接受2／3；超过7走 `model_data_utility.cpp:0x7b5` 原断言。这是VDF通用输出枚举，**不是A7C2 system-frequency 的3／4映射，不应改成3／4**，也未证明通知订阅接入。
- 追加定位 `extern_BKID_APP_MENU_MOVIE_REC_FRAMERATE_XAVC` 原 callback **`0x2a707c4`**，函数名字符串 `0x3800af8`，读取 **`0x2934a04`**，按表 **`0x37ff86c`** 转换；它没有读取 HS getter `0x29349b4`，不能仅凭函数名将其当成目标系统频率 callback。
- 精确扫描 HS current getter `0x29349a0`、decl getter `0x29349b4` 的直接 BL 引用，得到58个 decl调用点；只检查其中通知／外部模型附近的有限候选。`0x27c9d84` 读取 HS decl 后通过 `0x2a4f39c` 写入 model `0x3c1` 的另一路帧率，属于帧率派生路径，没有证实为系统频率。`0x2aa3cb4` 仅将HS decl复制到 snapshot+`0x26c`，同样排除为转换 callback。没有把这些候选写成已确认目标。

- 最后一个已定位 current 候选 **`0x2a9c098`** 在 `0x2a9c0d0` 读HS current，按表 **`0x3803938`**（基址 `0x2a9c340`）将 raw2／3 都送到 **`0x2a9c2c0: mov w19,#0; b 0x2a9c2d4`**，并依赖画质字段。该候选并非频率3／4构造，也没有建立system-frequency身份，未将其归为目标或提出删除检查。

**8轮追加调查到此收尾：没有找到可诚实报告为“FX30原 system-frequency callback及其rate2／3拒绝表”的证据，仍未知。** 已给出已确认的普通producer拒绝表、远端当前值／列表，以及通用VDF已有支持；不能把它们换名充当缺失的callback。后续需沿真实 HS model PID0x39c 的外部通知订阅关系定位，验证该通知是否存在、raw2／3进入什么转换及原非法值行为。

## 6. 最小修复判定与未覆盖项

| 项目 | 本样本结论 | 最小必要动作 |
|---|---|---|
| HS raw2／3 定义 | 已有 | 保持原数值；不新增或重排枚举 |
| 原 allowed 表 | raw2／3=false | 扩展对应 allowed；继续使用 FX30 实际 PID0x39c 及其规则 |
| 通用 decl 选择器 | 已透传 | 本层无需修复 |
| 普通 AP 帧率 | 已证拒绝2／3 | 接15／13并保留guard、store及ABI |
| 普通 HS 画质来源 | 已证拒绝2／3 | 接本实例原HS24来源，另核对应码率组合 |
| 远端 current rate | 已支持2→5、3→6 | 本消费者无需照搬A7C2补丁 |
| 远端 HS 支持列表 | 仅五项 | 正确HS owner／UID扩展为七项，并保护scratch及helper |
| system-frequency 等价通知 | 未证实 | 继续有限追踪；没有依据直接给补丁 |
| 同形普通模板 | 实现阶段补齐11个，见下表 | 其它形态、convert2MovieMainParams和编码器仍未完成覆盖 |

当前已交付上述普通参数和远端列表的补丁组件，主线负责模型允许值、菜单注册、画质支持与ELF集成；系统频率和完整参数／码率转换仍是独立阻塞。没有删除断言、伪造成功、强制模型值或拿 S&Q 结果代替普通录像。

## 7. 复核方法及工具负结果

E0：`readelf -lW/-Ws` 确认 ELF 段、动态符号与依赖视图；相关动态导入包括 `memcpy`、`__assert_fail`、`mpr::SetMovieRecParam(mpr::movieRecParam const&)`，业务内部函数缺符号，使用原函数名字符串和机器指令建立身份。以下均为离线命令：

```sh
sha256sum scratch/fx30-qemu-work/usr/lib/appFw.so
readelf -lW scratch/fx30-qemu-work/usr/lib/appFw.so
kuna strings scratch/fx30-qemu-work/usr/lib/appFw.so --filter 'set_recording_frame_rate_setting_movie|determine_movie_rec_frame_rate' --encoding ascii --json
kuna decompile scratch/fx30-qemu-work/usr/lib/appFw.so 0x2a4ef70 --addr --mode fast
kuna decompile scratch/fx30-qemu-work/usr/lib/appFw.so 0x2301f38 --addr --mode fast
aarch64-linux-gnu-objdump -d --start-address=0x2319604 --stop-address=0x2319a20 scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x22e8490 --stop-address=0x22e853c scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2beab58 --stop-address=0x2beac00 scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2bee56c --stop-address=0x2bee648 scratch/fx30-qemu-work/usr/lib/appFw.so
```

直接读取、校验核心表，不生成候选：

```sh
python3 - <<'PY'
from pathlib import Path
import hashlib, struct
b = Path('scratch/fx30-qemu-work/usr/lib/appFw.so').read_bytes()
assert hashlib.sha256(b).hexdigest() == '72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883'
assert list(struct.iter_unpack('<II', b[0x37e5f98:0x37e5fe0])) == [(0,1),(1,1),(2,0),(3,0),(4,1),(5,1),(6,1),(7,0),(8,1)]
assert b[0x3932620:0x3932627].hex() == '001b23231d1f21'
assert b[0x393273c:0x393274a].hex() == 'daf6daf66af76af710f745f745f7'
assert b[0x312208c:0x3122094].hex() == '000507090b0d0f11'
assert list(struct.iter_unpack('<IIII', b[0x3123648:0x3123698])) == [(0,33,121,3),(1,33,122,4),(4,33,123,7),(5,33,124,1),(6,33,125,2)]
assert b[0x37fd100:0x37fd108].hex() == '3a000204060a0c08'
assert 0x2bee628 + 4 * struct.unpack('<h', bytes.fromhex('10f7'))[0] == 0x2bec268
# Proposed instruction bytes decoded in memory; this does not patch the ELF.
branch = struct.unpack('<I', bytes.fromhex('04000014'))[0]
assert branch & 0xfc000000 == 0x14000000
assert 0x2beb0d4 + 4 * (branch & 0x3ffffff) == 0x2beb0e4
print('FX30 pinned consumer tables and reuse targets: PASS')
PY
```

`kuna strings` 和 `kuna xrefs --to 0x312e050 --json` 对明确有 ADRP+ADD 引用的函数名返回 **0 xref**。未将此误判为“无人使用”：通过精确目标的 AArch64 ADRP+ADD 扫描找到 `0x2319930/0x2319938`，再由 objdump 验证。扫描仅定位给定字符串引用，没有全函数反编译。kuna 按指定地址反编译时提示其自动边界把业务入口包含在大型 `Application_System_Init` 中；上述函数入口及控制流以原指令核对，伪代码用于辅助阅读。

原调查完成SHA、核心只读表断言与逐分支原指令核验。实现阶段用共享ELF追加器与编辑器仅在主机内存构建、读回候选，并运行下述组件host测试；没有落盘候选、运行VM、连接设备、发布或提交。保留工作区已有主线／其他调查改动。静态结论的风险边界是未完成的系统频率callback／映射、其它形态参数生产者、共享查询／码率／编码匹配及运行时验收，任何一项都不能由本报告中的“已支持”局部结论代替。

## 8. 实现接口、11实例规格与验收边界

组件为 [fx30_hevc_consumers.py](../../tools/fx30_hevc_consumers.py)，host测试为 [test_fx30_hevc_consumers.py](../../runtime/analysis/test_fx30_hevc_consumers.py)。SHA gate固定原件 `72d9136f…`，源身份、frame guard/load/store、普通两表、HS24 load/guard、四个原输出叶及远端五项表／callsite均做preimage检查。

```python
# 在仓库根运行，并令 tools 在 Python import path 中；本例只构建内存对象。
from pathlib import Path
from fx30_elf import extend
from fx30_elf_edits import apply_existing
import fx30_hevc_consumers as consumers

original = Path("/path/to/pinned/FX30/appFw.so").read_bytes()
chunks, relatives = consumers.prepare(original)
# 主线在这里与菜单／模型等组件一起追加；这里只演示本组件。
stored, layout = extend(original, chunks, relatives)
# 主线最终分配的HS owner0x21行；菜单组件负责实际注册及ownership核对。
new_hs_ids = {2: 0x1048, 3: 0x1049}
edits, retargets = consumers.connect(original, layout, new_hs_ids)
candidate, records = apply_existing(original, stored, layout, edits, retargets)
result = consumers.verify(original, candidate, layout, new_hs_ids)
assert result["recording_verified"] is False
```

`prepare(original)` 返回两个RX chunk（画质分派880B、远端代码及只读字面表240B）和空RELATIVE列表；没有绝对指针，无需新增重定位。`connect` 返回47条明确的文件偏移编辑和空retarget字典，供主线与其它组件统一应用。远端UID必须显式传入，主线最终分配为 **`{2: 0x1048, 3: 0x1049}`**，质量新行为0x104a；组件检查两个值为不同的新u32、把owner固定为0x21，**实际菜单注册及ownership交叉验证由主线菜单组件负责**。最终host测试已经使用该UID映射，但不把host字面表验证当作原UI／菜单注册验收。

所有新分派采用`a64_b`检查分支范围；若主线追加地址使B／BL超出±128MiB，组件拒绝，不截断立即数。远端字面表与代码同处RX，运行时只读；原helper可使用的七项工作副本在每次调用栈SP下方新分配112B，结束恢复SP，不借原`x29+0x110`局部空间。使用7次LDP/STP复制，避免追加代码远调PLT memcpy的分支距离问题。仅替换原HS callsite的第一条指令，保留原通知、helper、owner/UID支持检查、抑制检查、capacity guard及current-rate映射。

| 普通实例 | entry | frame guard | frame表 | HS24 hook | quality rate表 |
|---|---:|---:|---:|---:|---:|
| mode_transition | `0x2bd7490` | `0x2bd79f8` | `0x3931e8c` | `0x2bd8ba0` | `0x3931fa8` |
| set_double_slot_settings | `0x2bdb2b8` | `0x2bdb820` | `0x3932010` | `0x2bdc9c8` | `0x393212c` |
| set_movie_format | `0x2bdf0e0` | `0x2bdf648` | `0x3932194` | `0x2be07f0` | `0x39322b0` |
| set_proxy_setting | `0x2be2f08` | `0x2be3470` | `0x3932318` | `0x2be4618` | `0x3932434` |
| boot | `0x2be6d30` | `0x2be7298` | `0x393249c` | `0x2be8440` | `0x39325b8` |
| set_movie_rec_param | `0x2beab58` | `0x2beb0c0` | `0x3932620` | `0x2bec268` | `0x393273c` |
| set_audio_recording | `0x2bee980` | `0x2beeee8` | `0x39327a4` | `0x2bf0090` | `0x39328c0` |
| set_external_mic_audio_format | `0x2bf27a8` | `0x2bf2d10` | `0x3932928` | `0x2bf3eb8` | `0x3932a44` |
| set_embedded_lut | `0x2bf65d0` | `0x2bf6b38` | `0x3932aac` | `0x2bf7ce0` | `0x3932bc8` |
| set_movie_rec_param_meta | `0x2bfa3f8` | `0x2bfa960` | `0x3932c30` | `0x2bfbb08` | `0x3932d4c` |
| set_eframing | `0x2bfe220` | `0x2bfe788` | `0x3932db4` | `0x2bff930` | `0x3932ed0` |

11个方法名逐一由原pretty-function字符串及其机器码引用核对；HS24 load／guard指令前缀在整个固定源样本恰有11处，均匹配本表。A7C2的17个实例不能按数量或偏移强行套用：本FX30未找到另外6个相同命名实例。**覆盖声明仅限这11个已证的普通模板实例，不能推出没有其它形态生产者。**

每个实例都保留原raw`w27`和`raw<=6` guard，AP表输出`20/18/15/13/10/22/21`并回本实例原store。画质rate表仅改raw2／3两项，使其走本实例HS24载入点；新80B分派器先执行原`ldr w0,[x29,#0xb4]`，仅当raw2／3才接受如下四值，其余新画质进入原quality断言。所有其它raw返回原hook+4继续原减16／guard／表，没有把旧24p改成另一套规则。主线确认其新exclusion island负责raw2／3时16→14、23→24及raw4时14→16，原in/outadj+1且其它rules保留；本组件接受规范值14/17/24/27，不重复实现或放宽该归一化。

| 新raw2／3的画质model值 | 参数语义 | 本实例原叶（以set_movie_rec_param为例） | MPR VQuality／color |
|---:|---|---:|---|
| 14 | 140M 4:2:2 10bit | `0x2bec790` | `(15,1)` |
| 17 | 100M 4:2:0 10bit | `0x2bec2a4` | `(13,0)` |
| 24 | 50M 4:2:0 10bit | `0x2bec2c4` | `(8,0)` |
| 27 | 30M 4:2:0 10bit | `0x2bec2d0` | `(5,0)` |

140M叶是FX30原函数既有完整`mov15; str quality; mov1; str color; b common`，不靠把14减16后下溢索引，也不修改旧24画质表。其它3叶同样复用FX30原HS24完整store/return；所有11个对应原叶及common branch均逐字节保护。model值与UI名称、共享查询与编码参数表可接受性必须由主线画质／编码组件继续验证，本组件的MPR字段输出不是编码器实际消费证据。

验证命令：

```sh
python3 -m pytest runtime/analysis/test_fx30_hevc_consumers.py -q
```

稳定交回复核：对固定原件单独执行`_source(original)`，11实例及远端callsite／表／原叶的全部preimage断言通过；`prepare`仍为880B与240B两个RX chunk、0条RELATIVE。接口保持`prepare(original)`、`connect(original, layout, new_hs_ids)`、`verify(original, candidate, layout, new_hs_ids)`。本轮不改实现、不扩大补丁，等待主线原VM触发栈再判断必要消费者。

最终结果 **29 passed（3.44s，原件未缺失，无skip）**；使用主线最终UID0x1048／0x1049。host测试包括：11实例×raw0..9／非法值×全部0..32画质及非法值的有限A64分派求值；仅四个新画质到正确原叶；其它raw保持原分支；七项private-stack构造、caller-saved寄存器最坏clobber下恢复SP与callee-saved寄存器、相邻栈未覆盖；实际共享ELF追加器／编辑器内存接线与readback；guard、S&Q表、old24 guard、current remote、literal UID及新代码篡改拒绝；允许主线单独修改菜单allowed。私有原件缺失时相关fixture测试会skip，纯分派／栈测试仍可执行；可用`APPFW_ORIGINAL`指定固定原件。

远端helper在host测试中是明确的ABI边界，未执行原helper，也没有伪造VM成功回执。`recording_verified=false`；system-frequency callback仍未定位且不改，shared query／`convert2MovieMainParams`／编码匹配、其它形态生产者、实际菜单消费与成片均未验收。主线负责实际改码／集成及后续VM消费栈。
