# FX30 Open Gate：CP 实验镜像的容器与加载约束

本报告是只读、有界核对，服务于主线 **CP 实际 mode selector 的独立派生实验**。本轮只新增本文；未连接真机、未启动 VM、未执行 CP、未修改原件、未制作更新包或提交代码，也未重复 sensor／全 31 mode 调查。`flavor=null`；scope、证据和 timeline 均内嵌于本文。路径除特别注明外相对研究工作区根目录；`scratch/` 为本机私有研究产物，不随公开仓库分发。

**结论：在独立副本中保持 17,220,776 B、固定基址和原有段描述，做有字节白名单的原位替换，可以静态复核，也符合现有局部 CPU 工具的等长输入约束。这不证明真实启动器接受、可刷写或硬件拍摄成立。** 原 CP 有实际使用的启动／段描述头，但本轮没有确认一个覆盖整个 raw CP 的自校验字段或验证函数；包级 CRC／加密尾部、NOR 加载元数据与真实启动认证必须分别讨论。append 没有已证明的加载／执行契约，不能由 FAT 余量或文件尾的零字节推导可用空间。

## 1. 固定原件与证据身份

| 对象 | 实际核对结果 | 证据 |
| --- | --- | --- |
| `scratch/fx30-qemu-work/menu-root/cp/cpapp-b.bin` | 17,220,776 B = `0x106c4a8`；SHA-256 `2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247` | E-CP |
| `scratch/fx30-qemu-work/fw/0700_part_image/dev/nflasha8` | 24,031,232 B = `0x016eb000`；SHA-256 `81e64fe613e4fbe6b11193e626530295208518389f0333175dfa6b636713e2dd`；CRC32 `1d277506` | E-PART |
| FAT 内 `/cpapp-b.bin` | 本轮直接由原 `nflasha8` 在内存读出，长度、SHA-256、全部字节与上列 CP 相同 | E-PART → E-CP |
| `final/fx30-qemu/BODYDATA.DAT` | 906,619,304 B；SHA-256 `33f287f322990b20796cafcd968d130fac04228f5b620b823f407b09a02428f9` | E-DAT |
| `fw/0750_nor_loader/loader_nor.tar`，下文 `fw/` 均指 `scratch/fx30-qemu-work/fw/` | SHA-256 `1edaab7c63196e84a941f5f2ad9595705e20d3e934735d9bcb20279b57f86d8a` | E-NOR |
| 上述 tar 内 `loader_nor.bin` | 94,176 B；SHA-256 `5887ce4e6ca5fe1acdf6b675457f70e9798c61686f1d62c95190158855c96b22`；配置 load `0xfe049000` | E-NOR |

原 CP 是 **raw A32／Thumb 混合镜像**，不是 ELF、不是 AP Linux kernel。`CP_VA = file_offset + 0x108000`；不能把 ELF 的节追加、动态重定位、AP 内核签名检查直接移植到此文件。raw 无标准 import/export 表，本文使用实际启动器、头字段读取和跳转作为等价锚点。AP `pci_ep_cp.ko` 的 imports／relocations 另在 §4 核对。

## 2. 原包层：已确认的是哪些校验

### DAT 与 FDAT

本轮用现有 vendored `fwtool-sdk/fwtool/sony/dat.py`、`fdat.py` 只读原包，直接确认：

| 层 | 字段／函数 | 本轮结果与边界 |
| --- | --- | --- |
| DAT | magic `89 55 46 55 0d 0a 1a 0a`；`readChunks()` | `DATV` 4 B、`PROV` 4 B、`UDID` 92 B、`FDAT` 906,619,152 B、`DEND` 4 B |
| DAT CRC | `readDat()` → `_calcCrc()` | DEND `0x4ee4e136`，本轮全范围重算通过；这是 CRC32，不是公钥签名 |
| FDAT 加密 | `decryptFdat()` → `AesCbcCrypter` | 识别 `CXD90057_k8`；parser 从尾部排除 `0x110` B，前 `0x10` B 用作 IV，余 `0x100` B 不参与其解密 |
| FDAT 尾部 | 原包 FDAT 尾部 `0x10 + 0x100` B | 确认存在；后 `0x100` B SHA-256 `3f782861ce552c3d457611460b941affa5891b1de18922f727712d6744140ca1`。本文未验证其密码学类型、公钥、签名覆盖区或 updater 验签调用链，不能把“解密成功”称为“签名通过” |
| 解密 FDAT 头 | `FdatHeader`、`readFdat()` | magic `UDTRFIRM`、version `0100`、mode `U`、LUW `N`；model `0x11030082`、region `0`、version `6.01`、非 accessory |
| FDAT 头 CRC | `_calcCrc()` 覆盖 `[12, FdatHeader.size)` | 原头 `checksum=1924038608`；本轮读入头的内存快照后重算通过；不覆盖整个 CP 或整个 firmware tar |
| FDAT payload 定位 | `firmwareOffset`／`firmwareSize` | `1253888`／`901823488`；`numFileSystems=2`。这两个 offset/size 属于包容器，不是 CP 内部布局 |

该 parser 的 `AesCbcCrypter.encrypt()` 明确报 `Encryption not supported`。这只表明现有导入工具没有这条写包能力，不能推导“任何 CP 字节实验都不可能”，也不能推导有能力生成可被设备接受的包。

### 分区 checksum 与容量

`fw/0701_part_image_sum/part_image.sum` 的 CP 分区条目原文为：

```text
0,1d277506,016eb000,000001a4,00000000,000003e8,root,root,-1,-1,dev/nflasha8,
```

本轮将原分区长度与 CRC32 对照后相等。该条目校验的是**整个 FAT 分区镜像**，不是一个单独 `cpapp-b.bin` 的 raw header。即使文件等长，只要内容改变，分区 CRC 也通常改变；包内既有 CRC／签名尾部不能自动继承为派生文件的认证证据。CRC 数值偶合也不代表内容认证。

`fw/0100_config/mount.conf` 写 `/dev/nflasha8 /cp vfat 67108864 16384`，`fw/0300_partconf/partinf.conf` 亦标 CP Data 为 64 MiB。必须区分**目标分区配置 64 MiB**、**此次包中的 FAT image 24,031,232 B**、**raw CP 文件 17,220,776 B**；任何一项都不是 CP 可执行内存上限或 append 许可。

## 3. raw CP 启动／段描述头：确证字段与未确证自校验

### 入口和头的实际消费者

首四个 little-endian word 为：

```text
file+0x00  e59f1004  ldr r1, [pc, #4]
file+0x04  e2811004  add r1, r1, #4
file+0x08  e1a0f001  mov pc, r1
file+0x0c  0010800c  地址字面量
```

因此开头三条是 A32 启动指令，`+0x0c` 不是已证实的 checksum。启动继续到 `0x108010`；不能因为主体 selector 为 Thumb 就把 raw 文件入口也设为 Thumb。

本轮用 Capstone 独立读原字节确认下列 **CP VA**：

| 位置 | 原字节对应行为 | 能证明什么 |
| --- | --- | --- |
| `0x108398` | 启动／映射设置函数入口，分析名，未恢复 Sony 符号 | 此函数确实消费下列头，而非只靠猜结构 |
| `0x1083a8..0x1083bc` | `r1=0x128000`、`r2=0x17c`、`r0=0x108da0`，调用 `0x108a04` 的内存复制逻辑 | 文件 `+0x20000` 的 `0x17c` B 头被复制到启动工作区 |
| `0x1083c0` | 从复制头 `+0x16c` 读 `0x128000` | 头的默认物理基址字段被实际使用 |
| `0x1084bc..0x108520` | 逐项读 `+0x124..+0x150`，调用映射函数 `0x108768`，传入相对源地址、长度、VA 与属性 | 下表各段的映射依据；属性传值依次为 `0xf/0xd/0xc/0xc`，本文不将其擅自命名成物理 MPU/MMU ABI |
| `0x108524..0x108530` | 对 `base + header[+0x148]` 调 `0x108c54`，长度 `0x418`；后者转入填零逻辑 | 至少 BSS 起始处的一段有启动期写入，零字节并非天然 code cave |
| `0x1086dc`／`0x108740` | 分别读头 `+0x170`／`+0x178`，其原值为 `0x100e000`／`4` | 字段有消费者；本文未确定其完整语义，不能命名为 checksum／文件总长 |
| `0x10874c` | 调 `0x1089e0`，该目标当前原指令为 `bx lr` | 这个具体 hook 为 no-op；不能推广为整个启动链没有认证 |
| `0x108758..0x10875c` | 读复制头首 word，经 `blx r0` 跳转 | runtime entry=`0x5bc318`，对应 file `+0x4b4318`；目标首指令读 MPIDR，仍为 A32 |

### 头内四组段描述

`header_va=0x128000`，`header_file=0x20000`。表中三元组为 `{relative_offset, size, virtual_address}`，均由上述原指令读回；前 3 段落在原文件内，第 4 段覆盖运行时内存并越过文件末尾。

| 头内偏移 | relative_offset | size | VA | 按默认基址对应 file 范围 |
| --- | --- | --- | --- | --- |
| `+0x124` | `0` | `0xa51860` | `0x128000` | `[0x20000, 0xa71860)` |
| `+0x130` | `0xa52000` | `0x43a920` | `0xb7a000` | `[0xa72000, 0xeac920)` |
| `+0x13c` | `0xe8d000` | `0x17f4a8` | `0xfb5000` | `[0xead000, 0x102c4a8)` |
| `+0x148` | `0x100e000` | `0x546e74` | `0x1136000` | 对应 offset `[0x102e000, 0x1574e74)`，后部没有文件数据；运行时／BSS 范围 |

**文件尾的具体陷阱：** 原文件最后 `0x40000` B（从 `+0x102c4a8` 至 `+0x106c4a8`）本轮逐字节检查全为零。其末尾地址 `0x11744a8` 已处在第 4 段的运行时范围内；在 EOF 后直接 append，对应的线性地址仍落在这个运行时段内。仅保留原指针或看见零填充，不足以证明新增指令不会与 BSS／运行时状态冲突。

### 自校验的严格结论

本轮**没有确认 raw CP 的完整性校验字段、覆盖区或全镜像校验函数**，也没有通过修改实验排除这类检查。不能写“CP 无签名／无自校验”，同样不能写“CP 已证实必须修某 checksum”。

字符串 `Check-sum : %s` 位于 file `+0x42d504`，对应的函数 `0x5354d4` 是将调用者指向的前 `0x7f` 字节求和，再把负和低字节与第 `0x7f` 字节比较的 128 B block checker；邻近是 HDMI PHY／header 调试输出。这不足以证明它校验 raw CP 镜像。另有 `LIF: [BL]HEADER_NG`／`CHECKSUM_NG` 字符串，本轮未闭合其调用链及输入对象，故不将其算作 raw CP 自校验。对“checksum”全文命中必须先确认被校验对象。

## 4. 原 rootfs、kmodloader 与 NOR 加载责任

### 原 Linux init 能确认到的边界

读取对象为 `scratch/fx30-qemu-work/rootfs/sbin/init`、`sbin/init2` 和 `sbin/initrc/*`：

1. `/sbin/init` source `insmod_drv1`、`setup_nflash`、`setup_rootfs`，再运行 `/sbin/init2`。
2. `insmod_drv1` 加载 AP 的 `devno/dma330/crypt-emmc/emmc`；`setup_rootfs` 在条件满足时 pivot/chroot 后进入 `init2`。
3. `init2` 按 `fstab` 挂载 `/cp`（`/dev/nflasha8`，vfat），再 source `insmod_drv2`，然后启动 `/usr/bin/bootin.elf &`。
4. `insmod_drv2` 包含 `pci_ep_cp.ko`、`pcieatu.ko`、`pcie-if.ko` 等 AP 驱动；所读脚本未出现 `cpapp-b.bin` 读取、hash 或执行命令。

`rootfs/init` 在当前工作目录是实验 shell init（`FX30_SHELL_READY`），**不是原厂 CP 加载证据**；原包启动参数 `kemco.txt` 是 `init=/sbin/init`。

**kmodloader 的有界负结果：** 在所查原 rootfs／usr 文件名、rootfs init 脚本、AP 用户态二进制的 `kmodloader`／`kmod_loader`／`cpapp-b.bin`／`cpImg.dat` 字符串，以及此次所查 Sony 内核源码中，没有定位到一个名为 `kmodloader` 的 CP raw 文件加载／校验函数。不能给不存在的定位编造 Sony 函数名。Linux `insmod` 加载 AP `.ko` 与 CP 自己的启动／模块布局是不同层；本轮不声称已穷尽后者。本节的 CP bootstrap 函数使用地址分析名，**未证明其原符号叫 kmodloader**。

`pci_ep_cp.ko` 本轮核 import、symbol 和 relocation：仅见 `pci_enable_device`、`pci_disable_device`、`pcidma_connect`、`pcie_root_ctrl`、UDIF／PCI driver 注册、`printk` 等；probe 在 `.text+0x88`，成功启用 PCI 后调 `pcidma_connect(...,1)`。其已查函数没有文件读取或 CP hash 验证调用。它证明 AP 端建立 PCIe 连接的职责，不证明 raw CP 是由此模块从 FAT 读入，也不排除它之前的启动器校验。

### NOR 包有明确的 CP 配置与装载函数

原 `loader_nor.tar:pformat_config.txt` 的 TOPPERS 条目：

```text
# TOPPERS
file_param{
    path    = "cpapp-b.bin"
    load    = 0x00108000
    start   = 4096
    size    = 0
    ldrinfo = 3
    update  = 1
    ddr = 1
}
```

这确认了**配置中的 CP 文件名、load、start、size、ldrinfo、update、ddr 值**。`size=0` 不能解读为“可无限 append”，`start=4096` 也不是 raw CP 的文件偏移。该 tar 的 MD5 清单列 `loader_nor.bin`、`LdrBkupList.txt`、`pformat_config.txt`，并没有单列 raw CP 的 MD5；不能据此宣称 CP 无任何其他保护。

本轮进一步直接从 **FX30 这个 tar 的 loader_nor 原字节**核到下列 AArch64 调用／字符串引用，未借用其他相机地址：

- `0xfe0529e8` 一条加载决策路径按运行时字段决定跳过或调用 `0xfe0588cc`；`0xfe052a08` 引用 `LDR:Skip cpapp-b.bin load from NOR flash.`。另一路 `0xfe052974` 检查交接区 `0x800107f20` 的标志，存在 `LDR:cpapp-b.bin@cetus transfer complete.` 记录。可见加载有交接／跳过分支，不能简化成每次 Linux 开机固定 `read(/cp/cpapp-b.bin)`。
- `0xfe0588cc` 使用记录号 `5`，调用 `0xfe056b80`／`0xfe056ba8` 后将返回值左移 9 位用于读区间计算；另调 `0xfe056b58` 取得加载地址一类数据，再调 `0xfe058c84`。`0xfe058908` 引用 `NOR_W:CPAPP-B.BIN Load size Err at %s()`；该错误分支有默认长度计算。
- `0xfe058934` 调上述读取助手，返回非零后 `0xfe058948` 引用 `NOR_E:CPAPP-B.BIN Load Err:%d`。另一个预加载调用点 `0xfe0589f4` 向同一助手传 `0x500000` 长度。

记录访问器也已从本 FX30 loader 原指令复核：索引计算均是 `(record_id - 1) << 6`，基表位于运行时信息区，而非 raw CP 内。对记录号 5，slot 起点为 `0xfe040140`：

| 访问器 VA | 读取字段位置 | 已证明语义 |
| --- | --- | --- |
| `0xfe056b80` | `0xfe040040 + index`，即 slot `+0x00` | 调用方将结果左移 9 位，参与读取源区间计算 |
| `0xfe056ba8` | `0xfe040044 + index`，即 slot `+0x04` | 调用方将结果左移 9 位，参与加载长度计算 |
| `0xfe056b14` | `0xfe040048 + index`，即 slot `+0x08` | 调用方用返回值参与条件判断；本文未证明它是 checksum 或某个具名 flag |
| `0xfe056b58` | `0xfe040050 + index`，即 slot `+0x10` | 返回值被用作加载目标地址，后续路径还可能加 `0x500000` |

这些是具体大小／记录驱动的装载证据，**不是已恢复的完整真实 bootloader 验签链**。没有从实际设备的 NOR／INFO／EXBL 读取当前记录，没有确认 raw CP 改动后它会读取多少、是否认证、如何恢复。读取助手的底层校验、所有冷／暖启动分支及 @cetus 生产者均保留未知。也不把 AP kernel 的认证机制套到 CP。

## 5. 对主线等长原位派生实验的约束

主线可以将以下内容作为**离线派生实验的审查契约**，不需要制作更新包：

- 输入绑定本报告 CP SHA-256 与 17,220,776 B；输出为独立路径，避免与输入同文件／同 inode。原件在实验前后重算摘要。
- 每处 patch 列出 file offset、CP VA、预期旧字节、新字节、指令状态／长度及消费者。保持文件等长；只允许精确列出的差异，禁止自动覆盖段头或尾部零区。
- 对 mode selector 的局部指令／表项检查须沿用原始基址、Thumb bit、合法目标／取指边界，并记录输入、派生和输出摘要。只修改某值不代表其下游使用语义已经成立。
- 保持原 `+0x20000` 头、原段边界及未列入白名单的字节不变，可减少布局变量；**不能使可能存在的外部 CRC／签名或 raw 自校验自动有效**。

现有 [`tools/fx30_cp_cpu.py`](../../tools/fx30_cp_cpu.py) 的源约束为：要求精确 expected SHA-256、固定长度和 `image[12:16] == 0x10800c`，按 raw 地址映射入本地 Unicorn RAM；selector 只执行到 `0x352c78` 的业务调用前边界。原件与明确提供摘要的派生件都可以进入此局部合同，但该工具**没有验证完整 `0x17c` 头、完整启动认证或 CP RTOS 启动**。其额外头字段检查应由静态审查承担。本轮仅阅读工具，未运行它，也未重做 31 mode。

### append 的严格未知

| 问题 | 当前判据 |
| --- | --- |
| 新增字节是否随实际启动路径被装载 | 未知；NOR 中存在按记录／扇区、预载区间和交接状态分支 |
| 新增 VA 是否可执行、是否覆盖运行时状态 | 未证明；EOF 的线性地址已落入第 4 运行时段，存在明确布局冲突风险 |
| 是否需改段头、记录长度、文件内校验或外层校验 | 外层内容校验不能自动继承；raw／bootloader 的完整修改规则未知 |
| 原末尾全零能否作为 stub 空间 | 不能据此认定；需独立证明生命周期、映射权限、别名、初始化写入及消费者 |
| 现有局部 CPU 工具是否接受文件增长 | 当前固定长度检查会拒绝；改工具放宽长度也不能证明真实 loader 支持 |

因此本轮不给 append 大 stub 或重打包方案，也不作“改了必砖”或“绝对不能改”的无证据断言。

## 6. 当前 QEMU 根本不执行 raw CP

源证据与 [`opengate-runtime-gap.md`](opengate-runtime-gap.md) 一致，本轮直接读相关启动源码：

- `runtime/analysis/fx30_qemu.py` 的 QEMU loader 只加载 DTB、AP kernel、initrd，CPU0 的入口是 AP kernel；`cortex-a35`／`-smp` 不是 CP 的 reset／RTOS 环境。
- `fx30_import.py` 从 `nflasha8` 把 CP 文件导入 guest 树，随后写自定义 `INIT_TEMPLATE`；文件存在不等于执行。
- `fx30_session.py::MODULES/OMITTED` 明确省略 `pci_ep_cp.ko`、`pcieatu.ko`、`pcie-if.ko`；当前没有完整 CP link 与 raw 镜像装载接线。
- `fx30_cp_cpu.py` 属于另一个显式、受限的本地 CPU 函数实验；不是当前菜单 QEMU 自动调用的 CP 启动器。

故“菜单 VM 仍能启动”无法验证 CP 派生件的装载或 selector 消费；局部 CPU 执行通过也不等价于真机可刷、CP 全系统启动、连续 CMOS 读出或 Open Gate 成片。`capture_verified`／`recording_verified`／`opengate_verified` 均不能因本报告升级。

## 7. 复现、Evidence → Finding → Path 与剩余边界

以下命令从项目根运行，全部只读；依赖本地被忽略的原 Sony 资产与已存在的 vendored parser，不创建缓存或解密文件：

```bash
python3 -B - <<'PY'
from pathlib import Path
import hashlib, io, struct, sys, tarfile, zlib
sys.path[:0] = [
    'final/fx30-qemu/runtime/analysis/vendor/fwtool-sdk',
    'final/fx30-qemu/runtime/analysis/vendor/host-python',
    'final/fx30-qemu/runtime/analysis/vendor/fwtool',
]
from fwtool.sony import dat, fdat
from fwtool.archive.fat import readFat
root = Path('scratch/fx30-qemu-work')
cp = (root / 'menu-root/cp/cpapp-b.bin').read_bytes()
assert len(cp) == 17220776
assert hashlib.sha256(cp).hexdigest() == \
    '2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247'
assert struct.unpack_from('<4I', cp) == \
    (0xe59f1004, 0xe2811004, 0xe1a0f001, 0x10800c)
assert struct.unpack_from('<I', cp, 0x20000)[0] == 0x5bc318
assert struct.unpack_from('<I', cp, 0x2016c)[0] == 0x128000
for off in (0x124, 0x130, 0x13c, 0x148):
    print('segment', hex(off),
          tuple(hex(v) for v in struct.unpack_from('<III', cp, 0x20000 + off)))
assert not any(cp[0x102c4a8:])
part = (root / 'fw/0700_part_image/dev/nflasha8').read_bytes()
assert len(part) == 0x016eb000 and zlib.crc32(part) == 0x1d277506
entry = next(e for e in readFat(io.BytesIO(part)) if e.path == '/cpapp-b.bin')
assert entry.contents.read(entry.size) == cp
with tarfile.open(root / 'fw/0750_nor_loader/loader_nor.tar') as archive:
    print(archive.extractfile('pformat_config.txt').read().decode('ascii'))
    loader = archive.extractfile('loader_nor.bin').read()
    assert hashlib.sha256(loader).hexdigest() == \
        '5887ce4e6ca5fe1acdf6b675457f70e9798c61686f1d62c95190158855c96b22'
with Path('final/fx30-qemu/BODYDATA.DAT').open('rb') as stream:
    assert hashlib.file_digest(stream, 'sha256').hexdigest() == \
        '33f287f322990b20796cafcd968d130fac04228f5b620b823f407b09a02428f9'
    stream.seek(0)
    package = dat.readDat(stream)  # Includes DEND CRC verification.
    crypter, plain = fdat.decryptFdat(package.firmwareData)
    # The decrypted generator does not support arbitrary seeking.
    header = io.BytesIO(plain.read(fdat.FdatHeader.size))
    info = fdat.readFdat(header)  # Includes header CRC verification.
    assert (crypter, info.model, info.region, info.version) == \
        ('CXD90057_k8', 0x11030082, 0, '6.01')
    print(crypter, hex(info.model), info.region, info.version)
print('Read-only container/header checks passed; no execution or flash claim.')
PY
```

反汇编复现使用本机 `capstone` 对上述原始 `bytes` 解码：CP 启动器设 `CS_ARCH_ARM/CS_MODE_ARM`、selector 设 Thumb；NOR 设 `CS_ARCH_ARM64`、base=`0xfe049000`。只读 `readelf -Ws` 与 `aarch64-linux-gnu-objdump -dr scratch/fx30-qemu-work/usr/kmod/pci_ep_cp.ko` 复核 AP imports／probe。

| Evidence | source_ref／重现入口 | content_hash 或原字节锚点 |
| --- | --- | --- |
| E-CP | 上列 CP 原件、复现代码、§3 的地址和字段 | 固定 CP SHA-256 见 §1 |
| E-PART | 原 `nflasha8`、`fw/0701_part_image_sum/part_image.sum`，复现代码 | 分区 SHA-256 见 §1；`.sum` SHA-256 `9de09619d7560407f10e6dd44a785d36e9497b07104563108fe5ce3fa98502dc` |
| E-DAT | 原 `BODYDATA.DAT`、现有 `dat.py/fdat.py`，复现代码 | 包 SHA-256 见 §1；DEND CRC、FDAT header CRC 实算通过 |
| E-INIT | 原 `rootfs/sbin/init`／`init2`／`initrc/insmod_drv2`，直接读文本与 `rg -n 'cpapp\|kmodloader'` | SHA-256 依次 `c83de1abeeb779f7473181b51face32ecfedfa3bd5c0fc346ae0c628f1b0ac5e`／`45d3b907e6ef96c9a930cd3e6f919db700bffb5f18c386abfdb655f4d9954aeb`／`19757bdd450061f861e2da44a6a93be2525668e3f7edc64e5a99a25bde56564e` |
| E-PCI | `usr/kmod/pci_ep_cp.ko`；上述 readelf／objdump | SHA-256 `ee3268616db7a75e464eb5d3f58ceb2c775424294e80ad8ef4d497fe12f364ff` |
| E-NOR | 原 NOR tar／其中 config 与 loader 原字节；复现代码与 §4 VA | tar／loader SHA-256 见 §1 |
| E-QEMU | `fx30_qemu.py`、`fx30_import.py`、`fx30_session.py`、`fx30_cp_cpu.py`；只读函数源码 | 项目源码行号可能随主线变化；以所列函数与常量定位，未宣称运行证据 |

| Finding | evidence_ids | location／status／confidence | 含义 |
| --- | --- | --- | --- |
| F-RAW | E-CP、E-PART | raw CP 及 `0x108398`；observed／high | 固定原件与实际段描述可静态复核；完整 raw 自校验仍未知 |
| F-LAYERS | E-DAT、E-PART、E-NOR | 包／分区／NOR；observed／high | 这些校验或加载元数据不等于 raw 自校验；验签接受性未验证 |
| F-LOAD | E-INIT、E-PCI、E-NOR | 原 init、PCIe probe、NOR loader；observed／high | 原 init 挂 CP 分区和建 AP link；NOR 中另有实际 CP 载入路径；kmodloader 符号未定位 |
| F-LOCAL | E-CP、E-QEMU | 等长派生／局部 CPU；bounded inference／high | 可定义静态及局部 CPU 实验；不能提升为真实启动或可刷结论 |
| F-APPEND | E-CP、E-NOR、E-QEMU | EOF／第 4 段／记录长度；unverified feasibility／high | 无 append 可执行合同，且存在与运行时段重叠的具体风险 |

`severity=n/a_re`，均为逆向事实／边界而非漏洞评级。

**P-1，path_type=callflow：** 原 DAT → DEND 与 FDAT 头检查（E-DAT／F-LAYERS）→ firmware tar 中 `nflasha8` 与分区 CRC（E-PART／F-LAYERS）→ FAT 内固定 CP（E-CP／F-RAW）。另一条启动证据链为 NOR 配置／记录访问与传输分支（E-NOR／F-LOAD）→ CP A32 bootstrap 复制／消费段头 → runtime entry（E-CP／F-RAW）；这两条之间的设备实际写入及认证状态未知，未用图示补成已验证链。当前 QEMU 仅导入文件而不接这条 CP 启动链（E-QEMU／F-LOCAL）。

Timeline：核原件摘要／原 FAT 成员 → 核原包层 CRC 和身份 → 核原 init 与 AP PCIe imports → 从原 NOR tar 定位配置与加载函数 → 核 CP bootstrap／段头及 EOF → 写单文件报告。一次直接把 `ChunkedFile` 传 `readFdat()` 的尝试因 `Seeking is not supported` 非零退出；改为只把解密头保存在 `BytesIO` 后重算通过，全程无落盘解密产物。无其他运行结果。初始宽文件枚举遇到与本任务无关的旧 USB evidence 目录权限拒绝，随后搜索限定在 FX30 和所需加载材料，没有把不可读目录当作负证据。

验证结果：本报告内嵌的只读复现代码已原样执行，退出码 `0`；DAT DEND CRC、FDAT 头 CRC、原 FAT 内 CP 全字节相等、四组段描述、尾部零区与固定原件摘要均通过。报告的两条本地链接存在，未发现占位标记；`git diff --check` 无报错。末次 CP 读回仍为 17,220,776 B、SHA-256 `2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247`。仅有本文为本 worker 的新增文件；未运行与文档无关的回归／构建，也未提交。

剩余未知：真实设备当前 NOR／EXBL／INFO 记录、真实 bootloader／@cetus 交接的认证与长度契约、raw CP 自校验的字段和消费者、所有冷／暖启动分支、CP RTOS／MMU／BSS 完整生命周期、派生 selector 的系统级消费与成像。以上均不因等长、局部 CPU 通过、菜单正常或磁盘容量充足而消失。
