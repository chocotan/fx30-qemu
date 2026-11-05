# FX30 HEVC compact ELF：加载器与初始化时机审核

> 范围：本机只读 FX30 6.01 原件、派生文件与 glibc 2.25 源码。允许写入本报告和独立 scratch 证据；不连接 USB、不写相机/物理 SD、不提交或推送。本文是主线紧凑构建的独立审核，不能替代实际 QEMU 验收。`flavor = null`。

## 结论

**在原 `appFw` 的 `DT_INIT` 前初始化新增 RW 指针槽，是有原加载器依据的减重方案。** 原 `.rela.dyn` 不必复制；原有指针的 `R_AARCH64_RELATIVE` addend 可留在原表定点改写，新增槽可以用一个小型 RX 初始化器逐个写入。原 `DT_INIT=0x1591cc0` 和原 `init_array` 必须继续按原顺序执行。

两个边界不能省略：依赖库构造函数在 `appFw` 自身初始化前执行；RELRO 在此之前已保护。新槽因此必须在独立 `PF_R|PF_W` 段、旧 `PT_GNU_RELRO` 保护范围之外。依赖闭包没有导入 `Application_System_Init`，但这不是对任意运行期回调的完整排除证明。

现有 builder 的“PHDR 最多一页”是本地实现策略，**不是 glibc 2.25 的硬限制**。2.25 的初始文件缓存实际为 832 B；PHDR 不在缓存内时，会 `lseek(e_phoff)` 后单独读取 `e_phnum * sizeof(Phdr)`。

## 原件与证据定位

下列地址均为 ELF link-time VA；`appFw` 的第二个 LOAD 起 file offset 与 VA 相差 `0x10000`，不要把它们混用。

| 对象 | 长度 | SHA-256 |
|---|---:|---|
| FX30 6.01 原 `appFw.so` | 79,032,104 | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| 现有 HEVC v3 | 101,963,344 | `8f3960ef9d1171ca5f2bb5354db59dea6f8f76d807ea5b26598757f67509e50b` |
| FX30 随包 `ld-2.25.so` | 120,616 | `90b4fe734ba7faa08d4591b1363bff478e7bde399a821fc0b2d021c062a58a9a` |
| 本地 Sony source RPM 中的 `glibc-2.25.tar.xz` | 见本地源包 | `067bd9bb3390e79aa45911537d13c3721f1d9d3769931a30c2681bfee66f23a0` |

源码来自已有 `analysis/source-audit/nested/067bd9bb…`，溯源记录为 `sony-target-dev-glibc-2.25-14000006.src.rpm!glibc-2.25.tar.xz`，`14000106` 同样包含该 tar。**没有把这个源包宣称为 FX30 6.01 loader 的逐位可复现构建**；关键行为另以 FX30 shipped loader 指令核对。

私有复核证据放在项目根下 `scratch/fx30-qemu-work/hevc-compact-loader/`：

- `elf-identities.json`：原件/v3/ld 的 hash、动态表和 PHDR。
- `dependency-audit.json`：原 `appFw` 的 38 个对象 DT_NEEDED 闭包，无缺件；每件保存身份、依赖、IFUNC、COPY/IRELATIVE 与 app 入口导入检查。
- `ld-2.25.asm`：原 loader 的反汇编，供下列有限地址复查。
- `shipped-loader-regions.json` 与同名 `.asm`：有限 PHDR/init/RELRO 指令区的原件摘要与地址。
- `source-file-hashes.json`：8 个实际读取的 glibc 2.25 源文件的大小和摘要。
- `audit-check.json`：输入未变、源码/有限指令区摘要、依赖闭包和分支距离断言的集中核验结果与工具版本。
- `glibc-2.25/`：仅提取本审核需要的 loader 源文件，没有修改原 archive。

公开报告不分发这些固件原件或源代码副本。后续主线发布时需选取不含固件的摘要证据。

## E-imports：原库导入、导出和重定位

`appFw` 是 little-endian ELF64 AArch64 `ET_DYN`，动态符号共 804 个；有 800 个非空 undefined imports。16 个 `DT_NEEDED` 包括 `libNetCommon.so`、`libGOConnectionManager.so`、`AdjChkConfig.so`、`libqrencode.so`、`libInfraSKD.so`、`libCertificateManager.so`、`libssl.so.3`、`libpng.so.16`、`libjsoncpp.so.24`、`libpthread.so.0`、`libstdc++.so.6`、`libm.so.6`、`libdl.so.2`、`libgcc_s.so.1`、`libc.so.6`、`librt.so.1`。

原库仅一个全局/弱定义导出：`Application_System_Init@0x16ef760`。HEVC 的内部表及新增槽不会通过新增动态符号暴露给依赖。

| 表 | 记录数 | 类型/数量 |
|---|---:|---|
| `.rela.dyn` | 939,407 | `RELATIVE(1027)=926,874`；`ABS64(257)=12,499`；`GLOB_DAT(1025)=34` |
| `.rela.plt` | 731 | `JUMP_SLOT(1026)=729`；`TLSDESC(1031)=2` |
| 原 app IFUNC / COPY / IRELATIVE | 0 / 0 / 0 | 未发现 relocation-time app resolver |

注意 `TLSDESC=1031` 不是 `IRELATIVE=1032`。依赖闭包中 `libpthread.so.0` 定义五个 IFUNC：`siglongjmp`、`vfork`、`__vfork`、`longjmp`、`system`；不得泛称“所有依赖都没有 IFUNC”。38 个对象未发现 COPY 或 IRELATIVE 记录，也没有对象以 undefined symbol 导入 `Application_System_Init`。

这五个 pthread IFUNC 的四个不同入口为 `0x10a10`（longjmp/siglongjmp）、`0x10f90`、`0x10fa0`、`0x126f8`；每个只有 `ADRP x0; LDR x0,[GOT]; RET` 三条指令，没有进入 AP 的调用。它们返回下层实现地址，不会主动消费 HEVC 新表。此结论只针对已核对原件，不泛化到其他版本或新增 IFUNC。

## F-init：初始化顺序和 ABI

原动态表：

| 动态项 | 原值 |
|---|---|
| `DT_INIT` | `0x1591cc0` |
| `DT_INIT_ARRAY` / `DT_INIT_ARRAYSZ` | `0x3d23d38` / 2344 B（293 槽） |
| `DT_FINI` / `DT_FINI_ARRAY` | `0x2f8bba8` / `0x3d24660` |
| `DT_RELA` / `DT_RELASZ` / `DT_RELACOUNT` | `0xd2d0` / 22,545,768 B / 926,874 |

glibc 2.25 `elf/dl-init.c:24–73` 的 `call_init` 先调用 `l_addr+DT_INIT`，然后从索引 0 开始调用每个 `DT_INIT_ARRAY`。参数类型为 `void (*)(int argc, char **argv, char **env)`；`_dl_init:108–121` 逆序走 `l_initfini`，依赖先于对象本身，循环依赖顺序未定义。

FX30 shipped loader 对照：

- `0xd4a0` 是 `call_init` 形态入口；`0xd4c8` 取 `l_info[DT_INIT]`。
- `0xd4f0–0xd508` 读取原 tag 值，叠加 `l_addr`，将 argc/argv/env 分别放入 `w0/x1/x2` 后 `blr x3`。
- `0xd50c–0xd554` 读取 `DT_INIT_ARRAY` 与大小，每项同样传三参数调用。
- `0xd66c–0xd6a4` 逆序走 initfini，调到 `0xd4a0`。

原 app `.init@0x1591cc0` 只有 20 B：保存 FP/LR，调用 `0x16e9df4`，恢复并返回。该被调例程只检测 `__gmon_start__` 的 GOT 槽，非空则尾调 PLT。需要保留这段原入口，不要把它当成可覆盖的无效 padding。

初始化器可仅使用 caller-saved `x3–x17`（避免平台寄存器 `x18`），不碰 x0–x2、SP、LR、x19–x29、SIMD callee-saved 状态，完成后 `br` 到 `base+原DT_INIT`。若采用 `bl` 或 C helper，必须显式保存/恢复对应状态。尾调路径不能先改 LR。

## F-relro：写保护早于初始化

glibc 2.25 `elf/dl-open.c:390–425` 先完成 `_dl_relocate_object`；`elf/dl-reloc.c:303–328` 在重定位尾部调用 `_dl_protect_relro`，然后 `dl-open.c:564` 才 `_dl_init`。

FX30 shipped loader 同样有此保护：`0xa2d8–0xa300` 按真实页大小向下对齐 `l_addr+l_relro_addr` 和末端；`0xa320–0xa324` 用 `PROT_READ=1` 调到 mprotect wrapper `0x16400`。`0xa660–0xa678` 先置 `l_relocated` 并检查 `l_relro_size`，非零走 `0xaac0–0xaac4` 调用 `0xa2d8`。`0x11998–0x119a8` 是 dlopen 路径把 argc/argv/env 交给 `_dl_init@0xd5d8` 的调用。

原 `PT_GNU_RELRO` 声明区为 `[0x3d23d38, 0x47d0000)`；实际保护以 loader 页大小向下对齐起止。新槽需要是新 `PT_LOAD(RW)` 的完整 file-backed 8 B 对齐范围，并且不能与旧 RELRO 及任何其他 LOAD 的页级映射重叠。不推荐在 shim 中临时 mprotect 旧 RELRO。

原第二个 LOAD 的内存末端为 `0x9dc99f8`，其大块 BSS 必须保持。新增 LOAD 的起点需要从**旧内存末端**向上对齐，不能按原文件长度选 VA，避免覆盖 `.bss`。

## F-phdr：追加 LOAD 与 PHDR 读取

glibc 2.25 `elf/dl-load.c:86–96` 初始 `FILEBUF_SIZE=832`；`:1022–1034` 在 PHDR 不在已读缓存内时单独 seek/read。`:1041–1100` 扫描全部 program headers，记录 `PT_PHDR`、`PT_LOAD`、`PT_DYNAMIC`，并检查 LOAD 的 align 与 offset/VA 同余。`:1220–1239` 若无可映射 PHDR 会自行复制到 malloc 内存，否则给 PT_PHDR 地址加 base。

原 app 有 6 个 PHDR（336 B）。新构建应给追加 PHDR 表提供真实 file-backed R/RX 映射、正确 `p_vaddr/p_offset`，并在 `e_phoff/e_phnum` 指向该表；旧原 LOAD、RELRO 和节表可以逐位保留，原 dynamic 除 `DT_INIT` 外无需改变。PT_LOAD 按 VA 排序，避免页级覆盖。保留一页以内的表作为 builder 上限是可行的，但报告/代码注释不应把它描述成 glibc 限制。

FX30 shipped loader 对应 `0x4dd0–0x4e04`：取 `e_phnum`，以 56 相乘，检查 `e_phoff+表长` 与当前缓存长度；超出则跳 `0x5218`。`0x5228–0x5248` 先 `lseek@0x161f8`（syscall 62），再 `read@0x161a0`（syscall 63）并核对实际读取表长。因此文件尾 PHDR 无需被复制到 ELF 第一页。表放大仍会增加 alloca/扫描负担，不能把“无一页硬门槛”理解成允许无界表。

别名 PT_LOAD 也能把原 `.rela.dyn` 文件页映射到新 VA，再接少量尾记录，减少磁盘复制，但它要改 `DT_RELA/RELASZ`、处理原表终点 `0x158d838` 的非页对齐尾部，并保持新旧段页映射与 RELA 连续布局。原段 `p_align=0x10000`，不同 loader 页大小还会改变需复制的最后一页大小；新段仍增加约22MB虚拟别名范围。它不是“原表后面直接 append”这一行修改，且不满足本轮保持原动态重定位项的优先约束。本次不实施该备选，也不把它报告成已加载通过。

## F-base：ASLR 与初始化器要求

`elf/dl-map-segments.h:35–66` 对 ET_DYN 先为整个映射范围预留空间，并定义 `l_addr = l_map_start - first.mapstart`。原 app 第一个 LOAD 的 link VA 为 0，因此可由 `runtime(某个shim标签) - linkVA(同一标签)` 恢复 base。

`ADR` 只覆盖 ±1 MiB；`ADRP+ADD` 的目标页差覆盖 ±4 GiB，且应加上完整 low12；直接 `B` 为 ±128 MiB。原库内存末端 `0x9dc99f8` 向上64KiB对齐后最早 RX VA 为 `0x9dd0000`；从这里到 `.init@0x1591cc0` 的差为 **−142,861,120 B**，已超出 B 范围，宜用 `base+原DT_INIT` 的间接 `br`。PC/目标必须以同一 label 计算，不能拿页基址减完整 VA。

小表存 `(slot_linkVA,target_linkVA)`；两者运行时都加 base，仅初始化显式声明的新 `Relative` 槽，未声明的零槽保持零。如果显式声明的 target link VA 恰好为 0，含义是 ELF base，不能把它误当成空槽跳过。运行时重复调用仍应把 `base+target` 写入，而不能对已有槽值再加 base。ASLR 基址不能写死为上一次 QEMU 映射值。

当前 v3 恰有 4,232 条新增 Relative；每对 16 B 时小表为 67,712 B，而现有做法的新 RELA=22,545,768+4,232×24=22,647,336 B。原库→v3 增长共22,931,240 B，因此避免复制原 RELA 会消除主要增长，剩余新表、code 和对齐仍需独立计数。这是存储账，不等于紧凑候选已经构建或通过验收。v3 另有11个原 RELATIVE pointer retarget，可修改原 addend 后保留原 RELACOUNT。

## 本机复现与已做核验

在项目根目录执行，下列命令只读原件：

```bash
readelf -W -l -d scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0xd4a0 --stop-address=0xd5d8 scratch/fx30-qemu-work/rootfs/lib/ld-2.25.so
aarch64-linux-gnu-objdump -d --start-address=0xa2d8 --stop-address=0xa358 scratch/fx30-qemu-work/rootfs/lib/ld-2.25.so
aarch64-linux-gnu-objdump -d --start-address=0x4dd0 --stop-address=0x4e08 scratch/fx30-qemu-work/rootfs/lib/ld-2.25.so
aarch64-linux-gnu-objdump -d --start-address=0x5218 --stop-address=0x525c scratch/fx30-qemu-work/rootfs/lib/ld-2.25.so
python3 -m json.tool scratch/fx30-qemu-work/hevc-compact-loader/audit-check.json
```

集中断言通过：原 app/ld 摘要未改变；8个源文件摘要一致；7个有限 loader 指令区摘要一致；依赖闭包38对象无缺件/无 COPY或IRELATIVE/无 app入口导入；app只有一个导出且无IFUNC；最小新增 RX 与原 `.init` 的距离超出 B 范围。这些是静态核验，`binary_loader_executed=false`。

## 应测项与边界

1. 静态比较原 `DT_RELA/RELASZ/RELAENT/RELACOUNT`、原 LOAD/BSS、旧 section headers 均保持；仅已授权 old RELATIVE addend 和旧 pointer slot 定点变化。
2. 对新增所有槽检查 RW、8 B 对齐、无重叠、目标在合法原/新映射内；核对真实新表计数及不应初始化的零槽。
3. 对 shim 做隔离 CPU 验证：多组非零/高位 ASLR base、寄存器/SP/LR保持、全部槽值、原 DT_INIT 尾调目的。此审核尚未执行这项。
4. 用 FX30 的实际 `ld-2.25.so` 装载派生 DSO/完整 app，检查 PHDR 在文件尾、BSS保持、RELRO与新 RW 权限，观察原 init / init_array / `Application_System_Init` 顺序。此审核尚未执行实际装载。
5. 主线集中 QEMU 验证 HEVC 29.97p/25p 菜单与完整 getter/quality route；该业务验收与 loader 层成功分开。

没有证据支持“依赖构造函数绝不会通过运行期回调提前进入 app 隐藏表”；已排除普通动态符号直接引用和 app 内 relocation-time resolver。这条剩余风险需以上述实际装载/原 AP 验收收敛。

## Evidence → Finding → Path

| Evidence | source_ref / 复现 | Finding | 置信度 / 状态 |
|---|---|---|---|
| E-imports | `readelf -Ws/-Wr 原appFw`；私有 `dependency-audit.json` | F-init 前置 resolver 风险已缩小；app 自身没有 IFUNC/COPY/IRELATIVE | high / 已静态核对，任意回调未知 |
| E-init | glibc 2.25 `dl-init.c`；FX30 ld `0xd4a0–0xd6a4` | shim 先于原 init/init_array，参数为 argc/argv/env | high / 源与原指令一致 |
| E-relro | 2.25 `dl-open.c`、`dl-reloc.c`；FX30 ld `0xa2d8–0xa354,0xa660–0xa678,0xaac4` | 新槽必须在旧 RELRO 之外的 RW | high / 源与原指令一致 |
| E-phdr | 2.25 `dl-load.c:86–96,1022–1034,1220–1239`；FX30 ld `0x4dd0–0x4e04,0x5218–0x5258` | 无“一页”硬限制 | high / 源与原指令一致 |
| E-base | 2.25 `dl-map-segments.h`、原 LOAD | base 恢复和 VA/offset/BSS 边界 | high / 静态事实，具体 shim 待验 |

P-loader（`path_type=callflow`）：PHDR读取 → LOAD映射/BSS补零 → 现有重定位 → RELRO保护 → 依赖构造函数 → 新 DT_INIT shim → 原 DT_INIT → 原 init_array → 外部显式调用 `Application_System_Init`。

本轮记录：先锁定三件原件摘要；再统计原/依赖符号和重定位；从已有 Sony RPM 的原2.25 tar提取有限源码；最后对照 shipped ld 初始化与 ABI，落本报告。最初误以为缓存中已经完整解出的 `glibc-2.25/` 可直接读 loader 文件，实际只缓存少量命中文件，转而从原 tar 定向提取；请求不存在的 `elf/dl-sort-maps.c` 返回 KeyError，其余8个目标文件成功提取，失败保留且未作为证据。

没有运行真机或完整 VM，没有修改 tools/runtime；当前结论是加载器层方案依据，不能宣称候选已通过菜单、编码或实机验收。
