# FX30 6.01：IMDB 服务屏蔽与 A7C2 observer 移植审计

FX30 可以使用与 A7C2 一致的十项服务 target-mask 补丁。先前“FX30 表布局不支持该补丁”的否定结论来自把表头字段误当文件名指针；本轮用原二进制的 API 和消费方纠正了它。补丁只改变十个目标位字段的低字节，保留依赖库、函数代码、字符串、重定位和 ELF 初始化数组。**这是一项经过主机自检的启动基线补齐，不是原厂 UI 已运行的证明。**

范围与授权：仅静态读取本机官方 FX30 6.01 提取物、读取 A7C2 对照代码、编写工具与本报告、写 `scratch/fx30-qemu-work/derived/` 派生文件。本轮不启动 VM、不接真机、不写真实 SD、不修改原 `usr/`、`rootfs/`、`fw/`，不提交。普通固件逆向报告，`flavor=null`。

从项目根目录执行：

```bash
# 仅内存中计算、检查，不写固件或派生文件。
python3 -B final/fx30-qemu/tools/port-baseline.py scratch/fx30-qemu-work --self-test
# 写固定 derived 路径，读回验证；已有不同内容或 symlink 时拒绝。
python3 -B final/fx30-qemu/tools/port-baseline.py scratch/fx30-qemu-work --self-test --write
```

[工具](../../tools/port-baseline.py)复用 [fx30_import.py](../../runtime/analysis/fx30_import.py) 的 `ELF64` 读取器，但在读取 ELF 结构前先校验原件完整 SHA-256。它不调用旧 `patch_imdb`，不安装 rootfs、不重建 cpio。程序化接口 `patch_imdb(data)` 返回 `(patched_bytes, audit_dict)`，便于导入器在组装派生镜像时接线。

| 对象 | 大小 | SHA-256 |
|---|---:|---|
| FX30 原件 `usr/lib/libIMDB.so` | 75,632 B | `dd425502b7b2eec5352f94350aec40b7a8da78d618839f933cdef473907c2daa` |
| 本轮 `derived/libIMDB-ui.so` | 75,632 B | `7b05def5b62a99094d5c6bac6e1e0c98b0d2e10fa3fd9f2fd8f2aa746d3ea760` |
| A7C2 原件（来自对照工具的固定身份） | 75,632 B | `14f3cd439bf27a6878b97d155c3cd97cc534a57395f922aed56e59a5b8b32f31` |
| A7C2 十项补丁结果（本地对照副本） | 75,632 B | `0ebba8dd2fefad4684419d1111a56c659c7fd04473c04da39e6f2e7d8ac0facf` |

## 二进制确认的表布局与原型

FX30 `libIMDB.so` 是 ELF64 little-endian AArch64 DYN。动态符号 `imdb_raw` 的 VA 为 `0x1dbd0`，大小 `0x41b0`。`IMDB_get_entries` 位于 `0x9e6c`，从 GOT 取 `imdb_raw` 后明确执行 `add x0,x0,#0x100`；故表基址为 **VA `0x1dcd0`，文件偏移 `0xdcd0`**。不能直接照搬 A7C2 的表 VA `0x1db20`。

`IMDB_find_entry` 位于 `0x9e00`：`0x9e30` 从 `entry+12` 读 16 位 ID，`0x9e3c` 从 `entry+8` 读 32 位 target mask，`0x9e40` 与调用方 mask 做 `tst`，`0x9e64` 按 `0x48` 前进。`entry+0` 等于 `0x28` 时终止。FX30 有 229 条非 sentinel 项，sentinel 为索引 229、VA `0x21d38`、文件偏移 `0x11d38`。

消费方 `im.elf` 同时确认两种 mask 和文件名位置：`0x4065b4` 读 `+8` 做目标筛选，`0x4065c4` 读 `+4` 做阶段筛选，`0x4065d0` 读 `+16` 作为名称。模块 loader `0x405f5c` 的 `0x405f6c` 从 `+16` 取 filename，`0x405fd0`/`0x405ffc` 从 `+24` 取 init 符号，并交给 `dlsym`，最后 `blr` 调用。

| entry 内偏移 | 宽度 | 已确认用途 |
|---|---:|---|
| `+0x00` | 4 | 类型/控制 opcode；sentinel 为 40 |
| `+0x04` | 4 | 阶段选择 mask；本次不改 |
| `+0x08` | 4 | target mask；本次清低 3 位 |
| `+0x0c` | 2 | 模块 ID；`IMDB_find_entry` 比较此字段 |
| `+0x0e` | 2 | 内置模块选择字段；非零时上述 loader 改用 `/usr/lib/libObj.so` |
| `+0x10` | 8 | filename 的 link-time VA，不是 `+0` 或 `+8` |
| `+0x18` | 8 | init 符号名字的 link-time VA，不是函数地址 |
| `+0x20..+0x40` | 5 × 8 | 其余入口/参数字符串槽；本轮不修改、不以猜测原型调用 |

从机器 ABI 能确定的等价接口是：

```c
struct ImdbEntry; /* exactly 0x48 bytes */
struct ImdbEntry *IMDB_get_entries(void);
struct ImdbEntry *IMDB_find_entry(uint16_t id, uint32_t target_mask);
int32_t IMDB_find_target_bit(const char *target);
```

`find_entry` 对 `target_mask==0xffffffff` 返回 NULL，对未找到或 sentinel 返回 NULL；这里的输入/返回类型是 ABI 等价声明，不声称恢复了 Sony 原 C typedef 或 const 修饰。`find_target_bit` 在 `imdb_raw+8` 起扫描 target 名指针，每项 8 B，以 `strncmp(...,40)` 比较，命中返回 `1u<<index`，失败或 NULL 输入返回 -1。头部 names 为 `default`、`qemu`、`sim`，对应位 `1`、`2`、`4`；服务表的 `IMDB:qemu` 控制项 mask 为 `6`。因此 A7C2 的 `mask &= ~7u` 包含 default/qemu/sim，不能误改阶段 mask 或只清单独的 qemu 位。

模块 init 的通用 C 源原型不能从这些名称一概推定；普通模块 loader 对 `dlsym` 结果按无显式参数的调用序列执行，应用 loader 另有参数选择。本工具只修改 target mask，不伪造 init 指针或自行调用 init。

## 十项精确补丁

下表 index 从 `IMDB_get_entries()` 的返回地址按零开始计数。文件偏移由 PT_LOAD 映射求得，不能用 VA 直接索引整个文件。

| 服务名称（完整匹配） | index | entry VA | mask 文件偏移 | before → after | init 符号 |
|---|---:|---|---|---|---|
| `libUsbBusPower.so` | 43 | `0x1e8e8` | `0xe8f0` | `ffffffbf → ffffffb8` | `UsbBusPower_Init` |
| `libInfraUsbCmn.so` | 44 | `0x1e930` | `0xe938` | `7fffffff → 7ffffff8` | `InfraUsbLib_init` |
| `libsensapi.so` | 45 | `0x1e978` | `0xe980` | `7fffffff → 7ffffff8` | `senser_init` |
| `libUsbControl.so` | 46 | `0x1e9c0` | `0xe9c8` | `ffffff9f → ffffff98` | `UsbControl_Init` |
| `libBusPower.so` | 47 | `0x1ea08` | `0xea10` | `ffffff9f → ffffff98` | `BusPower_Init` |
| `libInfraCrypt.so` | 88 | `0x1f590` | `0xf598` | `ffffff9f → ffffff98` | `iCrypt_init` |
| `libHotplug.so` | 97 | `0x1f818` | `0xf820` | `ffffff9f → ffffff98` | `Hotplug_Init` |
| `libTetheringResource.so` | 136 | `0x20310` | `0x10318` | `7fffffff → 7ffffff8` | `TetheringResource_Init` |
| `libNetServiceTethering.so` | 137 | `0x20358` | `0x10360` | `7fffffff → 7ffffff8` | `netservicetethering_init` |
| `libInfraMediaPwrMgr.so` | 142 | `0x204c0` | `0x104c8` | `ffffff9f → ffffff98` | `InfraMediaPwrMgr_init` |

前九项 type 为 `0x20000002`、阶段 mask 为 `4`；MediaPwrMgr 的 type 为 `0x20000003`、阶段 mask 为 `2`。工具逐项验证 index、type、阶段 mask、原 target mask、packed ID、完整 filename 和 init 名，十项必须各命中一次，随后核对完整 output SHA-256 和恰好十个变化字节。此集合已与 [A7C2 prepare-assets.py 的 SKIP](../../../a7c2-qemu/runtime/analysis/prepare-assets.py) 做 AST 字面量比对，相同。

mask 清位使 default/qemu/sim 的服务查找和启动筛选不再选中这些条目；其他 target 位仍保留。它没有抑制任何依赖库的 ELF `.init`/`.init_array`。**服务 init 与动态链接器的库构造函数是两层机制。**

## A7C2 为什么仍保留 USB 库，libObj 怎么加载

[A7C2 prepare-assets.py](../../../a7c2-qemu/runtime/analysis/prepare-assets.py) 的补丁修改 IMDB，不删除十个 filename 所代表的库或整个 libObj。逻辑模块名也不保证有独立文件：FX30 的 `libsensapi.so`、`libHotplug.so`、`libInfraInput.so` 没有独立提取文件，但相关入口 `senser_init`、`Hotplug_Init` 在 libObj 中，表项 packed ID 的高 16 位为 `0x07fb`。`im.elf+0x405f78` 读取该高半字，非零时 `0x405f88..0x405f94` 选择常量 `/usr/lib/libObj.so`，而不是表中的 filename。

两机 `im.elf` 完全相同，SHA-256 均为 `5171f576d8b76cfbf15581389183b390c445bd6ff9dd97fd6668c5f64e77dc91`。其初始 `dlopen` flags 在 VA `0x41973c` 为 `0x101`（RTLD_LAZY|RTLD_GLOBAL）。原 IMDB 顺序为 index 32 `libMWF.so / MWF_Init`，index 36 内置 `libInfraInput.so / infra_input_init`，index 53 `libgpe.so / GpeInit`。这提供原生的全局装载链：先 MWF，后通过内置模块装 libObj，再到 GPE。

`libObj.so` 的 DT_NEEDED 在两机都直接包含 `libInfraUsbCmn.so`、`libsencore.so` 和 `libUsbControl.so`。只因这些服务被屏蔽而删除 InfraUsbCmn/UsbControl，会让 libObj 本身无法映射。主机 ELF 证据也表明 FX30 GPE 的未定义 `GetLogicalAddress` 来自 libObj（FX30 VA `0x101e38`），libObj 的未定义 `_ZTIN3MWF13ObjActiveBaseE` 来自 MWF（FX30 VA `0x63210`）。这是符号供应关系，不能单凭它认定全局 `/etc/ld.so.preload` 必需。

[A7C2 launcher](../../../a7c2-qemu/runtime/analysis/qemu-menu-probe.py) 通过 `LD_PRELOAD=/simulation/menu-observe.so` 加载 observer；[编译规则](../../../a7c2-qemu/runtime/analysis/build-observers.sh) 和现有 ELF 的 DT_NEEDED 都只包含固件 libc/libdl/libpthread/loader，没有 libObj、MWF 或 USB 库。observer 的 dlopen wrapper 转交真实 loader，并在请求含 RTLD_DEEPBIND 时清掉该位，使 IPC 等调用能被拦截；它不自动递归 preload libObj，也没有统一给十项 init 返回成功。

FX30 当前会话脚本还有显式 `LD_PRELOAD="/usr/lib/libMWF.so /usr/lib/libObj.so ...tap..."`，导入器还有 `/etc/ld.so.preload` 配置。这会在执行程序启动时映射两库及各自 DT_NEEDED，并运行 ELF 构造函数；和 A7C2 由 im 顺序装模块不同。按 A7C2 基线接线时，应针对应用进程保持 observer/tap 的拦截顺序并核对原生装载日志；本轮没有重演 FX30 的旧链接错误，不能把早先报告中“/etc/ld.so.preload 是必需的”升级为已证事实，也不在本轮改该配置。

A7C2 的十项屏蔽还带两个明确补偿，移植时必须单独处理：

| 原 observer 行为 | 原因与移植限制 |
|---|---|
| `MENU_CRYPT_LIB=1` 时，constructor 中以 `0x101` dlopen 原 `libInfraCrypt.so` | 为 appFw 的 `iCrypt_HasPublicKey` 提供真实符号，不调用 `iCrypt_init`。使用 LAZY 是因为提前 NOW 加载曾被依赖的 OSAL 未解析符号阻塞。 |
| `MENU_BUSPOWER=1` 时，在 appFw 依赖就位后 dlopen 原 `libBusPower.so`，dlsym 并调用原 `BusPower_Init(void)` | 原 appFw 的 BusPower 同步请求需要真实模块 worker。mask 只阻止 IMDB 自动启动；后续恢复此原模块是显式步骤。不能称它为“BusPower 永久省略”。 |

这些实现见 [menu-observe.c](../../../a7c2-qemu/runtime/analysis/menu-observe.c) 的 `load_crypt_library`、`start_bus_power_module` 及 appFw 初始化包装，以及 [start-menu.py](../../../a7c2-qemu/runtime/analysis/start-menu.py) 中的 `MENU_CRYPT_LIB`/`MENU_BUSPOWER` 设置。原 A7C2 专有地址不能直接用于 FX30：例如 A7C2 libObj 的 `GetLogicalAddress` 为 `0x10763c`，FX30 是 `0x101e38`，两者 SHA-256 也不同。

## 证据与结论链

| Evidence | source_ref / 内容摘要 | repro_command / 内容身份 |
|---|---|---|
| E-imports | FX30 libIMDB `.dynsym`/`.dynamic` | `readelf -Ws -d -W scratch/fx30-qemu-work/usr/lib/libIMDB.so`；原件 hash 见首表。导入以 `strncmp` 和 C/C++ runtime 为主，没有 dlopen、文件/设备 I/O。 |
| E-exports | 同上 DLL 导出 | `imdb_raw`，`IMDB_find_entry@0x9e00`，`IMDB_get_entries@0x9e6c`，`IMDB_find_target_bit@0x9e7c`。 |
| E-layout | FX30 libIMDB `.text`，im.elf 消费方 | 下方 objdump 命令；im.elf hash 见上文。 |
| E-deps | 两机 libObj DT_NEEDED、FX30 GPE/MWF/libObj 符号 | 下方 readelf 命令；FX30 libObj=`b8c1cd83c697bc849534f11cd96a898ce2fc72b4b16256de155c07b307a455c6`，MWF=`5b95e59183d2eb9939533915c3b315297520b12c2797b356c7db79c4ae407d1b`。 |
| E-baseline | A7C2 prepare-assets、launcher、observer、build script | 仓库相对链接见上文；source hash=n/a（持续维护的源码），原件及补丁二进制 hash 见首表。 |
| E-patch | 本工具与 scratch 派生二进制/JSON | 首段两个工具命令；before/after 完整 hash 见首表。 |

| Finding | severity | evidence_ids | confidence | location / status |
|---|---|---|---|---|
| F-layout：旧否定结论应撤回；filename 在 +16，target mask 在 +8 | n/a_re | E-layout, E-exports | high | FX30 libIMDB；静态确认 |
| F-mask：可精确迁移 A7C2 十项集合，只改 10 B | n/a_re | E-layout, E-baseline, E-patch | high | WORK/derived/libIMDB-ui.so；主机验证 |
| F-link：服务屏蔽不等于删库，observer preload 不等于自动加载 libObj | n/a_re | E-deps, E-baseline, E-layout | high | 原 im 装载链/observer；静态确认 |
| F-ui：该补丁不足以证明原厂 UI 已消费显示数据 | n/a_re | E-patch | high | VM 未运行，`ui_verified=false` |

P-baseline，`path_type=callflow`：`im.elf → IMDB_get_entries → +8 target / +4 phase 筛选 → +14 选择 standalone 或 libObj → +16 dlopen → +24 dlsym(init) → 实际模块入口`。F-mask 在筛选处阻止十项自动进入；F-link 允许原 loader 保留和映射依赖库。

本轮关键记录依次为：先读取 AGENTS 与当前实现并保留已有修改；用 API 反汇编纠正表定位；用 im 消费方和两机 hash 确认装载 ABI；生成并自检十项派生物；记录 VM/UI 尚未验证。技能包中 `ida-reverse` 引用的 `../tool-index.md` 和 `../field-journal/precedent-reverse.md` 不存在，本轮未启动 IDA 服务，使用已安装 `/usr/bin/kuna` 和 GNU binutils 完成静态证据。

复查关键命令（项目根目录）：

```bash
aarch64-linux-gnu-objdump -d --start-address=0x9e00 --stop-address=0x9ef4 scratch/fx30-qemu-work/usr/lib/libIMDB.so
aarch64-linux-gnu-objdump -d --start-address=0x405f5c --stop-address=0x406040 scratch/fx30-qemu-work/usr/bin/im.elf
aarch64-linux-gnu-objdump -d --start-address=0x406500 --stop-address=0x40661c scratch/fx30-qemu-work/usr/bin/im.elf
kuna decompile scratch/fx30-qemu-work/usr/lib/libIMDB.so IMDB_find_entry --mode reliable
readelf -d -W scratch/fx30-qemu-work/usr/lib/libObj.so
readelf -d -W final/a7c2-qemu/runtime/analysis/menu-observe.so
readelf -Ws -W scratch/fx30-qemu-work/usr/lib/libgpe.so | rg GetLogicalAddress
readelf -Ws -W scratch/fx30-qemu-work/usr/lib/libObj.so | rg 'GetLogicalAddress|_ZTIN3MWF13ObjActiveBaseE'
readelf -Ws -W scratch/fx30-qemu-work/usr/lib/libMWF.so | rg _ZTIN3MWF13ObjActiveBaseE
```

工具版本：kuna 1.892、GNU objdump/readelf 2.47。原反汇编输出保存在本地 `scratch/fx30-qemu-work/derived/imdb-port-audit/{fx30-imdb-api,fx30-im-loader,fx30-im-filter}.asm`，这些私有运行资料不放入交付代码包。

## 已验证与后续最小接线

主机验证已通过：十项集合与 A7C2 一致；before/after 摘要匹配；差异恰好为十个 target mask 的最低字节；default/qemu 控制项不变；错误模型且同尺寸的 A7C2 文件、篡改原件、截断文件、已补丁输入均拒绝；输出可新建、相同内容可重用，不同内容及 symlink 拒绝；原 FX30 libIMDB 读回不变。派生 JSON 明确记录 `libraries_removed=[]`、`vm_tested=false`、`ui_verified=false`。

| 后续项 | 本轮可交给主线的最小动作 | 当前验收状态 |
|---|---|---|
| IMDB 集成 | 在新组装的 rootfs 安装派生 libIMDB，保留原有依赖库，移除旧的删库规避；将本工具 audit 写入资产清单 | 工具/派生物完成，运行时接线由主线处理 |
| MWF/libObj/observer 装载 | 基于原 im 顺序核对 LAZY|GLOBAL、全局符号和 constructor 时机；将 observer 放入应用进程的 LD_PRELOAD | 静态链确认，动态装载未验收 |
| Crypt/BusPower | 分别验证真实符号加载与原 worker 延迟启动；不直接照搬 A7C2 地址 | A7C2 方案已解释，FX30 未运行 |
| 原厂 UI 显示/输入 | 按 FX30 libObj/appFw 原件重新定位 observer 和资源/OSD 消费点 | 本轮无 VM，无显示/输入通过结论 |

补丁也不会提供缺失的 USB IC、CP/ASIC、CMOS、镜头或编码硬件模型。USB 内核模块的独立省略策略仍需主线保留其原因与验收记录；本轮没有扩大它们的修改范围。
