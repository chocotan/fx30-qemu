# FX30 像素位移菜单：逐值支持与原运行准入复核

**主线后续验收：** 固定28字节profile在原M模式下已实读Off／4／16及两组全部18个间隔值，原mode／interval禁止状态为0，见[开发报告](README.md)。下述枚举／布尔映射的静态覆盖边界保留，不把本次运行通过外推到其它版本或所有状态。

日期：2026-11-05；`flavor=null`。范围为本机固定 FX30 6.01 原库的只读分析和已有证据整理。本分工没有运行 QEMU、连接真机、生成补丁、调用 setter、清除 BSS 或修改原 callback；主线的 28 字节产品 profile、只读 observer 和集中验收另行记录。

## 结论及主线使用方式

**逐值支持尚未整体闭合。新增证据只完整排除了第一张枚举映射，布尔映射和后备枚举仍未知。** 因此不能把“整参数支持已开放”或“第一张枚举没有键”写成逐值查询必然返回 1。主线可以按已经完成的 28 字节 profile 集中验证，不需要为这个未知预先修改运行规则。

本轮已确认的安全定位方式是同时记录：原菜单 getter、整参数禁止字节、各值禁止字节、原产品查询返回值，以及选择前后的原模型状态。活动像素位移会主动锁住 RAW 类型和静态快门等参数；**whole inhibition 非零本身不代表选择失败**。应核对当前模型是否已经归一化到原要求的值、该目标值是否仍被禁止，以及退出后计数是否恢复。

## 原件与证据

原件为本机 `runtime/analysis/ui-originals/appFw.so`，79,032,104 B，SHA-256：

```text
72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883
```

下述地址均为 ELF VA，运行时加实际 `appFw` load bias；BSS 地址没有对应文件字节。源 bool 位于文件的数据表，不能与 BSS 禁止状态混用。

| Evidence | source_ref／内容 | 复核与状态 |
|---|---|---|
| E-imports | [既有产品规则报告](../2026-11-05-fx30-pixel-shift/product-rules.md)的原件身份、279 个去重未定义函数导入、唯一具名全局函数导出 `Application_System_Init` | 复用已完成的导入／导出调查，本轮没有重新宣称完成全库 survey |
| E-enum | 本机私有 `scratch/fx30-qemu-work/pixel-shift-menu-validity/enum-keys.json` 及 `extract_enum_keys.py` | 固定原件 Reader；2,109 条记录，未知 key 为 0、key 唯一，完整 key 槽与 2,109 次原 map move 的地址、值逐一吻合；`selfcheck=PASS` |
| E-abi | 同目录 `map-xrefs.txt`；既有 `pixel-shift-rules/value-support-query.asm`、`value-support-query.c` | 原指令及原调用者确认查询参数；Kuna 输出只作辅助，不把不可靠的指针类型当 ABI |
| E-desc | 同目录 `descriptors.json`；既有 `pixel-shift-rules/menu-callbacks.asm` | 固定原件活动 RELATIVE 验证 registry→descriptor→全部 inhibition 指针；未读取 guest 值 |
| E-rules | 既有 `pixel-shift-rules/evidence.json`、`graph-fa-out.txt`、`inhibit-counter-consumer.asm` | 原规则及禁止计数语义；不是这轮 QEMU 成功记录 |

私有 scratch 工件是本机复核材料，不随公开库或固件发布。上述原件 SHA 为源内容锚点；本报告没有导出固件片段。新工件尚未经过主线集中发布／回归检查。

## 四层逐值映射：确证和未知

原查询 `0x295fa9c` 的顺序保持不变：

| 顺序 | 运行时 map | 构造／源证据 | `0x435 / 0x676 / 0x677` 的状态 |
|---|---|---|---|
| 1 | `0x8e2bf70`，显式枚举 | 原直线构造区间 `0x1646194..0x16737fc`；栈上 `[frame+0x2e290,frame+0x4f1d0)`，stride 64；原 `0x16737fc → 0x295fbfc` 消费 | **完整闭合：2,109 条均无这三个键** |
| 2 | `0x8e2bf00`，范围 | 既有固定源表 1,447 条审计 | 已有结论：没有这三个键；本轮未重复扫描 |
| 3 | `0x8e2bf38`，布尔 | 新定位原 `0x168a688 → 0x2960078` 构造调用 | **未知：没有完整恢复它的参数键／bool 配置** |
| 4 | `0x8e2bfa8`，后备枚举 | 新定位原 `0x168d794 → 0x295fbfc` 构造调用 | **未知：没有完整恢复其参数键／逐值配置** |

只有四层都无参数键时才缺省允许。某层有参数键但没有目标值，或目标支持 bool 为 0，都会拒绝；不能把“缺值”当成“缺参数键”。布尔分支还明确只接受 `value <= 1`，因此若某参数实际在此 map 中，值 2 或间隔 2..8 都值得重点观察；本轮**没有证据**表明这三个参数实际位于布尔 map。

E-enum 的第一张 map 同样没有 RAW 类型 `0x387/0x38d/0x393`、旧快门 `0x432` 和静态快门 `0x43c`，但这不排除后续两张 map，也不证明执行端支持这些设置。未重复使用先前“搜索 MOV 0x435 未命中”的否定实验作为新证据。

本机已完成的提取命令为：

```sh
python3 scratch/fx30-qemu-work/pixel-shift-menu-validity/extract_enum_keys.py \
  > scratch/fx30-qemu-work/pixel-shift-menu-validity/enum-keys.json
```

该脚本只解析字节、传播常量并断言完整性，不执行 Sony 代码；首次失败是 Capstone 把帧指针命名为 `fp`，修正该别名后才得到完整 PASS。主线集中验收前无需重跑构造器或 xrefs。

## 原 query 的安全只读 ABI

下面是 **AArch64 原指令及原调用者已证的调用形状**，没有指针输出参数：

```c
#include <stdint.h>

typedef uint8_t (*fx30_product_whole_query)(uint32_t pid,
                                           uint32_t unused_context,
                                           uint8_t log_failure);
/* ELF VA 0x295f20c */

typedef uint8_t (*fx30_product_value_query)(uint32_t pid,
                                           uint32_t model_value,
                                           uint32_t unused_context,
                                           uint8_t log_failure);
/* ELF VA 0x295fa9c */
```

- whole query 在入口覆盖 `w1`；只使用 `w0=pid`、`w2` 的低 8 位作为失败日志开关。
- value query 保存 `w0=pid`、`w1=value`，`w3` 低 8 位控制失败日志；传入的 `x2/w2` 没有作为指针解引用。后续出现的 `x2` 指向函数自己的栈上 key，不能误当调用者传入的输出 buffer。
- 原适配调用点 `0x27022ec` 与 `0x270235c` 分别传 `log_failure=0`；产品检查调用点 `0x2aad5d0`、`0x2aae948`、`0x2aae964` 分别检查三个 PID，并传 `log_failure=1`。
- 若在本机 guest 诊断中使用，可在**原静态构造完成、原 AP 已初始化、映射及函数入口身份核对通过**后，使用整数 context 0、日志开关 0；whole 读三个 PID，value 读 `0x435:0..2`、`0x676/0x677:0..8`，保留全部原返回值。
- 这些查询读取产品 map，不写参数／Backup／inhibition，不等同于原 setter 的准入结果。**本分工只完成静态 ABI 核对，没有 guest 调用验证。** 若主线尚未接入这个已证 ABI，可先记录 BSS；不得为调用方便猜测 `void *`／输出指针签名，也不调用 ABI 尚未确认的规则内部方法。

原 map 是运行时 C++ 容器。AP 未初始化时直接读零 BSS 后调用查找，或把 map 头当参数对象传入，均不在已证安全前提内。原菜单 getter 内部已经执行原锁；不要另外猜 `0x2aa1b44/0x2aa1750` 的对象布局、构造／析构 ABI。

## 已接只读 logger 的原状态 tuple

主线已接 mode getter `0x1e20b0c`、4 张间隔 getter `0x1e20f6c`、16 张间隔 getter `0x1e20d3c`，以及 ready 指针函数 `0x293d2f0`。这轮不重复接线；ready 项的含义和消费验收沿用主线已有证据，本分工不扩大其语义。

| model PID | registry → descriptor | whole inhibition | value inhibition | 原 current 读回 |
|---|---|---|---|---|
| `0x435` | `0x40a7140 → 0x40d4b28` | `0x831ed50` | Off／4／16：`0x831ed51..0x831ed53` | 菜单 getter `0x1e20b0c`；原 getter `0x2936188` 返回 `0x831ed44`，`0x293619c` 返回相关状态对象 `0x831ed48` |
| `0x676` | `0x40a9550 → 0x40f1718` | `0x83218cc` | `0x83218cd..0x83218d5` | 菜单 getter `0x1e20f6c`；原对象指针 `0x293b1d4 → 0x83218c0`、`0x293b1e8 → 0x83218c4` |
| `0x677` | `0x40a9560 → 0x40f2448` | `0x83218e4` | `0x83218e5..0x83218ed` | 菜单 getter `0x1e20d3c`；原对象指针 `0x293b1fc → 0x83218d8`、`0x293b210 → 0x83218dc` |

建议在同一逻辑快照中保留以下元组，继续沿用已接 logger：

```text
(step, original_mode_getter, original_interval4_getter,
 original_interval16_getter, existing_ready_observation,
 mode_whole, mode_values[3], interval4_whole, interval4_values[9],
 interval16_whole, interval16_values[9],
 whole_product[435,676,677], value_product[435:0..2,676:0..8,677:0..8])
```

`mode=0/1/2` 为 Off／4／16；间隔 `0..8` 为 Shortest／1／2／3／4／5／10／15／30 秒。产品查询不等于 BSS 禁止字节；同一 PID 的两类读回必须分列。异步 UI 切换期间，一次无锁的多个 BSS load 不具有事务原子性；宜记录稳定前后两次读回，保留瞬态，不擅自清值以取得“整齐”快照。

### RAW／快门的关联检查

原描述符的附加只读地址如下。其 current getter／值索引 ABI 在本分工没有完整闭合；不根据 `whole−8` 之类地址规律伪造 current getter，应复用主线已确认的原 getter，或将 current 标为未读。

| PID／语义 | descriptor | whole inhibition | 各值 inhibition |
|---|---|---|---|
| `0x387` RAW 类型 | `0x40d33f8` | `0x831da1c` | `0x831da1d..0x831da22`，6 值 |
| `0x38d` 槽 1 RAW 类型 | `0x40de0a8` | `0x831da90` | `0x831da91..0x831da96`，6 值 |
| `0x393` 槽 2 RAW 类型 | `0x40de0e8` | `0x831db04` | `0x831db05..0x831db0a`，6 值 |
| `0x432` 旧 shutter 域 | `0x40c81d0` | `0x831ed20` | `0x831ed21..0x831ed22`，2 值 |
| `0x43c` still shutter 域 | `0x40d14b8` | `0x831edc0` | `0x831edc1..0x831edc3`，3 值 |

在 4／16 激活后，原规则对每个 RAW 类型都是 `only Uncompressed + whole lock`，静态快门则是 `only Electronic + whole lock`；因此它们的 whole=1 可是正常状态。应观察原 current 是否为原要求、对应目标值 inhibition 是否为 0；若 whole 与所有值同时禁止，先对照产品逐值返回和当前运行来源，不全局放宽。原规则 value ID 分别为 `0x21a5 / 0x229b / 0x22a6`（三组 Uncompressed）、`0x23e1`（静态 Electronic）；这些是 exclusion value ID，**不能直接当 model value 整数提交**。

旧 shutter `0x432` 与 still shutter `0x43c` 是两个参数域，原像素位移规则同时要求前者的 Mechanical、后者的 Electronic。不能凭字面冲突改掉 HAITA 或快门保护。

## Off／取消被阻塞时最小日志点

既有模式输入的完整直接来源仍是五类：人脸注册／编辑等 system mode、直播状态、Still Auto、Movie／S&Q、排序记录且媒体正在写。原 `0xfa`（像素位移拍摄状态）的 17 项输出会禁止**再次启动**、固定 AF／曝光锁等，**其中没有直接模式 `0x1f1` 目标**。现有证据不支持“进入模式就必然把 Off 禁止”的自循环结论；若实际出现循环，应保存原失败并根据读回定位。

最小诊断顺序是：先看模式 getter 是否已经变化，再看 `whole + Off/4/16` 四字节；记录仍处于 Movie／Auto 或媒体写入状态的原模型；比较退出／Off 前后原值。若从菜单请求始终没有到原 setter，定位原命令／回调消费；若请求到了但又被归一化，定位规则输入及当前状态。不要通过拍摄 start 动作代替 Off，也不要把 UI 退出键与 CP 拍摄取消混为一次成功。

若已有快照仍无法解释，可在原禁止更新入口 `0x2701220` 加**仅记录**的有界探针建议，按原寄存器记录 `(caller_pc, w1, w2, w3&0xff)`，过滤 `w2` 为模式 exclusion `0x1f1` 或其 Off／4／16 value ID `0x202a..0x202c`。`w3=1/0` 分别是计数增／减，原 signed 计数数组为 `0x81f65f8 + 4*w2`；不得调用此函数做“查询”，不得修改计数、BSS 或返回值。该入口的 `w1` 是参数／动作 ID，并非可靠的规则来源 ID；要定位来源需关联原 dispatch `0x2701368/0x2700688` 的已证上下文，不能从 `w1` 猜来源。

RAW／电子快门的相关诊断同理，只观察原规则固定与恢复过程。若探针 ABI 未接入并验证，优先使用已有 logger；本分工没有实现／要求新的全局 hook。

## Evidence → Finding → Path 与完成边界

| Finding（severity=n/a_re） | Evidence／置信度／状态 | Path |
|---|---|---|
| F-enum：第一张枚举确实没有三个 PID | E-enum；high，静态完整闭合 | 原 2,109 条 key → 原 move → `0x16737fc` 构造 → `0x295fa9c` 第一层 |
| F-remaining：整体逐值缺省仍未知 | E-abi 及原 bool／后备构造调用；high，对未知边界的确认 | 范围未命中后仍会查 bool、后备枚举 → guest 原 query 可读回，但未在本分工执行 |
| F-inhibition：活动模式 whole lock 可正常出现 | E-rules、E-desc；high，原配置／消费者已证 | 原模式 → only target／whole lock → original model current + 值 inhibition；不得清 BSS |
| F-off：没有证明像素位移状态直接自锁 Off | E-rules；high，有界否定 | 5 条模式输入＋17 条拍摄状态输出 → 已接 tuple → 必要时仅记录原计数变更 |

本轮时间线：复用原产品规则与导入证据；定位 enum／bool／后备构造及原查询调用者；第一张枚举完整提取 PASS；保存 12 个原描述符；随后仅根据已有材料整理本报告。主线要求集中验收后，本分工停止额外构造器／源码扫描，没有干扰 28 字节 profile 或共享代码。

未验收：布尔／后备枚举的完整键表、原 query 的 guest 调用、RAW／快门 current 的全部专用 ABI、实际 Off／取消行为、CP 物理位移和 RAW 成片。`capture_verified=false`；本报告不能作为 QEMU 菜单或物理像素位移已经通过的证据。
