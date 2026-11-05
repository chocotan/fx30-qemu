# FX30 CP Trinity：执行器消费者与协议边界

日期：2026-11-05；`flavor = null`。本轮已收束，等级为**原件离线静态证据**，没有设备／VM／补丁／commit。范围与授权见本页第1节及本目录 [scope.md](scope.md)。上一轮 [cp-ibis.md](cp-ibis.md) 保持原样。

**新增确认：`0x015d5e88/89` 被实际读取并复制为拍摄参数 `+0x274/+0x275`；总计数 `obj+0x5ae4` 在 mode `0x17` 下来自另一个上游参数对象的 `u32 +0x120`。`a70c22 → 7fdff4` 会消费 total 作条件性的末帧判断，但尚未找到 4／16 两套 XY／半像素轨迹、执行器到位回报或曝光许可。** 本轮没有识别外部执行器协议终点，也没有证据支持“count未被40ee处理器读取，所以不支持”的推论。

## 1. 范围、样本与方法

用户限定只推进最后一个 CP 未知，最多16轮；入口限定为三处：`0x015d5e88/89` 的读取者、`0x7fdff4`、`0xa70c22`。后者的 total 来源是用户中途补充的同一调用链问题。没有重做 `0x40ee` 表项、菜单或普通防抖，也没有修改原 CP 或上一轮报告。

| 项 | 固定值 |
|---|---|
| 原件 | `scratch/fx30-qemu-work/menu-root/cp/cpapp-b.bin`，17,220,776 B |
| SHA-256 | `2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247` |
| 地址 | **CP VA = raw + `0x108000`**；ARMv7 Thumb2；奇数函数指针含 Thumb 位 |
| 工具 | Python 3.14、Capstone 5.0.7，显式 `CS_MODE_THUMB` |
| 复用 | 上轮 `trinity*.asm`、`handoff.json`；`param17c.txt` 仅为旧候选索引，没有当成穷尽证据 |
| 本轮工件 | `scratch/fx30-qemu-work/pixel-shift-actuator/`；`cp_thumb.py`、定点汇编、Xrefs、验证及 SHA 清单 |

**E-imports 等价锚点：** raw CP 没有 ELF 动态导入表，沿用上一轮原 Thumb 调用、RAM load/store 和函数指针表作锚点；本轮没有进行全库 strings，也没有重试 Kuna。已有 Kuna 对 `7fdff4/a70c22` 的 ARM／SWI／baddata 伪 C 不参与结论。原字节 `f0b5 03af` 在两个真实入口均正常解为 Thumb `push` / `add r7,sp,#0xc`。

定点扫描会遍历 raw 的半字位置来筛选指定 MOVW/MOVT、分支目的地址或字段偏移。它产生**候选**，可能落在数据或32位指令第二半字，只有局部控制流和基址已复核的命中进入下面结论；它不能穷尽别名、间接调用和 bulk copy。

## 2. `0x015d5e88/89` 的真实读取者

`0x2e48d0` 是有效函数入口：`0x2e48e6` 从 `[r7,#0x10]` 取 caller 的输出参数对象到 `sb`，`0x2e48f4` 先复制 `0x12d8` B 参数到该对象。因此不能未经 caller 证明就给 `sb` 指派固定 RAM 基址。

本轮找到并核实的直接读取是：

```text
002e5d46  45f68860  movw  r0, #0x5e88
002e5d4a  c0f25d10  movt  r0, #0x15d
002e5d4e  0078      ldrb  r0, [r0]
002e5d50  89f87402  strb.w r0, [sb, #0x274]
002e5d54  45f68960  movw  r0, #0x5e89
002e5d58  c0f25d10  movt  r0, #0x15d
002e5d5c  0078      ldrb  r0, [r0]
002e5d5e  89f87502  strb.w r0, [sb, #0x275]
```

同一函数后段 `0x2e7708` 读取同一 `sb+0x274`，`0x2e770c` 调用 `0x7dcbb0`，实参为 `(r6,r5,u8[sb+0x274],sb)`。后者在 `0x7dcbbc` 保存该字节到 `r4`，按零／非零参与条件，在 `0x7dcbf6` 保存到全局参数 `0x01b16c28+0x6d6`；部分分支将它传 `0x80a9f2` 或 `0x80ac0c`。`0x80a9f2` 读取参数、限制一个标量并返回 `s16`，caller 将结果保存至对象 `u16 +0x9a0`。这一段没有恢复出 XY 对、4／16查表或物理到位判断；没有擅自把未命名标量认成位置／曝光许可。

`field-274-275-xrefs.txt` 保留全部固定偏移候选；其它读取涉及状态门控和参数打包，但本轮没有逐个证明它们与上述 caller 对象同一。尤其 `0x8e421c/22` 使用**另一全局基址 `0x01b5223c`**，而 `0x7bcbfa/7bcc00` 使用 `0x01b16c28`。没有中间复制证据就不能把它们按同偏移连接，更不能称作 IMX684 的物理像素位移接口。

**有限覆盖：** 精确 `5e88/5e89` MOVW 后接同寄存器 `MOVT #0x15d` 的局部窗口找到上述读和原写函数；完整32位 literal `0x015d5e88/89` 无命中。只支持这些访问已找到，不支持“再无其它消费者”。

## 3. `obj+0x5ae4` 的来源已经向上闭合一层

这里使用不同符号避免混淆：`S` 是上游配置对象；`C` 是有 `+0x208/+0x5ae4` 的拍摄序列对象；`P=C+0x20` 是传下游的参数视图。

### 3.1 主初始化来源：`S+0x120`，经原全局中转

| 原位置 | 实际操作 |
|---|---|
| `0xa63752` | 保存 `S` 到 `r4`；读 `S.u32+0x134` 为 capture-mode |
| `0xa63758..70` | mode为`0x17`时将1存入 **u8 `0x01547840`**；其它mode取`S+0x120`低8位。这一字节与完整total不是同一字段 |
| `0xa63772/74` | 调 `0x429b98(S)` |
| `0x429b9e..a8` | 按`S+0x134`查原TBB表；mode `0x17` 项原字节为`0x11`，目标为`0x429bce` |
| `0x429bce..d4` | `ldr.w r4,[r5,#0x120]; mov r0,r4; pop {...,pc}`，即mode `0x17`直接返回`S.u32+0x120` |
| `0xa63778..88` | 将返回值存入 **u32 `0x01547848`** |
| `0x428604` | `r4=C`；`0x428626/34` 将`r8`设为`0x01547848` |
| `0x42866a` | `ldr.w r0,[r8]`取得total；mode `0x17` 的原TBH项为`0x0032`，目标`0x4286ea`；该正常路径不改写`r0` |
| `0x42874c/60` | `sb=0x5ae4; str.w r0,[r4,sb]`，即 `C.total = *(u32*)0x01547848` |

因此 **mode `0x17` 下的主初始化链是 `S.u32+0x120 → GetExposureMax@0x429b98 → 0x01547848 → C.u32+0x5ae4`**。`GetExposureMax` 名称来自本函数附近的原日志字面量；它按多种mode处理，不是本轮新命名的 PSMS 专用函数。没有在这里凭名称赋予位置控制含义。

`0xa6378a..a8` 还将 `S+0x134` 存入 `0x01547868`，`0x428646/48` 再保存至 `C+0x210`。本轮顺路闭合的是 **0x17的参数传递源 `S+0x134`**，没有找到是谁最初生成／填入这个值。

### 3.2 保存／恢复的另一写入路径

`0x4395a8..b6` 将另一上下文 `u32 +0x2cb8` 写回 `C+0x5ae4`；反向保存可见 `0xa6aa98..a4`：从拍摄对象 `+0x5ae4` 写上下文 `+0x2cb8`。这保留了原总数，不能把恢复路径误作“count的最初来源”。

**仍缺：** `S+0x120/+0x134` 的上游构造者与 AP 请求字段的逐层对应。本轮没有证明 AP `0x40ee +9` 就被复制到`S+0x120`；也没有证明4／16在当前FX30实际参数下的值。AP已确认两种模式均`enable=1`、count分别4／16，因此不能从接收处理器只读`+8`推断后端不支持。

## 4. `a70c22 → 7fdff4` 确实消费 total；目前只确认末帧条件

`C+0xb64==4` 是此段入口条件；另有 `+0x9ad` 和 `+0x65cc` 分支。两个调用点都构造同一三字段记录：

```text
T.u32+0 = C.u32+0x208     // current
T.ptr+4 = C+0x7bc
T.u32+8 = C.u32+0x5ae4    // total

7bbc54 → 80d8d4 → 7fdff4(C+0xbc8, P=C+0x20, &T,
                          *(u32*)(C+0x5990)+0x20)
```

在 `0x7fe070`，`ldm r6,{r0,r1,r2}` 得到 current、指针、total；`0x7fe074` 读取 `*(u32*)(T.ptr+4)` 到`r3`；`0x7fe076` 把 current、total 分别放在调用栈第5、6实参位置。随后调用：

```text
8078c8(context, P, selected_buffer,
       *(u32*)(C+0x7c0), current, total)
```

`0x7bbf8e(P+0x1f0,P+0x1e8)` 先选择缓冲：根据模式与条件返回 `0x01b03bb0 + remainder*0x12d8`，remainder来自序号模1／2／3的分支；**这不是已经证明的4／16位移轨迹表**。这里 `P+0x1e8 == C+0x208`。

`0x8078c8` 的确定消费如下：

```text
008078e2  d7f80c90  ldr.w sb, [r7, #0xc]   // 第6实参 total
008078e6  0af073fa  bl    #0x811dd0
008078ea  28b1      cbz   r0, #0x8078f8
008078ec  d4f8e801  ldr.w r0, [r4, #0x1e8] // P.current
008078f0  0130      adds  r0, #1
008078f2  4845      cmp   r0, sb
008078f4  03d1      bne   #0x8078fe          // 条件不符则返回
```

该判断还受 `context+0x60`、模式谓词`0x811dd0`和`context+0x62`控制。满足分支时进入 `0x807916`，部分分支把传入的第4实参左移1交给 `0x73f32a`。后者转成调用 `0x25d670(1,4,0x3ffff,2*value)`。**`C+0x7c0` 的值尚未命名，`0x25d670` 是这条旁路未展开的确切软件边界；不能把它认成 XY／半像素 phase，或认成曝光许可。** 第5实参 current在本次展开的`0x8078c8`自身没有另外读栈使用；当前序号的实际比较来自`P+0x1e8`。

在本次完整展开的 `0x7fdff4/0x8078c8/0x807916` 中没有见到“total==4／total==16选择不同XY表”的分支。**这只是这些函数的局部结论**：total=4和16会在不同序号满足末帧条件；它不等于两种物理轨迹已经恢复，也不证明下游其它模块没有轨迹。

## 5. `0x7fdff4` 的两字节尾消息与确切队列边界

原函数另取 `Q=*(u32*)0x00c97100`，原表值为`0x01b18ce4`。它将 `u8 P[0x1e8]` 和 `u8 P[0x9a8]` 写入 `Q+0x1b9/+0x1ba`，然后尾调：

```text
7bc9ca(0x10011, 1, 2, Q+0x1b9)
```

**尾消息的这两字节本身不含total，也不是两个有符号XY坐标的已识别协议。** total已经在上节另一调用里实际消费，不能因为尾消息没有total就把它丢掉。

`0x7bc9ca` 命中原范围表`0xc968dc`的 `[0x10000,0x18001)` 一行，原行首`u16=0x02a6`、下一`i16=0`。它把请求标识与`arg1`打成u32，并复制指定payload，再向通用队列提交：

| 消息块偏移 | 这一调用实际值／内容 |
|---|---|
| `u16 +0` | `2` |
| `u16 +2` | `0x02a6`，来自原范围表；语义未命名 |
| `i32 +4` | `0`，来自同一表；语义未命名 |
| `u32 +8` | `6`（4字节内部头 + 2字节payload） |
| `+0x10/+0x14` | `0xb38284` 返回的两个word，语义未进一步证明 |
| `u32 +0x18` | `(0x10011<<8)|1 = 0x01001101`，原LE字节`01 11 00 01` |
| `u8 +0x1c/+0x1d` | `u8 P[0x1e8]`、`u8 P[0x9a8]` |
| 提交 | `0xb36768(msg,0x008f013a)`写消息分配元数据，`0x507118(0x008f013a,msg)`提交 |

`0x507118` 是共享的消息链表／通知实现：查对象、将消息节点插入链表、调用`0xb363d6`通知；另保留了一个可选间接转接分支。该函数正常入队返回0只是软件排队结果，没有位置误差／稳定阈值输入。

同一目的 `0x008f013a` 也被 `0x15076c` 一带的格式化文本消息使用，原格式串`0x1507ec`为`%4X %s %s`；本轮保留同队列候选引用和此局部正证。这支持**该目的承载共享文本／事件记录**，不足以给它取外部BIS控制器名称。接收任务与`0x01001101`的消费端没有闭合；也不能仅凭共有队列证明任何内部消息绝不会被转接。

原函数的其它旁路也保留了边界：`0x7ce000 → 0xa31682 → 0xa2c598`，以及`0x7c8098`内的条件参数复制；本轮未从它们恢复出执行器XY、回报或曝光授权，没有把这些调用省略后声称所有下游已穷尽。

## 6. 最终判定与未闭合边界

| 问题 | 本轮结果 |
|---|---|
| `0x015d5e88/89`是否有读者 | **有**：`0x2e5d4e/5c`；副本`P+0x274/+0x275`进入参数计算 |
| `C+0x5ae4`主初始化来源 | **mode0x17已闭合到 `S.u32+0x120`**；上游填充者仍缺 |
| `a70c22 → 7fdff4`是否消费total | **有**：传给`0x8078c8`作条件性末帧比较 |
| 是否区分4／16物理轨迹 | **未找到证据**；局部只见通用total条件，不得推成不支持 |
| `C+0x7c0`是否phase | 只证明作为word传递、部分分支乘2；物理含义未确定 |
| 绝对XY／半像素目标、4／16顺序表 | **未恢复** |
| 执行器到位回包／曝光许可 | **未恢复**；末帧条件和软件入队都不等于到位 |
| 是否已进入外部模块／MMIO | **未识别确证外部执行器终点**；边界为未闭合的原内部调用／消息消费端 |
| FX30物理支持／不支持 | 本轮均不足以判定；`capture_verified=false`，`actuator_settled_verified=false` |

本轮交付是“消费者与total来源推进 + 明确停止边界”，没有承诺解锁完成。后续如果继续，仅需查 `S+0x120/+0x134` 的生产者、`0x25d670` 的第4实参用途及上述尚未闭合的原下游；已有菜单、40ee表和普通IS不需要重做。

## 7. 复现、校验与失败记录

从项目根目录运行：

```bash
python3 scratch/fx30-qemu-work/pixel-shift-actuator/cp_thumb.py dump 2e5d46:2e5d62 7fdff4:7fe0b0 8078c8:807956
python3 scratch/fx30-qemu-work/pixel-shift-actuator/cp_thumb.py dump 429b98:429c48 a63752:a637d8 428604:428686 4286ea:42877a
python3 scratch/fx30-qemu-work/pixel-shift-actuator/cp_thumb.py field 274 275
python3 scratch/fx30-qemu-work/pixel-shift-actuator/cp_thumb.py mov 5ae4
python3 scratch/fx30-qemu-work/pixel-shift-actuator/cp_thumb.py xref a70c22 7fdff4 7e34e4 7e34f0
```

提取器读取固定原件并断言SHA；不会执行或修改CP。`verification.json` 记录保存汇编的原字节与有上下文的mnemonic核对、固定Xref正控制、两个Thumb入口以及原件／旧报告未变校验。`count-table-check.json` 单独记录 mode0x17 TBB/TBH 的原表值与真实目的地址；表数据不是可执行指令，保存的线性汇编中那些`movs/asrs`不参与路径判断。`artifact-sha256.json` 固定本轮证据内容。

失败也保留：

- 初版提取器名`inspect.py`遮蔽Python标准库，Capstone导入出现circular import；已重命名为`cp_thumb.py`并以干净入口重验。不是CP代码失败。
- 一次dump命令带了拆开的`7dcb b0`参数，报输入格式错误；stderr保留在`bounded-command-error.txt`，已用正确范围单独提取。
- 首次保存汇编自检将IT块里的条件指令单独解码，`movne`退化成孤立`movs`而失败；已改按保存段完整上下文核对，并保留失败说明。没有因此否定CP后端。
- 技能包相对路径`field-journal/precedent-reverse.md`和`tool-index.md`初读缺失；找到路由包precedent及可用本地工具后继续，未启动／安装IDA，未重试Kuna。

原件SHA保持本页值；`cp-ibis.md` SHA保持`8cd117babc41a3cc03271fc82d860b8d92065cdada029c8cc9aba9bddc8f6363`。验证是静态证据一致性检查，没有动态消费者／执行器／RAW测量验收。

## 8. Evidence → Finding → Path 与阶段记录

所有Finding的严重度为`n/a_re`。

| Evidence（本机source_ref；hash见清单） | Finding / 置信度 / 状态 | Path（callflow） |
|---|---|---|
| E-state：`consumer-transport.asm`、`boundary-details.asm`、`live-consumers.asm` | F1：找到RAM读者与参数计算消费者；high，静态已验证 | P1：`5e88/89 → P+274/275 → 7dcbb0`；XY仍缺 |
| E-count：`count-writer-prologue.asm`、`count-source-final.asm`、`count-table-check.json`、`count-origin.asm` | F2：mode17的total来自S+120；high，静态已验证 | P2：`S+120 → 429b98 → 1547848 → C+5ae4`；S的生产者缺 |
| E-total：`entry-paths.asm`、`count-origin.asm` | F3：total有真实末帧消费者；high，静态已验证 | P3：`a70c22 → 7fdff4 → 8078c8`；轨迹／到位／许可缺 |
| E-queue：`consumer-transport.asm`、`boundary-details.asm`、`same-queue-users.json` | F4：两字节消息进入共享记录队列；high（布局），medium（用途范围），接收端未闭合 | P4：`7fdff4 → 7bc9ca → 507118(8f013a)` |
| E-limit：`parameter-consumers.asm`、原件及旧报告SHA、`verification.json` | F5：同偏移不等于同结构；物理能力未判定；high，边界已记录 | 防止把IMX684另一基址／排队／末帧比较提升为执行器证据 |

Timeline：S0先读上一轮并建立本页 → S1核实原件、用Thumb复核两个入口 → S2找到状态实际读者及副本 → S3展开7fdff4消息与末帧消费者 → S4用户补充count重点后闭合mode17 total的原上游字段 → S5保存未展开软件边界、失败与一致性校验，在限定轮数内收束。
