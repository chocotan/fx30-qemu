# FX30 父菜单产品过滤与记录布局审计

日期：2026-11-05；`flavor=null`。本页只核对父菜单注册表、父记录起点、产品过滤消费者及 ID 关联，不作功能全扫描。

**父记录的九个产品显示字节已由真实消费者确认：通用父记录 `P+0x2b..P+0x33`，当前 FX30 列 7 对应 `P+0x32`。** 最初的 `+0x2a..+0x32` / 当前 `+0x31` 猜测有一字节偏差；`P+0x2a` 是另一枚举条件，不能当作第一个产品列。父项与叶候选的偏移不同，不能复用叶行的 `+0x22`。

Drive 的直接 owner 是 **十进制 211（`0xd3`）**，其父注册表目标确实为 `0x4323378+0x20=0x4323398`。另一个父 ID **210（`0xd2`）** 指向 `0x432dcc0+0x20=0x432dce0`。前者 FX30 产品字节为 0，后者为 1；它们共享同一个 20 项 Drive 数组及相同原回调。主线应保留这类父入口别名，避免把每条被过滤记录重复算成一种隐藏功能。

## 范围与身份

本任务授权为本地官方 FX30 6.01 原件的只读调查。本页是主报告的父过滤分支，scope 直接记在本节：`auth=用户授权本机固件研究`，`in_scope=父记录布局、产品消费者、Drive owner/别名`，`network_profile=offline`。未连接 USB、未启动 VM、未生成补丁、未修改原件、未提交或推送。独占输出仅本文件，保留其他研究者已有改动。

- 原件：本机私有资产 `runtime/analysis/ui-originals/appFw.so`，79,032,104 B。
- 原件 SHA-256：`72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`，本轮独立重算一致。
- ELF：AArch64 little-endian ELF64 `ET_DYN`。地址均为 **ELF VA**；本文菜单数据位于第二个 `PT_LOAD`，文件偏移为 `VA-0x10000`，代码地址在本文范围内 VA=文件偏移。下面复核脚本仍经 `PT_LOAD` 换算，不依赖该简式。
- 工具：`/usr/bin/aarch64-linux-gnu-objdump`、`/usr/bin/kuna`、Python 3、pyelftools，以及项目既有 `tools/fx30_elf.py` 的只读 `Elf` 解析器。未启动或等待 IDA。
- E-imports / E-exports：本轮 `.dynsym` 独立核对 **279 个去重 UND 函数**，边界含 `dlopen/dlsym/dlclose`、`memcpy`、`osal_*`、MPR/Fsys；唯一具名 global 函数定义为 `Application_System_Init@0x16ef760`。本文私有函数不以 `dlsym` 可调用为前提。

## E-parent-registry：返回的是通用父记录，不是外层起点

`util` vtable `0x431a888` 的 `+0x10` 经活动 `R_AARCH64_RELATIVE` 指向 **`0x1dbcee0`**。该原查找函数的关键指令为：

```text
0x1dbcee0  cmp   w1, #0x4b7
0x1dbcee4  b.gt  0x1dbcf08             // 超出普通父 ID 范围使用缺省记录
0x1dbcee8  adrp  x0, 0x4783000
0x1dbceec  ldr   x0, [x0, #0x120]     // GOT@0x4783120 -> 0x480fe10
0x1dbcef0  ldr   x1, [x0, w1, sxtw #3]
0x1dbcefc  ldr   x0, [x0, #0x9e0]     // GOT@0x47809e0 -> 缺省记录0x431bbf8
0x1dbcf00  csel  x0, x0, x1, eq       // null slot 使用缺省记录
```

因此普通父 registry 有 `0x4b8=1208` 个按 ID 索引的槽，槽值是记录指针；null 槽不是有效独立菜单。本文未遍历全部槽。原函数是 signed `b.gt`，本页扫描建议只对合法 `0..0x4b7` 使用，不将其误述为完整的负值边界防护。

以下指针均独立核对了活动 RELATIVE，而非只读 raw slot：

| 含义 | 指针槽 VA | 活动目标 |
|---|---:|---:|
| 父 registry 基址 GOT | `0x4783120` | `0x480fe10` |
| Drive 父 ID 211 (`0xd3`) | `0x48104a8` | **`0x4323398`** |
| Drive 父 ID 210 (`0xd2`) | `0x48104a0` | **`0x432dce0`** |
| 主 Drive item1、ID `0x274` 的叶 registry 槽 | `0x4808260` | `0x4325d90` |

独立的 24 B 菜单入口 wrapper 也闭合了父 ID 与指针：

```text
wrapper@0x3d2bed8: u32 +0=211, ptr +8=0x4323398, ptr +0x10=0
wrapper@0x3d2bec0: u32 +0=210, ptr +8=0x432dce0, ptr +0x10=0
```

`0x1dd2604` 优先取 wrapper `+8`，非空即送入 `0x1dd25b8`；另一 `+0x10` 分支送入不同记录类型的 `0x1dd24e8`。这里只将**已确认的 `+8` 父记录分支**用于本布局，不把后一类型也强行按同一 schema 解析。

对比既有文档使用的外层记录 `B`：普通 Drive `B=0x4323378`，通用父视图 **`P=B+0x20`**。原消费者 `0x1dc706c` 从 vtable `+0x10` 取 `P` 后复制 **`0xa0` B** 到栈，再传给父过滤器。父 `P` 的前 u32 是名称资源键 `0x021c7228`，不等于父 ID 211；不能照搬“叶行首 u32 是 ID”的扫描规则。

## E-parent-filter：九列、modal、回调及极性

### 产品显示读取：`0x1dd2534`

原指令：

```text
0x1dd2540  mov   x19, x0
0x1dd2544  bl    0x1dcccc4             // 返回产品列 c
0x1dd2548  add   x0, x19, w0, sxtw
0x1dd2554  ldrb  w0, [x0, #0x2b]      // P[0x2b+c]
0x1dd2558  ret
```

机器字节 `0x1dd2554`: **`00 ac 40 39`**。Kuna 使用显式函数范围 `0x1dd2534-0x1dd255c` 独立反编译得到：

```c
char parent_product_byte(char *P) {
    return P[(int)sub_1dcccc4() + 0x2b];
}
```

沿用[已闭合的产品列来源和 FX30 实读结果](../../docs/analysis/native-burst-menu-binary.md)，`c` 的合法状态为 `0..8`，所以读取区间严格为 **`+0x2b..+0x33` 共9字节**。本页不重做 `0x16f05f0` 型号来源研究，也不把文件初值 8 当作 FX30 当前值。

### modal 两字节：`0x1dd25ac`

```text
0x1dd25ac  ldrb  w1, [x0, #0x29]      // 第2个布尔
0x1dd25b0  ldrb  w0, [x0, #0x28]      // 第1个布尔
0x1dd25b4  b     0x1dcce0c
```

`0x1dcce0c` 是转发到原 **`0x1dc1740 is_modal_menu_valid(bool,bool)`** 的包装器，`w0/w1` 被作为该函数的两个布尔参数传入。既有证据已确认该函数依赖两个运行状态 A/B，不能把这两个字段简单改名为无条件的“照片/视频”二分。

### 合取与极性：`0x1dd25b8`

```text
0x1dd25c8  bl    0x1dd2534
0x1dd25cc  tst   w0, #0xff
0x1dd25d0  b.eq  0x1dd25f4            // 产品字节0 -> 返回0
0x1dd25d8  bl    0x1dd25ac
0x1dd25dc  tst   w0, #0xff
0x1dd25e0  b.eq  0x1dd25f4            // modal不成立 -> 返回0
0x1dd25e4  ldr   x0, [x19, #0x50]
0x1dd25f0  br    x0                    // 调原父显示callback
0x1dd25f4  mov   w0, #0
```

Kuna 显式范围反编译同样给出：产品字节及 modal 均非零才执行 `P+0x50` 回调。**产品字节的极性是 0=拒绝，非零=继续；非零不代表已经保证可见，更不代表允许提交参数。**

另一实际调用链 `0x1dc706c` 也先用 `0x1dd2534`，产品不通过直接返回 0；通过后调用 vtable `+0x8c8=0x1dc0f08`，后者读同一 `P+0x50` 回调，随后另做 modal/祖先 modal 判断。因此该字段已被真实显示路径消费，不是仅按原数据分布命名。

`P+0x2a` 的独立用途也有原指令：`0x1dc720c` 和 `0x1dc7374` 都对父记录读 `ldrb ...,#42`（`0x2a`），为0跳过某类菜单登记。这里不推断该集合的完整 UI 业务名称；足以证明它不能移入产品列。

## E-parent-schema：可供主线使用的偏移

| 含义 | 通用父视图 `P` | 既有外层 `B=P-0x20` | 依据 |
|---|---:|---:|---|
| 名称资源键 | `+0x00` | `+0x20` | 两条 Drive 记录同为 `0x021c7228` |
| 上一级父关系/祖先 ID 字段 | **`+0x14`** | **`+0x34`** | `0x1dbdb50`；Drive 为 sentinel `0x4ba` |
| modal 布尔 | `+0x28/+0x29` | `+0x48/+0x49` | `0x1dd25ac` |
| 独立枚举条件 | `+0x2a` | `+0x4a` | `0x1dc720c/0x1dc7374` |
| 九产品显示字节 | **`+0x2b..+0x33`** | **`+0x4b..+0x53`** | `0x1dd2534` 与合法 c=0..8 |
| **FX30当前列7字节** | **`+0x32`** | **`+0x52`** | 上项+c=7 |
| 候选数量 | `+0x34` | `+0x54` | `0x1dd2650/0x1dd2744` |
| 候选数组 | `+0x38` | `+0x58` | `0x1dd265c/0x1dd2750`，叶 stride `0x98` |
| 参数 / 命令字段 | `+0x44/+0x48` | `+0x64/+0x68` | 原Drive记录 `0x421/0x16af`，沿用既有提交链 |
| 父显示 callback | `+0x50` | `+0x70` | `0x1dd25e4`、`0x1dc0f1c` |
| 原 getter / setter / command | `+0x58/+0x60/+0x68` | `+0x78/+0x80/+0x88` | 两条Drive均经活动RELATIVE指向原接口 |

**父自身 ID 不在 `P+0x14`。** registry 索引和 wrapper `+0` 提供自身 ID。`0x1dbdb2c` 对已经查到的父记录读取 `P+0x14`，检查 `0x4ba` sentinel，否则再按该 ID 查可用祖先；所以 `+0x14` 是上一级关系，不能拿来替代当前 registry 索引，也不能声称 Drive 的 ID 是 `0x4ba`。

## E-drive-owner：直接归属与可用父解析分开

vtable `0x431a888+0x2a0=0x1dc5eb4` 为叶候选求父入口。它的查表原指令为：

```text
0x1dc5ed8  adrp  x2, 0x478f000
0x1dc5ee0  ldr   x2, [x2, #0x5f8]     // GOT@0x478f5f8 -> 0x308def0
0x1dc5ee4  ldr   w20, [x2, w1, sxtw #2]
```

`owner[0x274]` 是 u32，读取 VA `0x308e8c0`（`0x308def0+0x274*4`），值 **`0x000000d3=211`**；不是把字符串编号或小端字节误当父 ID。之后父查表得到 `P=0x4323398`。

该函数还会对直接 owner 调 vtable `+0x1a0=0x1dc74ac`（产品字节检测）；不适配时枚举候选父 ID 再选适配者。因此 **owner 数组中的211是直接归属，不保证所有运行状态下最终返回值都仍为211**。本页没有运行该函数，不将 fallback 的最终结果写成动态已知。

两个 Drive 父入口的静态对照：

| registry ID | 通用父P / 外层B | 九列 c0..8 | FX30 c7 | c7字节 VA / 文件偏移 |
|---|---|---|---:|---|
| 211 / `0xd3` | `4323398 / 4323378` | `111111101` | **0** | `43233ca / 43133ca` |
| 210 / `0xd2` | `432dce0 / 432dcc0` | `000000010` | **1** | `432dd12 / 431dd12` |

两者 `P+0x34=20`、`P+0x38=0x4325cf8`，`P+0x50=0x1e34708`（原恒真显示回调）；原 getter / setter / command 都是 `0x1e231fc / 0x1e36a9c / 0x1e4cc48`，modal 均为 `1/0`。这提供一个明确的**相同业务、多父入口、互斥产品布局**对照，主线不能把 ID211 和 ID210 当作两个新功能。

## 产品列映射的复用边界

以下为既有已闭合模型，沿用而未重做来源：

| 列c / 合法内部状态 | 原 product_model 枚举名 | 父字节 |
|---:|---|---|
| 0 | 8 `PRODUCT_MODEL_GS` | `P+0x2b` |
| 1 | 7 `PRODUCT_MODEL_YS` | `P+0x2c` |
| 2 | 6 `PRODUCT_MODEL_DZ` | `P+0x2d` |
| 3 | 5 `PRODUCT_MODEL_SA` | `P+0x2e` |
| 4 | 1 `PRODUCT_MODEL_YT` | `P+0x2f` |
| 5 | 2 `PRODUCT_MODEL_GL` | `P+0x30` |
| 6 | 4 `PRODUCT_MODEL_ALCIN_UUD` | `P+0x31` |
| **7** | **3 `PRODUCT_MODEL_LAX`；既有FX30动态实读列7** | **`P+0x32`** |
| 8 | 0 `PRODUCT_MODEL_LS` | `P+0x33` |

## 机器指令固定值与摘要

下列 SHA-256 对原件指定 **`[start,end)` 原始机器字节** 计算，不含反汇编文本；能用于主线独立复核原件版本和消费者身份。

| Evidence | VA区间 | SHA-256 |
|---|---|---|
| E-parent-registry | `[1dbcee0,1dbcf14)` | `5a7932f953a7d27f808d8d06dc2f9e230ffaa7665b0c16e0e1ea8a15d993cc5a` |
| E-parent-filter-product | `[1dd2534,1dd255c)` | `e03408674236bec61e690811d5e3b3e83dd733437a65ee30aae6c9a0244eb465` |
| E-parent-filter-modal | `[1dd25ac,1dd25b8)` | `8e9fb98bf04828352740758cfadf14d2f5bac248a0604516cab271e29eb5d5e5` |
| E-parent-filter-combined | `[1dd25b8,1dd2604)` | `111dbccacd95a6296ffe7a071d2256accb00c98c9c240d484e072ac16cb84936` |
| E-parent-filter-util | `[1dc706c,1dc7178)` | `a391448de79d0b1810efbc1aa1f859db8a07623947f1487aaecb3e4dafd878b3` |
| E-parent-schema-callback | `[1dc0f08,1dc0f28)` | `7bc9488ad5fb3bdc098412f5ba6c698246998eee9ba78ccf8c3f57f6c6a657f1` |
| E-parent-schema-ancestor | `[1dbdb2c,1dbdc08)` | `243a7877cf129e0623ab8b9f4da923120eaa1564ed111516e85926d930ad74f6` |
| E-drive-owner-read | `[1dc5ed8,1dc5ee8)` | `0b74557f2537620fd38544ed78cd40a5dbec64923575bdad083c63797f2ca791` |

各 Evidence 的 `source_ref` 为本页身份中的原件和表内范围，`artifact_path=n/a`（不分发原固件），`repro_command` 为下一节命令。数据表及指针固定值统一绑定完整原件 SHA。

## 复核命令与自检

从仓库 `final/fx30-qemu/` 执行，需用户自行准备相同原件；本页未分发原库：

```bash
sha256sum runtime/analysis/ui-originals/appFw.so

aarch64-linux-gnu-objdump -d --start-address=0x1dbcee0 --stop-address=0x1dbcf14 runtime/analysis/ui-originals/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x1dd2534 --stop-address=0x1dd2628 runtime/analysis/ui-originals/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x1dc706c --stop-address=0x1dc7178 runtime/analysis/ui-originals/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x1dc5eb4 --stop-address=0x1dc5f84 runtime/analysis/ui-originals/appFw.so

kuna decompile runtime/analysis/ui-originals/appFw.so 0x1dd2534 --addr --define-function 0x1dd2534-0x1dd255c --mode reliable
kuna decompile runtime/analysis/ui-originals/appFw.so 0x1dd25b8 --addr --define-function 0x1dd25b8-0x1dd2604 --mode reliable
```

以下只读 assert 本轮已执行通过；覆盖原件身份、活动 RELATIVE、owner、wrapper、实际 opcode 和两条父记录，未扫描功能全集：

```python
import hashlib
import struct
import sys
from pathlib import Path
sys.path.insert(0, 'tools')
from fx30_elf import Elf, RELA

b = Path('runtime/analysis/ui-originals/appFw.so').read_bytes()
assert hashlib.sha256(b).hexdigest() == '72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883'
e = Elf(b)
r = {o: a for o, i, a in RELA.iter_unpack(e.rela_bytes) if i == 1027}
def rd(v, n):
    o = e.file_offset(v, n)
    return b[o:o+n]
def u(v):
    return struct.unpack('<I', rd(v, 4))[0]
def q(v):
    return r.get(v, struct.unpack('<Q', rd(v, 8))[0])

assert r[0x4783120] == 0x480fe10
assert r[0x478f5f8] == 0x308def0
assert r[0x431a888+0x2a0] == 0x1dc5eb4
assert u(0x308def0+0x274*4) == 211
assert r[0x480fe10+211*8] == 0x4323398
assert r[0x480fe10+210*8] == 0x432dce0
assert u(0x3d2bed8) == 211 and r[0x3d2bee0] == 0x4323398
assert u(0x3d2bec0) == 210 and r[0x3d2bec8] == 0x432dce0
assert rd(0x1dd2554, 4) == bytes.fromhex('00ac4039')
assert rd(0x1dd25ac, 8) == bytes.fromhex('01a4403900a04039')
assert rd(0x1dc5ee4, 4) == bytes.fromhex('54d861b8')
assert rd(0x4323398+0x2b, 9) == bytes([1,1,1,1,1,1,1,0,1])
assert rd(0x432dce0+0x2b, 9) == bytes([0,0,0,0,0,0,0,1,0])
for p in (0x4323398, 0x432dce0):
    assert u(p+0x14) == 0x4ba and u(p+0x34) == 20
    assert q(p+0x38) == 0x4325cf8 and q(p+0x50) == 0x1e34708
    assert [q(p+x) for x in (0x58,0x60,0x68)] == [0x1e231fc,0x1e36a9c,0x1e4cc48]
print('parent layout / owner / product consumer: PASS')
```

## Findings、Path 与主线使用建议

| F-id | severity | evidence_ids | confidence / status | location | 结论 |
|---|---|---|---|---|---|
| F-parent-products | `n/a_re` | E-parent-filter、E-parent-schema | high / 静态已验证 | `1dd2534/1dd25b8` | 父九列为 `+2b..+33`，0拒绝；FX30用 `+32` |
| F-parent-base | `n/a_re` | E-parent-registry、E-parent-schema | high / 静态已验证 | `480fe10/4323398` | 通用父起点为既有外层+20，首u32并非ID |
| F-parent-id | `n/a_re` | E-parent-registry、E-drive-owner | high / 静态已验证 | `308def0/3d2bed8/1dbdb50` | 自身ID来自索引/wrapper；`P+14`为祖先关系 |
| F-parent-alias | `n/a_re` | E-parent-registry、E-drive-owner | high / 静态已验证 | `4323398/432dce0` | Drive有互斥产品父入口，应按业务和共享子表去重 |

以上 status 只覆盖所述静态结构；实际父 fallback、可见 UI、参数提交与硬件功能未获本轮动态证据。

**P-parent-display，`path_type=callflow`：** wrapper `+8` / 父 registry → 通用父 `P`（E-parent-registry）→ `0x1dd2534` 读 `P[0x2b+c]`（E-parent-filter）→ 原 modal `P+28/+29` → 原显示 callback `P+50` → 原父/叶列表与后续命令（E-parent-schema）。其中产品不通过即返回0。另一路 util 消费者及叶 owner 查找见 E-drive-owner，不能拿静态直接 owner 代替运行时可用父解析。

主线可以将 **有效父registry槽对应的 `P+0x32=0` 且另8列至少一列非零** 纳入“父级产品隐藏记录”候选，但必须：

1. 保留父registry ID、P、产品向量、名称键、子表和回调身份，单列父项与叶值，不混用 schema。
2. 去重同名/同提交参数/同子表的产品替代入口，Drive211/210就是对照；“被隐藏记录数”不等于“隐藏功能数”。
3. 独立保留 modal、显示callback、逐值支持、inhibition 与原提交路径；显示字节解锁不能作为功能可执行的结论。

Timeline 摘要：本轮先从相邻父过滤器定位真实读取 `+0x2b`；再用活动重定位核对通用记录起点及wrapper；随后核对owner查表和祖先字段；最后以Kuna交叉反编译及只读assert验证证据。没有做状态模型重复研究或全功能扫描。

本页新增文档已完成；未操作USB/VM、未修改固件、未提交。父字段已达到主线静态纳入候选的证据标准；新增菜单的实际显示、可选和拍摄仍需后续单独验收。
