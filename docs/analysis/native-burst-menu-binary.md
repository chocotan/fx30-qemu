# FX30 6.01 原生可选连拍菜单：真实 Drive 表与二进制补丁边界

**后续速度成果（2026-11-04）：** 原 item1 的 Hi+/Hi/Mid/Lo 已通过四档设置、getter、拍摄页图标与重进验收，见[七字节速度报告](../../report/2026-11-04-fx30-burst-speed/README.md)及[子项/支持规则分析](native-burst-speed-binary.md)。以下保留固定连拍 v4 的调查与原证据。

**固定连拍 v4 状态：** FX30 运行时产品列已读回为 7；派生 `appFw.so` 只改 `0x37a963c` 和 `0x4315e4a` 两字节，原菜单单张→连拍→单张验收通过。较长多轮操作仍存在 `vpool_alloc` 等待。复现、截图和最终摘要见[交付报告](../../report/2026-11-03-fx30-native-burst-menu/appfw-selection.md)及[机器可读证据](../../report/2026-11-03-fx30-native-burst-menu/evidence.json)。

本文按调查阶段保留静态发现与动态补充。前文关于 12 B 复制、ENTER 禁用及待定位规则的内容是早期对照；最终实现以文末追加结论和交付报告为准。`scratch/` 原件与 `runtime/analysis/menu-runs/` 大日志仅保留在研究工作区，不随 GitHub 分发。

日期：2026-11-03；只读静态复核；`flavor=null`。目标原件为 `scratch/fx30-qemu-work/usr/lib/appFw.so`，79,032,104 B，SHA-256 `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`。地址均为 **appFw ELF VA**，不是运行时绝对地址；本原件 `.data.rel.ro` 的 `file_offset = VA - 0x10000`。未启动 VM、未改原件、未写主线代码、未提交。

E-imports/E-exports：AArch64 ELF64 ET_DYN，279 个去重 UND 函数；可见边界包括 `dlopen/dlsym/dlclose`、OSAL 消息分配/收发/释放和 MPR/Fsys 接口。唯一具名全局函数定义为 `Application_System_Init@0x16ef760`；本文私有 getter/setter/callback 不能靠 `dlsym` 调用。工具为 readelf、AArch64 objdump、Kuna、pyelftools；Kuna 对私有函数常标为 exported 函数的 interior，本文以实际入口和 BL/RELATIVE 为准。

## 当前结论（先落确定证据）

1. **FX30 已经有完整的普通 Drive Mode 父项和 20 个候选值记录，且已有 `drive=1` 的连拍行。** 不需要新建参数、伪造命令或只改文字。
2. 真实父项为 **`0x4323378`** 和 **`0x432dcc0`**：两者 `+0x54=20`，`+0x58` 均经 `R_AARCH64_RELATIVE` 指向 **`0x4325cf8`**，`+0x64=0x421`，`+0x68=0x16af`。
3. 两个父项的原当前值 getter、setter、命令入口分别为 **`0x1e231fc / 0x1e36a9c / 0x1e4cc48`**（父项 `+0x78/+0x80/+0x88`，全部有活动 RELATIVE）。这与既有 Drive 参数和原命令调查完全一致，证明该表不是偶然包含 `0x421` 的字符串/规则数据。
4. 候选行从 `0x4325cf8` 起，步长 **`0x98`**。每行自身在 `+0x40/+0x44` 保存模型值/参数，在 `+0x78` 保存逐值有效性回调；不能把前行尾部或 A7C2 的行偏移套到 FX30。
5. **item0** 位于 `0x4325cf8`：ID `0x273`、`value=0`、`param=0x421`；说明文本资源 `+0x0c=0x0204e093`，在 `string_english.uxc` 对应 `0x1e04e093@0x3884`：“Normal mode for capturing a single image with each press of shutter button.”。
6. **item1** 位于 **`0x4325d90`**：ID **`0x274`**、`+0x40 value=1`、`+0x44 param=0x421`、`+0x48 command=0x16b0`；说明文本资源 `+0x0c=0x0204e15d`，对应 `0x1e04e15d@0x60cc`：“Hold down shutter button for continuous shooting.”。
7. item1 还通过活动 RELATIVE 保留速度子项接口：`+0x50=0x1e25684`（速度当前值 getter）、`+0x58=0x1e36b28`（速度 setter）、`+0x60=0x1e51d88`（速度命令入口）。此外 `+0x8c=4`、`+0x90` 经 RELATIVE 指向 **`0x4383280`**。该表有 4 条、每条 `0x50` 的速度记录，模型值依次 `0/1/2/3`，参数均为 **`0x666`**、命令均为 `0x16b0`。所以 item1 是“连拍＋速度选项”，不是只设置图标。
8. 主线所述补丁——仅将 item1 `+0x18..+0x23` 的 12 B 改成 item0 同字段——**位置和原字节均复核一致**。原值如下：

```text
item0 +0x18: 01 00 00 01 01 01 01 01 01 01 01 01
item1 +0x18: 01 00 01 01 00 01 01 00 01 01 00 01
差异:             ^^       ^^          ^^       ^^
offsets:         +1a      +1c         +1f      +22
```

执行 item1→item0 的复制时，实际 4 字节不同：`+0x1a: 1→0`、`+0x1c: 0→1`、`+0x1f: 0→1`、`+0x22: 0→1`。派生补丁保留 item1 的 ID、模型值、参数、说明、图标和全部回调，结构上比换行/换参数安全得多。

对应文件偏移：item1 行 `0x4315d90`，其 12 B 可见性字段 **`0x4315da8..0x4315db3`**；item2 行 `0x4315e28`，同字段 `0x4315e40..0x4315e4b`。item1/item2 的 `+0x78` 指针槽分别是 VA `0x4325e08/0x4325ea0`、文件偏移 `0x4315e08/0x4315ea0`，两者都有活动 RELATIVE；若未来改回调，必须同时处理 raw slot 与 RELA addend。

## 动态对照结果：可见性已过，ENTER 仍有独立禁用门

主线报告：仅应用上述 item1 可见性补丁后，Drive 列表在原 `drive=0` 时显示 Single、Continuous、Self Timer；DOWN 能高亮 Continuous，但 ENTER 弹出“現在この機能は無効です”，当前值仍为 0。本文没有亲自运行 VM，这一结果作为主线提供的动态证据记录。它与下面的静态结构吻合：**候选可见性和逐值有效性是两个不同字段/消费者，不能以前者通过代替后者。**

### ENTER 禁用门的精确读取点

item0/item1/item2 的 `+0x78` 均有活动 RELATIVE：

| 行 | 回调 | 原指令语义 |
|---|---|---|
| item0，value=0 | `0x1e231c4` | 原锁内调用 `0x2935e7c()` 取得 `0x831ebdc`，读取 **`+9 → 0x831ebe5`** |
| item1，value=1，带速度 | **`0x1e2318c`** | 同一原锁内读取 **`+10 → 0x831ebe6`** |
| item2，value=1，不带速度 | **`0x1e2318c`** | 与 item1 完全同一个回调和同一个字节 |

`0x40a7000` 的参数映射以 `0x421` 关联 `0x40cbec8`；后者 `+0x08=17`，并分别经 RELATIVE 指向 `0x831ebe4`（头）及 `0x831ebe5..0x831ebf5`（17 个逐值字节）。因此 item1/item2 的回调明确读取 **Drive value=1 的逐值 inhibition 状态**，不是猜测的 UI 标志。动态弹窗发生在命令执行前也与此一致。

**换 item2 不会绕过这道门。** item2 可用于验证“不带速度选项的固定连拍”表现，但若只改它的可见性而保持 `+0x78=0x1e2318c`，ENTER 仍应受同一 value=1 状态约束。

`0x831ebe6` 位于 BSS，不是可直接改写的 ELF 文件字节；其值由原规则/排除引擎计算。动态确认时应在 ENTER 前后读回 `0x831ebe5/0x831ebe6`，并观察回调实际返回，区分“该字节非零导致禁止”与更上游其它 guard。最终方案应继续定位造成该 value=1 状态的具体产品支持/排除记录，而不是把回调永久改成 0。把 `0x1e2318c` 强制返回 0 虽可作为诊断实验，却会同时绕过所有运行时连续拍摄禁止条件，不能称为已证明安全的最终补丁。

## item1 与 item2 的准确差异

| 字段 | item1 `0x4325d90` | item2 `0x4325e28` | 含义 |
|---|---|---|---|
| ID | `0x274` | `0x275` | 两个独立的原候选行 |
| `+0x40/+0x44` | `1 / 0x421` | `1 / 0x421` | 都提交同一 Drive=1 |
| `+0x48` | `0x16b0` | `0x1e71` | item1 接连续速度命令；item2 无该后续命令 |
| `+0x50/+0x58/+0x60` | 原速度 getter/setter/command | 全 0 | item1 有速度接口，item2 没有 |
| `+0x8c/+0x90` | `4 / 0x4383280` | `0 / 0` | item1 有四档速度子项，item2 无子项 |
| `+0x78` | `0x1e2318c` | `0x1e2318c` | **二者共享同一禁用门** |

若目标只是“可选择固定连拍”，item2 是合理的简化对照；若还要保留 Hi+/Hi/Mid/Lo 的原速度选择，item1 才是完整路线。两者都不能省略 value=1 validity 的处理。

## 尚需收窄的风险

**目前不能把“复制 item0 的 12 B”表述为已经证明的最小型号过滤修复。** 这会把单张项在该字段中的全部条件一并复制给连拍，同时改变 4 个位置；其中 `+0x1a` 是 `1→0`，另外三个是 `0→1`，显然不是统一含义的“支持位置 1”。在消费者和条件极性闭合前，存在同时放宽其它产品/模式、改变禁止态而不仅是可见态的风险。

第一版 QEMU 实验可以把它作为明确的**对照补丁**，用来证明该字段确实是 item1 不可选的原因；若实测通过，也应继续比较四种单点/组合修改，找出最小必要条件。不得因为菜单能选就跳过 single→continuous→single、重进、still/movie 和原 getter/Backup/命令验证。

### 不采用的替代点

- 两个父项虽然字段略有差异，但共享同一组 items；直接改父项 count、items 指针或 `param` 没有必要，也会影响 20 个值。
- item2 虽可简化 UI，但与 item1 共用 validity；其 `+0x18` 又与 item0/item1 都不同，不能宣称换行后就会提交成功。
- `0x421` 的 17 项 BSS 逐值状态不是候选数组，不能改 17→18；其中 value=1 的状态正是 ENTER 使用的禁用门，也不能在启动时粗暴清零后假定规则引擎不会重算。
- A7C2/A7M4 的 `scr7181_0002_controller::init_drive_mode_validity` 不能移植：FX30 同号 controller 已改为 FTP/手机传输标记初始化，机型间函数名和地址不可复用。

## 已核命令路径

```text
选择 item1（value=1 / param=0x421）
  → 原父项 Drive getter/setter/command
     0x1e231fc / 0x1e36a9c / 0x1e4cc48
  → item1 自己的连续速度接口（0x666）
     0x1e25684 / 0x1e36b28 / 0x1e51d88
  → 原 Backup、当前值同步和参数发布
```

`0x1e36a9c(w0=value)` 已反编译确认：使用原锁，经 `0x2f71754(...,0x421,...,4)` 写 Backup，同步当前/备份字段，再调用 `0x275a768(0x421)` 和 `0x2759b70(0x421)`。不需要也不应由新菜单代码直接写 BSS。

## 复核范围与剩余验收

本文件证明的是**原表身份、精确字段、可见性与 validity 的分离，以及原命令接线**。主线的派生 ELF/QEMU 选择结果需绑定派生 SHA 单独记录；本 worker 未执行该测试，也不把“可高亮”写成“可选择已验收”。

后续只需收敛两个已定位边界：

1. `+0x18..+0x23`：已由动态结果证明能放开候选显示，但仍应确定每字节型号/模式语义，尽量缩小 4 字节修改。
2. `+0x78 → 0x1e2318c → 0x831ebe6`：已确定为 ENTER 前的 value=1 inhibition 读取；最终应定位具体产品支持/排除来源并保留其它运行时禁止条件。

完成判据仍是：Continuous 可高亮且 ENTER 不弹无效；原加锁 getter 变为 Drive=1；single→continuous→single、退出重进、still/movie 和 Backup/通知一致。item1 路线还应进入速度子项并核对参数 `0x666`；item2 路线则明确不宣称速度可选。CP `4008`、CMOS 和实际连拍另列，不由菜单结果推断。

## 复核命令

```sh
APP=scratch/fx30-qemu-work/usr/lib/appFw.so
sha256sum "$APP"
readelf -rW "$APP" | grep -E '043233(d0|e8|f0|f8)|04323400|04325d(e0|e8|f0)'
aarch64-linux-gnu-objdump -d --start-address=0x1e36a9c --stop-address=0x1e36b28 "$APP"
aarch64-linux-gnu-objdump -d --start-address=0x1e2318c --stop-address=0x1e231fc "$APP"
kuna decompile "$APP" 0x1e4cc48 --addr --mode reliable
kuna decompile "$APP" 0x1e51d88 --addr --mode reliable
kuna decompile "$APP" 0x27cd124 --addr --mode reliable
```

用 ELF `PT_LOAD` 映射读取 `0x4323378/0x432dcc0` 和 `0x4325cf8 + n*0x98`，不能直接把这些 VA 当文件偏移。UXC 中字符串前 4 B 是 little-endian 资源键；上述说明文本通过低 24 位 `0x04e093/0x04e15d` 与 appFw 的 `0x0204e093/0x0204e15d` 对应。

## 追加复核：12 B 消费者已闭合，可收窄为当前产品一字节候选

日期：2026-11-03；同一 SHA-256 原件重新核对一致。本轮只读 ELF、原反汇编及既有日志，仅在本文末尾追加；未启动或操作 VM、未修改原件或主线代码。**普通 Drive 候选显示从这 12 B 中只按当前产品选择一个产品列，并另外使用两个 modal 布尔；它不是统一的 12 位产品掩码。** 当前 FX30 的运行时产品列尚未由本 worker 读到，不能把某个候选地址直接写成已经动态确认的最终补丁。

### E-vis-consumer：普通候选显示的真实调用与数据路径

`0x1dd2628`（按可见候选计算索引）、`0x1dd2724`（计数）、`0x1dd2784`（收集候选 ID）均以父记录 `+0x34` 为数量、`+0x38` 为数组指针、步长 `0x98` 遍历候选记录，并把每行 ID 送入 `0x1dcb278`。这里父记录是通用数据视图，不能把它的偏移与上文外层 Drive 父记录混用。

```text
候选 ID（item1=0x274 / item2=0x275）
  → 0x1dcb278
  → vptr=0x431a888 的 util 对象，调用 0x1dc7494
  → 非 sentinel ID 跳 0x1dc73b0
      → vtable +0x5e8 = 0x1dbcf14，按 ID 查原候选记录
      → memcpy 原候选记录 0x98 B 到栈
      → 0x1dd2838：读取 row[0x1b + product_column]；0 则立即不显示
      → vtable +0x8d0 = 0x1dc0f28：执行该行 +0x38 的显示 callback
      → 父项及候选的 modal 判断（vtable +0x478 = 0x1dc1740）
```

候选 ID 注册数组为 `0x4806ec0`；`0x1dbcf14` 对合法 ID 取 `*(0x4806ec0 + ID*8)`，因此 `0x4808258/0x4808260/0x4808268` 分别通过活动 RELATIVE 指向 item0/item1/item2。此路径由索引查找实际消费记录，不依赖 Kuna 能否给 `0x4325cf8` 返回直接 xref。

`0x1dd2838` 的关键原指令：

```text
0x1dd2848  bl    0x1dcccc4
0x1dd284c  add   x0, x19, w0, sxtw
0x1dd2858  ldrb  w0, [x0, #27]     // row[0x1b + product_column]
```

`0x1dc73fc` 复制整行后，`0x1dc7400` 调此检查器；`0x1dc7408` 检查低字节，不成立走 `0x1dc740c` 返回 0。item0/item1/item2 的 `+0x38` 都是 `0x1e34708`，该原函数为 `mov w0,#1; ret`。**这条显示链没有用 `+0x78` 的 inhibition callback 代替显示 callback。** 因而保留 `+0x78=0x1e2318c` 与只改一个产品列并不冲突。

### E-vis-fields：逐字段语义，及对原文差异方向的更正

| 行内偏移 | 消费者与可证语义 | item0 / item1 / item2 原值 |
|---|---|---|
| `+0x18` | `is_modal_menu_valid` 的第一个布尔；still 分支使用它 | `1 / 1 / 1` |
| `+0x19` | 同函数的第二个布尔；下述 `A=1,B=1` 分支使用它 | `0 / 0 / 0` |
| `+0x1a` | 另一菜单项枚举路径的独立登记条件，不是普通列表的当前产品列 | `0 / 1 / 0` |
| `+0x1b..+0x23` | 9 个按 `product_column=0..8` 选择的产品可见性字节；非零通过 | 逐列见下表 |

`0x1dc1740` 的原 assert 字符串为 **`virtual bool menu::util::util_instance::is_modal_menu_valid(bool, bool)`**，位于 `0x3088e00`，源路径字符串为 `menudata/menu_data.cpp`。其 vtable `+0x8f8` 指向 `0x1dc4a94`，后者在原锁内分别通过 `0x293c9e4 → 0x83224fc`、`0x2930d00 → 0x822edd8` 取得状态 `A/B`。原控制流精确为：`A=0` 返回第一个布尔；`A=1,B=0` 也返回第一个布尔；`A=1,B=1` 返回第二个布尔；其它组合进入原 assert。不能仅凭两个布尔的排列，把第二个无条件命名为“所有 movie 状态下的可见性”。对本次 still 目标，三个 Drive 行的 modal 字节已经相同，无须改它们。

`+0x1a` 的独立消费者是 **`0x1dc7178`**（入口 prologue 已按原指令复核；先前从 `0x1dc7180` 开始的 Kuna 输出漏了首两条指令）。该函数遍历另一菜单候选集合；父级检查成立后，内部以 `0x98` 遍历候选，在 **`0x1dc7300: ldrb w4,[x1,#26]`** 读取 `row+0x1a`，为 0 则跳过，否则把 `{type=1, id=row->id}` 加入输出。vtable 引用在 `0x431afc8/0x431b910`。本轮没有闭合这个集合在全部 UI 流程中的最终用途，因此不把它猜称为已验证的 My Menu 功能；已经足以证明复制 item0 到 item1 会改变独立枚举行为。

**差异方向已复核：** 执行 **item1→item0** 复制时，实际为 `+0x1a: 1→0`、`+0x1c/+0x1f/+0x22: 0→1`；早期文字曾把方向写反，发布前已按原始字节更正。这种复制会取消 item1 的上述枚举资格，并同时放开三个产品列，不能称为仅当前 FX30 的产品可见性补丁。

### E-vis-product-index：产品列来源与映射边界

`0x1dcccc4 → 0x1dc46cc → 0x16f0728` 形成产品列读取链：

- `0x16f0728` 读取 32 位内部状态 **`appFw+0x47d20b0`**，索引 `0x2f9cae0` 的 9 个 u32：`8,7,6,5,4,3,2,1,0`。
- `0x1dc46cc` 对这个返回值 `p`：`p=1..8` 时读取 `0x30887b0[p-1]`，该表 8 B 为 `07 06 05 04 03 02 01 00`；否则返回列 8。
- 内部状态为合法 `0..8` 时，两次映射合成后，**`product_column` 恰好等于 `*(u32 *)(appFw+0x47d20b0)`**。该地址文件原值是 8，这是文件初始化值，不能冒充启动后 FX30 的运行时读数。非法状态也不能按此等式任意外推。
- 状态写入入口 `0x16f05f0` 的原 assert 签名为 `void feature_manager::update_product_model()`；它通过 `0x292d278 → 0x8220540` 读取 `product_model`，按 switch 转成上述内部状态。型号枚举原名称由 `0x4178810..0x4178898` 的值/字符串指针对读取，不靠名称猜硬件型号。

| 产品列／`+0x47d20b0` 合法值 | `product_model` 枚举值与原名 | 行内字节 | item1 原值 | item2 原值 | item2 对应文件偏移与最小动作 |
|---|---|---|---:|---:|---|
| 0 | 8 `PRODUCT_MODEL_GS` | `+0x1b` | 1 | 0 | `0x4315e43: 00→01` |
| 1 | 7 `PRODUCT_MODEL_YS` | `+0x1c` | 0 | 1 | `0x4315e44` 已是 1，无须修改 |
| 2 | 6 `PRODUCT_MODEL_DZ` | `+0x1d` | 1 | 0 | `0x4315e45: 00→01` |
| 3 | 5 `PRODUCT_MODEL_SA` | `+0x1e` | 1 | 0 | `0x4315e46: 00→01` |
| 4 | 1 `PRODUCT_MODEL_YT` | `+0x1f` | 0 | 1 | `0x4315e47` 已是 1，无须修改 |
| 5 | 2 `PRODUCT_MODEL_GL` | `+0x20` | 1 | 0 | `0x4315e48: 00→01` |
| 6 | 4 `PRODUCT_MODEL_ALCIN_UUD` | `+0x21` | 1 | 0 | `0x4315e49: 00→01` |
| 7 | 3 `PRODUCT_MODEL_LAX` | `+0x22` | 0 | 0 | `0x4315e4a: 00→01` |
| 8 | 0 `PRODUCT_MODEL_LS` | `+0x23` | 1 | 0 | `0x4315e4b: 00→01` |

**上述名字与真实 FX30 的对应关系未在本轮静态调查中绑定；尤其不能因名字像某型号就断言 FX30 是 LAX、GS 或其它列。** 主线在现有 VM 中只需读回 `appFw_load_bias+0x47d20b0` 的 u32 即可唯一选列；本 worker 未执行此读回。`+0x1b/+0x1d` 分别是列 0/2 的产品条件，不能因当前处于 still 就选择其中一个。

### 最小可实测候选及主线现状

主线当前选择固定连拍 **item2**，因此不应再按 item1 的四字节差异做补丁。item2→item0 的整段复制实际改变的是 **7 个产品列**：`+0x1b/+0x1d/+0x1e/+0x20/+0x21/+0x22/+0x23`，全部 `0→1`；modal 两字节和 `+0x1a` 都没有变化。

取得合法列 `c` 后，最小产品显示候选是 **只令 `item2[0x1b+c]=1`**，文件偏移公式为 **`0x4315e43+c`**；若原来就是 1，此显示补丁为零字节。另两个 modal 布尔维持原值即可通过既有 still 分支。对 item1，同一公式为 `0x4315dab+c`，仅列 1/4/7 原值为 0，且不应顺带把 `+0x1a` 从 1 改为 0。

主线另已报告产品逐值支持来源：构造器片段 `0x165339c..0x16533c4` 取 `0x37a9630`、以数量 17 调 `0x295f5ec`，再关联参数 `0x421`；value=1 的支持 bool 在 `0x37a963c`。本轮按范围不继续调查或修改这条支持规则。**若主线证实的该一字节支持补丁加当前产品显示一字节足够，则派生 ELF 可由当前 8 个差异字节收窄为最多 2 个；这是基于消费者的下一候选，不是本 worker 已经运行通过的版本。** 原 inhibition 引擎与 `+0x78` callback 应继续由原代码执行。

主线提供的动态证据为 本地归档 `runtime/analysis/menu-runs/20261103-220635-fx30-appfw-product-select`：v3 派生 SHA-256 前缀 `6ca0c717`，7 个显示字节加 1 个产品支持字节；`after-12` 高亮原连拍行，`after-13` ENTER 后菜单值为「連続撮影」，原 getter Drive **0→1**，`after-14` 拍摄页显示 HI+，无 forced setter/diag。主线报告 19 项 pytest、6 项 C 检查与 build 已过。本 worker 未重跑这些验证；固定 item2 的 HI+ 状态不等于速度子菜单已经恢复。后续 single→continuous→single 回归中，UP 释放一度未消费，主线正在保留输入诊断；**往返、退出重进及 still/movie 综合验收尚不在本追加段标为完成**。

### 本轮静态复核与可复现命令

通过的独立断言：三行 12 B 原值、item1 四处差异的正确方向、item2 七处差异、两张索引映射表、`0x1dd2858` 的原指令字节 `00 6c 40 39`、`0x1dc7300` 的原指令字节 `24 68 40 39`，以及候选数组/vtable 的活动 RELATIVE。原件摘要再次一致。Kuna 曾把私有地址当作大函数 interior，某次引用查询超时；本段采用已复核的实际 prologue、原指令和重定位，不用不完整的函数归属证明边界。

```sh
APP=scratch/fx30-qemu-work/usr/lib/appFw.so
sha256sum "$APP"
kuna decompile "$APP" 0x1dc73b0 --addr --mode reliable
kuna decompile "$APP" 0x1dd2838 --addr --mode reliable
kuna decompile "$APP" 0x1dc1740 --addr --mode reliable
kuna decompile "$APP" 0x1dc4a94 --addr --mode reliable
kuna decompile "$APP" 0x1dc46cc --addr --mode reliable
kuna decompile "$APP" 0x16f0728 --addr --mode reliable
kuna decompile "$APP" 0x16f05f0 --addr --mode reliable
aarch64-linux-gnu-objdump -d --start-address=0x1dc7178 --stop-address=0x1dc73b0 "$APP"
aarch64-linux-gnu-objdump -d --start-address=0x1dd2838 --stop-address=0x1dd2860 "$APP"
```



## 主线追加：FX30 实际产品列与两字节派生实现

主线在 `20261103-221441-fx30-appfw-burst-roundtrip-diagnostic` 的原 VM 中只读得到 `appFw+0x47d20b0=7`，字节 `07 00 00 00`；随后 `20261103-221827-fx30-appfw-two-byte-roundtrip` 再次读回一致。因此当前产品列为 7，item2 的显示字节确定为 VA `0x4325e4a`、文件偏移 `0x4315e4a`。本结果补齐上文 worker 未执行的运行时读回，不把静态原值 8 当作 FX30 实际列。

启动 inhibition 的真实链为 `0x295e4b0←0x275a138←0x275a2f4←0x2702344←0x27023cc←0x16f12f0`。`0x27022a0` 的产品适配循环调用 `0x295f20c` 检查整参数，再调用 `0x295fa9c` 检查逐值支持，未通过时经 `0x2701220` 更新禁止计数。构造器 `0x165339c..0x16533e4` 从 `0x37a9630` 读取 17 对 `(value,bool)`，调用 `0x295f5ec` 后关联参数 `0x421`；其中 value=1 的 bool 是文件偏移与 VA 相同的 `0x37a963c`，原值 0。其不支持值集合与启动逐值禁止日志吻合。

最终工具 `tools/patch-appfw-burst.py` 只把 `0x37a963c` 和 `0x4315e4a` 两字节从 0 改为 1。profile=`appfw-native-burst-menu-v4-two-byte`，派生 SHA-256=`e352e4c5fcf3d76dfcadc82b7568782d550b549f0562e493be3edda25fe8d2e3`，原件 SHA 不变。全部 code、RELA、inhibition callback、modal 字节和其它产品列均原样保留。

`20261103-221827-fx30-appfw-two-byte-roundtrip` 已观察 Drive=0→1→0→1，说明两字节已被原列表与原提交链实际消费；该扩展运行末尾 MENU 释放未消费、原 AppFw 等待 `vpool_alloc`，返回 1，**整次多轮验收仍是失败**。去掉每次 MENU 重复强制 still 事务后仍复现，不能把消息池阻塞写成已解决。完整单轮验收及截图/摘要以[主线报告](../../report/2026-11-03-fx30-native-burst-menu/appfw-selection.md)和同目录 `evidence.json` 为准。
