# FX30 HEVC v3 的 ELF 体积账与 compact 接线审计

旧 HEVC v3 比原 `appFw.so` 增加 **22,931,240 B**。其中 **22,545,768 B（98.319%）** 是原 `.rela.dyn` 的 939,407 条记录再次存入新 R 段；不是菜单新增了二十多 MB 的业务代码。新建 RX 空间只有 **1,792 B**，其中非 NOP 指令 1,436 B、NOP 244 B、remote 表字面量 112 B。去掉重定位表的大副本，保留当前菜单语义，才是首要减法；删除符号或 strip 原文件不能解决本次重复存储的根因。

本报告是**旧 v3 构建及源码快照的只读账目**。compact 的后续实现、加载器时序和 VM 验收由主线单独完成；本报告不将尺寸推算记为已生成或已验证的新候选。机器可读账目见 [size-ledger.json](size-ledger.json)。

源码行号固定到审计基线提交`9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331`，避免后续compact实现移动行号后改变引用含义。标为“仅本机未发布”的组合实验只作调用者记录，不是本次公开代码依赖。

## Scope

- 授权依据：用户要求调查 HEVC 增大原因，并明确要求“ELF 不要复制那么多”。
- `in_scope`：本机两份 ELF、旧 v3 manifest、`tools/fx30_elf*` 和五个 HEVC 组件及其调用者；只读解析、独立计数、尺寸闭合、实现接线建议。
- `network_profile=offline`；未连接相机、USB 或物理 SD，未启动 VM，未修改运行代码/工具，未提交。
- 原件和旧候选保持不变。新增工件仅为本报告、JSON，以及本机 `scratch/fx30-qemu-work/hevc-compact-storage/` 的审计脚本。
- 本报告使用普通逆向模板 `flavor=null`；不涉及漏洞定性、IOC 或 ATT&CK。

## 1. 原件、候选与入口证据

| 样本 | 文件大小 B | SHA-256 |
|---|---:|---|
| `runtime/analysis/ui-originals/appFw.so` | 79,032,104 | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| `runtime/analysis/appfw-hevc30/appFw.so`（旧 v3） | 101,963,344 | `8f3960ef9d1171ca5f2bb5354db59dea6f8f76d807ea5b26598757f67509e50b` |
| 差额 | **22,931,240** | 原体积的 29.015% |

**E-imports：**原件为小端 AArch64 `ET_DYN`。独立解析 `.dynsym` 得到 800 个有名字的 undefined dynamic symbols、1 个 defined global/weak dynamic symbol；`DT_NEEDED` 共 16 项，包含 `libc.so.6`、`libdl.so.2`、`libpthread.so.0`、`libstdc++.so.6` 等。加载相关导入含 `dlopen`、`dlsym`、`dlclose`、`__cxa_atexit`、`__cxa_guard_acquire/release`。这是 ELF 结构与依赖边界证据，不是在本机加载 Sony 库。完整依赖表和统计在 JSON 的 `original_structure`。

原件存在 `DT_INIT`，其入口 VA 为 22,617,280；同时有 2,344 B 的 `DT_INIT_ARRAY`。这些事实支持继续研究“小 shim 初始化新增指针”的放置方式，**本审计没有证明哪个 constructor 时刻之前不存在外部读取者**。

## 2. 每个新增字节去了哪里

下表按互不重叠的存储范围计算，合计与实际文件差额完全一致。

| 新增内容 | 字节 B | 说明 |
|---|---:|---|
| 再存一次原 RELA 记录 | **22,545,768** | 原 939,407 条 × 24；新 active 表只改了其中 11 条的 addend |
| 新增 RELATIVE 记录 | 101,568 | 4,232 条 × 24 |
| registry 原容量 | 33,328 | 4,166 项 × 8 |
| registry 新增容量 | 40 | 5 项 × 8 |
| alias/owner 原容量 | 16,664 | 4,166 项 × 4；含义是 primary ID → parent owner |
| alias/owner 新增容量 | 20 | 5 项 × 4 |
| primary cache 原容量的零文件字节 | 99,984 | 原缓存位于 `.bss`，新段把这份容量实体化到文件中 |
| primary cache 新增容量 | 120 | 5 项 × 24 |
| HS/quality 菜单行 | 2,280 | 15 行 × `0x98` |
| normalization 数据 | 476 | 规则、state、island、trigger/target adjacency |
| RX 分配 | 1,792 | 含 NOP 和 112 B remote literals |
| 新 program header table | 560 | 10 项 × 56 |
| 段间对齐文件填充 | 128,640 | 4,312 + 63,744 + 60,584 |
| **总计** | **22,931,240** | **sum_verified=true** |

原 `.rela.dyn` 仍原样存在于原文件范围；旧构建没有把它搬走腾出空间。它另外在尾部放了一份 active 表，并令 `DT_RELA/RELASZ/RELACOUNT` 和对应 section header 指向新位置。这就是接近一整份重定位表的净增长。

### 2.1 新增三段

| flags | file offset | filesz / memsz B |
|---|---:|---:|
| RX | 79,036,416 | 1,792 |
| RW | 79,101,952 | 136,024 |
| R | 79,298,560 | 22,664,784 |

新 R 段的 22,664,784 B = 新整张 RELA 22,647,336 + owners 16,684 + 规则 204 + program headers 560。不存在另一份未记账的大媒体/菜单资源。

### 2.2 小表复制与真实新增的区别

- registry 共 4,171 项。原容量内有 **4,154 项 target 完全不变**，12 项改指向复制的 HS/quality 行；新增容量 5 项含两个保留 fallback ID `0x1046/0x1047` 和三个新菜单 ID `0x1048/0x1049/0x104a`。不能因为两个 fallback 是 dummy 就当作未使用空间改写。
- owner/cache/registry 三个数组总共 150,156 B，其中扩容本身只有 **180 B**，原容量重建占 149,976 B。cache 的 99,984 B 是把原来 `NOBITS` 容量新写成零，不是从原 ELF 复制了同尺寸文件内容。
- HS 菜单行：6 旧行 912 B + 2 新行 304 B。quality 行：6 旧行 912 B + 1 新行 152 B；总 2,280 B。旧行仍可能有必要共同组成连续数组，不应为省不足 2 KB 改动菜单寻址策略。
- normalization 476 B 中，旧 standard rows 120 B、新 standard rows 48 B、新 quality rules 36 B、state/island 128 B、旧 adjacency 指针 128 B、新 adjacency 指针 16 B。
- 原 RELA 的 22 MB 冗余和这些 KB 级连续数组不是同一规模的问题；首轮 compact 可先保留小表的现有语义。

## 3. 新增 4,232 条 RELATIVE 的来源

`patch-appfw-hevc30.patch_bytes()` 先合并 `menu.prepare()` 和其余四个 `prepare()`，再一次调用公共 `extend()`。独立重跑这些只读 `prepare()`，得到的分配与 manifest 一致。

| 组件 / chunk | 条数 | RELA 字节 |
|---|---:|---:|
| menu / `hevc_menu_rows` | 23 | 552 |
| menu / `hevc_menu_registry` | **4,171** | **100,104** |
| quality / `hevc_quality_rows` | 14 | 336 |
| exclusion / `hevc_quality_normalization_states` | 5 | 120 |
| exclusion / `hevc_quality_normalization_island` | 1 | 24 |
| exclusion / `hevc_quality_normalization_trigger` | 9 | 216 |
| exclusion / `hevc_quality_normalization_target` | 9 | 216 |
| consumers / RX only | 0 | 0 |
| matching / RX only | 0 | 0 |
| **总计** | **4,232** | **101,568** |

registry 自身只有 33,368 B，却带出 100,104 B 的新 RELA。原因是把完整 registry 每个槽声明为 `Relative`，即使 4,154 项仍指向原记录。除 registry 外只剩 **61 条 / 1,464 B**。

源码锚点（行号是 JSON 记录 hash 对应的旧实现快照；后续 compact 可能改行号）：

| 文件 / 行 | 行为 |
|---|---|
| [`tools/patch-appfw-hevc30.py:23`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/patch-appfw-hevc30.py#L23) | 聚合各组件 chunks/relatives 并调用 `extend` |
| [`tools/fx30_hevc_menu.py:111`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_hevc_menu.py#L111) | 复制 8 行、完整 registry、owners 和 cache |
| [`tools/fx30_hevc_menu.py:147`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_hevc_menu.py#L147) | 为 registry 全部 4,171 项创建 RELATIVE |
| [`tools/fx30_hevc_quality.py:94`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_hevc_quality.py#L94) | 7 行各 2 个指针，共 14 条 |
| [`tools/fx30_hevc_exclusion.py:50`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_hevc_exclusion.py#L50) | state/island/adjacency 共 24 条 |
| [`tools/fx30_elf.py:254`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_elf.py#L254) | `new_rela_size = old.rela_size + len(relatives)*24` |
| [`tools/fx30_elf.py:321`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_elf.py#L321) | old prefix + 新条目 + old suffix，再存入尾部 |
| [`tools/fx30_elf.py:335`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_elf.py#L335) | 切换 active RELA 动态标签 |

## 4. 能否不加 initializer，直接找原槽位

本轮查到的几个捷径没有足够容量，或实际已被占用：

| 检查 | 结果 | 对 compact 的含义 |
|---|---|---|
| 原 `.rela.dyn` 类型 | RELATIVE 926,874、ABS64 12,499、GLOB_DAT 34 | 没有 `R_NONE` |
| 原 `.rela.dyn` 全零记录 | 0 | 没有可直接转作新增重定位的空条目 |
| 原 `.rela.dyn` 重复 `r_offset` | 0 | 不能删重复 slot 腾空间；相同 target 不等于重复 relocation |
| `.rela.dyn` 后方空隙 | **0 B** | 下一字节就是 `.rela.plt` |
| `.rela.plt` | 731 项、17,544 B；729 JUMP_SLOT、2 TLSDESC，`R_NONE=0` | 全是有效记录；不能把 PLT 数据当空槽 |
| LOAD `filesz` 内不属于任何 section/header 的 gap | 6 段，共 29 B，最大 12 B，全部 RX | 容量不够；此结构筛选本身也没有证明 gap 未被代码引用 |
| 原 registry 末尾后 5 槽 | 均为非零指针且有原 RELATIVE | 原位加 5 项会覆盖有效指针 |
| 原 owner 末尾后 5 项 | `538,538,543,543,543` | 原位扩容会覆盖既有表数据 |
| 原 `.bss` 大片零值 | 有 86,356,672 B | 现有运行状态空间；零值不能证明未使用，不能自行拿来当新数据区 |

原 registry 末尾 VA 为 `0x480f0f0`，后 5 槽的原 RELATIVE 均在 JSON `array_boundaries.registry` 中。owners 的相邻值也已保存。没有把“看见零”提升为“可以写”。

有一种规模更小但涉及更多 ELF 调度修改的理论替代：搬迁 17,544 B 的 `.rela.plt`，将其旧区域用于延长 `.rela.dyn`。它只有 **731 条**容量，现有 4,232 条不够；只有同时消除大部分 registry 重定位后才值得另做验证。它还要核对 `DT_JMPREL/PLTRELSZ`、对应 section 和顺序。本轮未验证或推荐把这条复杂路线作为首选，也不据此断言所有非 constructor 方案都不可能。

## 5. 最小减法与必须接线的调用者

建议首轮保留原两个 LOAD 和老菜单记录，**原 `DT_RELA` 地址、长度、计数保持不变**，新增地址只交给小 initializer：

1. 原有 11 个 active pointer retarget 直接修改**原 RELA** 的 addend，并更新原 raw slot。无需为这 11 条复制整张表；它们仍由系统动态链接器执行。
2. 新 chunks 里的指针由 shim 做 `load_bias + target_VA` 初始化；新 fixup 元数据只描述新槽。不能把这 11 个已有重定位槽再做一次 `+bias`。
3. 原 `DT_INIT`/`DT_INIT_ARRAY` 调用顺序与 ABI 保持可追溯，并证明所有新增指针在首个 consumer 之前已完成初始化。失败、重入、第二次 `dlopen` 或运行期重复初始化的行为也要有明确判据。
4. 首轮可继续保留 150 KB 的连续 registry/owner/cache，以减少菜单语义变化。下一步若还需缩小，再考虑从已重定位的原 registry 复制旧容量、只修 15 个新目标，并把缓存放在**明确声明的新 `memsz`/NOBITS**，不要复用原 BSS 猜测空洞。
5. 选择无 libc 依赖的 initializer 时，直接 PC-relative 取 load bias/新元数据即可；没有必要为一个小循环新引入 `dlopen` 或网络/文件依赖。具体指令与加载器时序由实现验证。

**几何推算，非新候选：**仅保持旧三段起点及所有非 RELA chunks 不变、拿掉新整张 22,647,336 B RELA，文件尾会变为 **79,316,008 B**，比原件大 **283,904 B**。initializer 与新 fixup 元数据尚未计入；4,232 个 `(slot,target)` 的 16 B 明细也只有 67,712 B。由此可知“数百 KB 级新增”有明确存储基础，但最终大小与运行结果必须以 compact 实物为准。

### 5.1 共享解析、写入与 verifier

| 调用者 | 当前强依赖 | compact 必须处理 |
|---|---|---|
| [`fx30_elf.Elf.__init__`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_elf.py#L40) | `rela_bytes` 专指 active `DT_RELA`，要求 RELATIVE prefix 与 `DT_RELACOUNT` 精确一致 | 保持它仍只表示真实动态表；不要把 constructor fixup 混成“active RELATIVE”证据 |
| [`fx30_elf.extend/verify_extension`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_elf.py#L225) | 新表在尾部、动态标签切换、6 项 metadata whitelist、完整旧 prefix/suffix、新相对记录逐条存在 | 为 compact 使用明确的 storage 格式/分支；校验原表保持原位、新 `DT_INIT` 和新 fixup 的映射/内容，不再强制全表克隆 |
| [`fx30_elf_edits.apply_existing`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_elf_edits.py#L26) | 从旧表枚举 old index，写 `new.rela_off + index*24 + 16`；只允许原文件和新 RX 语义编辑 | 原表不搬迁时旧 index 仍可用，但文档不能再说“copied active RELA”；新增 initializer/metadata whitelist 和合法写区必须一并校验 |
| [`menu._relatives/verify`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_hevc_menu.py#L64) | `verify` 只从 `Elf(candidate).rela_bytes` 找 4,232 中的 menu 指针，并要求 raw word 与 active addend 相同 | 原槽核对真实 RELA；新槽核对 shim 初始化计划及独立加载后的指针值。继续检查 duplicate slot、指针 target、权限与原表保全 |
| [`quality.verify`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_hevc_quality.py#L252) | 14 个新行指针和旧 parent retarget 全从 `new.rela_bytes` 获取，`found == required` | 拆清旧槽与新槽的初始化来源；不可仅删除 missing-active 检查就宣称通过 |
| [`exclusion.Reader/verify`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_hevc_exclusion.py#L115) | `Reader(original)` 用原 RELA 还原 header；candidate verifier 主要检查 raw 指针、行数及保留项 | 原件 Reader 不需改；compact 的通用 initializer verifier 仍应完整覆盖 24 个新指针，不能把当前 raw 检查误当为运行时有效 |
| [`consumers.verify`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_hevc_consumers.py#L217)、[`matching.verify`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/fx30_hevc_matching.py#L118) | 无新 RELATIVE；只检查 RX 代码/literal、原 LOAD 和来源身份 | 不需要因为取消 RELA 复制改业务字节；新增 RX 位置变化时重新链接 ADRP/B/BL，并保留范围检查 |
| [`patch-appfw-hevc30.patch_bytes`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/tools/patch-appfw-hevc30.py#L23) | 组合 storage 与 semantic edits，回放 records 后再 `verify_extension` | 构建器必须传同一 compact 模式给存储/组件验证；反向恢复 whitelist 后核对完整原件 |
| `tools/patch-appfw-combined.py:22`（仅本机未发布实验，不属于本次代码） | 固定旧 v3 hash、`HEVC_SIZE=101963344`，并 canonical rebuild | 若纳入 compact 联动就需换成明确新 profile 和独立身份判据；不能只松开旧 hash/长度检查 |

`Elf.rela_bytes` 是“由 loader 消费的动态重定位”的事实接口。较小初始化方案可以新增独立 fixup 证据接口，但不应让老 verifier 从它读到伪造的 RELA 再声称 loader 已重定位。

### 5.2 测试与固定工件

- [`test_fx30_elf.py:26`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/runtime/analysis/test_fx30_elf.py#L26)：现有 host-loader fixture 只验旧 `extend` 的动态新 RELATIVE；compact 应增加初始化时序、指针实际值、constructor 原链和不重复加 bias 的独立证据。
- [`test_fx30_hevc_menu.py:131`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/runtime/analysis/test_fx30_hevc_menu.py#L131)：`retarget_in_candidate()` 的破坏测试只能改动态 RELA；compact 下新增槽必须改 initializer 计划后仍被 verifier 拒绝，不能让这类测试失去覆盖。
- [`test_fx30_hevc_quality.py:209`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/runtime/analysis/test_fx30_hevc_quality.py#L209)：14 指针语义不变，但存储/初始化断言需要新来源；共享 registry 测试在第 361 行仍需维持。
- [`test_fx30_hevc_exclusion.py:40`](https://github.com/chocotan/fx30-qemu/blob/9ac16c0b9bf8e58d49dd7de6e4e8d715f4de5331/runtime/analysis/test_fx30_hevc_exclusion.py#L40)、consumers/matching tests：都有 `extend → apply_existing → verify`，需要同模式调用，避免生产构建 compact、测试却只跑旧 clone。
- `runtime/analysis/test_fx30_appfw_combined.py:33`（仅本机未发布） 和本地 combined 工具固定旧候选身份；如果本轮不修改 combined，必须明确其仍只支持旧 v3。
- 旧 `candidate-static.json`、菜单 VM evidence、旧 manifest 和旧截图应作为旧 v3 历史证据保留，不覆盖其 hash 来假装 compact 已经过验收。`reproduce.py` 的原菜单操作不直接依赖 RELA，后续应核实它实际启动的新 profile 与 ELF 摘要。

## 6. 复现与本轮验证

需要本地自行取得的原件和旧 v3 私有工件；公开报告不附 Sony ELF。仓库根下以下代码只读原件和 manifest，可独立复算主账、全部原 RELA 类型及重复槽：

```bash
python3 - <<'PY'
from collections import Counter
import json
from pathlib import Path
import sys
sys.path.insert(0, 'tools')
from fx30_elf import Elf, PH, RELA, sha256
root = Path('runtime/analysis')
a = (root / 'ui-originals/appFw.so').read_bytes()
b = (root / 'appfw-hevc30/appFw.so').read_bytes()
s = json.loads((root / 'appfw-hevc30/manifest.json').read_text())['storage']
x, y = Elf(a), Elf(b)
assert sha256(a) == '72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883'
assert sha256(b) == '8f3960ef9d1171ca5f2bb5354db59dea6f8f76d807ea5b26598757f67509e50b'
cursor, padding = len(a), 0
for segment in s['new_segments']:
    padding += segment[2] - cursor
    cursor = segment[2] + segment[5]
chunk_bytes = sum(p['size'] for p in s['chunks'].values())
assert cursor == len(b)
assert len(b)-len(a) == chunk_bytes + y.rela_size + s['phnum']*PH.size + padding
slots = Counter(slot for slot, _, _ in RELA.iter_unpack(x.rela_bytes))
print({'growth':len(b)-len(a), 'old_rela':x.rela_size, 'new_rela':y.rela_size,
       'chunks':chunk_bytes, 'headers':s['phnum']*PH.size, 'padding':padding,
       'new_relative_by_chunk':dict(Counter(r['chunk'] for r in s['relative_relocations'])),
       'old_types':dict(Counter(info & 0xffffffff for _, info, _ in RELA.iter_unpack(x.rela_bytes))),
       'duplicate_slots':sum(v-1 for v in slots.values() if v>1)})
PY
```

本机完整审计脚本位于项目根的 `scratch/fx30-qemu-work/hevc-compact-storage/audit-storage.py`；它额外独立运行五个 `prepare()`、比对旧与新 RELA 扣除插入段后的 939,407 条序列、核对 11 个 addend 改动、逐项分析 RX 和数组边界，并以 assert 保证账目闭合。本轮已执行通过。该 scratch 路径是本机研究记录，不是公开仓库依赖。

本轮验证包括：两份 ELF 摘要、manifest 身份、5 组件 prepare 输出、原表完整保留、新表对应关系、全新分配的文件/VA 映射、按 24 B RELA 计数、无重叠分类和总差额闭合。没有运行旧 HEVC 功能 VM 或重复菜单用例；本报告没有变动可执行代码。

## 7. Evidence → Finding → Path

| Evidence | source_ref / content_hash | repro_command / 观察 |
|---|---|---|
| E-identity | 两份 ELF，摘要见第 1 节；manifest hash 见 JSON | 第 6 节代码；原 79,032,104 B、旧 v3 101,963,344 B |
| E-storage | [size-ledger.json](size-ledger.json)；脚本/工具 hash 见其 `audited_source_sha256` | 上述命令及本机完整审计脚本；差额逐字节闭合 |
| E-producer | 五个 `prepare()` 与 manifest `relative_relocations` | 本机完整审计脚本；23 + 4171 + 14 + 5 + 1 + 9 + 9 = 4232 |
| E-gap | 原 RELA、section headers、LOAD、registry/owner 边界 | 本机完整审计脚本；无 R_NONE、无重复 slot、无紧邻 gap、相邻数组已占用 |
| E-imports | 原 `.dynamic/.dynsym/.dynstr`；样本 hash 见第 1 节 | 本机完整审计脚本；16 依赖、800 有名 undefined、已有 INIT/INIT_ARRAY |
| E-callers | 第 5 节源码锚点；旧源码 hash 见 JSON | `rg -n 'rela_bytes|verify_extension|relative_relocations|HEVC_SHA256|HEVC_SIZE' tools runtime/analysis/test_fx30*` |

| Finding | severity / evidence_ids | confidence / location / status |
|---|---|---|
| F-copy：主要增长来自再次保存原动态重定位 | `n/a_re`；E-identity、E-storage、E-producer | high；`fx30_elf.extend`；validated（静态存储结论） |
| F-slots：没有支持当前 4232 条新增记录的已证明原空槽 | `n/a_re`；E-gap、E-producer | high；原 `.rela.dyn/.rela.plt` 和原数组边界；validated（限定于本轮已检查位置） |
| F-compact：保留原 RELA、小 initializer 处理新槽可大幅减体积 | `n/a_re`；E-storage、E-imports、E-callers | medium；新 storage profile；candidate（待实现和加载时序验证） |
| F-verifier：现有 menu/quality verifier 强依赖新增槽也出现在动态 RELA | `n/a_re`；E-callers、E-producer | high；menu.verify / quality.verify；validated（源码契约结论） |

**P-size，`path_type=callflow`：**用户 HEVC patch → `patch_bytes` 合并五个 prepare（E-producer）→ `extend` 给所有新槽建 RELATIVE → 把完整原表 prefix/suffix 加入新表（E-storage，F-copy）→ 动态标签转向尾部新 R 段 → 原表仍留在原处（E-gap）→ 文件增加 22,931,240 B（E-identity）。

审计时间线：核对两份工件身份 → 独立闭合尺寸账 → 拆分 4232 个槽 → 核对原空槽与数组边界 → 追共享 verifier/callers → 保存报告与 JSON。所有步骤仅本机离线。

剩余风险：storage 审计不证明 compact 的 constructor 时序、运行期菜单指针或 HEVC 编码可用；这些必须由新候选的独立加载与原 AP 消费证据验收。
