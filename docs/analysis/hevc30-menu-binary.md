# FX30 6.01 HEVC30/25 菜单、支持与原访问链

**结论：原 HS4K 已有 30/25 的枚举，普通菜单没有对应行，原 model 支持表还将 value2/3 置0。** 菜单层最小结构候选是保留原六行，补两行并登记新身份，count 6→8；同时启用已有的两个逐值支持项。下游画质、频率、exclusion 和通知须由各消费者调查闭合，本文不宣称这些修改即可完成录像。

目标：`scratch/fx30-qemu-work/usr/lib/appFw.so`，79,032,104 B，SHA-256 `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`。本工作由只读调查推进为获准的离线菜单组件，实现位于 [fx30_hevc_menu.py](../../tools/fx30_hevc_menu.py)，验证位于 [test_fx30_hevc_menu.py](../../runtime/analysis/test_fx30_hevc_menu.py)，**29项测试通过**。仅修改这两个文件与本文，`flavor=null`；未写固件文件，未启动/操作 VM，未连接真机/SD，未提交。所有地址为本 FX30 原件的 ELF VA：RX VA=file，RW file=VA−`0x10000`；BSS 无文件字节。不得移植 A7C2 地址或行布局。

## 1. 两个 PID namespace（必须区分）

| 对象 | model PID（原菜单/模型/Backup/发布） | exclusion PRM ID（原 PRM_ 名称数组） |
|---|---:|---:|
| HS4K 记录帧率 | `0x39c`（924） | **`0xc2`（194）** |
| S4K 记录帧率 | `0x39d`（925） | `0xc3` |
| HS4K 60/50 画质 | `0x3a4` | **`0x7e5`** |
| HS4K 24 画质 | `0x3a5` | **`0x7e6`** |
| HS4K 120/100 画质 | `0x3a6` | **`0x7e7`** |

model 名字记录中，HS 名字是 suffix-pooled 字符串 `0x39ad142`（`setting_movie_rec_frame_rate_xavc_hs_4k`），指针槽 `0x417dfd0`，之前16 B的 u32 为 `0,0x39c,40,0`。原 HS setter 也显式发布 `0x39c`，原父和六行均保存 `0x39c`，这是独立闭合的实际 model ID。

exclusion 的 `PRM_` 名称数组真实基址为 **`0x411b7b0`**；`+0xc2*8=0x411bdc0` 指向 **`0x39ad13e`**（带 `PRM_` 前缀），不是 suffix 指针。原 META 的 **`0x31bbd50 + 0xc2*8 = 0x31bc360`** 已读回 `(kind=0,model=0x39c)`；画质7e5/7e6/7e7在同一META中分别读回 `(0,3a4)/(0,3a5)/(0,3a6)`。先前将名称数组错置为 `0x411b6e0`，令索引多26，产生 dc、7ff、800、801等错误 exclusion ID；这些旧推导已撤回。两个 namespace本身成立，原menu/model39c并未改变。下文除专门说明外，PID指 model namespace；组件最终证据返回 `exclusion_pid=0xc2`。

## 2. 原 HS 父项、六行与访问函数

唯一共享 `0x43df420` 数组的真实父项为 **`0x43dd5a8`**（另一处同目标重定位属于候选登记数组，不能当第二父项）。

| 父字段 | 原值 |
|---|---|
| `+0x54` 候选数 | **6** |
| `+0x58` 候选数组 | **`0x43df420`**，活动 RELATIVE 与 raw一致 |
| `+0x64` model | **`0x39c`** |
| `+0x68` 数字 command | **`0x173d`** |
| `+0x70` 父显示条件 | `0x1de4760`，原模式/格式 guard，保留 |
| `+0x78` 原锁定 getter | **`0x1de727c`** |
| `+0x80` 原 setter | **`0x1e498ec`** |
| `+0x88` command callback | **`0x1e4fc88`** |
| `+0xa8` 父 inhibition | `0x1e2f4a8`，读 HS decl+8 |

getter 在 `0x2aa1b44/0x2aa1750` 原锁内调用 `0x29349a0`，读取 current u32 **`appFw+0x831dbb4`**。HS decl getter=`0x29349b4`，返回 **`appFw+0x831dbb8`**。setter 仍用原 Backup、当前/decl同步与 `0x2759b70(0x39c)` 发布；其赋值 helper=`0x1e4962c`，Backup调用=`0x2f71754`。command callback 由 `0x1dcab1c` 解选中值，再调用 `0x27cc1fc`，不需要新的 BSS 直写。

候选 stride=**`0x98`**；`+0=ID`，`+0x40=value`，`+0x44=model`，`+0x48=command`（这六行都是 `0x1e71` 哨兵），`+0x38=显示callback`，`+0x70=质量后续屏幕`，`+0x78=inhibition`。FX30 **不是** A7C2 的 `0xb8` 行，`+4` 也不是第二份 ID。

| ID | 行 VA | value / 原帧率 | `+0x38` 显示 | `+0x70` 后续屏幕 | `+0x78` inhibition | decl字节 |
|---|---|---|---|---|---|---|
| `0x79` | `0x43df420` | 0 / 60p | `0x1e33b88` | `0x1e55c80` | `0x1e2f5f8` | +9 |
| `0x7a` | `0x43df4b8` | 1 / 50p | `0x1e3395c` | `0x1e55c34` | `0x1e2f5c0` | +a |
| `0x7b` | `0x43df550` | 4 / 24p | `0x1e33b84` | **`0x1e55c84`** | `0x1e2f588` | +d |
| `0x7c` | `0x43df5e8` | 5 / 120p | `0x1e33b80` | `0x1e55d14` | `0x1e2f550` | +e |
| `0x7d` | `0x43df680` | 6 / 100p | `0x1e33958` | `0x1e55cd0` | `0x1e2f518` | +f |
| `0x7e` | `0x43df718` | 8 / INVALID | `0x1de723c` | 0 | `0x1e2f4e0` | +11 |

六行原值是 **`[0,1,4,5,6,8]`**；无 value2/3，也无 HS30/25 隐藏候选。全体原身份已通过 `0x4806ec0 + ID*8` 的活动 RELATIVE 逐项读回。

## 3. 已有枚举、支持表与逐值禁止状态

exclusion 枚举名字中，HS30p 字符串=`0x39e0649`，指针槽=`0x41231d8`；HS25p=`0x39e0688`，槽=`0x41231e0`。model 初始化 `0x15ffe10..0x15ffe54` 使用九对枚举映射 **`0x31b2d30`**：value0..8 对应 `0xf43..0xf4b`；按原名字依次60/50/30/25/24/120/100/24.00/INVALID。`0x270bb84` 确认每对8 B。

model39c 的原 `(value,bool)` 支持表为 **`0x37e5f98`**（RX，file=VA）：

```text
value: 0 1 2 3 4 5 6 7 8
bool : 1 1 0 0 1 1 1 0 1
```

`0x1650fc8..0x1651010` 取该表调用 `0x295f5ec`，再显式关联 model39c；数量使用 callee-saved x24，原 `0x1646164: mov x24,#9`，至此无再次显式写入。30/25的支持 bool 文件偏移是 **`0x37e5fac / 0x37e5fb4`**，原值均0。这里只定位候选，未修改。

model→decl 描述符映射：**`0x40a67b0` 的 model39c 经 `+8` RELATIVE 指向 `0x40e6b08`**；描述符 `+8 count=9`，头指向 `0x831dbc0`，逐值0..8分别指向 `0x831dbc1..0x831dbc9`。因此：

- value2/30p 的真实 inhibition = **`appFw+0x831dbc3` = HSdecl+0xb**。
- value3/25p 的真实 inhibition = **`appFw+0x831dbc4` = HSdecl+0xc**。

这些现成 BSS 字节由原规则引擎维护，不能永久清零。新 inhibition 可克隆原 HS24 的56 B函数 `0x1e2f588..0x1e2f5c0`，只改 load立即数为 b/c并重编码新PC的三个BL：`+0x14 → 0x2aa1b44`（lock）、`+0x18 → 0x29349b4`（HSdecl）、`+0x24 → 0x2aa1750`（unlock）。保留原栈/寄存器/锁寿命。不得继续读 S4K decl。

## 4. 产品与 NTSC/PAL

普通候选 `+0x1b..+0x23` 是9产品列，`+0x18/+0x19` 是两个 modal布尔，HS六行的 modal都是1/1。前三个普通HS行及INVALID的产品列为 `[1,0,1,1,0,1,1,1,1]`；120/100为 `[0,0,0,0,0,0,1,1,0]`。按已交付 Drive 主线的运行读数，FX30产品列为7，这些行在该列均是1；本 worker不重跑VM。

制式 current=`appFw+0x8322cb0`，地址 getter=`0x293dc78`。`0x1dd7108` 在原锁内检查 `==0`，HS60/24/120的 `+0x38` 尾跳它；`0x1dd70c8` 检查 `==1`，HS50/100尾跳它。因此现成 S4K30/25 的显示 callback可分别沿用NTSC/PAL判据。

## 5. 借用 S4K 行时保留哪些 HS 语义

S4K父=`0x43d7398`，model39d，count8，rows=`0x43db120`，原值 `[0,1,2,3,4,5,6,8]`。30行=`0x43db250`（ID81,value2），25行=`0x43db2e8`（ID82,value3）。

| 字段 | S4K30 | S4K25 | 新HS要求 |
|---|---|---|---|
| `+0` ID | 81 | 82 | 新唯一ID，并登记；不能抢原S4K身份 |
| `+0x40/+0x44` | 2/39d | 3/39d | 2/39c、3/39c |
| `+0x38` 显示 | `0x1e33b78 → 0x1dd7108` | `0x1e33950 → 0x1dd70c8` | 原制式判据可用 |
| `+0x70` 后续屏幕 | **0** | **0** | 接原HS24后续接口，不可照搬0 |
| `+0x78` inhibition | `0x1e2f400`（Sdecl+b） | `0x1e2f3c8`（Sdecl+c） | 改为上述HSdecl+b/c锁定回调 |
| 产品列 | 九列均1 | 九列均1 | 使用HS24的列，避免额外开放原HS不支持的产品列1/4 |

原HS24后续屏幕函数 **`0x1e55c84`** 在锁内读 `0x2934b08` 对应的真实HS24画质current：画质16/23返回 screen **`0x3bd`**（422确认），其它返回 **`0x407`**。若新30/25使用14/17/24/27，14同属422，需补14→3bd的分类；不能复制S行后令整个 `+0x70=0`，也不能假设原比较已涵盖14。

一种更少误带逻辑的构造是以HS24整行为语义模板，仅从原S4K30/25取视觉字段与制式显示回调，设置value2/3、唯一ID、HSdecl+b/c。若以S4K整行为模板，则必须显式修复上表全部字段及活动RELA。后续质量父项/gate的具体入口仍在本文件后续追加，不把其完成状态预先标真。

## 6. 原候选登记与新增身份边界

已证原primary候选指针登记数组起点 **`0x4806ec0`**，每项8 B，消费函数 `0x1dbcf14` 以ID索引；HS ID79..7e全部指回原HS六行。这意味着只在父项中增加count/rows，而保留S4K ID81/82，会让原按ID查找重新获得S4K行。必须同时更新新身份的登记与相关owner/cache/alias。

primary、owner与缓存的实际消费路径已闭合并实现迁移，见下文§8和§11；FX30保留原父级分组表，无须新增A7C2式primary identity alias表。**不存在已证可复用的unused primary ID，不能复用任何已注册非HS项**；实现追加1048/1049，保留1046/1047 fallback。

## 7. 证据与复核

| Evidence | Finding | Path |
|---|---|---|
| E-model：0x417dfd0、原setter39c、HS父/行39c；另核0x31bc360及真实names基址411b7b0 | model39c与exclusionc2为两个空间，旧dc索引撤回 | menu→getter/Backup/publish 与 exclusion PRM 分开 |
| E-menu：父count/rows、六完整行、primary登记和活动RELA | 无原HS30/25行，可借S4K视觉但须新身份 | 父枚举→ID查找→实际行 |
| E-support：九对bool、原constructor、九值decl descriptor | value2/3存在而支持为0；真实禁止字节已存在 | support→原rule引擎→逐值inhibition |
| E-modal：原锁定制式判据与两条尾跳 | 30/25分别沿用NTSC/PAL可见性 | 显示callback→制式current |
| E-quality：HS24+70与锁定真实画质读取 | 422确认16/23，若使用14需另补分类 | 新HS行→HS画质确认屏幕 |

已运行独立宿主断言：原文件大小/摘要；六行ID/value/PID；父getter/setter/command的raw与RELA；HS各ID登记；九对支持；decl count和逐值九指针；inhibition原指令及锁/getter调用。全部通过。命名空间纠正后保留真实model39c；原件摘要未改变。

复核示例（仓库根目录）：

```sh
sha256sum scratch/fx30-qemu-work/usr/lib/appFw.so
kuna decompile-all scratch/fx30-qemu-work/usr/lib/appFw.so --addr 0x1de727c --addr 0x1e498ec --addr 0x1e4fc88 --addr 0x29349a0 --addr 0x29349b4 --addr 0x1e55c84 --mode reliable
aarch64-linux-gnu-objdump -d --start-address=0x1650fbc --stop-address=0x1651014 scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x1e2f4a8 --stop-address=0x1e2f630 scratch/fx30-qemu-work/usr/lib/appFw.so
```

参考：已读[A7C2完整实现报告](https://github.com/chocotan/a7c2-re/blob/main/report/2026-11-01-hevc30-ntsc-retest/README.md)，以及该成果的 `source/implementation/development/menu/extension.py`。本地历史 `final/a7c2-firmware/hevc-30p/development/v4-menu/IMPLEMENTATION.md` 用于方法对照，不是 FX30 仓库依赖。FX30原布局参考[原生连拍分析](native-burst-menu-binary.md)。只借检查方法，不借其地址。

没有运行VM、菜单提交、编码或成片验收；静态候选不能外推为上述功能通过。并行主线已有文件改动保持原样，本 worker只维护本文。

## 8. 有界收尾：primary、cache 与新增 ID 的真正边界

本节在主线确认双namespace后追加。**FX30已证的登记是直接索引指针数组，不能默认存在A7C2那四张同构pair表或照抄其initializer补丁。**

| 对象 | 已证范围/入口 | 初始化/消费及限制 |
|---|---|---|
| primary候选指针表 | **`[0x4806ec0,0x480f0f0)`，4166×8 B** | 全4166项raw/活动RELATIVE/目标行ID=索引逐项通过，无空洞 |
| primary指针consumer | **`0x1dbcf14`** | `0x1dbcf14: mov w0,#0x1045`；`+4 cmp w1,w0`；`0x1dbcf20 ADRP`+`0x1dbcf24 LDR`经**GOT `0x46fab70 → 0x4806ec0`**取数组，再`0x1dbcf28 ldr x1,[x0,w1,sxtw#3]`；非法ID退原sentinel |
| primary默认行 | **`0x431bb10`，行ID `0x1047`** | 另一GOT `0x4706b58`；`0x1dc7494`显式将1047判为不可见，不能重用 |
| 紧邻secondary表 | **`[0x480f0f0,0x480fe10)`，420×8 B** | 全420项ID0..1a3逐项通过；第一项重新为ID0。不能把它当primary尾部空间 |
| primary cache | **`[0x788f1c0,0x78a7850)`，4166×0x18 B，BSS** | `0x1dd15f0`原initializer；循环`0x1dd16ac..0x1dd1734`；**`0x1dd1728 mov x0,#0x1046`**为数量，步长24 |
| secondary cache | **`[0x78a7850,0x78a7ee0)`，420×4 B，BSS** | 紧接primary cache；新primary项会直接撞入这里，不能只放宽loop上界 |
| parent cache | 起点 **`0x78a7ee0`**，1208×24 B | 同一initializer第一段，循环字节上界`0x25c0=1208×8`；会保存指向primary cache的指针 |
| owner | **`[0x308def0,0x3092008)`，4166×u32**，GOT **`0x478f5f8`** | `0x1dcc3c0 → 0x1dc5eb4`；HS行owner=**21**，原HS24质量ae..b3的owner=**2a**。parent表中对应内层记录为43dd5c8/43eceb8，`+44`分别39c/3a5 |
| 原先疑似alias的父分组表 | **`[0x308cc10,0x308def0)`，1208×u32**，GOT **`0x4703c00`** | `0x1dbdc08`按父ID查询，值域0..3f；它是父分组，不能按新增primary ID扩展。`0x1dbdb2c`从当前父记录+14取父归属并做可见性回退，也不是primary identity alias |

primary cache取址为GOT **`0x47546a0 → 0x788f1c0`**：原`0x1dd168c ADRP x19,0x4754000`，`0x1dd16a0 LDR x19,[x19,#0x6a0]`。primary registry同一循环通过`0x1dd1690 ADRP x22,0x46fa000`、`0x1dd16a4 LDR x22,[x22,#0xb70]`取得；这里是 **ADRP/LDR GOT，不是A7C2的ADRP/ADD pair复制初始化**。secondary cache取址为`0x1dd1694 ADRP x24,0x4722000`、`0x1dd16a8 LDR x24,[x24,#0x2a8]`，GOT `0x47222a8 → 0x78a7850`。

primary表的4166个指针由动态加载器执行原RELATIVE初始化。owner是只读dense u32数组，经单一GOT获取。primary cache及父cache中的primary指针都由原 `0x1dd15f0` 使用 `GOT0x47546a0` 初始化/查询，现已统一迁移；本路径不存在须照搬A7C2四张pair表的步骤。全text对三个迁移区域做直接ADRP/ADD及内存地址引用核对，未发现绕过GOT的直接地址别名；原RELA指向这三个区域的引用各只有该区域的base GOT。下面保留原消费者摘录作为证据。

### 新增身份是否可以最小重用

**原4166项全部有活动指针且目标ID与索引一致，没有空槽。** `0x1047`是实际sentinel；`0x1046`恰好是原primary数量。不能把二者称为unused后直接使用，也不能借S4K的81/82或HS INVALID的7e。

实现使用 **`0x1048/0x1049`** 并已通过宿主静态/ABI验证，运行验收仍待主线。新registry、owner、cache覆盖104a槽；1046/1047的登记均指向原DUMMY，owner为fallback4ba。lookup上界改1049，cache初始化数量改104a，并将primary cache迁移到独立新RW存储，以免覆盖原secondary cache。加入质量104a时统一容量为104b；旧身份和哨兵值保留。没有复用原已占用slot。

构造新行仍需要parent6→8、原六行登记指针重新指向新数组的相应位置、新两行全指针活动RELA、新身份登记、HSdecl+b/c以及两个原支持bool；每条旧行应逐字节保持。实际菜单结果和最终产物SHA由主线派生构建/VM验收另记。

## 9. HS24质量父gate及HS30所需字段

**原HS24画质父 `0x43ece98`**：count6、rows=`0x43edb40`、model=`0x3a5`；原getter=`0x1de76b4`、setter=`0x1e4a654`、command=`0x1e4fcc8`、父inhibition=`0x1e2e718`。六行IDae..b3的模型值是 **16/17/23/24/27/30(INVALID)**。正常质量行`+0x38=0x1e34708`（恒真）；INVALID显示函数=`0x1de7674`。

父显示gate **`+0x70 → 0x1de4fe4`** 保留原模式/格式条件后，明确要求 **`0x1dcd00c() == 4`**。该查询尾调 **`0x1dc8284`**：在原锁内读HS current `0x29349a0`；current=8时，再从HSdecl `0x29349b4` 的首个u32取有效帧率。所以新30/25要使用HS24质量父，必须把这个末端帧率门扩为有效2/3/4，保留原MOVIE/SQ/其它mode的外围分支，不能简单把整个gate强制返回1，也不能跳过INVALID归一化。

该父是否在格式follow-up dispatch直接被选中，还要核对原文件格式入口；本轮没有给出该dispatch补丁地址。新帧率行所需字段已闭合到：`+0 model39c的新身份`、`+0x40 value2/3`、`+0x44 model39c`、`+0x38 原NTSC/PAL显示`、`+0x70 HS质量确认`、`+0x78 HS逐值禁止`、HS产品/modal列。对于14/17/24/27质量方案，原确认函数`0x1e55c84`还缺14→422screen3bd，原质量列表则没有14；这些与质量支持/exclusion/producer必须一起接线，不在本文标完成。

## 10. owner/alias有界收尾原反编译

Kuna可能把私有函数标成exported大函数的interior；以下保留原入口与返回码，C仅作继续追踪线索，关键分支仍应核对原指令。没有把未闭合的alias名称或角色提升为已证。

### `0x1dc5eb4`，返回码 `0`

```c
uint4 sub_1dc5eb4(int8 *a0,int4 a1)
{
  uint4 v1; // w1
  uint4 v2 [32]; // stack - 0x80
  int4 v3; // w0 | w24
  code *v4; // pc | x2
  uint4 v5; // w0 | w20
  int4 v6; // w21 | w23
  int8 v7; // x21

  v5 = 0x4ba;
  if (a1 != 0x1047) {
    v5 = dat_308def0[a1];
    v4 = *(code **)(*a0 + 0x1a0);
    if (!((*v4)(a0,v5) & 0xff)) {
      v7 = 0;
      memset(v2,0,0x80);
      v2[0] = 0x4ba;
      v3 = (**(code **)(*a0 + 0x908))(a0,v5,v2);
      do {
        v6 = v7;
        if (v3 <= v6)
          return v5;
        v1 = v2[v7];
        v7 += 1;
        v4 = *(code **)(*a0 + 0x1a0);
      } while (!((*v4)(a0,v1) & 0xff));
      v5 = v2[v6];
    }
  }
  return v5;
}
```

工具注记：`note: 0x1dc5eb4 is interior to Application_System_Init (0x16ef760+0x6d6754), not an entry kuna discovered; decompiled from 0x1dc5eb4 as asked (--define-function 0x1dc5eb4 declares a function there)`

### `0x1dbdb2c`，返回码 `0`

```c
int4 sub_1dbdb2c(int8 *a0)
{
  int4 v1; // w1
  int4 v2 [32]; // stack - 0x80
  int4 v3; // w0 | w24
  int4 v4; // w1 | w20
  code *v5; // pc | x2
  int4 v6; // w21 | w23
  int8 v7; // x21

  v5 = *(code **)(*a0 + 0x10);
  v4 = *(int4 *)((*v5)() + 0x14);
  if ((v4 != 0x4ba) && (v5 = *(code **)(*a0 + 0x1a0), !((*v5)(a0,v4) & 0xff))) {
    v7 = 0;
    memset(v2,0,0x80);
    v2[0] = 0x4ba;
    v3 = (**(code **)(*a0 + 0x908))(a0,v4,v2);
    do {
      v6 = v7;
      if (v3 <= v6) {
        return v4;
      }
      v1 = v2[v7];
      v7 += 1;
      v5 = *(code **)(*a0 + 0x1a0);
    } while (!((*v5)(a0,v1) & 0xff));
    v4 = v2[v6];
  }
  return v4;
}
```

工具注记：`note: 0x1dbdb2c is interior to Application_System_Init (0x16ef760+0x6ce3cc), not an entry kuna discovered; decompiled from 0x1dbdb2c as asked (--define-function 0x1dbdb2c declares a function there)`

### `0x1dbdc08`，返回码 `0`

```c
uint4 sub_1dbdc08(unsigned long a0,int4 a1)
{
  return dat_308cc10[a1];
}
```

工具注记：`note: 0x1dbdc08 is interior to Application_System_Init (0x16ef760+0x6ce4a8), not an entry kuna discovered; decompiled from 0x1dbdc08 as asked (--define-function 0x1dbdc08 declares a function there)`

只读调查阶段复核：primary4166项的raw/活动RELA/ID全体一致，secondary420项全体ID一致，默认行ID1047，原件SHA不变。随后在明确授权下实现下述菜单组件；文件格式dispatch、画质政策、exclusion和媒体消费者由主线其它组件负责，未做VM或成片验收。

## 11. 稳定的菜单组件与主线接线

`tools/fx30_hevc_menu.py` 只使用现有 `fx30_elf` / `fx30_elf_edits`，提供以下接口，输入必须为钉住的原SHA。此处 `original` 是原件bytes，`extra`是主线从质量组件的registration_rows转换得到的 `(id,parent_owner,Ref)` 列表；layout/candidate由统一构建器产生。

```python
mc, mr = menu.prepare(original, extra_registry=extra)
# mc/mr与质量和消费者组件先合并，一次extend，再合并connect结果。
me, mt = menu.connect(original, layout)
result = menu.verify(original, candidate, layout, extra_registry=extra)
```

`connect`不再次接收extra，从登记chunk尺寸取得容量。名字统一使用 `hevc_menu_*`；质量使用 `hevc_quality_*`。主线既有builder负责统一extend/apply_existing及最终profile；本组件不写候选文件或启动程序。

- 新菜单8行按 `[0,1,2,3,4,5,6,8]` 排序；六旧行完整字节保持，ID79..7e的登记改指新数组对应位置。
- 新1048/1049从原S4K30/25借完整视觉结构，model39c、command173d，产品列沿用HS24；保留S4K原NTSC/PAL显示回调，`+70`接原HS24质量后续函数。
- 两个新56 B回调复制原HS24完整ABI，连接新PC的三个BL，在原锁内读**HSdecl+11/+12**；绝不恒定返回0或读S4Kdecl。
- registry、owner、primary cache各迁移一次。`GOT46fab70/478f5f8/47546a0`、HS parent items槽的raw与活动RELA同时连接；原cache与secondary/parent缓存地址不重叠。
- extra可含**所有旧质量ID ae..b3的新Ref**以及新104a。旧ID必须保留原owner，quality新行使用**owner2a**。verify逐个核对Ref范围、实际行ID和对应owner父的model PID，拒绝将quality挂到HS frame owner21。
- 原支持字节37e5fac、37e5fb4从0→1。数字PID、资源、owner和cache字节不会误登记为指针。
- 容量6→8、lookup max、cache count、全部8行、完整registry/owner、锁定回调、四个旧指针槽与全部新指针的raw/活动RELA均读回；有符号重定位或额外组件重定位会拒绝。

## 12. 验证与剩余边界

运行命令（仓库根目录，候选仅为宿主bytes，未写固件文件）：

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m pytest \
  final/fx30-qemu/runtime/analysis/test_fx30_hevc_menu.py -q -p no:cacheprovider
```

**29 passed，12.57 s。** 覆盖旧六行完整保留、两项新帧率、reserved fallback、lookup/cache扩容、全部旧六质量ID加104a混合登记、错误owner/身份/Ref、raw+RELA同时错误迁移、cache/回调/支持/上界/计数/GOT篡改，以及不同flag值下的有限A64指令检查。后者使用真实BL位移，模拟外部调用破坏caller-save寄存器，检查锁/HSdecl/解锁顺序、guard、栈对齐、callee-save与两个独立禁止byte；没有执行Sony应用或启动VM。

机械核对原META：`31bbd50+c2*8=(0,39c)`，画质7e5/7e6/7e7分别映射3a4/3a5/3a6；因此最终`verify`证据中的exclusion_pid为c2。该字段纠正不改变补丁字节。原件SHA再次保持用户指定值。

quality gate、14号画质行/支持、422确认、格式入口dispatch、exclusion、producer及系统频率/远端转换由主线对应组件接线，本组件不把这些边界报告为已完成。`menu_runtime_verified`与`capture_verified`仍为false。未VM、未commit；本文及两个获准文件以外的并行主线改动保持原样。
