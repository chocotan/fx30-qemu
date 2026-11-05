# FX30 6.01：视频、显示、音频、系统与连接类隐藏原菜单

日期：2026-11-05；`flavor=null`。本专题只读本机原件，不运行 VM、不连接 USB、不改固件、不提交。调查范围来自用户“还有哪些像连拍一样，原菜单实际存在但被隐藏”的要求；摄影曝光、AF和静态照片画质由另外专题覆盖。

**原记录层面确认10个菜单家族、22条原行具有当前FX30产品列为0而同一行其它产品列为1的直接证据。主线最终去重后，其中B“按组回放”和H“自动校时”另有同参数同值的当前产品开放原入口，因此只能算隐藏旧分支；余下8个家族、18条原行保留为后续调查候选。** 其余包括视频自拍定时、S-Log2显示辅助、Smart Zoom、触控灵敏度、自动关屏、开始/结束提示音、带Shot Mark视频的手机传输裁切和风扇Always Off。它们有真实登记、父菜单、资源和原回调；本报告没有把它们升级成“解锁即可工作”或“已经在FX30上运行”。HEVC30/25和Open Gate不在这22条之内。

## 范围、原件与工具

- 原件：`runtime/analysis/ui-originals/appFw.so`，**79,032,104 B**，SHA-256：`72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`。
- 英文资源：本机提取树 `scratch/fx30-qemu-work/usr/share/app/string_english{,_f,_g}.uxc`。下文`_f@偏移`表示`string_english_f.uxc`内资源键的文件偏移。appFw文本键以低24位对应UXC的`0x1e......`键；特殊图标字符不替换成臆造的英文名称。
- 地址均为该原件的**ELF VA**。本文菜单记录位于第二个LOAD，**FILE=VA−0x10000**；产品支持源表位于RX，**FILE=VA**。不能把VA直接交给文件写入工具。
- 工具：现有`fx30_elf.Elf/relative_targets`、Python标准库、`aarch64-linux-gnu-objdump`和本机Kuna。Kuna把私有函数标为`Application_System_Init`的interior；下面以实际入口、原指令、原槽位和活动RELA相互核对，未用这个大函数归属作证据。
- 本地有界复核脚本：`scratch/fx30-qemu-work/hidden-menu-movie/audit_shortlist.py`；它只检查45个明列的家族，不新增第二个全固件通用扫描器。共核对239条原行的registry、owner及父children关系，原件只读。

## E-M1：判据与真实消费者

已交付[连拍父项调查](../../docs/analysis/native-burst-menu-binary.md)及[四档速度调查](../../docs/analysis/native-burst-speed-binary.md)证明当前FX30运行产品列为**7**。本轮没有再运行VM。

| 层 | 本轮核对到的原消费者与精确字段 |
|---|---|
| primary登记 | `0x4806ec0 + ID*8`，4166项；目标行ID与索引相同 |
| owner | `u32(0x308def0 + ID*4)`；本报告每条行的owner均与下表父家族相符 |
| 父登记 | `0x480fe10 + owner*8`保存内层父视图指针；外层父地址`P=该指针−0x20`。只使用实际被行引用的非空槽，不能假设邻接owner槽一定非空 |
| 父children | 外层`P+0x54=count`、`P+0x58=rows`；按`0x98`步长回到原primary行 |
| 父显示产品列 | `0x1dd2534`调用`0x1dcccc4`后，`0x1dd2554: ldrb w0,[x0,#43]`读取内层`+0x2b+column`，即外层`P+0x4b+column`；当前列为`P+0x52` |
| primary显示产品列 | `0x1dd2838`；`0x1dd2858: ldrb w0,[x0,#27]`读取`row+0x1b+column`，当前列为`row+0x22` |
| primary其它条件 | `row+0x18/+0x19`为独立modal布尔，`+0x38`为显示callback，`+0x78`为逐值validity/inhibition callback；互不等价 |
| 子行 | 如有`0x50`子行，产品列另为`+0x0e+column`，当前`+0x15`；不能套用primary布局。本报告22条为primary行 |

下表22条的`+0x38`均通过活动RELA指向**`0x1e34708`**，原8字节为`20 00 80 52 c0 03 5f d6`，即`mov w0,#1; ret`。它不能抵消更早的产品列拒绝。所有`+0x78`仍是各自原锁内读取禁止状态的函数，没有将禁用条件强制返回0。

主线后提供的`hidden-menu/inventory.json`已用于独立交叉核对：22条的ID、VA/FILE、owner、模型值、参数、9列、显示/validity回调、名称/说明的原资源键/文件/偏移/文本，以及10个父标题全部一致。主线UXC使用固定text stream至EOF解析，补足本有界脚本的资源键直接定位。**审计中期的inventory曾将父`product_flags_raw`从内层`+0x2a`开始；本专题原消费者`0x1dd2554`读`+0x2b`，故两数组错开1字节。主线已据两份独立消费者审计将正式扫描器及最终inventory修正为`+0x2b..+0x33`，当前列`+0x32`，并加入共享父入口和同参数同值的开放替代检查。** 例如Display as Group旧raw为`00 01 01 01 01 01 01 01 00`，正确9列为`01 01 01 01 01 01 01 00 01`。旧raw[7]不能继续作父隐藏判据。

## E-M2 / F-M2：十个家族及原资源

状态为**静态确认原菜单被产品门控；运行效果待验证**。`P7`是父当前产品字节；叶当前列在后文均为0。

| 编号 | 原英文父项／隐藏值 | owner；外层父VA / FILE | 父文本键；英文资源位置 | P7；modal | 解释与边界 |
|---|---|---|---|---|---|
| A | `Self-timer`，视频：On / Off | `0x131`；`0x434e6b0 / 0x433e6b0` | `0x021c61c7`；`_f@0xb364` | 0；0/1 | 原说明明确为按电影键后延迟开始录像；不是Still Drive自拍。On/Off两行无`0x50`子表，本轮未闭合延迟时长控制 |
| B | `Display as Group`：On / Off | `0x1c0`；`0x43314a8 / 0x43214a8` | `0x021c6f26`；`_f@0x31958` | 0；1/1 | 原说明为将连续/间隔拍摄照片分组回放；主线发现当前产品开放的同参数`0x4ed,value0/1`原行`0x734/0x735`，父`0x1bf`。本行只算旧分支隐藏，不算新增能力 |
| C | `Gamma Disp. Assist Typ.`：S-Log2→ITU709(800%) | `0x322`；`0x4382470 / 0x4372470` | `0x021c6d90`；`_f@0x2c8fc` | 1；1/1 | 只隐藏一个类型；现有父菜单保留。名称键`0x021c76e0`在`_f@0x48468`是私用图标U+E638；语义由原说明键`0x021c60e4`、`_f@0x8684`明确给出 |
| D | `Zoom Range`：Smart zoom only | `0x10f`；`0x432e080 / 0x431e080` | `0x021c6ed6`；`_f@0x30a44` | 1；1/1 | 现有父菜单的一条原值；不等于已验证图像裁切路径或可用倍率 |
| E | `Touch Sensitivity`：Sensitive / Standard | `0x300`；`0x4355a78 / 0x4345a78` | `0x021c739f`；`_f@0x3ea24` | 0；1/1 | 父显示callback另有运行状态条件，触控驱动是否实现两种灵敏度未确认 |
| F | `Auto Monitor OFF`：Does not turn OFF / 2 Sec / 5 Sec / 10 Sec / 1 Min | `0x32b`；`0x4382b50 / 0x4372b50` | `0x021c65a6`；`_f@0x162c4` | 0；1/1 | 原参数名为`setting_still_auto_monitor_off`，是拍照显示相关；原父command指针为0，不能捏造非零命令入口 |
| G | `Audio Signal(Start/End)`：On / Off | `0x335`；`0x43811b0 / 0x43711b0` | `0x021c7637`；`_f@0x46adc` | 0；1/1 | 原说明为开始/结束提示音；不能推导为已有录音或监听功能 |
| H | `Auto Update`：On / Off，联网更新日期时间 | `0xb4`；`0x43fcfb0 / 0x43ecfb0` | `0x021c7915`；`_f@0x4f034` | 0；1/1 | 原参数名`setting_auto_sync_sever_date_time`；保留`sever`拼法。主线发现同参数`0x413,value0/1`开放原行`0xa10/0xa11`、父`0x364`；旧分支隐藏不代表FX30缺自动校时，也不是固件自动更新 |
| I | `Movie with Shot Mark`：Cut to 60 / 30 / 15 seconds / Don't Cut | `0x1d2`；`0x4370470 / 0x4360470` | `0x021c676b`；`_f@0x1b064` | 0；1/1 | 原说明明确为向手机传输时，以Shot Mark为中心裁出短片；不是新增机内录制时长或Open Gate |
| J | `Fan Control`：Always Off | `0x349`；`0x432a888 / 0x431a888` | `0x021c6e77`；`_f@0x2f62c` | 1；1/1 | 父项已在当前产品列支持，其第4值隐藏且逐值支持=0；涉及真实散热，列作已存在事实，不建议作为首个真机解锁目标 |

### 原9列字节与原modal

以下列0..8顺序与消费者一致，不把产品列猜命名为具体另一相机型号。每组均满足“当前列7=0、至少一个其它列=1”。父当前位为0的家族还有父门，不能只改叶行。

| 家族 / 行 | 叶原9列 | 父原9列 | 叶modal |
|---|---|---|---|
| A `3cb/3cc` | `01 01 01 01 01 01 00 00 00` | 相同 | 0/1 |
| B `736/737` | `01 01 01 01 01 01 01 00 01` | 相同 | 1/1 |
| C `94e` | `01 01 01 01 01 01 00 00 01` | `01 01 01 01 01 01 01 01 01` | 1/1 |
| D `34e` | `00 01 00 00 01 00 00 00 00` | 九列均1 | 1/1 |
| E `8ef/8f0` | `01 00 01 01 00 01 01 00 00` | 相同 | 1/1 |
| F `96d..970` | `01 01 01 01 01 01 00 00 01` | 相同 | 1/1 |
| F `971` | `01 00 01 01 00 01 00 00 00` | 同F父 | 1/1 |
| G `9a6/9a7` | `00 01 00 00 01 00 00 00 00` | 相同 | 1/1 |
| H `214/215` | `01 00 01 01 00 00 00 00 00` | 相同 | 1/1 |
| I `7ce..7d1` | `01 01 01 01 01 01 00 00 00` | 相同 | 1/1 |
| J `a00` | `00 00 00 00 00 00 01 00 00` | `00 00 00 00 00 00 01 01 00` | 1/1 |

## E-M3：22条原行的身份、文件位置与原有效性回调

以下每条已核对活动RELA：`registry[ID]→row`、父`rows+j*0x98→row`及row的原回调。叶`+0x48 command`均是原sentinel **`0x1e71`**；实际提交仍经父`+0x78/+0x80/+0x88`。所有叶的显示callback均为前述`0x1e34708`。

| 家族 / ID | 名称或类型；模型值 / model PID | 行VA / FILE | 当前产品字节FILE，原0 | 原validity `+0x78` |
|---|---|---|---|---|
| A `0x3cb` | On；0 / `0x471` | `0x4352938 / 0x4342938` | `0x434295a` | `0x1e1b9e4` |
| A `0x3cc` | Off；1 / `0x471` | `0x43529d0 / 0x43429d0` | `0x43429f2` | `0x1e1b9ac` |
| B `0x736` | On；0 / `0x4ed` | `0x436e9b8 / 0x435e9b8` | `0x435e9da` | `0x1e0c6dc` |
| B `0x737` | Off；1 / `0x4ed` | `0x436ea50 / 0x435ea50` | `0x435ea72` | `0x1e0c6a4` |
| C `0x94e` | S-Log2→ITU709(800%)；1 / `0x5de` | `0x437fa98 / 0x436fa98` | `0x436faba` | `0x1e00ffc` |
| D `0x34e` | Smart zoom only；1 / `0x453` | `0x4329f78 / 0x4319f78` | `0x4319f9a` | `0x1e1e02c` |
| E `0x8ef` | Sensitive；0 / `0x5c4` | `0x4367588 / 0x4357588` | `0x43575aa` | `0x1e02c34` |
| E `0x8f0` | Standard；1 / `0x5c4` | `0x4367620 / 0x4357620` | `0x4357642` | `0x1e02bfc` |
| F `0x96d` | Does not turn OFF；0 / `0x5e7` | `0x4388430 / 0x4378430` | `0x4378452` | `0x1e00544` |
| F `0x96e` | 2 Sec；1 / `0x5e7` | `0x43884c8 / 0x43784c8` | `0x43784ea` | `0x1e0050c` |
| F `0x96f` | 5 Sec；2 / `0x5e7` | `0x4388560 / 0x4378560` | `0x4378582` | `0x1e004d4` |
| F `0x970` | 10 Sec；3 / `0x5e7` | `0x43885f8 / 0x43785f8` | `0x437861a` | `0x1e0049c` |
| F `0x971` | 1 Min；4 / `0x5e7` | `0x4388690 / 0x4378690` | `0x43786b2` | `0x1e00464` |
| G `0x9a6` | On；0 / `0x5ef` | `0x4383830 / 0x4373830` | `0x4373852` | `0x1dff7b4` |
| G `0x9a7` | Off；1 / `0x5ef` | `0x43838c8 / 0x43738c8` | `0x43738ea` | `0x1dff77c` |
| H `0x214` | On；0 / `0x413` | `0x43fddc0 / 0x43eddc0` | `0x43edde2` | `0x1dfd594` |
| H `0x215` | Off；1 / `0x413` | `0x43fde58 / 0x43ede58` | `0x43ede7a` | `0x1dfd55c` |
| I `0x7ce` | Cut to 60 seconds；0 / `0x4fc` | `0x43e4698 / 0x43d4698` | `0x43d46ba` | `0x1e0987c` |
| I `0x7cf` | Cut to 30 seconds；1 / `0x4fc` | `0x43e4730 / 0x43d4730` | `0x43d4752` | `0x1e09844` |
| I `0x7d0` | Cut to 15 seconds；2 / `0x4fc` | `0x43e47c8 / 0x43d47c8` | `0x43d47ea` | `0x1e0980c` |
| I `0x7d1` | Don't Cut；3 / `0x4fc` | `0x43e4860 / 0x43d4860` | `0x43d4882` | `0x1e097d4` |
| J `0xa00` | Always Off；3 / `0x603` | `0x432c298 / 0x431c298` | `0x431c2ba` | `0x1dfde8c` |

通用On/Off名称键为`0x0204e07c / 0x0204e6d8`，分别在`string_english.uxc@0x32cc / @0x1a4f0`。其余高信号名称键：Smart Zoom=`0x021c78bf`、Sensitive=`0x021c7205`、Standard=`0x021c74c2`、Always Off=`0x021c6811`；本地`shortlist.json`逐行保留名称及说明键、UXC文件/偏移和解出的英文文本。

## E-M4：父提交链、支持表与运行条件

| 家族 | 父显示callback `+0x70` | getter / setter / command `+0x78/+0x80/+0x88` | 父整项inhibition `+0xa8` |
|---|---|---|---|
| A | `0x1e34708` | `0x1e1ba1c / 0x1e39cec / 0x1e4d448` | `0x1e1b974` |
| B | `0x1e34708` | `0x1e0c714 / 0x1e3e0bc / 0x1e4e488` | `0x1e0c66c` |
| C | `0x1e34708` | `0x1e0106c / 0x1e44480 / 0x1e4ec08` | `0x1e00f1c` |
| D | `0x1e34708` | `0x1e1e09c / 0x1e38e28 / 0x1e4d188` | `0x1e1df84` |
| E | `0x1e34288` | `0x1e02c6c / 0x1e43760 / 0x1e4e908` | `0x1e02bc4` |
| F | `0x1e34708` | `0x1e0057c / 0x1e4496c / 0` | `0x1e0042c` |
| G | `0x1e34708` | `0x1dff7ec / 0x1e44dcc / 0x1e4ef08` | `0x1dff744` |
| H | `0x1e34708` | `0x1dfd5cc / 0x1e35f20 / 0x1e50448` | `0x1dfd524` |
| I | `0x1e34708` | `0x1e098b4 / 0x1e3e6c0 / 0x1e50e88` | `0x1e0979c` |
| J | `0x1e34708` | `0x1dfdf6c / 0x1e45830 / 0x1e4f048` | `0x1dfde54` |

E的父显示`0x1e34288`尾跳`0x1dd7674`：原锁内调用`0x294e090`，读首字节并异或1，说明即使产品过滤放开，还受独立运行条件约束。本轮没有给该布尔臆造“触控硬件可用”等名字。

A的setter `0x1e39cec`已独立反编译：调用原锁、取得current和decl，`0x2f71754(...,0x471,...,4)`写Backup，同步两份值，调用`0x275a768/0x2759b70(0x471)`，再解锁。A两条逐值回调分别在锁内由`0x2936afc`取得decl，读取`+9/+10`。J的setter `0x1e45830`同形操作`0x603`；Always Off的`0x1dfde8c`在锁内读`0x293a518`返回decl的`+12`。C的`0x1e00ffc`在锁内读`0x2939f50`返回decl的`+10`。这三条独立读回路径排除了“只有文案没有模型接线”的解释，仍不能替代运行时允许状态或下游硬件实现的验收。

### 整参数门：原235×8产品map

构造源`0x37e0888`，消费者和缺省语义见[四档速度调查E-product-support](../../docs/analysis/native-burst-speed-binary.md)。查询`0x295f20c`仅在参数键不存在时缺省返回1；表内0明确拒绝。下表地址是**bool字节的VA=FILE**。

| 家族 / model | 原整参数支持 | 精确位置 / 解释 |
|---|---|---|
| A `0x471` | **0** | `0x37e0a2c` |
| E `0x5c4` | **0** | `0x37e0bbc` |
| F `0x5e7` | **0** | `0x37e0c3c` |
| G `0x5ef` | **0** | `0x37e0c54` |
| I `0x4fc` | **0** | `0x37e0af4` |
| B/C/D/H/J | 本整参数表无键 | 该查询缺省允许；不等于逐值、运行状态或硬件都允许 |

### 逐值门：本轮闭合的5张原表

`0x295f5ec`读取`(value,bool)`；紧邻注册代码明确把表关联到model。构造器关键窗口是`0x16530d8..0x1653140`、`0x1653b8c..0x1653be0`、`0x1655e60..0x1655eb0`、`0x1657418..0x1657464`和`0x1657d70..0x1657dbc`。

| 家族 / model | 原源VA=FILE；原(value,bool) | 对隐藏项的含义 |
|---|---|---|
| H `0x413` | `0x37a9508`；`(0,1),(1,1)` | 两值产品支持为1，仍需父/叶显示及实际网络服务 |
| D `0x453` | `0x37a9ae8`；`(0,1),(1,0),(2,1),(3,1)` | Smart zoom value1还明确禁止，bool位于`0x37a9af4` |
| B `0x4ed` | `0x37ab090`；`(0,1),(1,1)` | 两值产品支持为1，仍需实际分组媒体消费 |
| C `0x5de` | `0x37ab8e8`；`(0,1),(1,0),(2,1),(3,1),(4,1)` | S-Log2辅助value1还明确禁止，bool位于`0x37ab8f4` |
| J `0x603` | `0x37abd00`；`(0,1),(1,1),(2,1),(3,0)` | Always Off value3还明确禁止，bool位于`0x37abd1c` |

本轮对范围源`[0x37bd770,0x37c1b44)`的1447个12B记录做有界查询，以上model及A/E/F/G没有匹配范围覆盖。未对A/E/F/G/I的其它逐值映射完成穷举，不把“没定位到”写成缺省允许，也不将整参数bool清1视为全部修改清单。

## F-M5：不应混入“可直接解锁功能”的项

| 原记录 | 观察 | 本报告处理 |
|---|---|---|
| XAVC HS 8K，ID`0x6d`，VA`0x43666b0`，value5 / model`0x399` | 原行、英文资源和当前产品门确实存在；9列`01 00 01 01 00 01 00 00 00` | 原菜单门控事实成立，FX30成像/编码路径支持8K没有证据；不列为优先解锁建议，不从共用软件菜单推导传感器能力 |
| 8K帧率/画质家族owner`0x20/0x27/0x28` | 原父和行存在，整参数`0x39b/0x3a2/0x3a3`为0 | 与8K格式是一整条缺硬件/流水线证据的链，不等同于只露出一个菜单 |
| HDMI 29.97p/25p/23.98p **8bit**，ID`0x9d4..0x9d6` | 原行有其它产品支持，但与已可见10bit行共用同一`0x5f7`和模型值2/3/4 | 可确认是隐藏原行，尚不能说解锁出新的输出位深；同一个模型值的产品专用表示需要追下游位深选择 |
| HDMI 59.94p/50p 8bit，ID`0x9d2/0x9d3` | 九个产品列全0 | 不满足本轮“其它列1”的强判据，保留为全产品关闭记录 |
| REC Lamp Only Rear Lamp On，ID`0x9fa` | 九列全0 | 不按“当前FX30型号特有隐藏”列举；On/Off旧行还与当前All On/All Off产品表示不同 |
| Power Save 20 Sec / No Limit，ID`0x977/0x979` | 九列全0；同父还有与已可见值重复的另一产品分支 | 不当作FX30独有隐藏功能，也不把重复菜单行凑成新增功能数 |
| Finder/Monitor选择、Finder放大/刷新率、触控板操作 | 有原行及型号过滤，但涉及EVF/眼感应/镜头等具体硬件 | 列作共用软件残留和硬件依赖，不宣称FX30可凭菜单获得不存在的取景器 |
| 旧FTP连接/PC Remote/保存目标父项`0x1e6/0x1fd/0x203` | 这些旧父及原行被产品过滤，整参数`0x50b/0x518/0x51b`为0 | 不能据此声称当前FX30没有FTP/远程拍摄；可能由新入口和参数覆盖，需先核对别名与入口 |
| Wind Noise Reduction原On value2、SteadyShot旧On、录音电平显示旧父 | 共用固件内存在其它产品行；同一用户能力也有当前可见的Auto/On、Active/Standard或其它界面 | 只证明具体旧行被过滤，不能重复计作新能力 |
| HEVC29.97/25、Open Gate | HEVC原普通菜单缺对应行，已实现版本需要追加；Open Gate属于另一路功能改造 | 均排除“原菜单现成隐藏”分类 |

## Findings与下一步路径

| Finding | 证据 | 状态与可执行调查路径 |
|---|---|---|
| F-M2：十家族22行的产品门控事实成立，B/H有开放替代 | E-M1/E-M2/E-M3及主线全表去重 | 保留8家族18行作为候选；优先考虑A视频自拍定时、C显示辅助。B/H仅隐藏旧布局，不建议作为新增功能；本文没有生成补丁 |
| F-M4：显示、整参数、逐值产品支持及运行inhibition独立 | E-M1/E-M4 | **静态证明成立**。C/D/J精确逐值拒绝已闭合；其它候选不能跳过未闭合逐值/运行条件 |
| F-M5：共用固件残留不能证明FX30硬件能力 | E-M2/E-M4及排除项 | **边界明确**。8K、风扇停转和EVF不能以菜单出现验收；后续需各自实际下游消费证据 |

**P-M1（callflow）**：原父登记与当前列检查（E-M1）→原父枚举`count/rows`（E-M3）→primary ID登记和owner回查（E-M3）→叶当前产品列及modal/显示callback（E-M1/E-M2）→原逐值validity及整参数/逐值支持（E-M4）→原setter/Backup/发布（E-M4）→未来运行时getter、界面和真实消费者验证。最后一步本轮未执行，不能把静态结果写成UI已出现。

建议先在隔离QEMU按单家族检查显示与提交，并读原getter，不改全局callback。A需核对延迟模型和REC准入；C需实际显示变换；B/H已有开放替代，停止将它们计为新增解锁目标。风扇J涉及散热控制，保留为原菜单事实，不列入普通UI回归默认项。

## 可复核命令、宿主结果与负记录

从项目根目录执行；原件及英文UXC需要读者自备，不随报告分发：

```sh
sha256sum final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
python3 scratch/fx30-qemu-work/hidden-menu-movie/audit_shortlist.py
python3 -m py_compile scratch/fx30-qemu-work/hidden-menu-movie/audit_shortlist.py
aarch64-linux-gnu-objdump -d --start-address=0x1dd2534 --stop-address=0x1dd25a0 final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x1e1b974 --stop-address=0x1e1ba54 final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
kuna decompile final/fx30-qemu/runtime/analysis/ui-originals/appFw.so 0x1e39cec --addr --mode reliable
kuna decompile final/fx30-qemu/runtime/analysis/ui-originals/appFw.so 0x1e45830 --addr --mode reliable
```

本地有界脚本、自检与语法检查通过：45家族239条原行的`primary→owner→parent→children`闭环、全部非零相关指针的活动RELA、五张逐值支持表、当前产品读取原指令和恒真显示回调均通过断言。

| 本地研究工件 | SHA-256 |
|---|---|
| `audit_shortlist.py` | `a14de4c9f783af1c8bee678a8e1149870a264eb608ee5e948a9e120ab1e829b5` |
| `shortlist.json` | `dc31eaf00a304cd0067e21af420328c0f8bf0490e6da78014f638abe76277ef6` |
| `value-support.json` | `471476186293ed91e0049bf624029f424af1163b46105f92208a992c0d78b945` |

本地工件保留在指定`scratch/fx30-qemu-work/hidden-menu-movie/`，是本机复核入口，不是公开分发依赖。正文的地址/字节及以下最小检查可独立复核关键结论：

```python
from pathlib import Path
from hashlib import sha256
from struct import unpack_from
import sys
sys.path.insert(0, 'final/fx30-qemu/tools')
from fx30_elf import Elf
b = Path('final/fx30-qemu/runtime/analysis/ui-originals/appFw.so').read_bytes()
assert sha256(b).hexdigest() == '72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883'
e = Elf(b)
def read(va, size):
    off = e.file_offset(va, size)
    return b[off:off+size]
for ident, row, owner in ((0x3cb, 0x4352938, 0x131), (0x736, 0x436e9b8, 0x1c0), (0x94e, 0x437fa98, 0x322), (0xa00, 0x432c298, 0x349)):
    assert unpack_from('<Q', read(0x4806ec0+ident*8, 8))[0] == row
    assert unpack_from('<I', read(0x308def0+ident*4, 4))[0] == owner
    flags = read(row+0x1b, 9)
    assert flags[7] == 0 and 1 in flags
    assert unpack_from('<Q', read(row+0x38, 8))[0] == 0x1e34708
assert read(0x37abd1c, 1) == b'\0'  # Fan Always Off value support
assert read(0x37ab8f4, 1) == b'\0'  # S-Log2 assist value support
assert read(0x37e0a2c, 1) == b'\0'  # Movie self-timer whole-param support
print('PASS: original menu identity and independent product gates')
```

负记录同样保留：曾试读邻接owner`0x132`，该父登记槽实际为0，后续地址映射拒绝并抛`ValueError: VA is not uniquely file-backed by a LOAD`；没有取到任何有效候选数据。随后的复核只使用由实际primary行引用、非空的父槽，不推断owner连续可用。初始父名称按`P+0x24`读取未能匹配多数资源；后以原资源及父视图布局确认名称在`P+0x20`，现工件已更正，未把初始空结果当作菜单不存在。

本轮没有任何VM/真机/媒体功能验收，也没有更改appFw、运行时配置或已有工作区实验；菜单存在、可显示、可提交、下游工作四项保持分开。主线独立资源解析的22条交叉核对已通过；父raw偏移差异已在E-M1明确交还主线核对。
