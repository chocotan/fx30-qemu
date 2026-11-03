# FX30 6.01 静态照片连拍：原 AP/UI 有界审计

> **后续动态更新（2026-11-03）**：虚拟 BK4 两个属性成对置 1，再经原 still 事务和原 Drive setter，加锁当前值 `drive=1`，原 MENU 已显示 HI+；没有新增独立覆盖菜单。参考研究所述“原选项列表不出现连拍”仍成立，实际 `4008`/拍照未验收。见 [原生连拍菜单报告](../../report/2026-11-03-fx30-native-burst-menu/README.md)。

工程结论：**按主线提供的产品资料核对，FX30 常规照片按单张能力处理；不要把间隔拍摄或电影记录帧率作为 burst 支持。此次离线静态调查没有找到足以推翻这一产品结论的原 UI 可选连拍证据。** 但“固件已删除全部连拍代码”是错误结论：本原件保留真实驱动模式转换、静态拍摄序列，以及经原事件分发可调用的 `cont_count_proc_normal`，不只是孤立字符串。

证据边界：可证的是共享实现存在、快门入口存在、连续张数处理存在且受状态门限约束；**尚未闭合 FX30 型号选择 → 原菜单允许值 → 连拍启动的可达链**。因此不能称为“发现隐藏连拍”，也不能称为“已从二进制证明绝对不存在”。主线最新补充的“MENU 已进入 MyMenu 页”和外部多源产品结论属于主线证据；本报告没有重新运行 VM 或访问外网。

## 范围与样本

只读取本地官方资产、已有派生树、源码和 VM 日志；没有运行相机程序/VM，没有修改固件、派生根目录、输入实现或 observer，没有提交或推送。唯一新增文件为本文。`flavor=null`；这是功能逆向，ATT&CK 不适用。

地址全部为 **appFw.so 或 libObj.so 的 ELF VA/load-bias 相对偏移**，不是运行时绝对地址。`.rodata/.text` 的 VA 与文件偏移在本 appFw 中相同；`.data.rel.ro/.got/.data` 要按 section 换算，不能直接按 VA 对文件 seek。

| 原件，项目根目录相对路径 | 大小 | SHA-256 |
| --- | ---: | --- |
| `scratch/fx30-qemu-work/usr/lib/appFw.so` | 79,032,104 B | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| `scratch/fx30-qemu-work/usr/lib/libObj.so` | 2,876,600 B | `b8c1cd83c697bc849534f11cd96a898ce2fc72b4b16256de155c07b307a455c6` |

两者为 AArch64 ELF64 小端共享库。请求中提及的 `libInfraInput.so` 在此原件目录不存在；**InfraInput 的实际实现由 libObj.so 导出**。导入地址使用只读的 [fx30-layout.json](../../guest/ui/fx30-layout.json) 并与 ELF 动态符号/重定位表核对。只读官方 UI 资源位于 `scratch/fx30-qemu-work/usr/share/app/`。派生树 `runtime/analysis/menu-root` 仅作读取，不是原件哈希的替代品。

工具：GNU readelf、AArch64 objdump、strings/rg、pyelftools、Capstone、NumPy，Kuna 1.892。使用针对已知字符串、重定位、表和少量函数的定点分析，没有全量反编译 appFw。Kuna 把许多私有函数误显示为导出 `Application_System_Init` 的 interior；本文入口以函数序言、虚表和真实 BL 为据，不采用该自动边界。

## E-imports：先区分 UI、存储、IPC 与硬件接口

下表的 appFw 地址为 **导入槽 VA**，不是目标函数入口。

| 分类 | appFw 导入与槽 | libObj/接口归属及意义 |
| --- | --- | --- |
| 文件 I/O | `Fsys_Open` `+0x47d0830`、`Fsys_Write` `+0x47d04c8`；POSIX `open` `+0x47d01a0`、`read` `+0x47d0210`、`write` `+0x47d08b0` | 路径/文件操作；库中存在这些符号不证明拍摄写盘已完成。libObj 自身也导入 Fsys/POSIX I/O。 |
| IPC | `osal_snd_msg` `+0x47d0b18`、`osal_snd_sync_msg` `+0x47d1288`、`osal_rcv_msg_tmo` `+0x47d0a80` | 原队列、同步请求及通知。libObj 同样导入 OSAL。 |
| 原 UI 输入 | `InfraInput::SetCallback` `+0x47d0180`，以及 `SetEventKeyList`、`GetInstance` 等 | libObj 的实际导出入口为 `GetInstance +0xc8bb4`、`SetCallback +0xc93a4`、`SetEventKeyList +0xca63c`、`RmCallback +0xc7c14`。不是单独的 libInfraInput。 |
| 静态拍摄/媒体 | `mpr::Capture` `+0x47d1378`、`mpr::RecordStill` `+0x47d0788`，以及 Enable/DisableCapture、GetStillRecStatus | appFw 为调用方；仍依赖实际成像、MPR 和媒体服务，不能由 UND 导入推断功能已可用。 |
| 成像硬件协议 | appFw 私有 `infra_wrapper_imaging`，见下文 `PID_SET_DRIVE_MODE` 的请求构造 | 经 OSAL 到成像服务，不是 UI 像素写入。libObj 导入 `ioctl +0x263910`，属于设备边界。 |
| 显示/数据流 | GRM/UX/Widget 等原接口；libObj 导出 `GRM_screenGetOnBitmap +0xf3784`，导入 `DataflowInfraPin::Send` | 原资源/绘制与数据流；出图和连拍能力是独立判据。 |

appFw 的唯一具名动态定义为 `Application_System_Init +0x16ef760`（264 B）；驱动序列、controller 和 cont-count 方法是私有实现，没有可直接 `dlsym` 的同名导出。

## E-ui：确实存在的驱动资源与 UI/controller 证据

| 资源或代码 | 原件位置 | 能证明什么 |
| --- | --- | --- |
| `DRIVE_MODE_CONT_SHOOTING_WITHOUT_OPTION` | appFw string `+0x2fa4a68`；初始化引用 `+0x159d90c/+0x159d914` | 通用 UI 枚举保留，不能单凭此证明 FX30 可选。 |
| `DRIVE_MODE_CONT_SHOOTING_LOW` | string `+0x2fb6c0b`；初始化引用 `+0x15e3004/+0x15e300c` | 仍有照片驱动相关文本，区别于 movie frame-rate。 |
| `RECALL_SHOOT_SET_DRIVE_MODE_CONT_SHOOTING` 及 HI_PLUS/HI/MID/LO | string `+0x2fb4636`、`+0x2fb4660/+0x2fb4692/+0x2fb46bf/+0x2fb46ed` | 共享拍摄设置召回枚举。不是型号支持表。 |
| `scr7140_0001_controller::set_recall_shoot_setting_value_item_drive_mode()` | 完整签名 string `+0x3176008`；定点代码引用例如 `+0x253c2d8..+0x253c2e4`、`+0x253c3cc..+0x253c3d8` | 有实际 controller 代码引用，属于召回设置。所列是代码引用位置，不冒充独立方法的已确认入口。普通 Drive Mode 菜单到该方法的可达性未验。 |
| `translator_icon_drive_mode::translate(...)` | 完整签名 string `+0x319f6c0`；实际引用例如 `+0x26c9a34/+0x26c9a3c` | 驱动图标翻译实现存在；不是选择连拍的 controller。 |
| `set_drive_mode_seq` / `set_drive_mode_cont_shooting_seq` | string `+0x3c03438/+0x3c0344b`；命令描述中的指针 `+0x4a94d50/+0x4a94ee8` | 原命令层分别关联 `setting_menu_drive_mode`、`setting_drive_mode_cont_shooting`。描述表包含共享命令，不保证 FX30 UI 发布它。 |
| 英文原 UI 文本 | `usr/share/app/string_english.uxc` 文件偏移 `0x23a4` 为 `Continuous Shooting`；`0x3888` 为每次快门拍单张的说明；`0x38d8` 为 drive mode 说明 | 多机型资源共存，不能把文本存在等同菜单可见或可选。 |

此处只把查实的源文本、引用和控制器角色列入证据。没有从资源名推造一个“FX30 连拍页”。主线已进入 MyMenu，说明 MENU/UI 路径实际工作；**MyMenu 不是连拍设置页**，仍需从原菜单核对是否有 Drive Mode 以及允许项。

已有离线观察文件 [20261102-231328-shooting-and-menu-acceptance/ui-log.txt](../../runtime/analysis/menu-runs/20261102-231328-shooting-and-menu-acceptance/ui-log.txt) 第 39325 行记录 `FX30_INPUT_READY id=10 count=1086`，39330–39336 行记录 ENTER、MENU 的成对 `1→0` callback 返回。已有 `after-01.png` 显示的是电影菜单中的 `記録フレームレート / 50p`，不是静态连拍率。此次没有以 callback 返回或截图单独推定拍摄成功。

### 0x322 的处理

**没有核实 `0x322` 为 FX30 Drive Mode 的 screen ID，不应沿用其他机型的编号或直接打开该号。** 数值命中存在多个命名空间：

- `+0x159ff24` 构造枚举值 `0x322`，随后 `+0x159ff30/+0x159ff38` 指向 `+0x3ae0810` 的 `STEADYSHOT_FOCAL_LENGTH_14MM`，这是防抖焦距值。
- `+0x417d450` 的参数命名记录把参数 ID `0x322` 对应到名称指针 `+0x417d460 → +0x39af655` 的 `shoot_set_registration_drive_mode_bracket_single3`。这是参数 ID，不是已证 screen ID。
- `+0x23e8af4` 等处也把 `0x322` 放入参数访问结构。没有证据把这些使用点连成普通连拍 UI 页面。

`0x322` 仍可作为主线已有运行态观察的待核对号，但必须同时记录原 screen/controller 名称与调用者，不能仅凭十六进制数字或包含“drive”的另一个表项认定。

## E-gate：原模型参数和仍未闭合的型号允许值

原命名/调度表能把具体设置与原方法、运行态数据对应起来：

| 模型项 | 已核定位 | 限制 |
| --- | --- | --- |
| `setting_menu_drive_mode` | 参数名称 `+0x39b7dd9`；命名记录 `+0x417ec38` 的 ID 为 **`0x421`**，名称指针在 `+0x417ec48`；方法表记录 `+0x4045690` | 名称表记录为 metadata/length/string，不能把名称后一个记录的 `0x422` 错配给本项。 |
| 该参数的访问器 | `+0x2884c10` 从 `+0x831ebe0` 读 word；`+0x2884c1c` 向 `+0x831ebd8` 写 word；`+0x2884c34` 向 `+0x831ebdc` 写 word | 地址在 BSS，值不是固件文件里的恒定字节。本轮不把这几个 word 的 current/default/proposed 角色强行定名。 |
| 逐值状态描述 | ID `0x421` 在表 `+0x40a7000` 关联 `+0x40cbec8`：头指针 `+0x831ebe4`，数量 **17**，其后 17 个逐值指针是 `+0x831ebe5..+0x831ebf5` | 给主线只读观察的头状态与 17 项逐值状态入口；尚未核实其初始化及 bool 极性，不把非零自动称为“支持”。 |
| `setting_drive_mode_cont_shooting` | 参数名称 `+0x39b9a5c`；ID **`0x666`**（命名 metadata `+0x41822b0`，名称指针 `+0x41822c0`）；状态描述 `+0x40db768`，头指针 `+0x8321720`，数量 **4**，逐值指针 `+0x8321721..+0x8321724` | 四种速度选项的共享状态，不能据数量直接宣告可选。 |
| 产品功能管理器 | `feature_manager::update_product_model()` **`+0x16f05f0`**，错误路径签名 `+0x2f9d210`；读取 `+0x292d278()` 后选择索引并写 `+0x47d20b0`；后续如 `+0x16f0728` 根据索引读取常量表 | 型号选择是实际代码，不是完整“全部机型均开放”的证明。此次未闭合 FX30 具体索引到该 17 项状态的初始化/排除规则。 |

通用 drive 枚举词典在 `+0x41a28e8` 起，16 B 一项 `{value:u32, string_length:u32, name_pointer:u64}`：`0=DRIVE_MODE_1_IMAGE_SHOOTING`、`1=DRIVE_MODE_CONT_SHOOTING`、`2=CONT_SHOOTING_LIMITED`、`3=SPD_PRIORITY_CONT`、`4=SINGLE_BURST_SHOOTING`、`5=SELF_TIMER`、`7=CONT_SELF_TIMER`、`8=CONT_BRACKET`、`9=BRACKET_SINGLE`、`10=FOCUS_BRACKET`。这是一份完整枚举词典，**不是 FX30 允许值列表**。

产品层面主线提供“常规单张、无 burst，另有 interval”的多源结论；离线库保留共享分支与此不矛盾。此次静态证据没有提供一个可以诚实命名为“把 FX30 burst 打开的隐藏开关”的地址。

## E-drive：真实驱动序列及成像命令

`sequence_set_drive_mode` 的 RTTI 名称在 `+0x394ee00`，`run()` 签名在 `+0x394eeb0`。RTTI 对象为 `+0x46f2480`，虚表可调用区从 `+0x46f24a8` 起，run 槽 `+0x46f24b8 → +0x2d7fa98`。

原调用链为：

```text
sequence_set_drive_mode::run +0x2d7fa98
  BL +0x2d7fb3c → wrapper +0x2dd5c24
    → implementation +0x2e3ec30
      → set_drive_mode_i +0x2e1b1e0
      → transport +0x2e32044(destination=0x90030001, size=16)
```

`+0x2e3ec30` 的 16 B 消息首 word 为 `0x40080005`，第二 word 取输入第一个 word；驱动转换器写 payload `+8` 的模式 byte、`+9` 的速度 byte及 `+12` 的 burst/count word。这里报告的是读到的 AP 消息构造，不声称 CP 执行过。

转换器 `+0x2e1b1e0` 明确有 `case drive=1`：写模式 byte `1`、count word `0`，再调用速度转换 `+0x2e16044`。drive=0 写模式 `0`、count `1`。枚举 8/9 有连续/单张 bracket 的共享分支；其他不接收的值进入带完整方法签名的断言路径。因此这份 AP **确有**通用连续驱动构造逻辑，不能说“只有英文资源，完全没有代码”。同样不能越过上游型号/UI gate，直接调用它作为原用户界面支持的证明。

## E-count：cont_count_proc_normal 真正可调用，但它不是连拍启动入口

确认入口为 **`sequence_still_record::cont_count_proc_normal +0x2dc2d68`**。它在 `+0x2dc2d98` 从 `x1` 指向的 payload 读取一个 64-bit 数值，在 `+0x2dc2da4` 引用 `cont_count: %d` 日志，在 `+0x2dc2d9c` 引用完整签名 string `+0x3960b20`。这不是未引用的残留字符串，也不是空返回函数。

原调用路径已经闭合到原序列事件分发：

```text
sequence_still_record::run +0x2dc39bc
  原序列队列取 tag 和 payload（+0x2dc3bbc..+0x2dc3bc4）
  jump table +0x395ed2c，基准 +0x2dc3c68，tag=2 → +0x2dc3cb0
    BL +0x2dc3cb8 → wrapper +0x2dc396c
      BL +0x2dc3994 → cont_count_proc_normal +0x2dc2d68
      → +0x2db4f0c(this, 1)
```

`sequence_still_record` 的原 RTTI 名称在 `+0x395ed78`，RTTI 对象 `+0x46f6b00`，run 虚表槽 `+0x46f6b38 → +0x2dc39bc`。`tag=2` 是本序列的内部事件标签，**不是一个可向 OSAL 随意发送的消息编号**；更上游事件来源尚未在此有界任务闭合。

包装函数三个真实 gate 均按当前 `this` 读取，全部满足才到达 `+0x2dc3994`：

| 汇编位置 | 条件 | 不满足时 |
| --- | --- | --- |
| `+0x2dc396c/+0x2dc3970` | `*(u32 *)(this+0x5ec) == 0` | 返回 |
| `+0x2dc397c/+0x2dc3988` | `*(u32 *)(this+0xcf0) == 0` | 返回 |
| `+0x2dc398c/+0x2dc3990` | `*(u8 *)(this+0xd44) == 0` | 返回 |

这些字段的业务名称未恢复，不把它们命名为型号 capability bit。进入 normal 方法后还会访问已建好的 deque、拍摄计数/完成状态和模型锁：例如 `+0x2dc2df4..+0x2dc2e08` 把收到的 count 写入队列项，`+0x2dc2e10..+0x2dc2e68` 根据已有计数与状态调用分组结束路径 `+0x2ddad24`，后续更新拍摄/显示状态。**单张拍摄也可有完成计数和分组收尾；调用此函数不等于正在 burst。**

可给主线下的只读观察点是 `run` 的 tag/payload、包装函数的三个字段、normal 入口和消息 count。不能直接用一个任意 `this` 或合成 count 调用该方法来“打开连拍”，它需要原构造/队列/生命周期。此次没有做该类调用。

## E-key：原快门 raw、press/release 与 UI 输入路径

完整注册及 32 B event ABI 见已有 [input-port-audit.md](input-port-audit.md)。本次补核快门数据，不把 Linux evdev 码与 Sony raw 码混用。

| 动作 | Sony raw | canonical/UIBIZ 与映射位置 | 原 AP ON / OFF 事件 |
| --- | --- | --- | --- |
| 半按/对焦锁快门 | **`0x1f1`** | `0x1d=UIBIZ_KEY_TACT_LOCK`；raw 表 `+0x2f9d390`，另有 RELEASE_LOCK alias `+0x2f9d398` | `0x000c0000=EVENT_INPUT_TACT_LOCK_ON` / `0x000c0001=...LOCK_OFF`；动作表 `+0x47d1780` |
| 全按拍摄快门 | **`0x0a7`** | `0x0f=UIBIZ_KEY_TACT_CAP`；raw 表 `+0x2f9d320`，另有 RELEASE_CAP alias `+0x2f9d328` | `0x000d0000=EVENT_INPUT_TACT_CAP_ON` / **`0x00150007=EVENT_INPUT_TACT_CAP_OFF`**；动作表 `+0x47d1820` |
| MOVIE/STARTSTOP，作区分 | `0x1f0` | `0x1c=UIBIZ_KEY_TACT_STARTSTOP`，raw 表 `+0x2f9d388` | 不用此键代替照片快门 |

UIBIZ 命名 metadata 在 `+0x4168e38/+0x4168e48`（CAP/RELEASE_CAP）及 `+0x4168f18/+0x4168f28`（LOCK/RELEASE_LOCK）；事件名的原字符串分别为 `+0x3c35f7b/+0x3c35f94/+0x3c35fe5/+0x3c36640`。alias 并不意味着要再注入一个不同 raw 的“释放键”；实际原转换器使用 status 选 press/off。

路径为：`libObj InfraInput → App::input_infra_callback +0x16f0b90 → queue 0x005503e0 → raw 转换 +0x16edf40 → 原动作转换 +0x16ebd48 → 调用点 +0x2192008 → 原业务消费者`。原 callback 复制完整 32 B event 后使用原 OSAL 发送。动作转换 `+0x16ebe38..+0x16ebee0` 检查 status（event+8）与 repeat（event+0x14）：`status=1, repeat=0` 选择 ON；释放 `status=0` 选择 OFF；长按保持原按下状态，不能连续制造 ON 来冒充连拍。

主线若验证照片输入，合理完整顺序是原 still 模式下：半按 `1f1:1` → 全按 `a7:1` → 全按释放 `a7:0` → 半按释放 `1f1:0`；previous status 为对应的 0/1，repeat=0，其余事件字段沿用已核的原 32 B ABI。持续按住是否会产生多张，必须由原 AP 与实际拍摄事件证明。

**`guest/ui/fx30-input.c` 默认只允许六个导航 raw。** 报告收尾时主线已并行新增 `FX30_CAPTURE_INPUT_PROBE=1` 的显式开关，使 `key_mask()` 额外接受 `0xa7/0x1f1`；这是主线修改，本 worker 只读确认该分支，未修改或测试它。callback 提交返回仅证明原回调返回；原输入缓存、capture gate 和原消费者是否接受还须主线观察。不要直接注入上述业务事件号跳过 raw 转换。

## 未决动态验证：给主线的最小观察清单

此次无需为完整性继续扩大静态扫描。原菜单已经可操作，下一轮由主线在既有隔离 VM 一起验证：

1. 使用原 UI 切换 **still 模式**，记录实际 screen/controller、模式参数和原菜单 Drive Mode 是否存在、显示/允许哪些值；MyMenu 或电影 50p 页不满足这个条件。只读记录 `setting_menu_drive_mode` 及上述 17 项状态、产品 feature 索引；先确定字节语义，不修改它们。
2. 原输入路径成对发送半按/全按并保持一次全按，核对实际 LOCK/CAP 业务事件、`sequence_still_record` 创建/启动及成像服务请求。验证长按只产生一个常规 still，或者发现确实被原 UI 允许并启动的连续驱动。
3. 记录 `+0x2dc396c` 三个 gate 和是否实际到达 `+0x2dc2d68`，同时保留内部 tag 与 payload 来源。**count handler 被调用仍不算 burst 通过**；须有原 UI 模式、连续 capture 请求/帧、实际多个文件与独立解码的共同证据。
4. Interval Shooting 单独记录启停、定时器及逐张 capture，不归入常规 burst 验收。若 Drive Mode 未开放且长按仍单张，保留这份否定结果，不通过篡改 gate、直接调用序列、写 screen 或构造媒体文件制造成功。

## Evidence → Finding → Path

| Finding | Evidence | 置信度与剩余范围 | Path |
| --- | --- | --- | --- |
| F1：固件保留实际通用连续驱动和张数处理；“完全删码”不成立 | E-drive、E-count 的虚表、BL、jump table 和请求构造 | 高，静态；不等于 FX30 原 UI 开放 | P-drive：原设置序列 → 成像消息；P-count：原 run/tag2 → 三个 gate → normal handler |
| F2：目前没有“隐藏 FX30 burst 已可达”的证据，工程上保持常规单张结论 | E-ui、E-gate；主线给出的产品资料结论 | 对“不足以宣告支持”为高；型号允许值初始化及原 UI 到序列链未闭合 | P-verify：原 still UI → 允许值 → 原快门 → 实际 capture/文件 |
| F3：快门 raw 与电影 STARTSTOP 不同，释放码不能猜 | E-key；原动作表与事件名 | 高，静态；新快门输入消费尚未动态验收 | P-key：InfraInput/libObj → App callback/队列 → raw/canonical/action → 原业务 |
| F4：0x322 不能当作已证驱动 screen ID | E-ui 的枚举/参数命名引用 | 高，对所列命名空间；不否认其他上下文可复用数字 | P-screen：先记录实际 controller/screen 名，再解释编号 |

## 离线复核命令

以下在项目根目录执行，均为只读静态操作：

```sh
readelf -h scratch/fx30-qemu-work/usr/lib/appFw.so
readelf -WsW scratch/fx30-qemu-work/usr/lib/libObj.so | rg 'InfraInput.*(GetInstance|SetCallback|SetEventKeyList)'
strings -t x scratch/fx30-qemu-work/usr/lib/appFw.so | rg 'sequence_set_drive_mode::run|sequence_still_record::cont_count_proc_normal|set_drive_mode_i\('
aarch64-linux-gnu-objdump -d --start-address=0x2dc396c --stop-address=0x2dc39bc scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2dc3c48 --stop-address=0x2dc3cc0 scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2e3ec30 --stop-address=0x2e3ecc0 scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x16ebe38 --stop-address=0x16ebee4 scratch/fx30-qemu-work/usr/lib/appFw.so
```

验证范围：原件摘要、定点汇编/反编译、RELATIVE 重定位和数据表交叉核对。没有新 VM、真机、拍照、编码/写盘实测；没有把现有主线导航或外部产品核对记作本 worker 的实测。保留的主要未知是 **FX30 型号 gate 的最终初始化/极性及原 UI 可达性**，而不是 cont-count 函数是否存在或是否有真实调用者。
