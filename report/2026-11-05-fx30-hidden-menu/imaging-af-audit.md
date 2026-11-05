# FX30 6.01 隐藏菜单：影像、画质与 AF 静态审计

日期：2026-11-05；`flavor=null`。**本报告确认原菜单和产品过滤，不确认功能解锁或实际拍摄。** 本轮仅使用本机原件的既有调查和主线 inventory 交叉核对；无 USB、真机、VM、固件补丁或提交操作。

## 已证结论

在影像／对焦范围，**RAW File Type、Full Time DMF、Long Exposure NR、Focus Bracket 及其配套设置**都有原厂菜单记录、真实英文资源和原回调，且 FX30 当前产品列 7 被拒绝。对这些候选检查全库同名／同参数父项及同参数同值的允许叶后，未发现可替代的当前产品叶记录；它们比单纯搜索到字符串更接近此前连拍的情形。**Regist. Face Priority 仅证实旧参数分支被过滤，另有同名动作入口，不能宣称整项功能缺失。**

**Pixel Shift Multi Shoot. 的 4／16 张，以及 Insect／Car/Train／Airplane**也有被产品过滤的原菜单，但其传感器控制、识别模型或执行端能力尚未验证，不能据此承诺只改菜单即可使用。**Recognition Part 有其它参数的当前产品允许分支，排除“整个 Recognition Part 隐藏”的说法。** JPEG／HEIF、HLG Still Image、普通 AF-C／DMF 也有当前产品列允许的记录，不列为这次新增的型号隐藏功能。

本报告没有继续调查 Drive 支持表、曝光／闪光或视频系统。Focus Bracket 的 Drive 行仅作为原菜单入口证据；整条包围拍摄序列的可执行性不在本轮结论内。

## 范围、原件与地址约定

原件：`runtime/analysis/ui-originals/appFw.so`，79,032,104 B，SHA-256：

```text
72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883
```

- 所有 `VA` 是 ELF 虚拟地址；本报告列出的菜单数据所在 LOAD 中，`FILE = VA - 0x10000`。它们不是设备上的运行时绝对地址。
- **父项地址使用主线 inventory 的 data-view 地址**。旧笔记的 outer record 地址比它小 `0x20`；例如 RAW File Type 的 outer=`0x4406828`、本文 parent=`0x4406848`。原 getter／setter／command 的 outer 槽位为 `+0x78/+0x80/+0x88`，即本文 parent 的 `+0x58/+0x60/+0x68`。
- 表中资源键是原 UXC 的 `0x1e……` 键。appFw 存储键为 `0x02000000 | low24(UXC_key)`，例如 `0x1e1c7563 ↔ 0x021c7563`。`F` 表示 `string_english_f.uxc`，`E` 表示 `string_english.uxc`。
- `flags` 均指 **0x98 叶记录的 9 个产品列，顺序 0..8**；当前列为第八个数，即索引 7。`101101000` 的当前列是 0，而列 0/2/3/5 为 1。
- 父级消费者已由独立调查确认：`0x1dd2554: ldrb w0,[x0,#43]`，即 data-view `+0x2b+column`；当前列为内 `+0x32`、outer `+0x52`。**早期 inventory 的 `product_flags_raw` 从 `+0x2a` 起，存在 off-by-one；本报告不以那份旧 raw[7] 作判据。** 下述候选首先由稳定不变的叶 `+0x22` 消费者成立，父项同名／同参数替代还须单独核对。

**E-imports／E-exports：** 原 ELF 有 279 个去重未定义函数导入，包含 `dlopen/dlsym`、OSAL 消息分配／收发／释放等既有边界；具名全局函数导出为 `Application_System_Init`。下列私有菜单回调由原指针及活动 `R_AARCH64_RELATIVE` 接线，不是可直接按名称 `dlsym` 的接口。

## E-filter：为什么这些是产品隐藏，而不是普通置灰

原索引 `0x4806ec0` 按叶 ID 取得 `0x98` 记录；owner 表 `0x308def0` 将其关联至父注册表 `0x480fe10`。本次关键行都能与原 ID 索引和父表范围对应，并保留原资源及原回调。

普通叶显示链 `0x1dc73b0` 复制原行后调用 `0x1dd2838`。关键指令为：

```text
0x1dd2848  bl    0x1dcccc4       // 当前产品列
0x1dd284c  add   x0,x19,w0,sxtw
0x1dd2858  ldrb  w0,[x0,#27]    // row[0x1b + column]
```

当前列 7 因此读取叶 `+0x22`。`0x1dc7404..0x1dc740c` 在该值为 0 时直接拒绝显示，**随后才检查显示 callback、父／叶 modal 条件**。本报告候选叶的显示 callback 均为原恒真 `0x1e34708`（`mov w0,#1; ret`）；它不能抵消更早的产品拒绝。独立 validity callback 仍被保留，且不能因产品过滤已证明就当成无效或应绕过。

`0x50` 子项另由 `0x1dd28d4` 消费 `row[0x0e + column]`，当前列为 `+0x15`；本报告不把 `0x98` 的 `+0x22` 套到子项。此次影像候选主体是 `0x98` 原叶表，不需要新增子项。

整参数支持又是独立一层：构造片段 `0x168db00..0x168db24` 将 `0x37e0888` 起 235 条 8 B `(param,bool)` 交给 `0x29602b0`；查询 `0x295f20c` 的 `0x295f27c` 读取已注册 bool，缺少键才缺省返回 1。**支持表为 0 本身不构成菜单隐藏证据**，但它说明只打开显示字节通常还不足以通过原 inhibition。下文列出的支持偏移在本原件 VA／FILE 同址。

## E-imaging：优先级较高的原生候选

| 原菜单／参数 | 原父项 VA／FILE；标题资源 | 已有内容 | 产品／参数证据 | 执行边界 |
|---|---|---|---|---|
| Full Time DMF `0x4b5` | `0x43317e8 / 0x43217e8`；`F:0x1e1c61a2@0xac94` | On／Off，自动对焦期间操作对焦环改变焦点 | 两叶 `flags=101101000`；支持 bool `0@0x37e0ac4` | 镜头、焦点控制与运行时规则未验 |
| RAW File Type `0x387` | `0x4406848 / 0x43f6848`；`F:0x1e1c6ff2@0x34040` | Uncompressed、Lossless Comp、Lossless Comp L/M/S、Compressed | 原 7 行、6 个唯一模型值，当前列全 0；支持 `0@0x37e0894` | RAW 编码器及实际文件格式未验；不能保证解锁无损／未压缩成片 |
| Long Exposure NR `0x3f7` | `0x43a6080 / 0x4396080`；`F:0x1e1c6465@0x126f0` | On／Off；原说明称处理时间与曝光时间相当 | 两叶 `flags=101101101`；支持 `0@0x37e0914` | 暗场／长曝光序列、耗时和成片未验 |
| Regist. Face Priority 的旧参数分支 `0x4cc`（整项隐藏未证） | `0x4370170 / 0x4360170`；`F:0x1e1c793b@0x4f630`（原文带图标） | 旧表 On／Off，另有同名动作入口 | 两叶 `flags=101101000`；支持 `0@0x37e0acc` | 同名 owner `0x43c` 动作父项=`0x439c1d8`、param=`0x1520`，不能把旧分支过滤等同于整项消失 |

原父接口均存在，以下地址按 **getter / setter / command callback** 排列：

| 参数 | 原回调 VA |
|---|---|
| `0x4b5` | `0x1e10064 / 0x1e3c190 / 0x1e4dd08` |
| `0x387` | `0x1e312a0 / 0x1e48e90 / 0x1e4fb88` |
| `0x3f7` | `0x1e2985c / 0x1e3528c / 0x1e4c948` |
| `0x4cc` | `0x1e0e624 / 0x1e3cf3c / 0x1e4e148` |

RAW setter `0x1e48e90` 的既有反汇编还显式使用 `param=0x387` 并调用原通知 `0x2759b70`，不是仅有名称的空菜单。RAW 父显示 callback 为 `0x1de42d0`，有独立条件；不能把它与叶恒真 callback 混为一谈。RAW、DMF、长曝光 NR 的样本 validity 分别 `0x1e31268 / 0x1e1002c / 0x1e29824`，均在原锁内取状态后读取逐值字节；本轮没有清这些状态。

### 关键叶记录：可独立定位

On／Off 原资源统一为 `E:0x1e04e07c@0x32cc`／`E:0x1e04e6d8@0x1a4f0`。下表的“可见性 FILE”就是当前产品字节位置，**用于审计定位，不是已验收的补丁清单**。

| ID／原名称 | VA／FILE | 模型值 | flags | 可见性 FILE | 原 validity callback |
|---|---|---:|---|---|---|
| `0x66f` DMF On | `0x43363d8 / 0x43263d8` | 0 | `101101000` | `0x43263fa` | `0x1e1002c` |
| `0x670` DMF Off | `0x4336470 / 0x4326470` | 1 | `101101000` | `0x4326492` | `0x1e0fff4` |
| `0x1c2` Long Exposure NR On | `0x4352808 / 0x4342808` | 0 | `101101101` | `0x434282a` | `0x1e29824` |
| `0x1c3` Long Exposure NR Off | `0x43528a0 / 0x43428a0` | 1 | `101101101` | `0x43428c2` | `0x1e297ec` |
| `0x6c7` Registered Face Priority On | `0x4373398 / 0x4363398` | 0 | `101101000` | `0x43633ba` | `0x1e0e5ec` |

RAW File Type 7 行都属于 `param=0x387`，叶显示 callback 均为 `0x1e34708`；名称资源全部在 `F`：

| ID／原名称 | VA／FILE | 名称键／UXC offset | 模型值／flags | validity callback |
|---|---|---|---|---|
| `0xa` Uncompressed | `0x43eb038 / 0x43db038` | `0x1e1c6f5b / 0x32350` | `0 / 101101101` | `0x1e31268` |
| `0xb` Lossless Comp | `0x43eb0d0 / 0x43db0d0` | `0x1e1c6b56 / 0x26754` | `1 / 000000001` | `0x1e31230` |
| `0xc` Lossless Comp (L) | `0x43eb168 / 0x43db168` | `0x1e1c7897 / 0x4d6a0` | `2 / 101101000` | `0x1e311f8` |
| `0xd` Lossless Comp (M) | `0x43eb200 / 0x43db200` | `0x1e1c6bfd / 0x285d4` | `3 / 101101000` | `0x1e311c0` |
| `0xe` Lossless Comp (S) | `0x43eb298 / 0x43db298` | `0x1e1c7894 / 0x4d648` | `4 / 101101000` | `0x1e31188` |
| `0xf` Compressed | `0x43eb330 / 0x43db330` | `0x1e1c6327 / 0xeec4` | `5 / 101101001` | `0x1e31150` |
| `0x10` Compressed（另一产品行） | `0x43eb3c8 / 0x43db3c8` | `0x1e1c6327 / 0xeec4` | `5 / 000000100` | `0x1e31150` |

槽位相关的两张原 RAW 类型表也存在：`param=0x38d` 的父 data view=`0x44072a0`、首叶=`0x43f4408`、支持 `0@0x37e089c`；`param=0x393` 的父=`0x4407340`、首叶=`0x43f4830`、支持 `0@0x37e08a4`。各 7 行、步长 `0x98`；不能把三个参数当一个支持开关，也不能把两条 Compressed 算成两种编码功能。

## E-focus：对焦包围与原设置组

入口为原 Drive 候选 `ID=0x280`，`VA/FILE=0x43264b0/0x43164b0`，名称 `F:0x1e1c7563@0x43dbc`：**Focus Bracket**。`value=10 / param=0x421 / command=0x1e71`；`flags=101101000`，当前字节 `FILE=0x43164d2` 为 0；显示 callback=`0x1e34708`，validity=`0x1e22f94`。原说明资源 `0x1e1c6e5e@0x2f128` 明确为“Continuously shoots images while automatically shifting the focus one interval.”。这证明是实际有值、有检查的候选，不是提示语。

原 **Focus Bracket Settings** 父 data view=`0x437c5a8`（FILE=`0x436c5a8`），标题 `F:0x1e1c63d3@0x10acc`。这是 `count=0 / param=0x1520` 的动作父项，outer `+8` 原入口=`0x1e218d4`；不能把 `0x1520` 误当成对焦包围参数，也不能套用普通 getter／setter 行。

| 原配套项／参数 | parent VA／FILE；标题键（F） | 原叶内容／首叶 VA／FILE | 独立整参数支持 | getter／setter／command |
|---|---|---|---|---|
| Focus Bracket Order `0x42a` | `0x439fd00 / 0x438fd00`；`0x1e1c6915` | `0→+`、`0→-→+`；`0x43ecff8 / 0x43dcff8`，2 行 | `0@0x37e0974` | `0x1e21a5c / 0x1e377bc / 0x1e50508` |
| Exposure Smoothing `0x42b` | `0x437c508 / 0x436c508`；`0x1e1c78a3` | On／Off；`0x43d4240 / 0x43c4240`，2 行 | `0@0x37e097c` | `0x1e2197c / 0x1e37848 / 0x1e50548` |
| Shooting Interval `0x42c` | `0x4391228 / 0x4381228`；`0x1e1c624c` | Shortest、1／2／3／5／10／15／30 sec；`0x43e2e40 / 0x43d2e40`，8 行 | `0@0x37e0984` | `0x1e2189c / 0x1e378d4 / 0x1e50588` |
| Focus Brckt Saving Dest `0x42d` | `0x434e8b0 / 0x433e8b0`；`0x1e1c76b4` | Current Folder／New Folder；`0x43c6d10 / 0x43b6d10`，2 行 | `0@0x37e098c` | `0x1e2166c / 0x1e37960 / 0x1e505c8` |

以上配套叶均按 `0x98` 步长排列，`flags=101101000`、当前列 7 为 0、显示 callback=`0x1e34708`。首叶源名称依次 `F:0x1e1c7267`、`E:0x1e04e07c`、`F:0x1e1c6af3`、`F:0x1e1c734e`；首叶 validity 依次 `0x1e21a24 / 0x1e21944 / 0x1e21864 / 0x1e21634`。说明文本明确关联 Focus Bracket，因此 Shooting Interval 不误归为普通间隔拍摄。

**F-focus → P-focus：** 原 UI 入口和设置组具备继续本机验证的价值，但还需独立验证 Drive value=10 的逐值支持、镜头移动、拍摄序列与保存；本报告没有将菜单存在提升为已能自动完成焦点堆栈或合成。

## E-hardware：菜单现成，但应单列能力风险

| 原菜单 | 原记录与资源证据 | 产品门／回调／支持 | 尚未证明 |
|---|---|---|---|
| Pixel Shift Multi Shoot. | parent=`0x4377348`（FILE=`0x4367348`）；标题 `F:0x1e1c6022`；`0x2bb Shoot 4 Shots`：`VA/FILE=0x437a658/0x436a658`、键 `0x1e1c757f`；`0x2bc Shoot 16 Shots`：`0x437a6f0/0x436a6f0`、键 `0x1e1c6940` | 两叶 `flags=101101000`、validity=`0x1e20a9c/0x1e20a64`；`param=0x435` 支持 `0@0x37e09ac`；父 G/S/C=`0x1e20b0c/0x1e37d34/0x1e4cc88` | 像素级传感器位移精度、CP 序列、RAW 组标记及合成链 |
| Recognition Target：Insect | `ID=0x6b2`，`VA/FILE=0x4350d50/0x4340d50`；`F:0x1e1c6996@0x213a4`，value=4 | `flags=101101000`；validity=`0x1e0ebd4` | 对应识别模型与硬件执行能力 |
| Recognition Target：Car/Train | `ID=0x6b3`，`0x4350de8/0x4340de8`；`F:0x1e1c674e@0x1ab90`，value=5 | 同 flags；validity=`0x1e0eb9c` | 同上 |
| Recognition Target：Airplane | `ID=0x6b4`，`0x4350e80/0x4340e80`；`F:0x1e1c7440@0x40afc`，value=6 | 同 flags；validity=`0x1e0eb64` | 同上 |
| Recognition Part 的 `0x64b` 通用分支（有其它参数替代） | parent=`0x43a02a0`（FILE=`0x43902a0`），标题 `F:0x1e1c76da`；首叶 `ID=0xfde`：`0x4403bb0/0x43f3bb0`、`F:0x1e1c6dc7` **Eye/Head/Body**；另有 Eye/Head、Eye、Follow Individ. Set. | 四叶 `flags=101101000`；首 validity=`0x1df8124`；`param=0x64b` 支持 `0@0x37e0c94`；父 G/S/C=`0x1df815c/0x1e46780/0x1e51908` | `0x64f/0x653` 各有当前列允许的前三种同名叶；不算整个 Recognition Part 缺失，通用分支的独立意义仍待核对 |

三个高级 Target 属于**同一个原父项** `VA/FILE=0x4355818/0x4345818`、`param=0x4c6`，父 G/S/C=`0x1e0ecec/0x1e3cbf4/0x1e52b80`；三叶显示 callback 仍是 `0x1e34708`。`0x4c6` 在这张整参数支持表中无条目，查询走缺省允许，**不代表各 value 的支持、算法或硬件已经允许**。其 Human／Animal／Bird 原行当前列均为 1，故不能将整个 Recognition Target 菜单称为 FX30 完全没有的功能。

## 全库替代项核对与排除项

没有用单个父产品字节作整项隐藏结论。对上述 12 个设置参数，已检索 **all parents 中同 parameter 或同原始 label** 的所有分支；对候选叶，已查 **all primary 中同 parameter＋model_value、当前列 7=1** 的替代。结果为：RAW 三参数、Full Time DMF、Long Exposure NR、四个 Focus Bracket 配套参数、Pixel Shift 均没有当前允许的同参数叶；Focus Bracket `0x421,value=10` 与高级 Target `0x4c6,value=4/5/6` 也无同参数同值的允许替代。**参数不同但功能／标签重复仍须去重**，以下两项因此降级或排除：

- Regist. Face Priority：旧 `0x4cc` 两叶被过滤，但 owner `1084/0x43c`、父 `0x439c1d8` 有相同标题和说明、`param=0x1520,count=0` 的动作入口。该动作最终接到哪个新服务尚未闭合，因此只证明旧分支隐藏。
- Recognition Part：除旧 `0x64b` 通用分支和动作 owner `1079/0x437` 外，owner `1170/0x492`、父 `0x43c53d0`、`param=0x64f` 的 `0xff5..0xff7`（从 `VA/FILE=0x44050b0/0x43f50b0` 起）以及 owner `1176/0x498`、父 `0x43bc9d8`、`param=0x653` 的 `0x100a..0x100c`（从 `0x4402070/0x43f2070` 起）均有 **Eye/Head/Body、Eye/Head、Eye** 的当前列允许原叶。故不列为整项隐藏功能。
- Shooting Interval：同名 owner `229/0xe5`、父 `0x43cf8b0` 是 `param=0x1520,count=0` 的普通间隔拍摄动作，其原说明为“Sets the interval for shooting still images.”；与 `0x42c` 的 Focus Bracket 间隔说明、参数及值域不同。此处确认的隐藏候选限于 **Focus Bracket 配套间隔参数**。

| 项目 | 排除／保留原因 |
|---|---|
| JPEG、HEIF(4:2:0)、HEIF(4:2:2)，RAW、RAW & JPEG、RAW & HEIF | 原 `0x384/0x386` 菜单已有当前列 7=1 的原叶。存在状态限制仍可能不可用，但不算型号产品列隐藏。 |
| JPEG／HEIF 画质 Extra fine／Fine／Standard／Light | 旧产品版本 JPEG 表存在被拒绝的重复行，**另有当前列允许的现行原表**。例如 JPEG 父 data view=`0x44061a8` 的首叶=`0x43e7be8`，HEIF 父=`0x4403138` 的首叶=`0x43e78f0`。不能按重复字符串／旧行再报告一套新画质功能。 |
| HLG Still Image | `param=0x3f9`，父 data view=`0x437cfa8`；On／Off 原叶=`0x4345ae0/0x4345b78`，当前列为 1。它不是本轮证实的型号隐藏项。 |
| 普通 Continuous AF、DMF、MF 辅助放大 | 原 Focus Mode 中 `ID=0x653 Continuous AF`、`ID=0x656 DMF` 当前列为 1；被拒绝的 `ID=0x654 Continuous AF` 是同参数／同值的另一产品行。MF 放大也有允许的原表，不能把它当新增隐藏功能；Full Time DMF 是另一参数 `0x4b5`。 |
| High ISO NR 的 High；Preset Focus／Semi Manual | 原记录存在，但相应叶 9 个产品列全为 0，缺少“其它产品采用此行”的正对照。本轮不把保留／废弃行计入高信号隐藏候选。 |
| AF Illuminator | On／Off 原菜单及 `0x4b2` 支持 bool=0 确实存在，但发光部件与驱动未验；不建议按普通软件菜单解锁解释。 |
| Aperture Drive in AF、Anti-flicker Shoot. | 原表和产品拒绝存在，另有参数支持门；镜头驱动、快门与防闪烁时序需要专项核验。保留为低优先级线索，本轮不以菜单存在声称实际可用。 |
| Focus Map | 主线已确认应按父 `+0x2b` 起算；旧 raw 数组起点会错判 owner `0x19a`。修正后当前产品列为 1，本报告不列为型号隐藏。 |
| RAW 位深、传感器分辨率／超采样能力 | 当前已证 RAW File Type 是压缩类型，不等于位深切换。未闭合可用的位深菜单及执行链，不报告“14/16-bit 解锁”。 |
| Focus Bracket 的深度／张数自定义 UI | 保存资料中有相关名称／动作线索，但本报告未闭合其具体菜单记录、字段和提交入口；不把它们计为本轮独立确认选项。 |

## E → F → P 与核对结果

| Evidence | Finding | 下一步路径 |
|---|---|---|
| E-filter：原产品读取指令、ID 索引／owner／父表、真实 UXC | 当前叶 `+0x22=0`、其它产品有非零值；产品过滤确实拒绝这些行 | 保留原 modal／显示／validity，先选择单一候选做本机独立实验 |
| E-imaging：RAW／Full Time DMF／NR／注册人脸的原行、回调与参数支持 | 菜单现成，显示和整参数支持是独立门 | 先验证原 UI 与 getter／setter；执行端另验，不生成批量真机补丁 |
| E-focus：Focus Bracket 原入口及配套原参数 | 有完整设置组线索，尚未证明对焦包围可完成 | 合并 Drive 专项的逐值支持证据后再安排验证 |
| E-hardware：像素位移与高级识别原行 | 原 UI 共享功能存在，硬件兼容性仍未知 | 单列高风险研究，不按连拍补丁的成功类推 |

使用主线严格解析器 [tools/inspect-hidden-menu.py](../../tools/inspect-hidden-menu.py) 生成的本机 `scratch/fx30-qemu-work/hidden-menu/inventory.json` 交叉核对；该 inventory 固定三份 UXC SHA 并按 record stream 解析至 EOF。**本轮成功核对 28 个选定父项和 108 条原叶记录**：源英文、模型值／参数、叶产品列、原显示／validity 和父 getter／setter／command 均一致。主线全表统计为 4,166 条 primary，其中 500 条符合当前产品隐藏判据；420 条 subitems，其中 137 条符合该判据。全表计数不是独立可解锁功能数，重复表／动作／硬件边界必须继续去重和分类。

本机派生证据保存在 `scratch/fx30-qemu-work/hidden-menu-imaging/` 的 `summary.txt`、`parents-summary.txt`、`key-records.json`、`imaging-anchors.json` 和 `mainline-crosscheck.json`；这些是研究工作区文件，本文不复制 Sony 大表。早期资源锚定脚本仅作历史对照，资源真值以主线严格解析器为准，不新增第二套发布工具。原件摘要保持一致；已有原始反汇编保存于同目录 `parent-filter-disasm.txt`／`parent-consumer.txt`。父字节起点使用独立确认的 `+0x2b`，不采纳早期 inventory 的错位数组。

替代项检查记录另存本机 `alternative-crosscheck.json`；同参数同值隐藏／允许冲突为 0，但同时保留 Regist. Face Priority 的动作替代及 Recognition Part 的跨参数替代，避免把这个零计数误解为所有标签都没有其它入口。

**未完成项：** 没有验证这些菜单在 QEMU 中可见／可提交，没有验证真实 AF、RAW、NR、像素位移或识别；`capture_verified=false`、`recording_verified=false`。本报告不是刷写方案，也没有进行真机／虚拟卡写入。
