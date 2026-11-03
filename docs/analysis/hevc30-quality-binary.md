# FX30 HEVC 30p/25p：原画质表与最小接线规范

**质量UI阻塞已定位到遗漏的原ENTER parent分派，补入2 B修复；当前12项测试通过（6.55 s），待主线原VM复验。** 交付为 [fx30_hevc_quality.py](../../tools/fx30_hevc_quality.py) 和 [test_fx30_hevc_quality.py](../../runtime/analysis/test_fx30_hevc_quality.py)。原 HS24 参数`0x3a5` 的 getter、setter、提交命令保留；原6×`0x98`菜单迁移为7×`0x98`（1064 B），新增唯一ID104a的140M42210行，普通HS30/25只显示14/17/24/27，旧24p保留16/17/23/24/27及原INVALID回退。新增RX回调480 B、14条新RELATIVE；当前源码SHA-256 **`f8e697753635161edf3f27e00fe32b914c9fe8eb8fc7e42a9e674a50bf0f4d8b`**。

组件只负责菜单、1 B原产品支持、两个原画质分派及第三个原ENTER parent分派；归一化/exclusion及MPR生产者由主线其它组件实现。本页MPR部分保留原始量化语义和静态接线证据，不表示质量菜单组件重复实现生产者。全部测试均为host字节/有限控制流核对及内存中的ELF构建；**未启动VM，未输出候选固件文件，未验收录制**。

目标原件：`scratch/fx30-qemu-work/usr/lib/appFw.so`，79,032,104 B；SHA-256 `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`（本轮起止重新计算一致）。地址均为 ELF VA；首 RX LOAD 的 VA=file，第二 RW LOAD 的 **file=VA−`0x10000`**。原件保持只读；用户后续扩展授权后，仅新增上述两个文件并更新本文，其它组件只读取/调用。未启动 VM、未写原固件，未连接真机或 SD，未提交。

范围：普通 HS4K 画质、产品支持、质量菜单与 MPR 参数表。HS帧率主表、NTSC种子、systemfreq消费者由并行调查负责，本文不重复。分析使用 objdump、Python/Capstone、pyelftools；按 `ida-reverse` 和 `docs-generator` 的证据结构记录，`flavor=null`。二者引用的辅助 `tool-index.md` 和 `field-journal/precedent-reverse.md` 在此 checkout 缺失；可用工具已实查。原 ELF 是 AArch64 ET_DYN，私有函数以原指令和活动 RELATIVE 定位，不以导出符号名代替。

## E1 → F1：正确参数身份，纠正名称数组索引

| 原参数 | PID | 精确名字字符串 VA | 字典字符串指针槽 VA |
|---|---:|---:|---:|
| `setting_movie_record_setting_xavc_hs_4k_60p_50p` | `0x3a4` | `0x39c4174` | `0x417e090` |
| `setting_movie_record_setting_xavc_hs_4k_24p` | `0x3a5` | `0x39c41a8` | `0x417e0a8` |
| `setting_movie_record_setting_xavc_hs_4k_120p_100p` | `0x3a6` | `0x39c41d8` | `0x417e0c0` |
| `setting_movie_record_setting_xavc_s_4k_30p_25p` | `0x3a8` | `0x39c434e` | `0x417e0f0` |
| `setting_movie_record_setting_xavc_s_4k_24p` | `0x3a9` | `0x39c4381` | `0x417e108` |

名字使用 suffix pooling，应以 `b.find(name+b'\0')` 查裸名；`PRM_` 开头的长串和连续名称指针数组不是 PID 字典。早期草稿由错误基址 `0x411b6e0` 推出的 `0x7ff/0x800` **已撤回**。主线已闭合真正 exclusion 名称基址 `0x411b7b0`，HS model39c↔exclusionc2、HS24 quality model3a5↔exclusion7e6；不能混用两套命名空间。HS4K 帧率 PID=`0x39c`、S4K=`0x39d`，沿用主线字典结论。新路径不创建一个伪 HS30 画质参数，也不把 S4K 的 `0x3a8` 当 HS 参数提交。

## E2 → F2：原质量父项、表长、getter与提交

| 项目 | HS60/50 | HS24（建议复用） | S4K30/25（140M模板） |
|---|---:|---:|---:|
| 父项 VA | `0x43f6b30` | **`0x43ece98`** | `0x43f34a0` |
| 父 `+0x54` count | 6 | **6** | 4 |
| 父 `+0x58` rows | `0x43f7468` | **`0x43edb40`** | `0x43f4f50` |
| 表字节数 | `0x390` | **`0x390`（912 B）** | `0x260` |
| 父 `+0x64` PID | `0x3a4` | **`0x3a5`** | `0x3a8` |
| 父 `+0x70` visibility callback | `0x1de4ed8` | **`0x1de4fe4`** | 本轮未展开 |
| 父 `+0x78` getter | `0x1de763c` | **`0x1de76b4`** | `0x1de781c` |
| 父 `+0x80` setter | `0x1e4a6d0` | **`0x1e4a654`** | `0x1e4a4e0` |
| 父 `+0x88` command | `0x1e4fcc8` | **`0x1e4fcc8`** | `0x1e4fcc8` |

父visibility确在`+0x70`。下面给出直接读取的绝对槽；旧草稿曾误标`+0x78`或`+8`，以本次原字节及RELA核对为准。

本轮机器读取的**权威绝对槽**：

| 字段 | HS24 VA | 原内容 |
|---|---:|---|
| count | `0x43eceec` | `06000000` |
| rows 指针 | `0x43ecef0` | `0x43edb40` |
| PID | `0x43ecefc` | `a5030000` |
| getter | `0x43ecf10` | `0x1de76b4` |
| setter | `0x43ecf18` | `0x1e4a654` |
| command | `0x43ecf20` | `0x1e4fcc8` |
| 父 visibility 原 callback | `0x43ecf08` | `0x1de4fe4` |

`0x43ece98` 起按既有菜单结构，`+0x54/count, +0x58/rows, +0x64/PID, +0x78/getter, +0x80/setter, +0x88/command` 均直接确认。这些字段与绝对槽一致；组件按真实偏移及原内容进行双重检查。

HS24 getter `0x1de76b4` 在原锁内调用 **`0x2934b08`**，读当前值；setter **`0x1e4a654`** 使用 `0x2934b08/0x2934b1c` 组成当前值/禁止状态对象，`0x1e4a698` 写 PID=`0x3a5`，调用原 `0x1e499e4`、`0x1e48c7c` 后以 `0x2759b70(0x3a5)` 通知。共用 command **`0x1e4fcc8`** 进入原 `0x27cc2dc`。应保留此链，不直接写 BSS。

原 rows、getter、setter、command 槽均有活动 `R_AARCH64_RELATIVE`（type1027）。迁移表时必须更新 raw指针及 RELA addend；只改原槽字节会被加载器重定位覆盖。

## E3 → F3：可复用的具体画质模板

候选记录步长 `0x98`，**`+0x40=model, +0x44=PID, +0x48=command`**，`+0x38` 为显示 callback，`+0x78` 为逐值禁止 callback。单个菜单ID位于 `+0`，**不是 A7C2 的两个重复ID**；资源在 `+4/+0x0c`，screen在`+0x14`。以下均由原行直接读取。

| 用途 | 原行 VA | menu ID | model | PID | 主文本资源（`+4`） | 原逐值禁止 callback |
|---|---:|---:|---:|---:|---:|---:|
| 140M422/10bit 文案来源 | **`0x43f4f50`** | `0xba` | **14** | `0x3a8` | **`0x021c6c86`** | `0x1e2e520`（属于S4K，不能照搬） |
| HS24 100M422/10bit | `0x43edb40` | `0xae` | 16 | `0x3a5` | `0x021c6976` | `0x1e2e868` |
| HS24 100M420/10bit | **`0x43edbd8`** | `0xaf` | **17** | `0x3a5` | `0x021c628c` | `0x1e2e830` |
| HS24 50M422/10bit | `0x43edc70` | `0xb0` | 23 | `0x3a5` | `0x021c6ffc` | `0x1e2e7f8` |
| HS24 50M420/10bit | **`0x43edd08`** | `0xb1` | **24** | `0x3a5` | `0x021c7240` | `0x1e2e7c0` |
| HS24 30M420/10bit | **`0x43edda0`** | `0xb2` | **27** | `0x3a5` | `0x021c75cf` | `0x1e2e788` |
| HS24 model30 备用项 | `0x43ede38` | `0xb3` | 30 | `0x3a5` | `0x0204ea15` | `0x1e2e750` |

前五条HS有效画质的原display callback均为 **`0x1e34708`**；model30原用`0x1de7674`，仅当前值为30时显示。实现中新增14按普通MOVIE+有效rate2/3显示，16/23在该范围隐藏；model30也在新rate2/3隐藏，离开该范围继续调用原`0x1de7674`，保持旧INVALID回退。140M的S4K行也用 `0x1e34708`，`screen=0x407`；HS24的422行16/23原 `screen=0x3bd`，420行原`0x407`。因此新增140M应以HS16结构继承HS的422确认行为，仅取S4K140的文本/说明/tooltip，并设`model14, PID3a5`，不能整行原封搬运S4K的PID、callback或screen。

HS24原五条有效行的9个产品列（`+0x1b..+0x23`）均为 **`01 00 01 01 00 01 01 01 01`**；S4K140相同。已知当前FX30产品列7对应`+0x22=01`，这批行自身没有当前产品显示拒绝。不要复制整段flags，更不要把所有产品列改1。

HS24 inhibition descriptor由参数映射 **`0x40a6840 → 0x40ed4f0`** 指向头字节 **`0x831dcd4`**，count=31，值0..30分别为`0x831dcd5+value`。原 `0x1e2e868` 调 `0x2934b1c` 后读`+0x19`，对应model16的`0x831dce5`；`0x1e2e7c0`读`+0x21`对应model24的`0x831dced`。新增model14可克隆同形锁内callback，仅把HS16 callback的load偏移 **`0x19→0x17`**，读取 **`0x831dce3`**。S4K140 callback调用`0x2934b94`，读的是S4K状态，不能复用为HS validity。

## E4 → F4：原产品支持14的精确bool

原构造器 **`0x1651234..0x1651250`** 把输入 **`0x37e6240`、count=`0x1f`** 交给 **`0x295f5ec`**，`0x1651258` 写参数 **`0x3a5`**，`0x1651278` 注册。`0x295f600` 明确把count左移3，故每条是 **8 B `(u32 value,u32 bool-storage)`**。该31条源表大小`0xf8`，与菜单6×`0x98`是两个对象。

| model | 原记录 VA=file | 原8 B | bool地址 | 原支持 |
|---:|---:|---|---:|---:|
| **14** | **`0x37e62b0`** | **`0e00000000000000`** | **`0x37e62b4`** | **0** |
| 16 | `0x37e62c0` | `1000000001000000` | `0x37e62c4` | 1 |
| 17 | `0x37e62c8` | `1100000001000000` | `0x37e62cc` | 1 |
| 23 | `0x37e62f8` | `1700000001000000` | `0x37e62fc` | 1 |
| 24 | `0x37e6300` | `1800000001000000` | `0x37e6304` | 1 |
| 27 | `0x37e6318` | `1b00000001000000` | `0x37e631c` | 1 |

**最小产品候选：file/VA `0x37e62b4: 00→01`，仅1 B。** 消费者 **`0x295fa9c`** 先查显式枚举映射`0x8e2bf70`，`0x295fac8..0x295fad8`按value查节点并读`node+0x0c` bool；为0走拒绝。这不是文案开关，也不是清零运行时禁止字节。

该1 B会增加PID3a5的静态支持范围；**菜单必须在rate4隐藏14，生产/查询必须仍拒绝rate4+14**，防止污染旧24p。值16/23在新rate2/3应隐藏并拒绝。仍保留原动态互斥、存储、代理、422确认及inhibition逻辑；静态support为真不等于运行时允许。

## E5 → F5：父visibility及两处分派的原字节

### 父项只认rate4的gate

原父visibility callback为 **`0x1de4fe4`**。原普通HS分支经 `0x1dccfbc()==6` 后调用`0x1dcd00c()`读rate；**`0x1de507c`**：

```text
VA/file 0x1de507c: 1f100071  cmp w0,#4
VA/file 0x1de5080: f4179f1a  cset w20,eq
```

实现仅把`0x1de507c`的CMP替换为BL到RX helper，返回所需NZCV并保留原CSET，其余原父函数逐字节保护。helper在原锁内读 **`0x294e2c0`**，即PID134a的`exposure_mode_still_movie_sq_for_setting_file_format`，只扩展MOVIE=1；继续调用原`0x1dccfbc`保证有效格式HS=6、原`0x1dcd00c`保证HS有效rate2/3并保留current=8时从HSdecl取值的回退。非新范围仍执行原`rate==4`比较。原函数中的`0x29498dc/0x2935e40`实际为USB streaming/是否写媒体状态，不能把它们当MOVIE判据。

追加RX到这两个早期通用getter的距离略超BL的128 MiB范围；实际链接器为超范围调用生成 **ADRP x16 / ADD x16 / BLR x16**，保持ASLR语义及原通用getter，未削弱范围校验。新增row14的inhibition仍读原model14禁止字节，不返回恒0。两个确认helper分别接`0x1e55cac`（w19比较）和`0x1e55b3c`（w20比较），只在新MOVIE率把14识别为422，其余重放原16比较，后继23比较仍原样。

### B1：原质量setter选择模型

| 项 | 地址/原值 | 候选 |
|---|---|---|
| 7 B表 | **`0x379b1b4`**：`00 00 1e 1e 0a 14 14` | `00 00 0a 0a 0a 14 14` |
| 精确修改 | **`0x379b1b6`**：`1e1e` | **`0a0a`** |
| 消费代码 | `0x27c8758` guard `rate<=6`；`0x27c8760..774`取表 | 保留 |
| signed-byte跳转基址 | `0x27c8778` | 保留 |
| rate0/1旧目标 | `0x27c8778` → PID3a4 | 保留 |
| rate2/3旧目标 | `0x27c87f0` | 改为下面的原3a5分支 |
| rate4原目标 | **`0x27c87a0`**，调`0x2934b08/0x2934b1c`，`0x27c87c0`写PID3a5 | rate2/3复用 |
| rate5/6原目标 | `0x27c87c8` → PID3a6 | 保留 |

### B2：原file-format后续页面选择

| 项 | 地址/原值 | 候选 |
|---|---|---|
| 7 B表 | **`0x30d774c`**：`00 00 0a 0a 0c 16 16` | `00 00 0c 0c 0c 16 16` |
| 精确修改 | **`0x30d774e`**：`0a0a` | **`0c0c`** |
| 消费代码 | **`0x1e55ad4..af0`**：读HSrate `0x29349a0()`，guard `<=6` | 保留 |
| signed-byte跳转基址 | `0x1e55af4` | 保留 |
| rate2/3原目标 | `0x1e55b1c`（缺省screen） | 改原rate4目标 |
| rate4原目标 | **`0x1e55b24`** → 读原HS24 quality getter `0x2934b08` | rate2/3复用 |

B2原`0x1e55b3c..b48`仅将model16/23识别为422后进入确认screen；新增14必须在**新rate2/3**识别为422，保留rate4原16/23规则。表路由只解决页面/模型选择，不自动补齐此比较和录制生产端。

## E6 → F6：原编码参数生产叶及HS24/60分派

以 `sequence_set_movie_format` 为例，原builder入口 **`0x2bdf0e0`**，断言签名字符串 **`0x39343b0`**。HSrate保存于 **w27**；普通HS60质量在w21，HS24质量快照在 **`[x29+0xb4]`**。输出builder **`+0x40=原FrameRate, +0x48=AP quality enum, +0x4c=yuv_color_space`**；不要套A7C2的w25和`+0xa0/+0xa4`偏移。

**普通HS质量rate表**是 **`0x39322b0`**，7×signed-u16、跳转基址 **`0x2be2bb0`**，消费代码 **`0x2be2b90..bac`**，原14 B：

```text
daf6 daf6 6af7 6af7 10f7 45f7 45f7
rate0/1 → 0x2be0718 （原HS60/50质量）
rate2/3 → 0x2be0958 （原断言）
rate4   → 0x2be07f0 （原HS24质量）
rate5/6 → 0x2be08c4 （原HS120/100质量）
```

**候选rate路由：`0x39322b4: 6af76af7→10f710f7`**，只把新rate2/3转到原HS24入口。该入口仍需按rate的质量helper，否则model14会过原unsigned guard后进入拒绝。

早期草稿引用的 **`0x393219c` 是另一分支，消费时直接读 `0x29350f8/0x2935120` 等不同getter，不是普通快照生产表**；不能把它作为普通HS补丁点。原frame-rate转换另有独立表，本规范假定主线帧率工作已补齐，不由质量路由冒充完成。

原HS24 quality表 **`0x393226c`**，12×signed-byte，原字节 **`00051313131313080d131310`**，索引`model−16`，基址 **`0x2be0818`**：

| model / 原语义 | 原叶 VA | AP quality / color |
|---|---:|---:|
| 16 / 100M42210 | `0x2be0818` | `(13,1)` |
| 17 / 100M42010 | `0x2be082c` | **`(13,0)`** |
| 23 / 50M42210 | `0x2be0838` | `(8,1)` |
| 24 / 50M42010 | `0x2be084c` | **`(8,0)`** |
| 27 / 30M42010 | `0x2be0858` | **`(5,0)`** |
| 14 / 140M42210 | 原HS guard拒绝 | 可用原S4K30叶 **`0x2be0d18 → (15,1)`** |

所有上述成功叶均回 **`0x2be0544`**，只写quality/color，不重写HSrate。140M原叶20 B：**`e0018052004b00b920008052004f00b907feff17`**。可以从新HS质量helper跳此叶，因为它只执行`MOV/STR/MOV/STR/B`，没有改codec/file-format的副作用；不能把整个S4K分派路径改接进来。

原HS60分支`0x2be0718`仅接受8/12/16/21/26，对应叶`0x2be07b0/7c4/7d0/7e4/7a4`，AP/color为`(18,1)/(16,0)/(13,1)/(10,0)/(7,0)`。旧rate0/1保持这些原行为。

### 11个原生产副本均须接线

精确原guard共同为 **`a0b740b9014000513f2c007148030054`**；可注入dispatcher替代首条LDR，自己读快照后按w27分流，原非新rate回`hook+4`。旧rate4走原guard与原表，14继续拒绝。

| scoped model | HS24 hook VA | 原140M叶 VA | 原common VA |
|---|---:|---:|---:|
| sequence_mode_transition | `0x2bd8ba0` | `0x2bd90c8` | `0x2bd88f4` |
| sequence_set_double_slot_settings | `0x2bdc9c8` | `0x2bdcef0` | `0x2bdc71c` |
| sequence_set_movie_format | `0x2be07f0` | `0x2be0d18` | `0x2be0544` |
| sequence_set_proxy_setting | `0x2be4618` | `0x2be4b40` | `0x2be436c` |
| sequence_boot | `0x2be8440` | `0x2be8968` | `0x2be8194` |
| sequence_set_movie_rec_param | `0x2bec268` | `0x2bec790` | `0x2bebfbc` |
| sequence_set_audio_recording | `0x2bf0090` | `0x2bf05b8` | `0x2befde4` |
| sequence_set_external_mic_audio_format | `0x2bf3eb8` | `0x2bf43e0` | `0x2bf3c0c` |
| sequence_set_embedded_lut | `0x2bf7ce0` | `0x2bf8208` | `0x2bf7a34` |
| sequence_set_movie_rec_param_meta | `0x2bfbb08` | `0x2bfc030` | `0x2bfb85c` |
| sequence_set_eframing | `0x2bff930` | `0x2bffe58` | `0x2bff684` |

每个副本：`leaf16=hook+0x28, leaf17=hook+0x3c, leaf23=hook+0x48, leaf24=hook+0x5c, leaf27=hook+0x68, fail=hook+0x74, leaf140=hook+0x528`。11个guard及140M叶已逐一读回相同，名称从各自原断言签名恢复。**不能只修set_movie_format一个副本。** 普通rate表也要按副本各自ADR/ADD定位，不能把第一表地址重复写11次。

## E7 → F7：原HS编码格式/码率查询也要识别140M

原共享转换器入口 **`0x2e6b004`**，原签名`infra_wrapper_mpr::detail::convert2MovieMainParams`在 **`0x39933b8`**。普通HS分支 **`0x2e6c154`**，此时HSrate在 **w22**；原7 B表 **`0x398d64c = 53 53 0a 0a 51 00 00`**，基址 **`0x2e6c174`**：rate0/1读`[x29+0x98]`，rate4读`[x29+0xa0]`，rate2/3走`0x2e6c19c`断言。

**候选 `0x398d64e: 0a0a→5151`**，让rate2/3读取原HS24的quality实参。质量分派hook为 **`0x2e6c178`**，原4 B **`00100051`**（`sub w0,w0,#4`），后续原表 **`0x398d654`**，失败目标 **`0x2e6c228`**。

| 新HS model | 原查询可复用叶 | Mbps | 原 VideoParamComb代码 |
|---:|---:|---:|---:|
| 14 | 新小helper装载140，跳 **`0x2e6c2d0`** | **140** | **7（HS42210原分支）** |
| 17 | `0x2e6c340` | 100 | 5（HS42010原分支） |
| 24 | `0x2e6c358` | 50 | 5 |
| 27 | `0x2e6c364` | 30 | 5 |

`0x2e6c2d0` 是原HS422码率查询尾部，24 B为 **`20cc1fb8004103f000402c913cfbff97000c40b9800200b9`**：以`[x29+0x7c]=Mbps`查原bitrate映射`0x968fb10`，回填码率并设置原VideoParamComb=7。140候选helper先`add x1,x29,#0x80; mov w0,#140`，再跳此尾部。这个尾部本来就用于HS422；**不能直接跳S4K140查询叶，否则可能设置AVC的组合代码**。

新rate2/3的query helper只允许14/17/24/27，其它值走原失败目标；旧rate4重放原SUB继续原表，保持14拒绝及16/17/23/24/27。原model14对应的140 Mbps确实已有其它格式使用，不需要新建codec、伪造ready或添加独立媒体生成器。

## P1：统一集成接口与责任边界

组件API已固定：`prepare(original) -> (chunks, relatives)`、`connect(original, layout) -> (edits, retargets)`、`verify(original, candidate, layout) -> evidence`。`registration_rows`仍公开，并提供主线要求的 **`EXTRA_REGISTRY`**：

```python
(
    (0x104a, 0x2a, Ref('hevc_quality_rows', 0x000)),
    (0x00ae, 0x2a, Ref('hevc_quality_rows', 0x098)),
    (0x00af, 0x2a, Ref('hevc_quality_rows', 0x130)),
    (0x00b0, 0x2a, Ref('hevc_quality_rows', 0x1c8)),
    (0x00b1, 0x2a, Ref('hevc_quality_rows', 0x260)),
    (0x00b2, 0x2a, Ref('hevc_quality_rows', 0x2f8)),
    (0x00b3, 0x2a, Ref('hevc_quality_rows', 0x390)),
)
```

owner=`0x2a`已从原owner数组逐条读回。菜单组件唯一负责registry/owner/cache；旧6个ID改指针但owner/cache身份不变，新增104a继承HS24 quality owner。质量组件只retarget父`0x43ecef0`，不复制共享表。当前菜单API为`menu.prepare(original, extra_registry=quality.EXTRA_REGISTRY)`、`menu.connect(original, layout)`及`menu.verify(original, candidate, layout, extra_registry=quality.EXTRA_REGISTRY)`，联合测试已通过。

主线归一化命名空间已更新：model39c↔exclusionc2，model3a5↔exclusion7e6，generic quality value IDs=`0x4245+v`；真正NAMESbase=`0x411b7b0`。主线island对新率16→14、23→24，旧rate4的14→16；质量组件不做第二份归一化或新增model。

下面是各组件完整链的原静态规范；菜单部分已由本组件实现，生产/查询部分由独立组件承担：

`path_type=callflow`：菜单选择 → B1选PID3a5 → 原setter/command → 原HS24质量快照 → 11个原MPR生产副本 → 原HS转换器/码率映射。E2/E3支撑菜单结构，E4支撑产品支持，E5支撑API/页面路由，E6/E7支撑实际参数消费；这些证据不能证明编码硬件已消费。

1. 固定原件SHA与本页全部preimage。模型/帧率路由用FX30 PID，禁止用A7C2 PID或连续名称索引。
2. 仅修改E5的两个2 B表项与E4的1 B产品bool；扩父visibility时维持原普通/非普通分支语义。
3. 把HS24原6行迁移为7×`0x98`=`0x428`（1064 B），新增14在前，其后保持16/17/23/24/27/30；设新唯一menu ID，并同步原registry/owner/alias及RELATIVE。这是候选结构，不是“原已有31行”。140行以HS16结构为底，取S4K140文本，PID3a5、model14，HS14禁止callback读`0x831dce3`。如集成选择保留原表另加独立新率父项，也须接同一原3a5接口与上述规则。
4. 显示规则：rate2/3仅14/17/24/27；rate4仅原16/17/23/24/27；model30保留原fallback语义，不成为正常新率选项。原产品列与其它模式过滤全部保留。
5. B2以及HS帧率/文件格式确认消费者把**新rate2/3+14**识别为422；旧rate4保留16/23判断。只改标签或只加“30p”菜单行不满足。
6. 11个生产副本的新rate质量dispatcher：14→原140M叶，17/24/27→各自原HS24叶，其它→各自fail；rate4及其它rate回原guard。保持w27与原FrameRate输出，不能强行设rate4。
7. 共享query新rate2/3接原HS24实参，并按E7新增14→140Mbps/HS422组合；旧rate4保持原表。生产端与查询端必须同时闭合。

集成静态验收覆盖rate0..8、越界大整数与quality0..30/越界值的有限笛卡尔积；重点比较旧0/1/4/5/6和非普通/SQ未变，新2/3只产四组AP/color和100/50/30/140码率，原始失败仍失败。运行验收由主线集中执行；本轮未跑VM，也不将`capture_verified`标为true。

## 只读复核脚本

在项目根目录运行，脚本只读取原件并检查关键preimage，不产生候选ELF：

```python
from pathlib import Path
import hashlib, struct
b = Path('scratch/fx30-qemu-work/usr/lib/appFw.so').read_bytes()
assert hashlib.sha256(b).hexdigest() == '72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883'
def read(va, size):
    off = va if va < 0x3d1392d else va - 0x10000
    return b[off:off+size]
for va, text in {
    0x379b1b4: '00001e1e0a1414',
    0x30d774c: '00000a0a0c1616',
    0x1de507c: '1f100071f4179f1a',
    0x37e62b0: '0e00000000000000',
    0x39322b0: 'daf6daf66af76af710f745f745f7',
    0x393226c: '00051313131313080d131310',
    0x398d64c: '53530a0a510000',
    0x2e6c178: '00100051',
}.items():
    expected = bytes.fromhex(text)
    assert read(va, len(expected)) == expected, hex(va)
assert struct.unpack('<I', read(0x43eceec, 4))[0] == 6
assert struct.unpack('<Q', read(0x43ecef0, 8))[0] == 0x43edb40
assert [struct.unpack('<II', read(0x43edb40+i*0x98+0x40, 8))
        for i in range(6)] == [(q, 0x3a5) for q in (16,17,23,24,27,30)]
assert struct.unpack('<III', read(0x43f4f50+0x40, 12)) == (14,0x3a8,0x1e71)
for q in (16,17,23,24,27):
    assert struct.unpack('<II', read(0x37e6240+q*8, 8)) == (q,1)
hooks = [0x2bd8ba0,0x2bdc9c8,0x2be07f0,0x2be4618,0x2be8440,
         0x2bec268,0x2bf0090,0x2bf3eb8,0x2bf7ce0,0x2bfbb08,0x2bff930]
for hook in hooks:
    assert read(hook,16) == bytes.fromhex('a0b740b9014000513f2c007148030054')
    assert read(hook+0x528,20) == bytes.fromhex('e0018052004b00b920008052004f00b907feff17')
print('PASS: FX30 original quality menu/support/dispatch and 11 MPR guards/leaves')
```

## 原VM阻塞及ENTER parent路由修复（后续实测证据）

主线原VM v2候选SHA-256=`9c7ccc0e1484f7ce5de89ddd1dff8905c7934ceab97f0054ed8a5fdb5dd7b679`，`031408`质量预览中format6/rate2成功，但记录设置ENTER不打开列表，质量140/100/30尝试均保持原quality24，作为否定结果保留。主线`031750`读回mode134a current/decl均1、USB streaming A=`0x836a5c8=0`、写媒体B=`0x831ebc8=1`、HSrate current/decl均2、format current/decl均6；`032213`直接调用原父谓词得到`quality_gate=1`；`032426`确认父禁止`0x831dcd4=0`、当前value24禁止`0x831dced=0`。因此本轮**没有**更换mode getter、修改NZCV或清零inhibition。

事件身份闭合：`EVENT_FUNC_MOVIE_SETTINGS_RECORD_SETTING_ON@0x3c39813`的metadata槽`0x4172028`之前8 B包含事件`0x001c0008`；原RX映射 **`0x308a4a0=(0x001c0008,0x3d2)`**，OFF1c0009也对应3d2。原父注册`0x480fe10+0x3d2*8 → 0x43cd1c8`，其ON/OFF字段在`0x43cd1e0`。实际quality owner2a则`0x480ff60 → 0x43eceb8`，即本组件PARENT+0x20，该地址/父rows指针此前无误。

**遗漏路由是原函数`0x1dc0914`，不是已改的API/SCREEN表。** 入口通过对象虚方法`+0x4d8`取格式，guard格式5..11，格式6走HS分支`0x1dc098c`，通过`+0x4e8`取HSrate。`0x1dc0998`保留无符号`rate<=6` guard；其后读取 **`0x3086a20`** 的7个signed-byte，以 **`0x1dc09b8 + signed_byte*4`**跳转：

| HS raw | 原字节 | 原跳转/parent | 修复后 |
|---:|---:|---|---|
| 0/1 | 00 | `0x1dc09b8 → owner29` | 不变 |
| **2/3** | **f3（−13）** | **`0x1dc0984 → fallback owner4ba`** | **05 → `0x1dc09cc → owner2a`** |
| 4 | 05 | `0x1dc09cc → owner2a` | 不变 |
| 5/6 | 07 | `0x1dc09d4 → owner2b` | 不变 |
| >6/负数按u32 | guard拒绝 | fallback owner4ba | 不变 |

**最小修复：VA=file `0x3086a22: f3f3 → 0505`。** 组件新增`ENTER_TABLE`，`_source`核对原7 B=`0000f3f3050707`，`connect`只修改这两个slot，`verify`逐字节保护整个`0x1dc0914..0x1dc0b88`原选择器代码。该函数在原活动RELATIVE槽`0x431b0e8`和`0x431ba30`登记，非猜测的标签函数。原SQ选择器`0x1dc0c18`及其它格式/非法值均不改；不采用force parent或修改禁止回调。

实物v2中的旧API表`0x379b1b4=00000a0a0a1414`已经使2/3到`0x27c87a0`；SCREEN表`0x30d774c=00000c0c0c1616`已经使2/3到`0x1e55b24`。二者分别用于setter/后续页选择，不能替代这个ENTER选择器；这是旧静态测试缺失的边界。

新增测试直接执行原`0x1dc0914`的LDR虚方法调用、格式switch、signed-byte HS表和函数epilogue，原/候选对照raw0..9、`0x80000000`、`0xffffffff`：**仅2/3从4ba→2a，其它返回值和保存寄存器不变**。另新增原metadata核对和含真实A0/B1路径的整个`0x1de4fe4`执行，对照原件证明NZCV/锁清理保持。以上是host有限指令执行，不代替原controller事件实际消费；本轮未运行VM，新的两字节修复需主线集中验收。

当前执行：`PYTHONDONTWRITEBYTECODE=1 python3 -m pytest final/fx30-qemu/runtime/analysis/test_fx30_hevc_quality.py -q --tb=short`，**12 passed in 6.55s**。组件SHA=`f8e697753635161edf3f27e00fe32b914c9fe8eb8fc7e42a9e674a50bf0f4d8b`；测试SHA=`09fd1062742b5b56639511c67d57380cff82b821b49278500c78d2796da81e29`；原件仍`72d9136f…24883`。接口、7条EXTRA_REGISTRY、1064 B rows和480 B RX尺寸均未变。

## 首版静态验证与失败记录（保留历史）

独立调查执行原位置 `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest final/fx30-qemu/tools/test_fx30_hevc_quality.py -q --tb=short`，最终 **9 passed in 5.73s**。随后主线将相同测试迁移至 `runtime/analysis/test_fx30_hevc_quality.py`，统一进入 `runtime/analysis/test_*.py` 回归集合；私有原件可通过 `FX30_APPFW` 指定。有限指令核对共4337次callback执行，覆盖声明模式、格式、raw/effective rate、current=8回退、越界值、7行完整显示集合（包括INVALID30状态）、两个422确认点、原frame screen实际消费flags、原model14禁止字节原样返回；另覆盖原件SHA拒绝、篡改行/代码/支持/指针拒绝、实际RELATIVE和LOAD权限、与菜单统一registry的联合构建及双verifier。测试不执行目标CPU或完整固件。

原始失败留存摘要：首轮8个setup error来自新RX→早期通用getter超出BL范围，已改为ASLR安全ADRP/ADD/BLR；后续一项新增INVALID回退测试初次失败因测试解释器尚不识别原`CSET w20,eq`，扩展这一已有指令的有限解释后9项通过。未把失败改记为运行成功。

冻结摘要：组件`51d4fac887a40d31937fb6402757d505d95f0d404f30d15adc944ab257a329ce`；测试`bc2f44c5d3df2ecc3f4aa7d680eb0a2bc398b1aae522cec0568cdffe5de18c24`；原appFw仍为`72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`。

未检查/剩余风险：主线四组件统一canonical build、原规则引擎运行及原编码硬件消费仍需主线集中验收；本组件不验证媒体成片。原产品support启用14只解决一道门，不能清除其余inhibition或宣称HEVC30录制成功。
