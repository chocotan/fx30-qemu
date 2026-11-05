# FX30 原 Drive、自拍、包围与曝光菜单的静态审计

日期：2026-11-05。此页为并行调查的 still / exposure 分支；只读本地官方 6.01 原件，未连接设备、未运行 VM、未构建或应用补丁。AF、画质、视频系统由其它分支核对。

## 当前已落定的结论

与已恢复的连拍同类、**原表真实存在且当前 FX30 产品列为 0** 的优先候选为：**Self-timer(Cont)**（连续自拍）、**Cont. Bracket**（连续曝光包围）、**Speed Prior. Cont.**（速度优先连拍）。它们有原名称、实际 Drive 值、原 validity 回调和父项提交接线；但仍分别有产品逐值支持、子项整参数支持或子项显示门，不能由“改一个显示字节”推导功能可用。

**Single Bracket、WB bracket、DRO Bracket 不属于整项被 FX30 产品列隐藏。** 当前原表这三项的有效版本产品列均为 1，Drive 逐值支持也为 1；若某运行状态看不到，须另查父项/modal/显示回调或 inhibition。Single Bracket 的65个子记录中，16个具名设置已开放，44个受产品列过滤的记录名称为空；不能将44个空记录表述成额外可用的EV／张数档位。

Single Burst Shoot.、Self-portrait、LPF Bracket、Remote Commander 也有记录，但对应行**九个产品列全部为 0**；这些只能称为共享固件中禁用的候选／遗留记录，不把它们等同于已证明适用于 FX30 的产品隐藏功能。两个没有名称的 Drive 值 15/16 不列成功能。

## E-source / E-imports / E-exports

- 原件：`runtime/analysis/ui-originals/appFw.so`（私有本机资产，不公开分发），79,032,104 B。
- SHA-256：`72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`，本轮重新计算一致。
- AArch64 ELF64 little-endian `ET_DYN`；279 个去重 UND 函数，包含 `dlopen/dlsym/dlclose`、OSAL 消息、MPR/Fsys 等原边界；唯一具名 global 函数定义为 `Application_System_Init@0x16ef760`。完整导入清单保留在本机 `scratch/fx30-qemu-work/hidden-menu-still/drive-audit.json`。
- 工具：现有 `/usr/bin/python3` + pyelftools、`/usr/bin/aarch64-linux-gnu-objdump`、`/usr/bin/readelf`；未启动 IDA 服务。skill 引用的根 `field-journal` / `tool-index` 在此安装缺失，已读取实际位于 `reverse-skill-router/field-journal/precedent-reverse.md` 的先例，并用 `command -v` 核对可用工具。
- 所有下列地址为 **ELF VA**；本页菜单记录属于第二 `PT_LOAD`，其文件偏移为 `VA - 0x10000`；位于第一 `PT_LOAD` 的支持表则 VA=文件偏移。不能混用。

## E-consumers：显示、产品支持与 validity 是独立边界

既有[Drive 消费者证据](../../docs/analysis/native-burst-menu-binary.md)和[速度子表证据](../../docs/analysis/native-burst-speed-binary.md)已闭合：

- 主候选 stride `0x98`；产品显示消费者 `0x1dd2838` 读 `row[0x1b+column]`，显示 callback 位于 `+0x38`，modal 位于 `+0x18/+0x19`。
- 速度／设置子项 stride `0x50`；消费者 `0x1dd28d4` 读 `row[0x0e+column]`，显示 callback 位于 `+0x28`，modal 位于 `+0x0c/+0x0d`。
- 原 FX30 运行时产品列 **7** 已在既有菜单验收中实读；本页沿用该已验收身份，不使用原文件初值 8。
- 原恒真显示 callback `0x1e34708` 为 `mov w0,#1; ret`。本页 20 个 Drive 行全部指向它；其成立不能越过先执行的产品列拒绝。
- 主候选 `+0x78` 是逐值 inhibition / validity callback。下表 20 行的 callback 均独立反汇编核对：在原锁内调用 `0x2935e7c`，再读 `base+9+Drive_value`。它既不是“显示值”，也不应该被强制替换为恒允许。
- 父项使用另一种视图：原父注册表 `0x480fe10` 指向下文 `record_base+0x20`；`0x1dd2534` 在视图 `+0x2b+column` 读产品列，`0x1dd25ac` 读视图 `+0x28/+0x29` 两个modal字节，`0x1dd25b8` 依次判产品、modal、视图 `+0x50` 的显示 callback。三个关键load已用独立字节断言复核。不能把主候选的 `+0x1b` 直接套到父项上。
- 普通 Drive 的两个原父项为 `0x4323378` / `0x432dcc0`，`+0x54=20`、`+0x58=0x4325cf8`；原 getter/setter/command 均为 `0x1e231fc / 0x1e36a9c / 0x1e4cc48`。这条父接线为已通过连拍验证的实际消费者，不以字符串命中代替菜单记录。

## E-drive：20 个原候选完整标注

产品向量顺序为 **column 0..8**，第 8 个数字才是 FX30 列 7；所有行的 modal 两字节为 `1/0`、显示 callback 均为 `0x1e34708`。`枚举`指独立 `+0x1a`，不等同于普通显示门。`支持`指原 `0x421` 逐值产品表中的 bool，而非运行时 inhibition。

| i / ID | 行 VA / 文件偏移 | 原英文名称（名称键） | Drive 值 | 产品向量 | 列7 / 支持 / 枚举 | validity callback | 结论 |
|---|---|---|---:|---|---|---|---|
| 0 / `273` | `4325cf8 / 4315cf8` | Single Shooting (`021c6d37`) | 0 | `111111111` | 1 / 1 / 0 | `1e231c4` | 已显示对照 |
| 1 / `274` | `4325d90 / 4315d90` | Cont. Shooting (`021c6a32`) | 1 | `101101101` | 0 / 0 / 1 | `1e2318c` | 已交付四档连拍原行 |
| 2 / `275` | `4325e28 / 4315e28` | Cont. Shooting (`021c6a32`) | 1 | `010010000` | 0 / 0 / 0 | `1e2318c` | 同值无子项版本，非另一种新功能 |
| 3 / `276` | `4325ec0 / 4315ec0` | Cont. Shooting (`021c6a32`) | 2 | `000000000` | 0 / 0 / 1 | `1e23154` | 全产品关闭，三速另一参数版本 |
| 4 / `277` | `4325f58 / 4315f58` | Speed Prior. Cont. (`021c6f4e`) | 3 | `010010000` | 0 / 0 / 0 | `1e2311c` | 确证产品隐藏；原说明明确首张锁 AF/AE |
| 5 / `278` | `4325ff0 / 4315ff0` | Single Burst Shoot. (`021c7235`) | 4 | `000000000` | 0 / 0 / 1 | `1e230e4` | 全产品关闭；不推导 FX30 可执行 |
| 6 / `279` | `4326088 / 4316088` | Self-timer(Single) (`021c6e8a`) | 5 | `111111111` | 1 / 1 / 1 | `1e230ac` | 原已开放；10/5/2秒 |
| 7 / `27a` | `4326120 / 4316120` | Self-portrait (`021c6cc7`) | 6 | `000000000` | 0 / 0 / 1 | `1e23074` | 全产品关闭；一人／两人子项 |
| 8 / `27b` | `43261b8 / 43161b8` | Self-timer(Cont) (`021c728c`) | 7 | `101101101` | 0 / 0 / 1 | `1e2303c` | 确证产品隐藏；7个原设置记录 |
| 9 / `27c` | `4326250 / 4316250` | Cont. Bracket (`021c72cb`) | 8 | `000000101` | 0 / 0 / 1 | `1e23004` | 确证产品隐藏；带65项原设置表 |
| 10 / `27d` | `43262e8 / 43162e8` | Cont. Bracket (`021c72cb`) | 8 | `101101000` | 0 / 0 / 1 | `1e23004` | 同值无子项版本，非另一个功能 |
| 11 / `27e` | `4326380 / 4316380` | Single Bracket (`021c790b`) | 9 | `000000111` | 1 / 1 / 1 | `1e22fcc` | **不是整项产品隐藏**；65项内另有过滤 |
| 12 / `27f` | `4326418 / 4316418` | Single Bracket (`021c790b`) | 9 | `101101000` | 0 / 1 / 1 | `1e22fcc` | 替代行被隐藏，功能已有开放行 |
| 13 / `280` | `43264b0 / 43164b0` | Focus Bracket (`021c7563`) | 10 | `101101000` | 0 / 0 / 1 | `1e22f94` | 原行记录；AF 分支负责功能结论 |
| 14 / `281` | `4326548 / 4316548` | WB bracket (`021c63bd`) | 11 | `101101111` | 1 / 1 / 1 | `1e22f5c` | **不是整项产品隐藏** |
| 15 / `282` | `43265e0 / 43165e0` | DRO Bracket (`021c748d`) | 12 | `101101111` | 1 / 1 / 1 | `1e22f24` | **不是整项产品隐藏** |
| 16 / `283` | `4326678 / 4316678` | LPF Bracket (`021c6bdb`) | 13 | `000000000` | 0 / 0 / 0 | `1e22eec` | 全产品关闭，原说明涉及可变低通滤镜 |
| 17 / `284` | `4326710 / 4316710` | Remote Commander (`0204e8f4`) | 14 | `000000000` | 0 / 0 / 0 | `1e22eb4` | 全产品关闭，硬件路径未知 |
| 18 / `285` | `43267a8 / 43167a8` | 无名称（`ffffffff`） | 15 | `000000000` | 0 / 0 / 0 | `1e22e7c` | 不命名、不列功能 |
| 19 / `286` | `4326840 / 4316840` | 无名称（`ffffffff`） | 16 | `000000000` | 0 / 0 / 0 | `1e22e44` | 不命名、不列功能 |

20 行都为 `param=0x421`；除 item1、6、8、9、11、14、15 的 `+0x48` 为 `0x16b0/16b1/16b2/16b4/16b3/16b5/16b6` 外，原字段均为 `0x1e71`。不把 `0x1e71` 猜成新业务命令。

### 原资源逐条身份

各名称 key 低24位映射到原 English UXC 的 `0x1e……` 键。以下为文件与键起点，名称内容与上表一致：

| 名称键 | 原资源键文件偏移 |
|---|---|
| `021c6d37` / Single Shooting | `string_english_f.uxc@0x2b8ec` |
| `021c6a32` / Cont. Shooting | `_f@0x232d8` |
| `021c6f4e` / Speed Prior. Cont. | `_f@0x320bc` |
| `021c7235` / Single Burst Shoot. | `_f@0x3ac1c` |
| `021c6e8a` / Self-timer(Single) | `_f@0x2fc18` |
| `021c6cc7` / Self-portrait | `_f@0x2a704` |
| `021c728c` / Self-timer(Cont) | `_f@0x3b9e0` |
| `021c72cb` / Cont. Bracket | `_f@0x3c3e8` |
| `021c790b` / Single Bracket | `_f@0x4ee70` |
| `021c7563` / Focus Bracket | `_f@0x43dbc` |
| `021c63bd` / WB bracket | `_f@0x107b8` |
| `021c748d` / DRO Bracket | `_f@0x4167c` |
| `021c6bdb` / LPF Bracket | `_f@0x2802c` |
| `0204e8f4` / Remote Commander | `string_english.uxc@0x21d74` |

高信号说明也已逐条读出，而非按名称猜业务：

- `0204e385` / `string_english.uxc@0xe7c4`：**“Hold down the shutter button for faster continuous shooting (Focus and exposure fixed from first shot.)”**。
- `021c79a5` / `_f@0x50d98`：Single Burst Shoot. 的说明为按一次拍7张、速度高于 Continuous Shooting；不由该文字推导 FX30 的帧率或 CP 支持。
- `021c6889` / `_f@0x1e384`：Cont. Bracket 无子项版本的说明为按住快门拍曝光递变的多张照片。
- `021c6df2` / `_f@0x2de10`：Single Bracket 说明为每按一次快门改变曝光，拍满设定张数后复位。
- `021c72b4` / `_f@0x3c048`：LPF Bracket 说明为 standard/high/off 三张低通滤镜效果；这是硬件依赖线索，不是 FX30 具备可变滤镜的证明。
- **item6/7/8/9/11/15 的说明槽 `0204e3f3` 实际资源是 “Registering...”**，此页保留原值，不把它美化成自拍／包围说明；有效名称、子表和模型值均来自其它独立字段。

## E-drive-support：具体产品拒绝来源

构造器 `0x165339c..0x16533e4` 从 `0x37a9630` 读取17对 `(u32 value,u32 bool-storage)`，以 count=17 调 `0x295f5ec`，随后关联 `param=0x421`。这是已有连拍支持链，本轮原反汇编再核对相同。

原值支持向量 value0..16 为 `1,0,0,0,0,1,0,0,0,1,0,1,1,0,0,0,0`；每值 bool 的 VA/文件偏移为 `0x37a9634 + 8*value`。因此新增优先候选的拒绝字节可精确绑定：

| 功能 | 行的FX30显示字节 VA / 文件 | Drive 逐值支持字节（VA=文件） | 独立子参数门 |
|---|---|---|---|
| Speed Prior. Cont.，value3 | `4325f7a / 4315f7a` | `37a964c = 0` | 无子表 |
| Self-timer(Cont)，value7 | `43261da / 43161da` | `37a966c = 0` | `0x66b` 整参数支持0，7子项各自显示 |
| Cont. Bracket，value8，带子表行 | `4326272 / 4316272` | `37a9674 = 0` | `0x66c` 整参数支持0，65子项各自显示 |

整参数映射仍是已闭合的 `[0x37e0888,0x37e0fe0)`、235×8 `(param,bool)`，由 `0x168db00..0x168db24 → 0x29602b0` 构造、`0x295f20c` 查询。未出现的键只说明**该整参数映射缺省允许**，不推出逐值查询或运行状态可用。

## E-drive-child：子表不能按记录数量冒充可恢复档位

下表所有原子表的指针、显示与 validity callback 的活动 `R_AARCH64_RELATIVE` 均已逐槽核对。所列整参数支持只来自原235项映射；**除既有已验收连拍速度外，本轮未追每个子参数的逐值产品构造器**，故不写“所有值支持”。

| Drive行 / 模型值 | 子表VA / 文件偏移 | 子参数 / 整参数支持 | 原记录数与可证边界 |
|---|---|---|---|
| item1 / 1 | `4383280 / 4373280` | `666 / 0`（bool `37e0cd4`） | 4：Hi+/Hi/Mid/Lo，产品向量均`101101101`；既有七字节连拍成果 |
| item3 / 2 | `43b6f80 / 43a6f80` | `667 / 0`（`37e0cdc`） | 3：Hi/Mid/Lo；九产品列全0，仅共享记录 |
| item5 / 4 | `43b7070 / 43a7070` | `668 / 0`（`37e0ce4`） | 3：Single Burst Shooting Hi/Mid/Lo；九产品列全0 |
| item6 / 5 | `43713c0 / 43613c0` | `669 / 映射未列出` | 3：Self-timer(Single) 10/5/2秒，九产品列全1，非新隐藏功能 |
| item7 / 6 | `43833c0 / 43733c0` | `66a / 0`（`37e0cec`） | 2：Self-portrait One Person/Two People，九产品列全0 |
| item8 / 7 | `4392d28 / 4382d28` | `66b / 0`（`37e0cf4`） | 7条中6条正常产品分流、1条全产品关闭；详下表 |
| item9 / 8 | `437d578 / 436d578` | `66c / 0`（`37e0cfc`） | 65条中16条有明确EV+张数、44条空名称、5条全产品关闭的无张数组合文字 |
| item11 / 9 | `438a4c0 / 437a4c0` | `66d / 映射未列出` | 同型65条；16个具名档的列7已为1，其余空记录不列新功能 |
| item14 / 11 | `43b7160 / 43a7160` | `66e / 映射未列出` | Hi/Lo两项已开放；第三项“WB bracket”全产品关闭，不能当新白平衡包围档位 |
| item15 / 12 | `4392f58 / 4382f58` | `66f / 映射未列出` | DRO Bracket Hi/Lo均已开放 |

### 连续自拍的六个确证产品隐藏子项

六条正常记录的产品向量均 `101101101`、modal=`1/0`、显示 callback=`1e34708`、子参数=`66b`；下面列名、原value、行VA和其FX30显示字节文件偏移。运行时有效性仍读取各自原 callback。

| 原名称 / 名称键 | 子value / ID | 行VA | 列7文件偏移（原0） | validity callback |
|---|---|---|---|---|
| Self-timer(Cont.): 10 Sec. 3 Img. / `0204ea3b` | 0 / `4d` | `4392d28` | `4382d3d` | `1e251ec` |
| Self-timer(Cont.): 10 Sec. 5 Img. / `0204ea3c` | 1 / `4e` | `4392d78` | `4382d8d` | `1e251b4` |
| Self-timer(Cont.): 5 Sec. 3 Img. / `021c6566` | 3 / `50` | `4392e18` | `4382e2d` | `1e25144` |
| Self-timer(Cont.): 5 Sec. 5 Img. / `021c760f` | 4 / `51` | `4392e68` | `4382e7d` | `1e2510c` |
| Self-timer(Cont.): 2 Sec. 3 Img. / `021c65d9` | 5 / `52` | `4392eb8` | `4382ecd` | `1e250d4` |
| Self-timer(Cont.): 2 Sec. 5 Img. / `021c669a` | 6 / `53` | `4392f08` | `4382f1d` | `1e2509c` |

value2 / ID`4f` / 行`4392dc8`名称槽原键`021c6f33`读出的是 **“Shoots 10 cont. shots 10 sec. after shutter button is pressed.”**，其九个产品列全部为0。它只说明共享表里留有10张记录，本页不把它计入六个正常产品隐藏档。精确UXC键偏移和说明均在本机JSON中可读回。

### 连续曝光包围的16个具名设置

16条的产品向量均 `101101101`、列7=0、modal=`1/0`、显示 callback=`1e34708`；参数为`66c`，原父项有 getter/setter/命令与子表。记录位置统一为 `0x437d578 + value*0x50`，其文件位置为VA−`0x10000`；显示字节再加`0x15`。全部16个真实英文名称为 `Cont. Bracket: <EV> <N> Image`，不是新写的资源。

| EV | 原具名张数 | 对应子value |
|---|---|---|
| 0.3EV | 3 / 5 / 9 | 3 / 4 / 6 |
| 0.5EV | 3 / 5 / 9 | 9 / 10 / 12 |
| 0.7EV | 3 / 5 / 9 | 16 / 17 / 19 |
| 1.0EV | 3 / 5 / 9 | 23 / 24 / 26 |
| 2.0EV | 3 / 5 | 45 / 46 |
| 3.0EV | 3 / 5 | 63 / 64 |

例如value3位于VA`437d668`、文件`436d668`，名称键`0204e625`，原英文`Cont. Bracket: 0.3EV 3 Image`位于`string_english.uxc@0x17628`；原validity=`1e24f84`。其余15条的资源键与callback逐行保存在本机JSON，未假定连续数值的所有65档都可用。

**Single Bracket 的相同16种具名组合已经开放**：同一组value在表`438a4c0`的产品向量为`101101111`、列7=1，参数`66d`。44个名称`0204e426`读出的字符串为空；它们虽在其它产品列为1，也缺少具名档位证据。其余5个无张数字符串记录九列全0。故本轮没有证明 Single Bracket 还有新的、可直接恢复的具名组合。

## E-exposure：BULB、长曝光、闪光与快门类型

以下固定短名单逐项通过：原parent registry slot → 活动RELATIVE → 注册视图 → 原名称资源 → 原候选表 → 原getter/setter/command。**注册可达不等于整条顶层目录已在UI验收。** 未遍历的顶层祖先和功能执行保留未知；不把资源中出现的“BULB Timer Settings”目录名称单独当成功能实现。

父项视图VA是原`0x480fe10`数组存的地址；其文件偏移均为VA−`0x10000`。下表`产品`是九列向量；`S`是整参数产品支持；`默认`只指该235项映射无键。除Silent Mode的modal=`1/1`外，以下父项modal均=`1/0`；全部显示callback=`1e34708`。

| 原英文名称 / 原名键 | parent ID / 视图VA / 文件 | 产品 / S | 参数 | 原getter / setter / command | 原整项validity |
|---|---|---|---|---|---|
| Interval Shooting / `021c7874` | `e3 / 43cf810 / 43bf810` | `111111111 / 默认` | `42f` | `1e2158c / 1e379ec / 1e50608` | `1e214e4` |
| BULB Timer / `021c630f` | `13a / 4323118 / 4313118` | `101101000 / 0` | `478` | `1e19e8c / 1e3a0c0 / 1e50c08` | `1e19de4` |
| Long Exposure NR / `021c6465` | `81 / 43a6080 / 4396080` | `101101101 / 0` | `3f7` | `1e2985c / 1e3528c / 1e4c948` | `1e297b4` |
| Silent Mode / `021c7a53` | `ef / 43bd018 / 43ad018` | `101101101 / 默认` | `436` | `1e209f4 / 1e37ed8 / 1e4ccc8` | `1e2094c` |
| Shutter Type / `021c63db` | `f4 / 43c8968 / 43b8968` | `101101101 / 0` | `43c` | `1de9d14 / 1e38194 / 1e4cd08` | `1e20524` |
| Shutter Type 另一版本 / `021c63db` | `f5 / 43e6318 / 43d6318` | `000000000 / 0` | `43d` | `1e204ec / 1e38220 / 1e4cd48` | `1e2040c` |
| e-Front Curtain Shut. / `021c64c6` | `f6 / 437c648 / 436c648` | `101101101 / 0` | `43e` | `1de9d8c / 1e382ac / 1e4cd88` | `1e2032c` |
| Shutter Type in Interval / `021c74c0` | `e9 / 4405af8 / 43f5af8` | `101101101 / 0` | `432` | `1e2120c / 1e37b90 / 1e50688` | `1e21164` |
| Shutter Type in Interval 另一版本 / `021c74c0` | `ea / 44073e0 / 43f73e0` | `000000000 / 0` | `433` | `1e2112c / 1e37c1c / 1e506c8` | `1e21084` |
| Flash Mode / `021c7a7a` | `159 / 4323438 / 4313438` | `101101101 / 0` | `496` | `1e15464 / 1e3ade0 / 1e4d888` | `1e152a4` |
| Flash Comp. / `021c7200` | `15a / 4368300 / 4358300` | `101101101 / 0` | `497` | `1e1526c / 1e3ae6c / 1e4d8c8` | `1e14cbc` |
| Exp.comp.set / `021c73c2` | `15b / 432dd80 / 431dd80` | `101101101 / 0` | `498` | `1e14c84 / 1e3aef8 / 1e52750` | `1e14bdc` |
| Wireless Flash / `021c605b` | `15c / 433c820 / 432c820` | `101101101 / 0` | `499` | `1e14ba4 / 1e3af84 / 1e4d908` | `1e14afc` |
| Flash Sync Spd. Prty. / `021c6b31` | `15f / 4388fc0 / 4378fc0` | `000000000 / 0` | `49c` | `1e14824 / 1e3b128 / 1e52790` | `1e14744` |
| Red Eye Reduction / `021c7ac9` | `160 / 43554f8 / 43454f8` | `101101101 / 0` | `49d` | `1e1470c / 1e3b1b4 / 1e4d948` | `1e14664` |

BULB Timer的名称在`string_english_f.uxc@0xe960`，Long Exposure NR在`_f@0x126f0`，Silent Mode在`_f@0x52ea8`，Shutter Type在`_f@0x10c74`，e-Front Curtain Shut.在`_f@0x136c4`，Shutter Type in Interval在`_f@0x41ee0`，Flash Mode在`_f@0x534f4`，Flash Comp.在`_f@0x3a2d8`，Exp.comp.set在`_f@0x3f0e8`，Wireless Flash在`_f@0x6f00`，Flash Sync Spd. Prty.在`_f@0x25f7c`，Red Eye Reduction在`_f@0x54018`。这组名称都在真实注册记录的标题槽，非全库字符串猜测。

### 原候选内容与排除结论

- **BULB Timer**：主候选表VA`43b16d8`，2×`98`；ID`43b/43c`，名称原资源为On/Off、模型值分别0/1、参数`478`，显示callback均恒真，validity=`1e19e54/1e19e1c`，产品均`101101000`。父级和两个值都对FX30隐藏；整参数bool位于`37e0a3c=0`。**Exposure Time**另有原parent ID`13b`、视图VA`43316a8`（文件`43216a8`），名称键`021c78d4` / `_f@0x4e160`，同产品向量；该项为无普通候选表的定制编辑器（保存字段`param=1520`、普通getter/setter/command槽均0），因此本轮只确证菜单记录隐藏，**没有把它猜成0x479的普通参数**。
- **Long Exposure NR**：表VA`4352808`，On/Off模型0/1、ID`1c2/1c3`、参数`3f7`，产品均`101101101`，原validity=`1e29824/1e297ec`。父、子、整参数bool `37e0914=0`三层拒绝同时存在；后续暗帧处理链与成片未验证。
- **Silent Mode**：表VA`43c49f0`，On/Off模型0/1，ID`2bf/2c0`，modal=`1/1`、产品均`101101101`、validity=`1e209bc/1e20984`。整参数映射没有`436`键，不是已证明所有逐值或运行状态都允许。FX30电子快门的既有行为与新增Silent设置是否有实质差异尚未知，不能据此宣传新静音硬件能力。
- **Shutter Type (`43c`)**：表VA`43ac6c8`，原值0/1/2为 **Mechanical Shutter / Electronic Shutter / “-”**；前两项显示callback恒真，第三项显示callback=`1de9cd4`。另一`43d`版本含Auto/Mechanical/Electronic，但九列全部为0。**e-Front Curtain Shut.** (`43e`)表`4379228`含On/Off/“−”，其placeholder有独立显示callback=`1de9d4c`。这些是确证原菜单，**不能以出现Mechanical文字证明FX30机身有可用机械快门**。
- **Shutter Type in Interval (`432`)**：表VA`4405f38`，Mechanical/Electronic模型0/1，父、子产品均`101101101`，整参数bool `37e099c=0`。另一`433`版本九列全0，单列遗留候选。
- **Flash Mode**：表`43277b0`，7行；Flash Off/Autoflash/Fill-flash/Slow Sync./Rear Sync.为原值0/1/2/3/5、产品`101101101`；Advanced Flash(value4)、Wireless(value6)九列全0。正常五项都留有独立validity；不能把7行统称7个正常闪光模式。整参数bool `37e0a5c=0`。
- **Flash Comp.**：原25行表`43268d8`，范围−3.0..+3.0，包含1/3与1/2档资源。**产品列不是唯一显示条件**：−2.7/−2.3等项的显示callback为`1e33860/1e3385c/...`，−2.5/−1.5等项为`1e33a78/1e33a74/...`，不同步长的原状态过滤仍应保留。整参数bool `37e0a64=0`；不可仅放开所有25行。
- **Exp.comp.set**：表`432fd48`，Ambient&flash / Ambient only模型0/1，产品`101101101`、validity=`1e14c4c/1e14c14`，整参数bool `37e0a6c=0`。
- **Wireless Flash**：表`433e630`，Off/On模型0/1、validity=`1e14b6c/1e14b34`，父子产品`101101101`、整参数bool `37e0a74=0`。
- **Red Eye Reduction**：表`4366ca0`，On/Off模型0/1、validity=`1e146d4/1e1469c`，父子产品`101101101`、整参数bool `37e0a94=0`。
- **Flash Sync Spd. Prty.**：表`438d160`，Auto/On/Off模型0/1/2；**父项与全部子项九产品列全0**，整参数bool `37e0a8c=0`。保留原记录证据，降级为全产品禁用／遗留项，不与普通FX30产品隐藏候选混列。

### 间隔拍摄的否定对照

**Interval Shooting**（`42f`）父项与原On/Off候选产品列均全1；普通整参数支持表没有拒绝键。不能列为像连拍一样被当前产品隐藏。

另外确实存在一个另一参数 **Shooting Interval (`42c`)**：parent ID`e0`，前缀base`4391208`、注册视图`4391228`（文件`4381228`），8条普通候选、表VA`43e2e40`，产品`101101000`，原getter/setter/command=`1e2189c/1e378d4/1e50588`，validity=`1e216a4`。同名的原定制时间编辑器parent ID`e5`、视图`43cf8b0`以及Shooting Start Time的ID`e4`、视图`43d7318`，产品均全1且无普通候选表。这证明名称重复对应不同UI实现；**不能因为`42c`隐藏就宣称FX30不支持间隔拍摄、或新增一个本来已有的功能**。本轮不以该旧八档版本代替原时间编辑器。

## F / P：建议的后续优先级

| 证据 → 发现 | 建议验证路径 | 当前等级 |
|---|---|---|
| E-drive + E-drive-support + E-drive-child → 连续自拍6个正常设置、连续曝光包围16个具名设置 | 最先在派生本机库中验证产品显示、原参数提交、getter、退出重进；保持原运行时inhibition，实际拍摄另验 | **A：确证原菜单和产品过滤，未实跑** |
| E-drive → Speed Prior. Cont.原行及首张AF/AE锁定说明 | UI验证后再核原拍摄sequence／CP能力，不承诺提升FX30帧率 | **A：静态产品隐藏，执行能力未知** |
| E-exposure → BULB Timer、Exposure Time、Long Exposure NR | 先闭合顶层设置目录与编辑器，再验原参数及曝光sequence；编辑器不套普通候选参数 | **A：原菜单和产品过滤；编辑器接线仍有限** |
| E-exposure → Silent、机械／前帘快门、闪光整组 | 独立列硬件依赖，保留菜单证据；先核FX30实际硬件／下游，不能当成只改字节即可有功能 | **B：菜单确证，硬件能力未证** |
| 全零产品行、空名称、已开放替代行 | 保留否定证据；不计入可恢复功能数量 | **C：遗留／占位／非隐藏** |

优先级是下一步实验建议，不是补丁部署许可；此页没有新增修改器，也没有变更任何原件。

## 可复核步骤和本机证据

本地有限分析脚本只写本机审计JSON，输入始终只读；它们不是公开资产或修改器：

```sh
python3 scratch/fx30-qemu-work/hidden-menu-still/audit_drive.py
python3 scratch/fx30-qemu-work/hidden-menu-still/audit_exposure.py
sha256sum final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x1dd2534 --stop-address=0x1dd2604 final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x165339c --stop-address=0x16533e8 final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x1e22e44 --stop-address=0x1e231fc final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
```

- `drive-audit.json`：20个Drive行、全部候选子表、逐行资源内容和键偏移、产品向量、modal、callback、精确model/param/command，以及活动RELATIVE断言。
- `exposure-audit.json`：15个精确父注册视图、所有对应原主候选ID及其注册表指针、资源键、getter/setter/command、产品与整参数拒绝位置；普通逐值支持明确标`not audited; no claim`。
- `exposure-callbacks.asm`：78个有界callback反汇编。BULB、Long Exposure NR、Silent、Flash Mode的整项callback都为原锁内读取状态结构`+8`，不是可见性恒真函数，禁止混同。

主线统一扫描器可用上述精确记录交叉复核，无须复制另一份全库扫描实现。

## 验证边界

所有“确证产品隐藏”均只代表原表与原静态显示消费者闭合；本轮未实际进入新增菜单、未提交原参数、未验证硬件执行或成片。没有改任何固件字节，也未提交或推送。应先保留所有原 validity / inhibition / modal / 命令，仅对有证据的产品适配源继续验证；不能把恒允许回调或清BSS当作恢复功能。
