# FX30 OpenGate：CP / 传感器模式与读出路径

日期：2026-11-04。`flavor = null`。范围与验收标准见 [scope.md](../../report/2026-11-04-fx30-opengate/scope.md)。本轮是原 FX30 资产的**离线只读调查**：不接真机、不启动 VM、不修改原件、runtime 或主线、不提交。参考 A7C II 报告和 verifier 的取证方法，全部地址、类名、计数和尺寸重新从 FX30 原件定位。

## 1. 结论与三层边界

**原 FX30 CP 中确有 IMX684 软件控制器、6192×4128 的原生 3:2 主帧模式，以及模式索引→descriptor→P2S 的实际数据消费路径；尚无完整有效画幅连续录像证据，不能据此宣称已实现 OpenGate。** 6192×4128 来自原模式记录，不来自规格猜测或相邻裸整数搜索。`a000/a100` 同尺寸但有 95 项 staged 命令差异，不能默认同帧率、位深或连续读出能力。固定 movie CreateCh 表的 689 项均不是 3:2，但这不证明动态路径或物理编码器绝对不支持。

| 层 | 已证 | 未证 / 后续阻塞 |
|---|---|---|
| Sensor / CP | `IMX684::C_ImagerCtrl_IMX684`、31 项模式；`a000/a100` 主帧 6192×4128；实际 SetMode、两组发送表、packet 编码与 P2S payload 写入机制 | 物理芯片型号、完整有效阵列边界、连续 full-height 帧、帧率、最终 sensor wire 命令语义 |
| ISP / 图像总线 | 原主帧记录经调用者选表，复制到 `0x160` 字节的驱动参数记录 | 原 CamCore/ISP 实际消费的 3:2 source、有效区域、canvas、stride、多平面和 backing；不是仅改输出宽高 |
| Encoder / 保存 | FX30 独立 AV 原件；有精确尺寸比较的 689 项固定 CreateCh 表，3:2 命中为 0 | 新尺寸二级配置、真实 backing、编码器消费、SPS、MPR/Fsys 写虚拟 SD、整文件独立解码 |

因此本轮交付的是**原件路径与可复核的候选来源**。`continuous_6192x4128_readout_verified`、`opengate_verified`、`recording_verified`、`capture_verified` 均保持 false。`5002` 的 **3096×2064＋两轴 2/1 原字段＋标称周期公式** 构成可实施的 3K OpenGate 研究候选，但 **full-FOV continuous 仍未证**，不作为已完成 6K 或完整画幅录像的替代成果。

## 2. 样本身份、地址域与导入锚点

以下路径均相对项目根 `20261009sony7c2/`：

| 样本 / 原来源 | SHA-256 | 地址口径 |
|---|---|---|
| `scratch/fx30-qemu-work/menu-root/cp/cpapp-b.bin` | `2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247` | 17,220,776 B；raw ARM/Thumb；CP VA = 文件偏移 + `0x108000` |
| `scratch/fx30-qemu-work/menu-root/system/av-cam.bin` | `35a17d2db0131a1c2a83f29a11722b69924ea70eae801ff69d343cecddded8a3` | 13,338,064 B；raw AArch64；AV VA = 文件偏移 + `0xffffffc001000000` |
| `scratch/fx30-qemu-work/usr/lib/appFw.so` | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` | AArch64 ELF64 DYN；与委派任务指定身份一致 |
| `scratch/fx30-qemu-work/fw/0700_part_image/dev/nflasha8` | `81e64fe613e4fbe6b11193e626530295208518389f0333175dfa6b636713e2dd` | FAT12；原 CP 来源 |
| `scratch/fx30-qemu-work/fw/0700_part_image/dev/nflasha3` | `278d5bc1e43345f94995380b86cb756c645401a7af16dc17a5e1707925934112` | FAT12；原 AV 来源 |

直接对上述 FAT 分区用 `7z x -so` 读取同名文件并摘要，与现有 menu-root 的 CP / AV 完全一致，无需再次解包或挂载。AP 的原 `usr/lib` 与 menu-root 副本摘要也一致。

CP 基址有独立入口证据：文件开头 `ldr r1,[pc,#4]` 读取文件 `+0xc` 的 literal `0x10800c`，随后 `add r1,#4; mov pc,r1`，对应文件 `+0x10`。AV 文件首指针为 `0xffffffc001000058`，文件 `+0x58` 为匹配的 AArch64 启动代码。两域均用各自函数/表引用复核，不能混用 CP VA、AV VA 与 raw offset。

**E-imports / 等价锚点：** CP / AV 是无 ELF IAT 的 raw 固件，本轮用 RTTI、虚表、内部调用与实际 load/store 指令作为等价锚点，不从“无导入表”推导功能否定。AP 的 `readelf -d` 已读回 16 项 NEEDED，包括 `libInfraSKD.so`、`libNetCommon.so`、`libpthread.so.0`、`libc.so.6`、`libdl.so.2`、`libstdc++.so.6`；UND 可见 `malloc`、`memcpy`、`memset`、`open`、`read` 等内存/文件 ABI。未执行任何固件。

## 3. 传感器身份与完整模式表

原字符串：

```text
CP raw 0xb07ef0: N6Camera6Imager6IMX68419C_ImagerCtrl_IMX684E
CP raw 0xb07f20: N6Camera6Imager21ImagerDrvParam_IMX684E
```

这证明的是原固件中的 **IMX684 软件控制器名**，不据此认定物理芯片零售型号。控制器字符串 VA `0xc0fef0` 被 typeinfo `0xd12064` 引用；vtable header `0xd10c44` 再引用该 typeinfo，实际函数指针起点是 `0xd10c4c`。参数类相应为 typeinfo `0xd120a0` / vtable header `0xd12070`。传感器构造函数 `0x8e7806` 在 `0x8e7816..0x8e7820` 写入同一控制器 vtable，在 `0x8e78b6` 传 count `0x1f`，并传入模式 ID、原几何表及运行期记录指针，排除了仅命中闲置字符串的解释。

- 模式 ID：CP VA `0xd10d68`，31 个 u32。
- 主帧几何：CP VA `0xe0278a`，31 项，步长 `0x26`；记录 `+8` / `+0x1a` 为宽 / 高。
- 参数对象构造 `0x8e92bc` 将原主帧表存入对象 `+0x34`。
- 驱动参数构造 `0x354204` 取该指针，`0x354266` 用 index×`0x26` 选记录；`0x8e98b4` 将完整 `0x26` 字节复制至子结构 `+0x28`。子结构位于整条 `0x160` 驱动记录 `+0x24`，所以最终宽 / 高为整记录 `+0x54` / `+0x66`。这与参考机型的记录步长不能混用。

| index | mode | 原主帧 | patch 列 | staged command `0001` |
|---:|---:|---:|---:|---:|
| 0 | `07e0` | 3840×2160 | 0 | `11` |
| 1 | `07e2` | 3840×2160 | 0 | `11` |
| 2 | `0820` | 5952×3348 | 1 | `0f` |
| 3 | `0830` | 5612×3156 | 2 | `0f` |
| 4 | `0880` | 5952×3348 | 1 | `0f` |
| 5 | `0890` | 5952×3348 | 1 | `0f` |
| 6 | `08c0` | 5952×3348 | 1 | `0f` |
| 7 | `08d0` | 5952×3348 | 1 | `0f` |
| 8 | `0aa0` | 1388×780 | 3 | `13` |
| 9 | `0ae0` | 1984×1116 | 4 | `12` |
| 10 | `0b20` | 1984×1116 | 4 | `12` |
| 11 | `0bc0` | 1984×1116 | 4 | `12` |
| 12 | `2820` | 4648×2616 | 8 | `0f` |
| 13 | `2830` | 4648×2616 | 8 | `0f` |
| 14 | `28c0` | 4648×2616 | 8 | `0f` |
| 15 | `28d0` | 4648×2616 | 8 | `0f` |
| 16 | `05c0` | 5952×3140 | 9 | `0f` |
| 17 | `05d0` | 5952×3140 | 9 | `0f` |
| 18 | `5000` | 2064×686 | 5 | `08` |
| 19 | `5002` | **3096×2064** | 6 | `04` |
| 20 | `5020` | 2064×1374 | 7 | `05` |
| 21 | `5200` | 2064×686 | 5 | `08` |
| 22 | `5220` | 2064×1374 | 7 | `05` |
| 23 | `5400` | 2064×686 | 5 | `08` |
| 24 | `8000` | 1024×682 | 10 | `03` |
| 25 | `a000` | **6192×4128** | 11 | `01` |
| 26 | `a100` | **6192×4128** | 12 | `02` |
| 27 | `c000` | 2064×686 | 5 | `08` |
| 28 | `c100` | 2064×686 | 5 | `08` |
| 29 | `e000` | 3122×688 | 13 | `0b` |
| 30 | `e010` | 3840×2160 | 0 | `11` |

末列是十六进制；尺寸是十进制。`a000/a100` 的主帧记录分别位于 VA `0xe02b40/0xe02b66`，raw `0xcfab40/0xcfab66`；其 6192:4128 精确为 3:2。它们是这张表中最大的 3:2 主帧；**最大表项仍不等于已经确认物理完整有效像素边界**。

## 4. SetMode → descriptor → P2S：已闭合的内容路径

```text
C_Imager::SetModeAsync @ 0x8e5abc
  → 所选控制器 vtable +0x20 = 0x8e8a4e
  → vtable +0xf4 = 0x352c24（async 标志 r2=1）
  → 0x8e99e6：原 mode ID → 31 项表中的 index；不存在返回 0xff
  → 控制器 vtable +0xf8 = 0x8e8218
  → mode_columns[index] → 154 项 patch 写入 descriptor.data

后续读出提交路径（vtable +0x40 = 0x35388c）
  → 0x8e80d8 消费两组实际 descriptor 指针
  → 0x8e829e → 0x8e857c 编码 command / data
  → 0x8e7442 → 0x3525ec → 0x8e76ba
  → payload 写往 P2S MMIO 0xf4800340 起
```

`0x352c24` 还检查初始化状态 `controller+0x6f3`；未初始化时直接返回 0。故即使今后执行这一接口，**零返回值也不能单独证明切模或读出成功**。

| 原结构 | CP VA | raw offset | 布局 / 边界 |
|---|---:|---:|---|
| 主发送表 | `0x1038904` | `0xf30904` | 261 个 descriptor 指针，末尾 null |
| 后续发送表 | `0x10388f0` | `0xf308f0` | 4 个指针，末尾 null；command 为 `0005/0459/0515/0601` |
| patch 表 | `0x1038d1c` | `0xf30d1c` | 154 项，步长 `0x14`；u32 指向 descriptor 的 data 字节，后跟 16 列 u8，末尾 null |
| index→列 | `0x1039938` | `0xf31938` | 31 个 u32；实际使用 0..13 共 14 列 |
| descriptor 数据范围 | `0x1123de8..0x112420c` | `0x101bde8..0x101c20c` | 每项 `{u16 command,u8 data,u8 extra}`；末端不包含在范围内 |

原 `0x3539bc..0x3539ea` **先**发 261 项主表、等待，再发 4 项后续表。主表里 command `0002` 出现两次，descriptor VA 分别是 `0x1123dec` / `0x1124208`；检查器以 descriptor 地址保留两项，不能按 command 简单去重。`0005/0515/0601` 三个 patch 目标属于后续表，漏掉后续表会错误拒绝合法原指针或漏算模式变化。

`0x8e80d8` 的正常分支实际从 descriptor `+0` 读 u16 command、`+2` 读数据，并交序列化；debug override 分支 `0x8e8248` 另有按 command/index 覆盖。`0x8e857c` 实际写地址高字节、低字节和 data，不是空 ACK。`0x8e76ba` 读取同一 packet buffer，逐 u32 写到 `0xf4800340` 起，并有长度上界检查。因此证明的是**原代码能够按模式改变下级发送内容**，不是只改 ISP 的显示宽高。

| 对照 | 全部 staged 变化数 | 低号命令的变化 |
|---|---:|---|
| `0880` 5952×3348 → `a000` 6192×4128 | 109 | `0001:0f→01; 0005:05→00; 0006:e7→00; 0007:01→00; 0008:90→00; 0009:06→00; 000e:09→00; 0010:22→00; 0019:29→2f` |
| `a000` → `a100`，同为 6192×4128 | 95 | `0001:01→02; 0019:2f→30`，另有 93 项 |
| `5002` 3096×2064 → `a000` 6192×4128 | 108 | `0001:04→01; 0016:03→02; 0019:5f→2f; 001a:01→00; 0023:03→02; 0028:02→05` |

完整差异由检查脚本输出。这些 descriptor VA 不是 CMOS 物理寄存器地址；P2S MMIO 是控制器窗口。命令号的物理含义仍未知，不将 `0006..0009` 命名成宽高，不从 staged 字节伪造最终 sensor 包。曝光、读出、模式转换、trigger 及 debug 路径会继续覆盖 descriptor，检查器明确不包含这些运行期覆盖。

## 5. 连续读出与 ISP：明确的停止点

原 `C_Imager::SetRead` 在 `0x8e5b8e`：错误分支引用其完整签名，正常分支调用控制器 vtable `+0x38 = 0x3532e8`。最终 descriptor 发送在另一个 `+0x40 = 0x35388c` 方法中；`0x8e5cc2` 的提交分支实际取该槽。**SetMode、SetRead、发送提交是不同步骤**，本报告没有把模式写值等同于连续采样。

原代码也确实按模式分组：`0x8e6a94` 比较 mode 是否 `>=0xa000`；`0x8e6ab6` 检查 `<0x4000` 的非零组；`0x8e6b4a` 检查 `0x5000` 族。`a000/a100`、`5002` 与常见 `08xx` 不能在只更换 mode ID 后就假设拥有相同读出调度。上述数值分类有原指令证据，尚未将每组等同于某个精确 movie/still 调度契约。

### 5.1 `5002` 的可实施坐标：3K 采样与标称时序

除 3096×2064 恰好是 6192×4128 两轴二分以外，原 CS 表还提供独立线索：`5002` 的 28 B 原记录位于 VA `0xd11264`，`+4/+5` 均为 2；`a000/a100` 同字段均为 1。原构造器 `0x354df8` 把源 `+4` 复制至驱动记录 `+4`、常数 1 写 `+5`，把源 `+5` 复制至驱动记录 `+6`、常数 1 写 `+7`，形成两对原字段 `2/1,2/1`，全尺寸模式为 `1/1,1/1`。因此 **两轴二分采样、保留全尺寸视场的候选解释**有参数一致性支持，不只依赖尺寸巧合；但这些字段的物理跳样/合并方式、边缘窗口及实际 full FOV 尚无连续帧确认。

周期算术也已从原 `0x8e991a` 闭合至字段，不需要猜寄存器补丁。函数使用 timing 记录 `+0` 的 u32 `H`、`+8` 的 signed u8 `s`、`+9` 的 u8 `d`、`+0xa` 的 u8 `n`，及 clock 对象 `+2` 的 u16 `C`：

```text
若 d != 0 且 n != 0：
  L = [n×(H+s)/C + (d-n)×H/C] / d
    = (H + s×n/d) / C
否则：
  L = H/C
```

源 clock pair 在 VA `0xe02786`，`C` 位于 `0xe02788`，值 72。两个 timing bank 的 `5002` 记录分别在 VA `0xd116f0` / `0xd119d8`，每项 24 B，两半 12 B 相同；记录 `+4` 为 u32 `V`。将原字段送入上述公式，`L×V` 的精确 host 结果是：

| bank | H | V（`+4`） | s / d / n | L | L×V | **若单位是 µs**的频率 |
|---|---:|---:|---|---|---|---|
| 0 | 326 | 3680 | 1 / 46 / 19 | `5005/1104` | `50050/3` | `60000/1001 ≈ 59.94` |
| 1 | 326 | 4416 | 1 / 23 / 2 | `625/138` | `20000` | `50` |

这证明了**原表的标称时序关系**，支持优先调查 `5002` 的预览/连续读出候选。物理时间单位、bank 的运行期选择、frame-period 全部消费者、SetRead 调度与最终曝光/读出覆盖尚未一起闭合，因此不能写成“原 CP 已运行 3K59.94p/50p”，也不能保证持续帧。原 `0x8e991a` 经原 EC / LC 构造器消费；本轮工具只是精确重建此标称算术，未把 host Fraction 运算冒充 CP 执行。

检查器的 `candidate_5002` 输出两轴原字段、两个 timing bank 的字段/分数、以及 **261＋4 项完整 staged command 序列**（含 descriptor 地址、重复 command 和 data）。这已经是可直接复核的只读命令重建成果；未含运行期曝光覆盖、packetization 或写回。`continuous_preview_or_movie_verified=false` 与 `full_fov_physical_semantics_verified=false` 显式保留。

### 5.2 连续内容仍需验收

本轮没有 CP 指令运行、VSync / CMOS DMA、连续帧或实际 ISP buffer。主帧进入驱动参数的静态关系不证明 ISP 已保留顶部/底部视场，更不证明填充行、光学黑区与有效阵列边界。完整画幅验收仍需带时变特征的真实虚拟 CMOS 场景，核对四边内容和多帧时间序列；16:9 拉伸、补边、静态图、仅输出 3:2 metadata 都不满足 scope。

## 6. 编码侧的有界否定证据

FX30 AV 的日志 `[ENCHANDLER]found CreateCh Table` 指向原调用者 raw `0x21d3ac`，其调用 raw `0x224490` 进行匹配；本轮从 FX30 的日志交叉引用独立定位，未套用参考机型偏移。

- 表 raw `0x392758`，步长 `0x90`，循环上界 `0x2b1 = 689`。
- 原匹配器 `0x224630/0x224640` 取 row `+0x7e/+0x80` 的 u16 picture 宽/高，分别与输入 `+8/+0xa` **精确比较**。
- row stream 值经原 `0x27bbc4` 与指针表 raw `0x3303d0` 还原为名字：`XAVCS_MP4` 123 项、`XAVCS_MP4_I` 60 项、`HEVC_MP4` 222 项、`XAVC_PROXY_AVC` 150 项、`XAVC_PROXY_HEVC` 36 项、`STREAMING_AVC_BSF` 40 项、`STREAMING_HEVC_BSF` 58 项。
- 完整 689 项中，非零宽高满足 `2W=3H` 的固定 row **0 项**，也无 6192×4128 / 3096×2064。
- 表中同时有 5760×3240 与 7680×4320；共享 firmware 表的存在不能证明 FX30 选得到、配置分配成功或硬件接受。

这个负结论只覆盖该**固定 movie/proxy/streaming 表**。动态传参、HEIF/still 旁路、二级配置与硬件上限没有在此推成“全部不可能”。即使新增固定行也仍须验证二级 config、DMM / source backing、输入布局和真实编码消费。相关主线独立调查见 [编码与缓冲报告](opengate-codec-binary.md)。

## 7. 可复核工具、范围哈希与验证

交付工具：[inspect-fx30-sensor.py](../../tools/inspect-fx30-sensor.py)。仅以 `rb` / `read_bytes` 读取原件，JSON 写 stdout；原件 SHA 不匹配即非零失败，不执行、不解包、不修改固件。依赖本机 Python 3 与现有 Capstone；无需 Kuna、QEMU、设备或网络即可复核主要结论。

从项目根执行：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B final/fx30-qemu/tools/inspect-fx30-sensor.py --self-test
PYTHONDONTWRITEBYTECODE=1 python3 -B final/fx30-qemu/tools/inspect-fx30-sensor.py \
  --work scratch/fx30-qemu-work

# 对原分区内文件再次独立核对来源；这两个命令只向 stdout 输出。
set -o pipefail
7z x -so scratch/fx30-qemu-work/fw/0700_part_image/dev/nflasha8 cpapp-b.bin | sha256sum
7z x -so scratch/fx30-qemu-work/fw/0700_part_image/dev/nflasha3 av-cam.bin | sha256sum
```

检查器输出原件摘要、完整 31 项主帧表、CS/timing 原字节、全部 staged 差异、`5002` 完整两组命令与标称周期、29 条关键指令逐项比对、29 个原始范围 SHA-256、完整固定编码几何计数及未验标志。下列范围均为 **raw 文件偏移＋长度**，末端不包含在内；完整范围表可由脚本重算：

| 文件 / 范围 | raw offset | 长度 | SHA-256 |
|---|---:|---:|---|
| CP RTTI | `0xb07ef0` | `0x56` | `6c14ee4f65750cf9024add187ca6086699b676c1ba28445104cf416aa8f1f134` |
| CP 控制器 vtable / modes | `0xc08c44` | `0x1a0` | `ae3823e2c30a24628c80505158d594ce1a285e953928315ffb8717642c23240d` |
| CP 主帧表 | `0xcfa78a` | `0x49a` | `37ea3874814fcc0434b1e04cefecc94539e76b77bceed420fac9f7e56880afeb` |
| CP 主发送表含 null | `0xf30904` | `0x418` | `4941737186fe41d1ff0f0480ebd12df4ea42131cd5df62bd209f3d6241fcbf81` |
| CP 后续表含 null | `0xf308f0` | `0x14` | `6dbab2e47ddcac8ee335fc37dfb0ecb97b2e238e5b4542861ef359b8a2de5f94` |
| CP patch 表含 null | `0xf30d1c` | `0xc0c` | `1939289581d28c14cddf35f7b9ce8993d610a65d7d83a8a00425074241f79016` |
| CP mode 列表 | `0xf31938` | `0x7c` | `3de1fa9404e163d7ee95b31f07b61ad18cfbc737b3c4ad2d53a9653ecb392d4f` |
| CP 初始 descriptor | `0x101bde8` | `0x424` | `e7fcbc9496db5f0b152ca54944916b9e2dec00ad0ce529dee63afdf6930cb632` |
| CP patcher | `0x7e0218` | `0x30` | `71f67b1bef01d54f7e4a17e828e52c6af41d222867317c452ee82f56858e2a1e` |
| CP P2S payload writer | `0x7df6ba` | `0x2a` | `a3b750b489f303f064d5d9dae87597767ec229e821c1192c6c68f72eab9154d0` |
| CP CS 采样字段复制 | `0x24cdf8` | `0x6c` | `a5eccf878a4649a6635ff767dc9a6d1f19d216a5063c4581197e77f093758451` |
| CP 分数周期公式 | `0x7e191a` | `0x78` | `7d8e437a0745bedd1d76d79567fb7cbbd19618b9687d41cee95325ad6da6496a` |
| CP 第二 timing bank | `0xc09810` | `0x2e8` | `81c0770805df1f6f53d9029fc7e7edfc720a4f37ce74fe10a277c9b52c89bd5a` |
| CP 原 clock pair | `0xcfa786` | `0x4` | `b859788a9dbba644077e97e2f3ed4bbe38964b502c70cc0cf3d48c5aa9ec7377` |
| AV CreateCh matcher | `0x224490` | `0x270` | `b6b394a1e929c72a6fb6473385da8454fa9b6ecf7855fbfbdb521a4b5feb1e66` |
| AV 689 项表 | `0x392758` | `0x18390` | `0c507ed05a0ae8529c83f58f733d9dda5881ce0ac790a2bdfc2ee32160c99bd7` |

验证结果：10 项 host self-check（边界、指针终止、重复 descriptor 保留、不修改 baseline、分数/非分数周期）通过；原件完整检查通过，29 条指令与 29 个范围均读回；三组模式差异分别为 109 / 95 / 108 项。主 CP / AV 运行前后摘要不变。未知样本摘要拒绝测试非零退出。最终私有 JSON 为 `scratch/fx30-qemu-work/opengate-sensor/evidence.json`，SHA-256 `464812e7534f0e6c35a1b5e8e120db5995a162dfca7df346d232c0bd401a8717`；检查器 SHA-256 `b6344c312856915de1f693133595806ca010ae8a9dae6bcfb8ac7f327e407157`。未运行 VM、真机、编码或媒体验收，也未对无关代码运行全量构建/测试。

失败保全：第一版 host 检查曾以 `inspection failed: duplicate descriptor command` 非零退出；实际原因是原 command `0002` 的重复 descriptor，加上有三个 patch 目标位于第二组发送表。现已保留指针身份和两表顺序，而非删除这个原固件事实。新增 timing self-check 还曾在非分数分支检测出 Python `0/clock` 导致 Fraction 被提升成 float 的断言失败；现统一使用 `Fraction(0)`，保留精确周期并通过回归。Kuna 1.892 对若干 raw Thumb 函数（如 `0x8e8870`、`0x8e8542`）生成 `Control flow encountered bad instruction data` 或跨函数内容；这些失败未作为结论依据，改用 Capstone 原指令。生成文本和本轮 JSON 收据留在私有 `scratch/fx30-qemu-work/opengate-sensor/`，不混入公开固件包。`r2/rabin2`、`mdir` 不可用；7z/Capstone 路径可用。技能相对引用的 tool-index 缺失，precedent 从已有 `reverse-skill-router/field-journal/precedent-reverse.md` 读回。

## 8. Evidence → Finding → Path 与交接

| E-id | source_ref | repro_command | content_hash |
|---|---|---|---|
| E1 | CP/AV/AP 原件及 FAT 来源 | §7 命令 / `readelf -h/-d/--dyn-syms` | §2 全文件 SHA |
| E2 | RTTI、typeinfo、构造器、31 modes、主帧拷贝 | `inspect-fx30-sensor.py` 的 modes / instruction_checks / range_sha256 | §7 对应范围 SHA |
| E3 | SetMode、两组指针表、patch、序列化、P2S load/store | 同一检查器；关键函数原始 Thumb 解码 | §7 / 完整 JSON 中 CP 范围 SHA |
| E4 | CS/timing 记录、模式分类及 SetRead / 提交分支 | 检查器 raw_cs_record/raw_timing_pair/candidate_5002；本文 VA 对应原字节 | CP 全文件 SHA；29 个范围内含两 bank、采样复制与周期公式 |
| E5 | AV CreateCh 精确匹配器、689 行与原 stream name getter | 检查器 av_fixed_createch_table / av instruction_checks | AV matcher/table 范围 SHA |

| F-id | severity | finding | evidence_ids | confidence / status | location |
|---|---|---|---|---|---|
| F1 | n/a_re | FX30 原软件控制器为 IMX684 | E1/E2 | high / 静态确认 | CP RTTI / 构造器 |
| F2 | n/a_re | 原 `a000/a100` 主帧为 6192×4128 | E2 | high / 静态确认，连续/有效边界未知 | `e02b40/e02b66` |
| F3 | n/a_re | 模式实际改变下级 descriptor 发送内容 | E3 | high / 静态机制确认，无执行 | `352c24→8e8218→8e80d8→8e76ba` |
| F4 | n/a_re | 同尺寸不代表相同读出/速率；完整连续 OpenGate 未证 | E2/E3/E4 | high / 边界明确，能力未知 | 两模式 95 项差异、模式分组、SetRead/提交 |
| F5 | n/a_re | 已查 689 项固定编码表无 3:2；硬件/动态路径未知 | E5 | high / 有界否定 | AV raw `392758` / `224490` |
| F6 | n/a_re | `5002` 为有两轴 2/1 字段和标称时序支持的 3K 候选；full-FOV continuous 未证 | E2/E3/E4 | high / 静态候选，连续内容未知 | `d11264/d116f0/d119d8/8e991a` |

- **P1 / callflow：** 原 FAT 来源→原 CP→RTTI/typeinfo/vtable→构造器 count / mode 指针→原主帧→驱动参数；停止于实际 ISP source / 数据帧（F1/F2）。
- **P2 / callflow：** SetModeAsync→mode ID 查表→列→154 patch→两组 descriptor→packet→P2S；停止于最终运行期包、sensor 命令语义与持续 CMOS 帧（F3/F4）。
- **P3 / solve：** 以原 `a000/a100` 为完整尺寸候选来源，补齐连续调度/有效区→同步 ISP/source/backing→原 movie 编码/保存→读回独立解码；这条验收路径尚未执行（F2/F4/F5）。

Timeline：先固定原件身份并找到 IMX684 原类→从构造器而非尺寸扫描恢复 31 模式→在前期落盘已证/未知→闭合 patch 与 P2S→记录重复 command/第二发送表及首次检查失败→重构检查器保留原顺序→独立核对 AV 固定表→完成 host 检查及证据报告。

交给主线的最小动作：可优先以 `5002` 的完整 staged 命令和原 sampling / timing 坐标验证 3K full-height 内容，再补齐原连续调度、曝光覆盖与 ISP/source/backing。`5002` **尚未证 full-FOV continuous**，不能替代用户的完整有效画幅目标，也不提升为已完成 6K；保持两个分辨率目标的证据状态独立。不能只把某个 `08xx` 的 ISP 高度从 3348 改成 4128，也不能只改 CreateCh picture 尺寸后报告 OpenGate 成功。本轮所有改动仅新增本报告和只读工具，保留同目录其他代理/主线的既有变更。按主线最新收敛要求，本轮不再扩大 SetRead 未知硬件命令调查，不生成猜测寄存器 patch。
