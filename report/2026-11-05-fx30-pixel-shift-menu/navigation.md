# FX30 像素位移：原菜单导航与有限验收计划

**主线后续验收：** 同目录[开发报告](README.md)已记录原QEMU4／16及18个间隔值读回通过。真实固定种子必须先经`TACT_EXPOSURE_MODE raw0x71c7 → UP → ENTER`从Movie5选到M4；只切general still会保留智能自动限制。下面保留最初离线预测，不能再将其无PASM前置的键列当完整验收步骤。

2026-11-05；`flavor=null`。本分工只做本机离线导航及观测合同核对，范围为此文件和项目私有 `scratch/fx30-qemu-work/pixel-shift-menu-navigation/`。没有修改 patcher、stage、runner 或 guest，没有启动或操控 QEMU、接触 USB／真机／SD，也没有提交。

**像素位移父项 `0xec` 已在原 Shooting → Drive Mode 页内，不需要新建菜单页、直接打开对象或强制 setter。** 原表上它紧跟在 Interval Shooting／Focus Bracket 之后。只开放本次像素位移及关联 RAW 的产品门、保留其它隐藏项时，它应是 Drive Mode 页的第 4 个可见条目。原菜单入口、子项及所有读回地址已经静态核对；下面的像素位移按键路线仍须主线用派生库的实际截图确认，不能将本报告当作已通过 VM。

原件身份及执行端调查见 [像素位移源报告](../2026-11-05-fx30-pixel-shift/README.md)、[AP序列](../2026-11-05-fx30-pixel-shift/ap-sequence.md)、[产品及运行时规则](../2026-11-05-fx30-pixel-shift/product-rules.md)。本报告不重复推导物理位移／CP能力。

## 原菜单所在页与输入

### E-page：原表确有自然入口

`appFw.so` 为 FX30 6.01 原件，79,032,104 B，SHA-256：

```text
72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883
```

原页描述 `ELF VA 0x3d2beb0` 开头四个 u32 为 `(5, 0x0200616e, 7, 0)`。条目从 `0x3d2bec0` 起，7 × 24 B，每行是 `u64 owner, parent*, branch*`；非零指针均已核对活动 `R_AARCH64_RELATIVE`。所有 VA 都要加运行时 appFw load bias，不能当作进程绝对地址。

| 原顺序 | owner | 父项／分支记录 VA | 本次相关显示情况 |
|---:|---:|---:|---|
|0|`0xd2`|`0x432dce0`|FX30 Drive Mode 父项，已开放|
|1|`0xd3`|`0x4323398`|其它产品的重复 Drive Mode 父项，仍隐藏|
|2|`0xd4`|`0x4397aa8`|Bracket Settings 分支，既有截图可见|
|3|`0xd8`|`0x4355638`|Self-timer Type 独立父项，仍隐藏|
|4|`0xd9`|`0x439d9c8`|Interval Shooting 分支，既有截图可见|
|5|`0xe2`|`0x43afd28`|Focus Bracket 分支，仍隐藏|
|6|**`0xec`**|**`0x4377348`**|**Pixel Shift Multi Shoot.，本次开放的原父项**|

原连拍 v7 的实际截图 `runtime/analysis/menu-runs/20261104-015321-fx30-speed-v7-value-1/after-06.png` 显示 Shooting 分类的第5页为 Drive Mode；`after-10.png` 显示该页只有 Drive Mode、Bracket Settings、Interval Shooting 3个可见条目，焦点位于第一项。既有报告与键序列见 [连拍导航](../2026-11-04-fx30-burst-speed/navigation.md)。这是历史原VM证据，不是本次像素位移的运行证据。

### 从干净官方种子抵达父项

前11键复用上述已验证导航；末4键由新增可见项位置推导：

```text
ENTER MENU LEFT DOWN RIGHT LEFT DOWN DOWN DOWN DOWN RIGHT
DOWN DOWN DOWN ENTER
```

第一行末尾应停在 Shooting → Drive Mode 页第一行；第二行将焦点移到像素位移并打开。必须逐段检查原截图，尤其是初设提示、照片模式、分类焦点和像素位移名称。其它功能 profile 同时开放 Self-timer Type／Focus Bracket 时，`DOWN×3` 不再适用。照片菜单页码会受产品过滤和其它 profile 影响，不能把历史 `8/56` 当作不变断言。

每次命名键须完整发送按下／释放，各等待原callback返回并让UI稳定；沿用已有工具默认串口邮箱：

| 键名 | raw code | status |
|---|---:|---|
|MENU|`0x1ab`|按下1，释放0|
|ENTER|`0x1ac`|同上|
|UP|`0x3`|同上|
|DOWN|`0x30`|同上|
|LEFT|`0x15`|同上|
|RIGHT|`0x1af`|同上|
|SHUTTER_HALF／S1|`0x1f1`|同上，实际拍摄探针须显式启用|
|SHUTTER／S2|`0xa7`|同上，实际拍摄探针须显式启用|

`tools/run-ui.py` 负责对完整CPIO大小／SHA和profile清单做守卫、逐键截图及最终诊断；它的成功退出和邮箱被删除都不能单独证明原AP已接受菜单值。输入证据要同时有 `FX30_INPUT_REQUEST raw=… status=… result=0`、`FX30_INPUT_CALLBACK_RETURNED`，再看原getter与实际像素。现有 `runtime/analysis/fx30_cli.py`／`fx30_session.py` 是启动、模块和日志边界，不提供本菜单的强制打开API。主线为新profile统一接线时应保留同样的资产身份守卫。

## 主模式、间隔与有限输入用例

### E-rows：两个编号域必须分开

原父项 `0xec` 有3个纵向候选：

| 模式 | 主row ID | 主row VA | PID／model value |
|---|---:|---:|---|
|Off|`0x2ba`|`0x437a5c0`|`0x435 / 0`|
|Shoot 4 Shots|`0x2bb`|`0x437a658`|`0x435 / 1`|
|Shoot 16 Shots|`0x2bc`|`0x437a6f0`|`0x435 / 2`|

两条活动模式各有9个横向子项。4张的当前间隔 getter/setter 是该主row **`+0x50 / +0x58` 的活动指针 `0x1e20f6c / 0x1e37dc0`**；16张为 **`0x1e20d3c / 0x1e37e4c`**。主row `+0x78` 和子row `+0x30` 是 validity，不能把它们当作当前值getter。

| interval enum | 菜单文字 | AP间隔ms | CP wire code |
|---:|---|---:|---:|
|0|Shortest|500|0|
|1|1 Sec|1000|1|
|2|2 Sec|2000|2|
|3|3 Sec|3000|3|
|4|4 Sec|4000|4|
|5|5 Sec|5000|5|
|6|10 Sec|10000|10|
|7|15 Sec|15000|15|
|8|30 Sec|30000|30|

4张子项表是 `0x43ce468 + n*0x50`，PID **`0x676`**，子ID `0x108..0x110`；16张为 `0x43d1130 + n*0x50`，PID **`0x677`**，子ID `0x111..0x119`。源资源的每个名字、model value及validity均由原inventory核对。CP wire code只复用源调查，不是本次VM运行结果；Shortest也不能推成零延迟。

### 有限验收序列

下表从“原子菜单已打开，Off被选中，mode getter=0”开始。选择方向遵循既有原菜单的纵向主项／横向子项结构，主线首轮要用每键截图确认。任何原inhibition拒绝都记失败并保留证据，不更改validity或清BSS。

| 用例 | 按键序列与前提 | 必须读回／截图 |
|---|---|---|
|A：4张Shortest|`DOWN`；若原4张间隔已经是0则`ENTER`|mode=1、interval4=0；原4张及Shortest文字；联动RAW／电子快门|
|B：4张全部9档|停在4张候选时，以当前原getter为起点逐次`RIGHT`到enum8；每次拍图并读回，最后`ENTER`|依次见0..8的原文字／值；interval16保持原值；禁止只数键而不读值|
|C：16张独立间隔|重新打开菜单，`DOWN`从4到16；先读interval16，再用有界LEFT／RIGHT差值选目标，例如enum6；`ENTER`|mode=2、interval16=6（10秒），interval4不变；不能把mode2当成2秒|
|D：会话内重进|提交后`MENU`回拍摄页，再`MENU ENTER`重开同父项|原getter及原选中项仍为目标模式／间隔；只证明会话内保留|
|E：Off恢复|重进后若当前为16张，`UP UP ENTER`；当前为4张则`UP ENTER`|mode=0；原限制解除的结果另读回，不要求所有关联参数自动回到修改前|
|F：菜单取消|从父项打开，保存三参数快照；执行一个可见预览方向，再`MENU`退出|记录退出前后mode／两间隔，返回原页面无挂死。若预览已由原setter提交，保留实际值；再用E明确恢复Off|

B可在初始interval4=0时执行恰好8次RIGHT；若初始值不是0，不假定左右循环：先用与原当前值相等次数的LEFT移到0，逐键核对0..8，然后8次RIGHT。这一有界方案依赖“LEFT在非0处递减、RIGHT在非8处递增”，不会在端点继续发送并猜测wrap。C同理用 `abs(target-current)` 次有方向移动，最多8次；4和16两组间隔分别维护。A的最短版本只适用于原getter先确认0的种子。

**MENU表示退出／取消当前屏幕，不等于参数事务回滚。** 既有连拍的左右预览就会走原setter；因此F单独记录原行为，不能凭按钮上的“Cancel”推定值恢复。也不能为了让该断言通过而额外写回模型。D若当前截图实际多一级引导／确认页，就先按原画面关掉该页并记入事件，不盲发后续序列。

## 每个阶段的原getter与保护状态

### E-getters：当前值地址

getter型别有两种：菜单getter为 `u32(void)`；底层getter为 `const u32*(void)`，需要解引用。原菜单getter均用同一原锁 `0x2aa1b44 / 0x2aa1750` 保护读数。下面的BSS直接读取仅用于诊断，跨多个参数不具原锁的原子快照语义；主线若加进程内只读观测，应复用原菜单getter，不写模型。

| 字段／PID | 原菜单getter VA | 原指针getter VA | 当前u32的BSS VA |
|---|---:|---:|---:|
|mode `0x435`|`0x1e20b0c`|`0x2936188`|`0x831ed44`|
|interval4 `0x676`|`0x1e20f6c`|`0x293b1d4`|`0x83218c0`|
|interval16 `0x677`|`0x1e20d3c`|`0x293b1fc`|`0x83218d8`|
|File format `0x386`|`0x1e31428`|`0x2934630`|`0x831d9fc`|
|RAW type `0x387`|`0x1e312a0`|`0x2934658`|`0x831da10`|
|Slot1 format `0x38c`|`0x1e30e40`|`0x2934720`|`0x831da74`|
|Slot1 RAW type `0x38d`|`0x1e30d28`|`0x2934748`|`0x831da84`|
|Slot2 format `0x392`|`0x1e30628`|`0x2934810`|`0x831dae8`|
|Slot2 RAW type `0x393`|`0x1e30510`|`0x2934838`|`0x831daf8`|
|Still shutter `0x43c`|`0x1de9d14`|`0x29362a0`|`0x831edb4`|
|拍摄状态 `0x76a`|—|`0x293d2f0`|`0x83228a8`|
|当前张数 `0x76b`|—|`0x293d318`|`0x83228bc`|
|test mode `0x76c`|—|`0x293d340`|`0x83228cc`|

活动像素位移的原规则目标：File format／各槽format的RAW为model value **0**，三种RAW type的Uncompressed也为 **0**；still shutter的Electronic为 **1**。这些是各参数本身的model enum，不是排除系统中的 `0x219f / 0x21a5 / 0x23e1` value ID。若原联动未发生，记录实际值和禁止来源，不通过host setter“补到正确”。test mode应保持0，避免把专用单张test分支当成4／16张。

### E-inhibition：只读原保护字节

| 参数 | whole禁止byte VA | 逐值禁止byte VA／顺序 |
|---|---:|---|
|mode|`0x831ed50`|`0x831ed51..0x831ed53`：Off、4、16|
|interval4|`0x83218cc`|`0x83218cd..0x83218d5`：enum0..8|
|interval16|`0x83218e4`|`0x83218e5..0x83218ed`：enum0..8|

字节为0才表示该综合禁止状态没有禁止；非0保留原值。与源报告一致，不能把原validity返回1解释为“可用”。父mode validity是 `0x1e20a2c`，Off／4／16为 `0x1e20ad4 / 0x1e20a9c / 0x1e20a64`。4张逐值validity为 `0x1e20f34 - n*0x38`；16张为 `0x1e20d04 - n*0x38`。

在主线已拥有的guest中可复用现有只读助手，**以下命令不启动另一台VM**：

```sh
P=$(pidof im.elf)
/simulation/menu-readmem /proc/$P/mem 0x831ed44 16 appFw.so
/simulation/menu-readmem /proc/$P/mem 0x83218c0 48 appFw.so
/simulation/menu-readmem /proc/$P/mem 0x83228a8 40 appFw.so
/simulation/menu-readmem /proc/$P/mem 0x831d9fc 256 appFw.so
/simulation/menu-readmem /proc/$P/mem 0x831edb4 4 appFw.so
```

helper按offset0的appFw映射求load bias，再加传入VA，使用 `/proc/PID/mem` 只读。非空输出不保证请求长度全部读到，主线必须检查 `bytes=N` 恰好等于请求，并保留原字节。整块读数对应字段位置按本表解码，不将紧邻的写侧槽／inhibition当成当前参数。

## 原AP触发、取消及验收边界

本机历史实际快门测试已证明原FX30订阅及callback接收自然S1／S2；本次可复现代码为[自然快门诊断](capture-attempt.py)，事件为`S1 down → S2 down → S2 up → S1 up`。`FX30_CAPTURE_INPUT_PROBE=1` 是现有输入桥的显式开关，主线负责本次stage身份与启用；本分工没有修改或运行它。应从关闭菜单、`general_shooting_mode=0`、mode=1／2且原拍摄状态允许的拍摄页做一次有界尝试，并比较输入前后的状态、原CP请求及日志。

源调查已证专用start：`0x2835b10` 检查 `*0x293d2f0()==1`（model `0x76a=STANDBY`），之后原状态写2，调用 `0x2dc14d8` 排AP event25。`0x2835ba8` 为cmd `0x1cae` 的原包装，内部调用该start gate。**本次尚未闭合自然快门S2到该专用动作的全部事件订阅链；不能把按键callback=0视为专用sequence已经进入，更不能直接调私有函数代替这项验收。**

专用取消的源边是 `0x2dc153c → event27 → 0x2db7c1c`。它可能等待当前真实帧，end-proc还有timer停止、still-unlock和 `0x40ef` 清状态。现有菜单的MENU键只已证明导航取消，未证明能取消正在进行的像素位移序列；原UI的专用Cancel控件到上述方法的完整路由本分工未闭合。若主线只完成菜单A..F，结果须保持 `source_execution_vm_verified=false`，不得把F写成序列取消通过。一次真实start尝试之后若确有资源owner，收尾必须以原状态／实际CANCEL／释放证据为准。

建议把验收分别输出为：

- `native_navigation_verified`：原MENU键抵达父项，原帧看到Off／4／16，逐事件有消费证据。
- `native_parameters_verified`：4／16及两组9档原getter正确、重进保持、Off恢复，原inhibition和联动结果已读回。
- `source_execution_vm_verified`：真正专用start／cancel／0x40ee／0x40ef进入和收尾已观测；仅菜单通过时为false。
- `capture_verified`、`sensor_shift_verified`：本报告保持false，菜单／CP消息不能代替真实受控位移和RAW组内容。

## 复核结果、证据链和交接

本机离线核对脚本位于项目私有 `scratch/fx30-qemu-work/pixel-shift-menu-navigation/verify_navigation.py`，结果 `evidence.json`。从项目顶层运行：

```sh
python3 -B scratch/fx30-qemu-work/pixel-shift-menu-navigation/verify_navigation.py > scratch/fx30-qemu-work/pixel-shift-menu-navigation/evidence.json
```

该脚本复用现有 `fx30_elf.Elf/RELA` 与已完成的hidden-menu inventory，只做指定页和getter的定点断言，不再创建通用scanner。原件SHA、7条原页记录和活动指针、两组9子项及getter/setter、10个带原锁菜单getter、3个状态指针getter和3组inhibition范围全部通过；原件前后SHA相同。关键原片段的文件偏移／长度／SHA在私有结果中绑定。

| Evidence | Finding／状态 | Path／交接 |
|---|---|---|
|E-page：`0x3d2beb0`、7条原记录、历史原UI截图|F1：原0xec已挂在Drive页，静态已证；本次VM未验|P1：复用前11键，DOWN×3＋ENTER，主线逐键截图|
|E-rows：3主项、18子项、原活动指针|F2：mode与两组interval互相独立，静态已证|P2：有界左右键、原getter、退出重进、明确Off恢复|
|E-getters／E-inhibition：原指令及BSS|F3：能只读辨认当前参数、RAW联动、ready及拒绝状态|P3：每阶段读回；拒绝原样保留，不改validity|
|既有S1/S2原消费＋AP源start／cancel边|F4：可以做自然键尝试，但专用动作路由及执行尚未闭合|P4：主线有界一次尝试；若未进入，执行／拍摄均保持未验|

本轮时间线：读取已有连拍／HEVC／capture验收 → 定位Drive原页中0xec的活动指针 → 核对原间隔getter和两组enum → 核对RAW／快门及状态指针 → 有界静态自检通过 → 交付本导航计划。没有重复运行旧VM，也没有改动其它工作分支。

**未做／风险：** 新派生库实际导航、原UI对子项左右操作和提交时机、重进／取消、自然快门专用路由都由主线统一验证；本分工不宣称这些项目通过。所有序列依赖上述初始焦点和仅本次产品门，须以原截图／getter纠偏。
