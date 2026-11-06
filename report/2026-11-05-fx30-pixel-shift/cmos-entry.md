# FX30 6.01：像素位移是否有 CMOS 控制入口

2026-11-06；原件离线调查；`flavor=null`。范围沿用[原调查授权](scope.md)，本轮只读原 AP／CP，没有运行 VM、连接真机或生成固件补丁。

**普通 CMOS 模式、曝光、读出和提交入口已经确认，而且被原拍摄控制代码实际调用；PSMS／Trinity 专用 CMOS 模式、位移相位字段及完整的逐帧同步路径仍未确认。** 本轮不能将 FX30 归类为“CMOS 没有入口”，也不足以确认它可以完成真实像素位移。已有证据支持继续追共享拍摄接口与像素位移控制的连接，不能据此提出可部署的 CMOS 解锁补丁。

| 用户问题的层次 | 当前结论 | 证据边界 |
|---|---|---|
| IMX684 是否有真实 CMOS 曝光／读出接口 | **有** | 原参数被读取并写入 descriptor；有实际虚方法及拍摄 caller |
| 是否有能装入像素位移所需 capture-mode 的软件入口 | **有局部入口** | `4014` 正常处理器允许 `0x17`；尚未证明 PSMS 原生产链实际提交它 |
| 是否有独立 PSMS CMOS 模式、相位或帧序列命令 | **本轮未确认** | 不从字符串缺失、共享基类或有限虚表检查推全局不存在 |
| 4／16 帧是否真正进入 CMOS 曝光／读出 | **未闭合** | AP 订阅、参数复制、mode17 到共同拍摄分支仍有缺口 |
| 位移到位是否控制下一次曝光 | **未确认** | 物理 XY 执行器与 CMOS 读出分开；普通触发检查不等于位移到位 |

`pixel_shift_verified=false`、`capture_verified=false`、`physical_asic_compatibility_verified=false` 保持。

## 1. 原 IMX684 驱动有实际数据消费者

原 CP 为 17,220,776 B，SHA-256 `2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247`；下列地址均为 **CP VA = raw offset + `0x108000`**，按 Thumb 解码，函数指针 bit0 为 Thumb 位。IMX684 RTTI 为 `0xc0fef0`，虚表函数区为 `0xd10c4c`，构造器为 `0x8e7806`。

| 原接口 | wrapper | 虚表槽 → IMX684 实际实现 | 已确认的消费 |
|---|---:|---|---|
| `SetModeAsync` | `0x8e5abc` | `+0x20 → 0x8e8a4e` | 原模式参数及配置表到 P2S；复用既有模式调查 |
| `SetExposure` | `0x8e5af6` | `+0x30 → 0x352dac` | 读取 reserved 曝光参数，写 descriptor data |
| `SetRead` | `0x8e5b8e` | `+0x38 → 0x3532e8` | 读取 reserved 读出参数，计算后写 descriptor data |
| 提交 | `0x8e5cc2` | 非零 `+0x40 → 0x35388c`；零 `+0x44 → 0x8e8146` | 非零还先调 `+0xe8`；不是只返回成功 |
| `CheckRamdomTriggerInhibit` | `0x8e5c30` | `+0xb8 → 0x8e8c54` | 按 mode 找参数并比较两个 u16 阈值，非空实现 |

`SetExposure` 在 `0x352dd6/0x352df4/0x352dea/0x352dfe` 分别读取参数 `u16+0/+4/+6`、`u8+9`。例如 `0x352e74` 将 `u16+4` 的低八位写到 descriptor `0x1123e2c+2`，高四位参与 `0x1123e30+2`；另一对 descriptor 消费 `u16+0`。原命令分别是 `0x12/13/16/17`。

`SetRead` 在 `0x353312` 读取 `u16+2`，经 `0x8e9156` 计算后写 descriptor `0x1123e9c/0x1123ea0`（命令 `0x2e/0x2f`）；`0x3533a2` 读取 `u8+6`，参与 descriptor `0x1123e98+2`（命令 `0x2d`）的位更新。另有 `+0xa/+0xe/+0x10/+0x12` 的真实消费者。**这些命令号是软件 descriptor 编码，不是已经恢复语义的 CMOS 物理寄存器地址；这些未知参数也没有被命名为位移 phase。** 原日志的 `PixRST` 表示的字段不能仅凭名字解释成 pixel shift。

两个方法保留控制器 `+0x534==1` 时返回2的状态检查；不能把任意返回0／2／5解释为曝光完成。原模式到 descriptor／P2S `0xf4800340` 的机制及31项 IMX684 模式，见[既有 CMOS 调查](../../docs/analysis/opengate-sensor-binary.md)。`0xa000/0xa100` 的6192×4128读出是原有全尺寸模式证据，未改称专用 PSMS 模式。

本 CP 是 raw 固件，没有 ELF 动态导入表；E-imports 等价锚点是原 RTTI／构造器／虚表、实际 BL、参数读写及 descriptor。AP 原导入与公开入口复用[AP专项](ap-sequence.md)，没有用字符串或导出名独立证明硬件可用。

## 2. 原拍摄上下文已经调用曝光、读出和提交

已固定原直接调用：

```text
拍摄上下文（例 0x43f186 取得 ctx+0x69c）
  → 0xa6fa60 → 0xa6fa72: SetExposure(context+0x1d0, 0)
  → 0xa6fa92 → 0xa6faae: SetRead(context+0x244, 0, caller_bool)
  → 0xa6face → 0xa6fae2: 提交 wrapper(0或1)
  → IMX684 实际虚表槽与 descriptor 消费者
```

另一原分支在 `0x4489ae/0x4489c8/0x4489ce` 连续调用相同三步，曝光／读出参数来自其上下文 `+0x86c/+0x8e0`。这说明 CMOS 入口已在原拍摄代码中接线。**本轮未证明开启 Trinity、capture-mode 为 `0x17` 时必然经过这些具体分支。** 不将两个端点存在当作中间路由已闭合。

额外执行了6组 CPU 局部包装器检查：原 `a6fa92` 将上下文 `+0x244`、channel 参数0与原 caller bool 原样传给 `SetRead`；扩展字节 `+0x270` 为1时还进入原 ZAF 分支。原 `a6face` 将输入0／1传给提交接口。外部 `C_Imager` getter、SetRead／ZAF／提交与尾调用 `0xa8a17a` 在该试验中均是**记录参数的桩**；未执行 IMX684 driver、MMIO或生成帧。这一结果只确认局部参数转发，不作为硬件消费验收。

## 3. capture-mode `0x17` 有局部参数入口，仍不是 sensor mode

新确认两个原命令表及写入者：

| 表 CP VA | 五个原 word | 处理器及写入 |
|---:|---|---|
| `0x1035f18` | `4014,30e231,1,0,3170cd` | `SET_CAP_MODE@0x30e230`：请求 `u8+8 → L.u32+0x134`；请求 `u32+0xc → L.u32+0x120` |
| `0x1035d88` | `4008,30d6a9,1,0,315fe1` | `SET_DRIVE_MODE@0x30d6a8`：请求 `u32+0xc → L.u32+0x120` |

`L=0x011f6f38` 是 LiroSeq 对象。强制字节 `u8 0x0155d6d8==0` 时，正常 `4014` 处理器保持请求 mode；原 invalid mask 是 `0x2043fc90`，**bit `0x17`（第23位）为0**，mode17能走到 `0x30e304` 保存。这是该处理器的局部接受，未验证前置、后置或传感器能力。原强制／调试路径也可以产生17，未使用该路径替代正常选择。

原 `a63dba` 返回另一个外层对象 `O=0x012bc9e0`；`427f9a` 将 `O+0x20` 交给 `a63752`，故旧证据的 `S=0x012bca00`：

```text
S+0x134 = O+0x154    capture mode
S+0x120 = O+0x140    total
L != S               两个对象不能因布局相同就视为已复制
```

`429c58` 重选器在 `429e8e/429e92` 写回上述 O 字段。另在 `427f42..427f5e` 有具体生成分支：`a5ea38()==0 && O.mode==2 && O.u8[0xde0]!=0` 时改成 `(mode17, companion1)`。`O+0xde0` 的生产者／语义未闭合，不把它命名为像素位移开关，也不与 `O+0x19c` 的 Trinity 标志混用。

尚缺：L 的实际 mode／total 如何复制到 S、PSMS 正常 AP 路径如何提供4014 mode17及4／16数量、mode17如何进入共同 CMOS 参数适配。**capture enum `0x17` 与 IMX684 `0xa000/0xa100/...` 是不同命名空间；它不是 CMOS 模式表的第17项。** 原 `40ee+9` 的 count 也没有被直接接成 `S+0x120`。

## 4. AP 逐帧请求与两个高级查询的边界

原 AP SHA-256 为 `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`，79,032,104 B；地址为 ELF VA，不把 CP 地址差套到 ELF。

`2db77ec..2db7808` 构造28 B记录：事件 `0x301a2 = MODEL_PIXEL_SHIFT_MULTI_SHOOT_REQUEST_CAPTURE`，其余24 B为零，经 `2737e44 → 2eafc04` 发到 AP 队列 `0x5503e0`、source `0x830128`。这个事件本身没有 CMOS mode、4／16张、XY或phase参数；消费者可能从原模型／上下文取数，**完整 subscriber 绑定仍未找到**。

独立确认通用命令 `402d2a0 → runner27175dc → factory2c36dc0 → ctor2c36a9c → run2dcd404`，后者经 `2dcd4a0 → 2dd87a4 → 2e35f5c` 发送16 B `4038` 到 `90040193`。其 AP selector `0/1/2/3/4/5 → wire2/10/12/8/9/3`。没有证明它就是上述 PSMS 事件的最终消费者，不能给 PSMS 擅选 selector。

IMX684 虚表 `+0xd4/+0xd8` 分别指向 `0x8e919e/0x8e91a8`：清零两个字节／三个word并返回5；原 caller `a6fb86` 明确比较5，非5才处理查询输出。这能证明**两个未命名高级查询没有实算输出**，但没有恢复其业务名称。它们不能被称作“PSMS能力拒绝位”，也没有依据建议改为返回0。`CheckRamdomTriggerInhibit` 有实际实现，仍未与位移到位建立关系。

## 5. 复核、失败与后续定位

从 `final/fx30-qemu/` 仓库根目录运行，只用 Python 标准库，原件由读者自备：

```sh
python3 report/2026-11-05-fx30-pixel-shift/verify-cmos-entry.py \
  --cp /path/to/original/cpapp-b.bin \
  --appfw /path/to/original/appFw.so
```

[验证器](verify-cmos-entry.py)与[证据清单](cmos-entry-evidence.json)固定两份完整源SHA、76个CP字节合同、18个IMX684虚表槽、7个descriptor命令、两个capture命令表、10个AP片段摘要。它只做源字节检查，不执行固件。未知／篡改 AP 或 CP 必须拒绝。Capstone 原 Thumb／A64 指令与分支复核在各调查中已完成；公开的标准库校验器复核相同固定字节及地址，不额外依赖反编译器。

失败与未采纳结果也保留：

- 初次 CPU 包装器试验漏列 `a6face` 尾调用 `a8a17a`，四个 SetRead 用例后报 `UC_ERR_READ_UNMAPPED`；补充显式外部尾调用边界后6组通过。未据该失败推 driver 错误，也未把桩的返回值当 CMOS ready。
- AP selector 手记末两项曾写反，自检失败后按原表修正为 `9/3`。
- 一段驱动反汇编初始未清 Thumb 位，已保留错误版并弃用；另有内部入口、嵌入表附近的线性解码只作索引。
- 主调查最初直接搜索 `4038/300c` 的五word命令表没有命中。这是查找方式的有界失败，未作“没有capture入口”的证据；已复用原 RelMsgReceiver／CamCore 路由审计。
- `333c9a` 有 `+0xde0` 的 byte 写入候选，但对象来自 `a5ed24` 查找；未证明它是 O，所以不接到 mode17 生成链。大范围同偏移候选同样不算对象别名证据。
- 旧专题中保存的历史文档摘要与当前 `cp-ibis.md` 不一致，只记文档版本差异；原 CP 摘要保持指定值。缺失的技能相对工具索引用实际本机工具路径与原字节校验替代。

原研究输出集中在项目根的 `analysis/scratch/fx30-pixelshift-cmos-20261106/`，分为 `imager-driver/`、`capture-selection/`、`ap-exposure/`，另有 CPU局部试验和首次失败记录。它们含原始过程和机器收据；最终结论以本页为准，不随公开包复制原固件或私有运行资产。

下一步最短定位依次是：补 PSMS `0x301a2` 的实际订阅绑定；补正常4014与 L→S 参数复制；补 mode17 到 `SetExposure/SetRead` 的准确分支和 reserved 参数来源；最后与[执行器调查](actuator-boundary.md)的 XY／半像素到位与曝光许可相接。CMOS 已有共用取帧接口，当前未知是这些连接和同步能否形成完整 PSMS 拍摄事务。

## Evidence → Finding → Path

所有 finding 为 `severity=n/a_re`，静态置信度高；未闭合项不作运行结论。

| Evidence / source_ref | Finding | Path / 状态 |
|---|---|---|
| E0：两源完整SHA，原RTTI／vtable，AP原导入专项 | F0：身份、Thumb及ELF地址域固定 | 已核；入口证据可独立复现 |
| E1：`8e5af6/8e5b8e`取槽，`352dac/3532e8`参数与descriptor写入 | F1：真实CMOS曝光／读出消费者存在 | reserved参数→descriptor→既有P2S；未生成物理帧 |
| E2：`a6fa72/a6faae/a6fae2`及`4489ae/c8/ce`原BL | F2：共同拍摄代码已调用CMOS三步接口 | capture context→exposure/read/submit；PSMS到达条件未闭合 |
| E3：4014／4008原表、`30e304/31a`与拒绝mask | F3：capture-mode17局部可保存，total有独立u32生产者 | AP PSMS→4014→L→S→driver：中间边未闭合 |
| E4：`a63dba/427f9a/429e8e/92` | F4：S／O字段别名闭合，不能误认L | mode17与IMX684 sensor mode映射未证 |
| E5：AP28B事件、通用capture factory与4038片段 | F5：两端均有实际实现，subscriber未绑定 | PSMS event→未知订阅→capture-start；保留缺口 |
| E6：虚表d4/d8完整短桩、caller比较5 | F6：两项未命名查询缺实算输出 | 不能推PSMS能力拒绝，不能据此改返回值 |
| E7：6组原包装器CPU转发，外部桩与尾调用已列明 | F7：局部参数转发成立 | 仅控制边单元证据；不是driver／CMOS消费验收 |

调查顺序：复用原AP／CP／执行器与31模式表 → 并行核驱动、capture选择、AP请求 → 主会话核对实际调用者与CPU转发 → 保存失败 → 汇总固定字节和剩余连接 → 公开标准库验证器及本报告。未重复运行菜单、OpenGate或成片测试。
