# FX30 QEMU 模拟器（ILME-FX30 6.01）

在 Linux 电脑上用 QEMU 跑 Sony ILME-FX30（FX30）的原厂固件：解包官方更新包、按相机自己的
`/sbin/initrc` 顺序加载内核模块、启动原厂进程 `bootin.elf` → `im.elf`。

> **当前状态（2026-11-02）**：内核、guest 根文件系统、相机模块链、原厂应用和 Sony UI 引擎
> （Stella）**都能实际跑起来**，但**还没有进入拍摄页面或菜单**：应用在等 `uipc` 端点
> （`0x86f` 轮询、`0x83f`/`0x8fc` 无接收方）的应答，且没有建屏/像素输出。详见
> [进展与阻塞](report/2026-11-02-fx30-qemu-bringup/README.md)。

本包是 [A7C II QEMU 运行时](../a7c2-qemu/) 的姐妹项目：复用了它的 QEMU 板级补丁、
固定地址 DTB 装配方法、串口控制协议和"每步留证据"的验收纪律；**没有**复用它的任何
相机二进制、地址常量或界面观测器（那些是 A7C II 专属的）。

![QEMU 窗口：能启动，但原厂固件还没有建屏](docs/images/qemu-window.png)

上图是 2026-11-02 实际运行 `./start.sh app --window` 时抓的窗口：QEMU 正常启动、GTK 窗口和
菜单都在，但 LCD 区域是空的（"Guest has not initialized the display (yet)."）。
**这是真实状态**：固件已经跑到 Sony UI 引擎，但还没有建屏/像素输出，见
[进展与阻塞](report/2026-11-02-fx30-qemu-bringup/README.md)。`--screenshot out.png` 可以在
不改窗口的情况下把 LCD 当前帧存成 PNG。

## 已经实测通过的部分

| 环节 | 证据 |
| --- | --- |
| 官方更新包解密与身份固定 | `IDENTIFIED model=0x11030082 version=6.01 region=0 crypter=CXD90057_k8`；包 SHA-256 固定 |
| 分区解析（FAT12 / ext2） | `nflasha3`（/system, vmlinux+initrd）、`nflasha7`（rootfs）、`nflasha8`（/cp）、`nflasha15`（/usr, 600 MB） |
| 内核启动到 guest shell | `Linux (none) 4.9.337-scel+ #1 SMP PREEMPT Thu Dec 25 02:47:45 JST 2025` |
| 相机模块链 | `insmod_drv1`/`insmod_drv2` 的 20 个模块全部 `rc=0`（含 `osal_uipc`、`ldec`、`utimer`、`dmm`、`upm`、`grm_ma`） |
| 原厂应用启动 | `bootin.elf 'target=qemu ' dmode=3` 拉起 `im.elf`；库加载、`CGL-VERSION: "20180404MCA"`、GRM 内存区打印 |
| 原厂 UI 引擎（Stella） | `I/stella(...): Created HeapAllocator`，按 `kemco.txt` 的 `wbimem=` 建堆（0x410524000…） |
| 虚拟 SD / 磁盘 | ❌ 未实现（本阶段不做） |
| 拍摄页面 / 菜单 | ❌ 未实现（停在 uipc 等待） |
| CMOS / 取景 | ❌ 未实现（本次目标不含） |

## 怎么运行

需要：Linux x86_64、Python 3.12+、`debugfs`（e2fsprogs）、`cpio`、`find`。
QEMU 二进制与 `libfdt` 已随包提供（`runtime/sources/`），无需重新编译；要自己编译见
[build-qemu.sh](build-qemu.sh)。

1. 准备你自己的 **ILME-FX30 6.01 BODYDATA.DAT**（官方更新包，仓库不提供固件）。
2. 导入（解密 → 组根文件系统 → 生成 initramfs）：

```bash
./start.sh prepare --bodydata /path/to/BODYDATA.DAT
# 或者放到本目录的 BODYDATA.DAT，直接：
./start.sh prepare
```

3. 启动到 guest shell 并执行命令：

```bash
./start.sh shell --command 'uname -a'
```

4. 按相机顺序加载模块并启动原厂应用（默认 2 vCPU + guest 自启动，观察 45 秒）：

```bash
./start.sh app --seconds 60
```

单 vCPU 下应用会把唯一 CPU 占满、串口 shell 不可用；两 vCPU 下串口只能输出不能输入，
所以 `app` 默认让 guest 的 init 自己执行模块链和启动，宿主只收控制台。要改回串口驱动：
`--no-autostart --smp 1`。

5. 要开窗口并截图：

```bash
./start.sh app --window --seconds 90            # 在本机 X11 上打开 QEMU 窗口
./start.sh app --screenshot lcd.png --seconds 60  # 无窗口，直接存一帧 PNG（640x480）
```

6. 需要看固件的实际 IPC 流量时（只观测、不改变行为）：

```bash
./tools/build-guest.sh          # 交叉编译 guest/fx30_ipc_tap.c（需要 aarch64-linux-gnu-gcc）
./start.sh app --tap --seconds 40
```

tap 会把 SID 和消息前 16 字节打到串口，用来定位"应用在等谁"。

每次运行都会写到 `runtime/analysis/menu-runs/<kind>-<时间戳>/`：
`console.log`（完整串口）、`virt.dtb`、`evidence.json`（本次事实摘要）。
2026-11-02 那次验证的副本已提交在 [`validation/evidence/`](validation/evidence/)，便于不开机复核。

5. 查看导入状态：

```bash
./start.sh status
```

## 目录

```
start.sh                     入口（prepare / shell / app / status）
build-qemu.sh                从固定源码离线构建 QEMU（可选）
source/                      QEMU 补丁、清单、dtc 源
runtime/sources/             已构建的 qemu-system-aarch64、libfdt、dtc
runtime/analysis/
  fx30_import.py             官方包解密、分区解包、根文件系统组装、cpio
  fx30_qemu.py               固定地址 DTB 装配 + QEMU 启动 + 串口事务
  fx30_session.py            guest 模块顺序、应用启动、证据摘要
  fx30_cli.py                CLI
  tap/fx30_ipc_tap.so        guest 侧 IPC 抓包（tools/build-guest.sh 构建）
  native_smp.py              2-CPU DTB 改造（A7C2 运行时来源，见 SOURCES.md）
  qemu-virt-board/           固定地址基准 DTB
  vendor/                    fwtool（DAT/FDAT 解析）与 Cryptodome
guest/fx30_ipc_tap.c          guest 侧 IPC 抓包源码（LD_PRELOAD）
runtime/bodydata-cache/      解出来的固件（.gitignore，不入库）
```

## 已知限制（都实测过）

- **2 vCPU 时串口输入失效**：`-smp 2` 下 PL011 收不到主机输入（`/proc/interrupts` 里
  `uart-pl011` 计数恒为 0，轮询读 `/dev/ttyAMA0` 也拿不到字节）。因此运行时默认 `--smp 1`。
- **单 vCPU 下应用占满 CPU**：应用启动后 shell 基本无法交互；`app` 子命令因此只在宿主侧
  读控制台，不再向 guest 发命令。
- **需要真实硬件的模块**不能加载，见 `fx30_session.py::OMITTED`（USB IC、PCIe/CP、
  eMMC、NFC、GLES 等），每条都写了观察到的现象和真正实现需要什么。
- **USB 内核模块已从镜像移除**：`usb_current.ko`/`usb_buspwr.ko` 会让内核线程
  `udm_usbcur`/`udm_usbprtm` 在 0x0 取指崩溃；移除后应用才能继续走到 UI 引擎。
  记录在 `native-assets.json` 的 `removed_modules`。
- **只转发 `kemco.txt` 的 `memrsv=`**：实测把 `mem=4G` 也转给内核会让可用内存只剩
  ~240 MB（ramdisk 装不下，panic），`cfg.uart=1`/`exception.stop=1` 会让内核在 20 s 处
  `BUG at panic.c:191`。需要时用 `--kemco-include` 显式选择。
- 固件、私有设置、解包结果与运行输出都不入库。

## 下一步（按依赖顺序）

1. **服务应答层**：让 `uipc` 上的 `0x83f` / `0x8fc` 等端点有接收方（A7C2 走的也是这条路：
   `LD_PRELOAD` 观测器代替缺席的 CP/DMM/显示服务）。这是进入界面的前置。
2. **显示通道**：FX30 的绘制在用户态（`libgpe.so` + `CGL/GLES`），需要软件 GPE/OSD 导出
   才能看到画面；A7C2 的 `menu-observe.c` 是同类实现，但所有地址/消息号和格式都要按 FX30 重推。
3. **输入**：`input.ko` 已加载，按键注入路径尚未接；先要有画面再校准键码。
4. 之后才是虚拟 SD、设置持久化、拍照/录像。

## 研究文档

- [本次进展与阻塞](report/2026-11-02-fx30-qemu-bringup/README.md)
- [启动链事实清单](docs/analysis/fx30-bringup-findings.md)
- [机器可读进度](validation/2026-11-02-progress.json)
- [源码来源](SOURCES.md) · [第三方许可](THIRD-PARTY.md)
