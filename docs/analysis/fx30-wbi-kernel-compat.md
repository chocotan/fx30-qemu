# FX30 WBI 内核路径与 A7C2 的兼容性核对

结论：**A7C2 已核实的 WBI 内核语义可以沿用到 FX30 公开源码；FX30 6.01 发布内核也保留了对应 sysfs 属性和实际处理函数。** “先把 `image_mode` 设为 0，再请求 drop”不能作为可靠清头顺序：该模式下 drop 会不写存储、却向调用者报告成功。drop 的意图是使快照首 512 B 失效，不是擦除整个 WBI 分区。清头不更新当前进程的代码，也不能仅凭接口返回成功认定下次启动会重新加载修改文件。

本报告只核对内核与本地包配置，不代替 libJit、loader 选路或设备实测结论。FX30 真机当前 mode、默认 backend、实际头内容及下一次启动路径均未知。

## 范围与证据等级

- 授权范围：用户要求验证 A7C2 调查是否适用于 FX30；只读本机已有官方源码、发布内核和包内配置，新增本报告。
- 未连接相机，未访问物理 SD，未运行 WBI 清理工具，未改任何固件字节，未挂起、重启或制作快照。
- 基线：[A7C2 WBI 生命周期报告](../../../a7c2-re/report/2026-11-01-wbi-lifecycle/README.md)，尤其是 `metadata/source-verification.json`。不重做其 loader／im／UPM 调查。
- `source-confirmed`：公开源码中的原分支；`binary-confirmed`：指定 FX30 6.01 内核中直接读出的属性／指令；`package-config`：包中默认值；`device-unknown`：未读真机，不能升格。
- 文档使用普通逆向模板（`flavor=null`）；原二进制不随报告分发。下文代码块仅用于主机只读复核，不包含设备写入命令。

## 原件身份与源码差异

### E-source：核心实现与 A7C2 完全相同

FX30 源码来源为 Sony [ILME-FX30 Ver.6.00 公布页](https://oss.sony.net/Products/Linux/B2B/ILME-FX30_Ver600.html)。本地包 `scratch/fx30-qemu-work/oss/linux-kernel.tar.gz` 为 109,982,872 B，SHA-256：

```text
ee8903a93e09a1be9624d7c7edd497cfbff25429a1027a95b5cdc79943c642f1
```

对照目录：

```text
FX30: scratch/fx30-qemu-work/oss/linux-kernel/
A7C2: sources/sony-ilce7cm2-ver201/extracted/linux-kernel/
已有最小基线副本: analysis/reference/wbi-kernel-source/linux-kernel/
```

最小基线副本不包含 `main.c`、`suspend.c`、`super.c` 和 `pm_core.c`，不能把文件缺失误记为实现不同；这几项已改与 A7C2 完整原源码核对。以下 12 个文件均逐字节相同，同时与 FX30 未改动源码压缩包中的对应成员一致：

| 路径 | SHA-256（FX30 与 A7C2 相同） |
| --- | --- |
| `kernel/power/warm.c` | `bd9a28ca3f779b7d4ff753ee48ebb70338fe63238f943a85810353a66b3ee2a0` |
| `kernel/power/wbi_raw.c` | `7e3e7c718fa285aba18115aa7b663860cc848432030db38acb2c0718db0ee1e8` |
| `kernel/power/main.c` | `4b0a9274e29d85d7e38bdac38ec768a1d8f37a46c49f817f6d88388827c5c693` |
| `kernel/power/suspend.c` | `cd9e078fbaba4ca9145dc12c01b07c385c764e8c6bb05773c8e450024230ede0` |
| `fs/super.c` | `1eaeca31408e8ce77cc38f884cd96c2bfedba290b2878214ca6668450e712a6f` |
| `drivers/udif/mach-cxd900xx/warm.c` | `948f8006ff13a60e7daecadb83628fcd8ba8f0fb4d8b51ca48b8a7310db8a310` |
| `drivers/udif/mach-cxd900xx/pm_core.c` | `e780e2a97348fc630de1c7d9b1bca5ce64d573c882ec9019405cea7bbf8135dd` |
| `drivers/udif/bdev.c` | `7d61f08d67041fd6cd38db50895640a20439ada7d3ab6ba94f593ee35fc81634` |
| `include/linux/warmboot.h` | `ccd4d6b7b1e73ebab557dc0c99bf454aea20da5b31a6975c7605483f2bcaf5a1` |
| `include/linux/wbi.h` | `a7d38702c3cf1b8bca5ec633b4162cdb1b354bc20fd14bb8ca337cbb98997d41` |
| `kernel/power/Kconfig` | `1a0a079ff8fb86b79ac04a39f72b099d2d852b5fd101717908a326c1b211415f` |
| `kernel/power/Makefile` | `9da84a4d3b678cca47b8b19985d01031f4e69e203ab48566e7f74ae9428a4aeb` |

### E-kernel：FX30 6.01 原发布内核

两份本地原内核相同：

```text
scratch/fx30-qemu-work/menu-root/system/vmlinux.bin
final/fx30-qemu/runtime/analysis/menu-root/system/vmlinux.bin
bytes: 6610952
SHA-256: 6c47049aff99bac2fcab2f43566a5ea26321b153d7e123bdc414e43a773d184c
Linux version 4.9.337-scel+ ... #1 SMP PREEMPT Thu Dec 25 02:47:45 JST 2025
```

它是 raw AArch64 Linux Image（文件头 `ARMd`），不是含动态导入表的 ELF：本报告的 `E-imports` 等价锚点是 Image 头、内核身份、属性描述符和有限指令核对；不声称取得了完整符号表／完整反编译。A7C2 基线原 `analysis/system/vmlinux.bin` 同为 6,610,952 B，但 SHA-256 为 `620a6a3c2b4f09a3696f2fbf06bab98b49be5eaad6bdb366a1f33319fcb6e9d2`，与 FX30 不同；下述偏移只属于表中固定 FX30 内核。

以 Image 链接映射 `VA = 0xffffff8008080000 + 文件偏移` 读取，原 `kobj_attribute` 包含：

| 属性 | 字符串文件偏移 | 描述符文件偏移 | mode | show VA | store VA |
| --- | --- | --- | --- | --- | --- |
| `image_mode` | `0x52ce28` | `0x619400` | `0644` | `0xffffff80080e38f8` | `0xffffff80080e3150` |
| `image_dev` | `0x52ce18` | `0x619420` | `0644` | `0xffffff80080e3818` | `0xffffff80080e3928` |
| `image_mem` | `0x52ce08` | `0x619440` | `0644` | `0xffffff80080e3760` | `0xffffff80080e34e0` |
| `image_drop` | `0x52cdf8` | `0x619460` | `0644` | `0xffffff80080e3188` | `0xffffff80080e3e28` |

`image_mode_store` 实际读输入首字节，接受数字 0～3，将值写到 `0xffffff80086e4178` 后返回输入长度；该段没有清头调用。`image_drop_store` 检查输入首字节为 ASCII `1`，再调用 `0xffffff80080e3dc0`，返回 0 时用输入长度代替返回值。不是仅凭同名字符串推断接口。

这条链已继续用原指令闭合到 `__wbi_drop`，没有重建 kallsyms。函数名称依据源码控制流、属性指针和原日志字符串对应标注：

| 原字节锚点（VA） | 字节 | 原指令／意义 |
| --- | --- | --- |
| `0xffffff80080e3e48` | `deffff97` | store 调 `_wbi_drop@0xffffff80080e3dc0` |
| `0xffffff80080e3e50` | `0010931a` | store 的 `csel w0,w0,w19,ne`；返回 0 改为输入长度 |
| `0xffffff80080e3dd4` | `14008052` | `_wbi_drop` 先令返回值寄存器 `w20=0` |
| `0xffffff80080e3de8` | `007841b9` | 读取 `image_mode@0xffffff80086e4178`，紧接 `cbz` 跳过写入 |
| `0xffffff80080e3df0` | `202040f9` | 读全局 `wb_default_device@0xffffff80086e41b8`，紧接 `cbz` |
| `0xffffff80080e3df8` | `202440f9` | 读全局 `wbi_sectorbuf@0xffffff80086e41c0`，紧接 `cbz` |
| `0xffffff80080e3e00` | `baffff97` | 调 `__wbi_drop@0xffffff80080e3ce8` |
| `0xffffff80080e3d08` | `012040f9` | 从 backend struct `+0x40` 读 open 回调；存在则 `blr x1`，非零返回走错误分支 |
| `0xffffff80080e3d20` | `024080d2` | 清零长度 `x2=0x200`，后继令填充值为 0 并调用内存清零 |
| `0xffffff80080e3d34` | `23008052` | 写回调 `w3=1`（扇区数） |
| `0xffffff80080e3d38` | `02008052` | 写回调 `w2=0`（起始逻辑扇区） |
| `0xffffff80080e3d44` | `842440f9` | 从 backend struct `+0x48` 取 write_sector；`0xffffff80080e3d48` 实际 `blr x4` |
| `0xffffff80080e3d68` | `012c40f9` | 从 backend struct `+0x58` 取 close 回调，其返回不覆盖保存的 write 返回值 |

后端结构字段与原 `include/linux/warmboot.h:37..53` 一致。三个缺失条件均到 `0xffffff80080e3e08` 释放锁，返回预设的 0。open 错误走 `0xffffff80080e3da4`；write 错误走 `0xffffff80080e3d88`，打印后仍调用 close 并返回保存的错误值。源码描述的“假成功”和“首 512 B”已得到 **FX30 发布内核实际指令**支持，但没有执行这些指令或访问存储后端。

可单独校验的有限函数区间（文件偏移，右端不含）：

| 源对应函数 | 区间 | SHA-256 |
| --- | --- | --- |
| `image_mode_store` | `[0x63150,0x63188)`，56 B | `6a37abf01c7a39ccbc5dd112f5a575f0bcbbd847efbf24c2be39f2c92f770a3e` |
| `__wbi_drop` | `[0x63ce8,0x63dc0)`，216 B | `707b50f569b49c96b5fb1132f278192df46d9de6586fdce0c14c2cc040d90d88` |
| `_wbi_drop` | `[0x63dc0,0x63e28)`，104 B | `0980ac2b056fd48358db8aa7a7042f9a8f9c7742c251713faf591656d8c7cc37` |
| `image_drop_store` | `[0x63e28,0x63e70)`，72 B | `0e6173fcb08ee3ec6cf836bc4cf6cd8ecaf26b0e15e572f6d2aabb54b7cbf275` |

其他有限原字节锚点：`__wbi_drop` 名称在 `0x438df8`；`dropped wbi` 在 `0x52c9a8`；`invl`、`prof`、`WBI0`、`WBI2` 分别在 `0x52cac0`、`0x52cb28`、`0x52cb30`、`0x52cb38`。未找到 `IKCFG_ST` 或 `IKCFG_ED`，不能从发布内核提取 IKCONFIG。

### E-config：公开编译配置与包内默认值

FX30 源码包原 `.config`（与工作副本相同）SHA-256 为：

```text
a3c03780ff2e87a1c255aec9de582665987c38f19c177f911de9f6ccbfab88c7
```

其中 `.config:654,671..686` 启用 `CONFIG_SNSC_SAFE_SUSPEND`、`CONFIG_WARM_BOOT_IMAGE`、`CONFIG_WBI_CLEAR_MEMORY`、`CONFIG_SNSC_SSBOOT` 和 basic optimizer，`CONFIG_WBI_DVERSION=0x20060224`；`:117` 禁用 `CONFIG_IKCONFIG`。A7C2 完整原源码的 `.config` 与它也逐字节相同。`kernel/power/Makefile:18` 明确在 WBI 开启时编入 `warm.o wbi_raw.o`。这些是 **公开源码包配置／构建规则**，不是对 6.01 真机 active 宏集合的完整证明。

原 6.01 包 `scratch/fx30-qemu-work/fw/0800_appli/setting/kemco.txt` 中：

| 行 | 内容 | 可证范围 |
| --- | --- | --- |
| 17 | `warm.mode=2` | 默认请求非零 mode；不证明真机当前 sysfs 值 |
| 18 | `warm.zerolen=64` | 零页节压缩相关参数，不是擦除长度 |
| 19 | `basic.prof_path=/log/ssbi_prof.bin` | SSBOOT profile 路径默认值 |
| 41 | `wbi_memclr=0x403E210EC` | RAM 控制标志物理地址，不是 p5 清头地址 |
| 55..58 | 四项 `wbimem=` | 额外保存内存范围，不是 WBI 存储分区 |

## FX30 可沿用的 WBI 语义

### F-drop：mode、backend、缓冲缺失时都可能成功但不写

- `severity=n/a_re`；`status=binary-confirmed`；`confidence=high`；证据：`E-source`、`E-kernel`（属性 → store → 三项 guard 已闭合）。
- `warm.c:393..412` 的 `_wbi_drop` 把 `ret` 初始化为 0，依次检查 `image_mode`、`wb_default_device`、`wbi_sectorbuf`；任一不存在均直接返回 0。
- `warm.c:420..433` 的 sysfs store 又把 0 改为输入长度，因此“sysfs 写入成功”可以对应完全没有进入存储后端。
- `warm.c:192..212` 的 `image_mode_store` 只修改模式变量。设 0 不会删除现有镜像，而且会阻止上述 drop 实际写入。
- `warm.c:1384..1423` 的 `wb_register_device(device,def)` 才负责加入后端，`def` 非零时更新默认后端，并尝试分配 512 B 工作缓冲。mode 非零也不能代替这两项前置条件。
- `include/linux/warmboot.h:174..177` 另有同近名的 inline `wbi_drop()`，函数体只返回 0；它不是上述 sysfs 实际调用的 `_wbi_drop()`。不能仅凭找到这个名称就认定调用了清头。

### F-header：drop 只请求清首逻辑扇区

- `severity=n/a_re`；`status=binary-confirmed`；`confidence=high`；证据：`E-source`、`E-kernel`（`__wbi_drop` 的清零长度、扇区与回调已闭合）。
- `warm.c:366..389`：后端 open 成功后将传入缓冲清零，调用 `write_sector(device, buf, 0, size >> 9)`；`_wbi_drop` 传入 `DEFAULT_SECTOR_SIZE=512`，因此是逻辑 sector 0、count 1。
- 不是全分区擦除；后面的内存数据和节信息可能仍保留。
- open/write 的实际失败会影响返回；close 的返回值在这条路径被忽略。实际持久化仍需对正确目标读回，不能只看 `dropped wbi` 日志。

### F-create：新快照可以重新写回有效头

- `severity=n/a_re`；`status=source-confirmed`；`confidence=high`；证据：`E-source`、`E-config`，发布内核包含对应格式常量（`E-kernel`）。
- `warm.c:1138..1269`：`do_make_image` 在写 payload 前先写 `invl`，随后写数据／节元数据，最后 `wbi_set_header` 并 `wbi_rewrite_header`。
- `warm.c:1082..1136`、`include/linux/warmboot.h:56..59`：SSBOOT 阶段决定有效标记为 `prof`、`WBI0` 或 `WBI2`；不能假定每次都写同一标记。
- `warm.c:1367..1378` 的 `wb_create_ssbi_finish` 还有再次写 `WBI2` 和 resume vector 的路径；平台调用点在 `pm_core.c:362..371`。
- 中途掉电会落在哪个阶段未知，不能用“强制断电”代替明确失效并读回。完成后的旧尾部也不等于被安全擦除。
- 返回值边界与 A7C2 相同：open 表达式会把负 errno 布尔化；最终 rewrite 返回值未被上层检查；`wbi_raw.c:83..86` 的 flush 直接返回 0；close 错误走 `close_error`，绕过 `send_error` 清头。默认 `wbi_errmode=0` 可吞掉若干制作错误。

### F-auto：自动清头是条件分支

- `severity=n/a_re`；`status=source-confirmed`；`confidence=high`；证据：`E-source`。
- `do_make_image` 的部分失败路径请求 `__wbi_drop(...,512)`，但忽略该清头的返回值。更早的 begin／prepare 错误不保证到此，不能泛化为“所有休眠失败都会清头”。
- `suspend.c:397..404` 在冻结进程后、warm state 下调用 `warm_boot_chk_opened_files`。`warm.c:1596..1643` 仅检查 `warm.chk_opened` 的指定名单；初始为空。名单路径不存在或挂载仍在使用时请求 `_wbi_drop`，然后中止休眠；drop 的返回值未检查。
- `pm_core.c:93..117` 的 reset／restart 只操作复位 GPIO 并等待；没有 WBI 后端清头调用。未穷尽 reboot notifiers、私有电源策略和 loader，故结论是“普通 reboot／掉电没有本报告能证明的清头保证”，不是声称所有隐藏路径绝不清除。

### F-memory：RAM 清理和 readonly cache 是不同层

- `severity=n/a_re`；`status=source-confirmed`；`confidence=high`；证据：`E-source`、`E-config`。
- 平台 `warm.c:43..97` 的 `wbi_memclear`／`wbi_bootmem_clear` 读取 RAM 中的 `wbi_memclr` 标志，仅在值为 EXEC 时清指定／空闲 RAM 范围，指定范围含控制字时跳过；没有 p5 存储写入。
- `fs/super.c:910..1032` 的 safe-suspend remount 只记录原本可写的文件系统；原本 readonly 的文件系统不进入这份恢复名单。
- `drivers/udif/bdev.c:349..389` 的恢复失效路径会跳过原本 readonly、且不在 suspend remount 名单中的 superblock。因此改磁盘文件后恢复旧内存，不保证消除旧映射／pagecache。
- 清头不会让已经运行的 appFw／CP 状态自动重新初始化；本报告不据此声称 libJit 可持久修改 CP 或保证冷启动。

## backend 与 p5：已知和未知

原 6.01 包配置中：

- `0100_config/mount.conf:17`：`/dev/nflasha5 /wbi wbi 314572800 0`。
- `0300_partconf/partinf.conf:25..26`：p5 标为 Warm Boot Image，条目为 `0x00041800,0x00096000,0x00000006,0xFFFFFFFF`，容量字段与 300 MiB 一致。

配置原件的固定身份如下，均在本轮读回而未修改：

| 包内路径 | 字节数 | SHA-256 |
| --- | --- | --- |
| `0800_appli/setting/kemco.txt` | 1,736 | `141de2bb9ea721700a7844fff741c225d55756819cce101e7b703fcac40d9f5c` |
| `0100_config/mount.conf` | 1,276 | `0ca833d35b80949f17585b37b8db1e35e767ea9f0dcd03c8c1ef747249750a30` |
| `0300_partconf/partinf.conf` | 3,986 | `9c072080269cdec8b0cff12bdfa9e3bb618d7b569e7caf1dd75e24d804fdabf7` |

这证明 **FX30 包内同样把 p5 配置为 WBI**。`/wbi` 在此是配置标签，不应凭该文本把它当成普通已挂载目录。

公开内核树中对 `wb_register_device(` 的搜索只命中 `kernel/power/warm.c` 定义和头文件声明／禁用宏，未找到实际存储驱动调用者。`image_dev` 可以更改默认后端，注册时 `def` 非零的较晚后端也可以覆盖先前选择，因此 **不能只凭 mount.conf 将运行中的 `wb_default_device` 等同于 `/dev/nflasha5`**。还需要私有 storage 模块或真机只读的 backend／分区／头部证据。

本报告未检查 FX30 官方 `ud_wbi_drop.elf` 的实现，也未验证其与 A7C2 工具是否字节一致；该条由独立的 loader／包调查负责。不能将 A7C2 工具地址或原 p5 内容迁移到 FX30。

## P-drop：原调用路径与验收边界

`path_type=callflow`：

1. `image_drop` 属性 store 检查非空输入及首字节（`E-kernel`、`E-source` → `F-drop`）。
2. `_wbi_drop` 检查 mode、默认后端、缓冲（`E-kernel`、`E-source` → `F-drop`）。
3. `__wbi_drop` 调后端 open、在逻辑扇区 0 请求写 512 B 零、close（`E-kernel`、`E-source` → `F-header`）。
4. 真正目标设备、写入和持久化只有在正确后端上读回才可验收（`device-unknown`，本轮未执行）。
5. 后续是否恢复旧快照、是否重新 exec 新文件、是否又建成有效快照，分别需要 loader／初始化／新头证据（`F-create`、`F-memory`；本轮未执行）。

## 对“先清 WBI，再修改字节”的判断

| 判断 | 核对结果 |
| --- | --- |
| A7C2 的内核清头概念能否用于 FX30 | 公开源码层可以，核心实现和挂起／恢复规则完全相同；FX30 发布内核的属性 → store → drop → 后端首扇区写请求也已闭合 |
| 先把 mode 关到 0，再 drop 能否保证清头 | 不能，源码明确允许不写而成功返回 |
| drop 是否擦掉整份镜像 | 不是，原路径请求首 512 B 失效 |
| 清一次能否保证后续一直没有 WBI | 不能，warm／SSBOOT 制作可重写有效头 |
| 普通关机、reboot、掉电能否代替清头验证 | 不能作保证；本报告未穷尽私有策略及设备启动选择 |
| 清头后修改文件，是否能立即改变当前程序 | 不能，当前进程、映射及 CP RAM 是另外的对象 |
| 现在是否已验证 FX30 真机可安全执行 | 没有；仅完成源码及发布内核的离线兼容性核对 |

## 只读复核

在项目根目录用主机 Python 3 运行；这段只读现有本地文件，验证两平台源文件相同及发布内核身份，不连接任何设备：

```bash
python3 - <<'PY'
from pathlib import Path
import hashlib
import struct
fx = Path('scratch/fx30-qemu-work/oss/linux-kernel')
a7 = Path('sources/sony-ilce7cm2-ver201/extracted/linux-kernel')
paths = [
    'kernel/power/warm.c', 'kernel/power/wbi_raw.c',
    'kernel/power/main.c', 'kernel/power/suspend.c', 'fs/super.c',
    'drivers/udif/mach-cxd900xx/warm.c',
    'drivers/udif/mach-cxd900xx/pm_core.c', 'drivers/udif/bdev.c',
    'include/linux/warmboot.h', 'include/linux/wbi.h',
    'kernel/power/Kconfig', 'kernel/power/Makefile',
]
for name in paths:
    b = (fx / name).read_bytes()
    assert b == (a7 / name).read_bytes(), name
    print(hashlib.sha256(b).hexdigest(), name)
p = Path('scratch/fx30-qemu-work/menu-root/system/vmlinux.bin')
b = p.read_bytes()
assert len(b) == 6610952
assert hashlib.sha256(b).hexdigest() == (
    '6c47049aff99bac2fcab2f43566a5ea26321b153d7e123bdc414e43a773d184c'
)
for name, offset in {
    b'image_drop\0': 0x52cdf8, b'image_mode\0': 0x52ce28,
    b'invl\0': 0x52cac0, b'WBI2\0': 0x52cb38,
}.items():
    assert b[offset:offset + len(name)] == name
assert b'IKCFG_ST' not in b and b'IKCFG_ED' not in b
base = 0xffffff8008080000
for name_off, attr_off, show, store in [
    (0x52ce28, 0x619400, 0x638f8, 0x63150),
    (0x52ce18, 0x619420, 0x63818, 0x63928),
    (0x52ce08, 0x619440, 0x63760, 0x634e0),
    (0x52cdf8, 0x619460, 0x63188, 0x63e28),
]:
    assert struct.unpack_from('<4Q', b, attr_off) == (
        base + name_off, 0o644, base + show, base + store,
    )
for start, end, digest in [
    (0x63150, 0x63188,
     '6a37abf01c7a39ccbc5dd112f5a575f0bcbbd847efbf24c2be39f2c92f770a3e'),
    (0x63ce8, 0x63dc0,
     '707b50f569b49c96b5fb1132f278192df46d9de6586fdce0c14c2cc040d90d88'),
    (0x63dc0, 0x63e28,
     '0980ac2b056fd48358db8aa7a7042f9a8f9c7742c251713faf591656d8c7cc37'),
    (0x63e28, 0x63e70,
     '0e6173fcb08ee3ec6cf836bc4cf6cd8ecaf26b0e15e572f6d2aabb54b7cbf275'),
]:
    assert hashlib.sha256(b[start:end]).hexdigest() == digest
for name, digest in {
    '0800_appli/setting/kemco.txt':
        '141de2bb9ea721700a7844fff741c225d55756819cce101e7b703fcac40d9f5c',
    '0100_config/mount.conf':
        '0ca833d35b80949f17585b37b8db1e35e767ea9f0dcd03c8c1ef747249750a30',
    '0300_partconf/partinf.conf':
        '9c072080269cdec8b0cff12bdfa9e3bb618d7b569e7caf1dd75e24d804fdabf7',
}.items():
    p = Path('scratch/fx30-qemu-work/fw') / name
    assert hashlib.sha256(p.read_bytes()).hexdigest() == digest
print('source equality, fixed kernel, attributes and drop instructions: PASS')
PY
```

本轮验证顺序：原件 SHA 与 A7C2 基线 → 12 文件及原 `.config` 逐字节比较 → 从 FX30 原源码压缩包流式读成员核对（含 `.config`，13 项）→ 原内核属性、四段函数指令／字符串及错误返回分支 → 包内默认值与分区标签。指令工具为本机 Python 3.14.7／Capstone 5.0.7，源码与属性校验使用标准库；未执行原固件代码或重建 kallsyms。

**验证结果：** 上述文档内只读复核命令实际执行 `rc=0`；12 项源码摘要表、4 个属性描述符、4 段函数区间、13 条指令字节表、三份包配置摘要、两平台原 `.config` 相等及本地引用链接均通过核对。源码压缩包所核 13 个成员无差异。没有运行 VM 或任何设备操作；没有改运行代码，因此未重跑功能回归。
