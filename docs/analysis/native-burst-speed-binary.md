# FX30 6.01 原连拍四档速度子表：只读静态调查

**后续动态结果：** 主线已将下述七字节候选交原 QEMU 验证，四档均能设置并保持当前会话选择，原 getter 与拍摄页图标对应。完整独立运行证据见[四档速度交付报告](../../report/2026-11-04-fx30-burst-speed/README.md)。本调查的静态事实与下面的静态验证范围保持不变，不冒充本 worker 亲自运行 VM。

范围：原件 `scratch/fx30-qemu-work/usr/lib/appFw.so`，79,032,104 B，SHA-256 `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`；本轮重新计算一致。ELF VA 与文件偏移按 PT_LOAD 换算；本表文件偏移为 VA−`0x10000`。仅静态读取、不启动 VM、不修改主线代码/固件。接续 [已有父项调查](native-burst-menu-binary.md)，不重复父项产品列和 Drive validity 的既有调查。

日期：**2026-11-04**；`flavor=null`。主线新交付目录为 `report/2026-11-04-fx30-burst-speed/`；本 worker 只维护本分析文档。

**最终静态结论：** `value=0/1/2/3` 的原资源分别是 **Hi+/Hi/Mid/Lo**。四条子记录自身的当前产品列字节均为 0；此外 **`0x666` 的整参数产品支持 bool 原值也是 0**，不是“四值全支持即可直接用”。在主线六字节 v6 之外，产品支持候选还需 **文件偏移 `0x37e0cd4: 00→01`**。四值独立支持查询在本原始静态配置中走缺省允许；运行时 inhibition 仍应由原引擎计算，不能强行清零或改 callback。

item1 的四档速度表确为 `0x4383280`、4×`0x50`；每行独立带显示与 validity 回调，不能套用父候选的 `0x98` 行布局。四行模型值依次 0、1、2、3，参数 `0x666`、命令 `0x16b0`。本文件中的结构、资源与支持表证据，均不等于实际 UI 已进入/可提交，更不等于连拍成片已验收。

## 已读取的原始行

| 序号 / ELF VA | ID `+0` | `+4` | `+8` | `+0x18 / +0x1c / +0x20 / +0x24` 资源 | validity `+0x30` | value `+0x44` |
|---|---|---|---|---|---|---:|
| 0 / `0x4383280` | `0x3e` | `0x021c618f` | `0x021c668f` | `0x02002eb5 / 0x02002eb7 / 0x02002e9e / 0x02002742` | `0x1e2564c` | 0 |
| 1 / `0x43832d0` | `0x3f` | `0x0204e623` | `0x021c68c1` | `0x020000d8 / 0x02000957 / 0x020008ab / 0x02002746` | `0x1e25614` | 1 |
| 2 / `0x4383320` | `0x40` | `0x021c7971` | `0x021c6f3e` | `0x02000a3a / 0x02000a3b / 0x02001103 / 0x02002747` | `0x1e255dc` | 2 |
| 3 / `0x4383370` | `0x41` | `0x0204e622` | `0x021c6a22` | `0x020000d9 / 0x02000958 / 0x020008ac / 0x02002745` | `0x1e255a4` | 3 |

共同字段：`+0x0c..+0x17` 原字节均为 `01 00 01 00 01 01 00 01 01 00 01 00`；`+0x28=0x1e34708`；`+0x38=0`（8 B）；`+0x40=0x1e71`；`+0x48=0x666`；`+0x4c=0x16b0`。八个 `+0x28/+0x30` 指针均有活动 `R_AARCH64_RELATIVE`（1027），addend 与上述 raw slot 一致。

完整字段边界如下；未闭合的角色明确保留未知，不猜测成要改的标志。

| 偏移 / 宽度 | 可证角色与边界 |
|---|---|
| `+0 / 4 B` | 子项 ID `0x3e..0x41` |
| `+4 / 4 B` | 名称文本资源，见 E-resource |
| `+8 / 4 B` | 说明文本资源，见 E-resource |
| `+0x0c/+0x0d / 各 1 B` | modal 两布尔，值为 `1/0`，原显示 predicate 实际消费 |
| `+0x0e..+0x16 / 9 B` | 产品列 `0..8`，非零才显示 |
| `+0x17 / 1 B` | 原值 0；本轮未找到独立消费，不把它当第十产品列 |
| `+0x18/+0x1c/+0x20/+0x24 / 各 4 B` | 图像资源键；四个槽在各 UI 场景的选择角色未全部闭合 |
| `+0x28 / 8 B` | 显示 callback，均为原恒真 `0x1e34708` |
| `+0x30 / 8 B` | 独立逐值 inhibition callback，见 E-validity |
| `+0x38 / 8 B` | 原值 0；完整用途未闭合 |
| `+0x40 / 4 B` | 原值 `0x1e71`；本轮不为此常量臆造命令角色 |
| `+0x44 / 4 B` | 速度模型值；`0x1dbe0a4` 明确读取此字段；`0x1dbe1ac..0x1dbe1b8` 将其交给父项 `+0x58` setter |
| `+0x48 / 4 B` | 原参数 `0x666` |
| `+0x4c / 4 B` | 原命令 `0x16b0` |

图像键以 `0x1a000000 | low24` 在原 `image_00_{169,32,43}.uxc` 与 `image_01_{169,32,43}.uxc` 的资源目录均可定位：Hi+ 的 `2eb5/2eb7/2e9e/2742` 在 image_01 的键偏移分别 `0x16720/0x16748/0x16554/0xd0d0`；Hi 的 `d8/957/8ab` 在 image_00 的 `0x4e44/0xfa9c/0xed2c`，第四键 `2746` 在 image_01 `0xd120`；Mid 的 `a3a/a3b/1103` 对应 image_00 的资源键，第四键 `2747` 在 image_01 `0xd134`；Lo 的 `d9/958/8ac` 在 image_00 的 `0x4e58/0xfab0/0xed40`，第四键 `2745` 在 image_01 `0xd10c`。未解码图像视觉内容，不以键命中代替实际图标显示证据。

## E-resource → F-resource：四档名称已由资源闭合

每个 appFw 文本资源以低 24 位对应 UXC 的 `0x1e……` 键；不是按表序猜名称。

| value | 原英文名称 | 名称资源 / 英文 UXC 文件与键偏移 | 英文说明资源 / 文件与键偏移 |
|---:|---|---|---|
| 0 | Continuous Shooting: Hi+ | `0x021c618f` / `string_english_f.uxc@0xa828` | `0x021c668f` / `_f@0x18bd8`：Hold down shutter button for continuous shooting at the maximum speed. |
| 1 | Continuous Shooting: Hi | `0x0204e623` / `string_english.uxc@0x175ec` | `0x021c68c1` / `_f@0x1eef4`：Hold down shutter button for continuous shooting at a high speed. |
| 2 | Continuous Shooting: Mid | `0x021c7971` / `_f@0x50148` | `0x021c6f3e` / `_f@0x31e70`：Hold down shutter button for continuous shooting. |
| 3 | Continuous Shooting: Lo | `0x0204e622` / `string_english.uxc@0x175d0` | `0x021c6a22` / `_f@0x23028`：Hold down shutter button for continuous shooting at a low speed. |

日文名称独立读取为「連続撮影: Hi+ / Hi / Mid / Lo」；键偏移依次 `_f@0xbd48`、主包 `@0x1d3a0`、`_f@0x602bc`、主包 `@0x1d388`。这里只证明资源归属，不宣称 UI 已绘出四行。

## E-child-filter → F-child-filter：四个子项都有当前产品过滤

实际子项显示函数 `0x1dd28d4`：拒绝 ID sentinel `0x1a5`；调用 `0x1dcccc4()` 取得产品列；**读取 `row[0x0e + column]`**，为 0 则返回 0；再把 `+0x0c/+0x0d` 两个布尔交给 modal 判断 `0x1dcce0c`；最后调用 `+0x28` 显示 callback。不能把父 `0x98` 记录的 `+0x1b` 或 `+0x1a` 布局平移猜测。

原指令 `0x1dd28f8: ldrb w0,[x0,#14]`（原字 `0x39403800`）与独立简化检查器 `0x1dd2b88..0x1dd2bac` 一致。`0x1dd2994` 收集可见 ID、`0x1dd2b2c` 计数，均按父 `+0x8c/+0x90`、子步长 `0x50` 调此检查器。`+0x28` 四行均为原恒真函数 `0x1e34708`；它不能抵消更早的产品字节拒绝。

四行产品列 `0..8` 的原字节都是 `01 00 01 01 00 01 01 00 01`，即列 1/4/7 为 0。主线已证当前 FX30 列 7，因此四行 **`+0x15` 原值都为 0**：

| value / 名称 | ELF VA | 文件偏移 | 静态最小当前列候选 |
|---|---|---|---|
| 0 / Hi+ | `0x4383295` | `0x4373295` | `00→01` |
| 1 / Hi | `0x43832e5` | `0x43732e5` | `00→01` |
| 2 / Mid | `0x4383335` | `0x4373335` | `00→01` |
| 3 / Lo | `0x4383385` | `0x4373385` | `00→01` |

**结论：父 item1 显示一字节没有同时放开速度子记录；若原 UI 消费上述子表，仍需这四个当前产品列字节。** 这是未执行的静态候选，本 worker 没有应用补丁或启动 VM。禁止粗改整段 flags、显示 callback 或 validity callback。

主线来讯：当前派生 profile=`appfw-native-burst-menu-v5-four-speed`，SHA-256=`ca0b0717cd446b0e25e4e0adb44c70b91fc166d795e50d3cda7f09b65ad242d4`，仅 `0x37a963c` 与 `0x4315db2` 两字节改变；表、资源与回调保持。主线尚在 RIGHT 展开导航，不在本文标记设置成功；此派生状态为主线提供，本轮未独立读取派生物。

## E-validity：四个独立逐值状态

四个 callback 都在原锁 `0x2aa1b44/0x2aa1750` 内调用 `0x293af68`，并读取其返回基址 `0x8321718` 的 `+9/+10/+11/+12`：

| value | callback | 实际读到的逐值 BSS 字节 |
|---:|---|---|
| 0 | `0x1e2564c` | `0x8321721` |
| 1 | `0x1e25614` | `0x8321722` |
| 2 | `0x1e255dc` | `0x8321723` |
| 3 | `0x1e255a4` | `0x8321724` |

getter `0x1e25684` 同样在原锁内，经 `0x293af54` 读当前值 `u32@0x8321714`。setter `0x1e36b28` 对 `0x666` 调原 Backup 写入 `0x2f71754(...,4)`，同步当前值与 `0x8321718` 首字段，再调用 `0x275a768/0x2759b70(0x666)`。command `0x1e51d88` 调 `0x1dcab4c` 由原子项 ID 取得模型值，交给 `0x27cd1d4`；后者对原命令 `0x16b0` 调 `0x2f717dc`、`0x27cd124`、`0x2f73e98` 等原命令链。callback 的静态存在不能证明运行时逐值状态为零。

## E-product-support → F-product-support：`0x666` 整参数原本被禁止

这是独立于四个子项显示的第三道边界。**不是四个逐值 bool 为 0，而是整参数 bool 为 0。**

原静态构造器尾部 `0x168db00..0x168db24`：

```text
0x168db00 adrp x1,0x37e0000
0x168db08 add  x1,x1,#0x888        // input begin = 0x37e0888
0x168db18 add  x2,x1,#0x758        // input end; 235 records of 8 B
0x168db1c mov  x0,x19             // x19 = 0x8e2bec8
0x168db24 bl   0x29602b0
```

`0x29602b0` 按 8 B `(u32 param,u32 bool-storage)` 复制键值到支持映射；查询 `0x295f20c(param,...)` 从 **`0x8e2bec8`** 取键，存在时由 **`0x295f27c: ldrb w0,[x19,#12]`** 返回 node 中的 bool；只有找不到参数键时才返回 1。

原件在 **VA/文件偏移同址 `0x37e0cd0`** 的实际 8 B 为：

```text
66 06 00 00 00 00 00 00
^^^^^^^^^^ ^^^^^^^^^^^
param=666  bool=0
```

因此 `0x666` 不是缺省允许的整参数。最小产品支持候选是 **`0x37e0cd4: 00→01`**；其余三字节 padding/storage 原样保留。该结论由初始化源记录、8 B 复制构造器和真实查询消费者相互核对；无需修改 getter/setter/command 或 validity callback。

`0x421` 的 value=1 支持字节 `0x37a963c` 与此 **不是同一记录**，所以原 fixed-item2 两字节方案或 item1 六字节方案都不会顺带改变 `0x666` 的整参数门。

### E-value-support：四个数值的支持与整参数门分开

原 `0x295fa9c(param,value,...)` 依次检查：显式枚举映射 `0x8e2bf70` → 范围映射 `0x8e2bf00` → 布尔映射 `0x8e2bf38` → 后备显式枚举映射 `0x8e2bfa8`。最后仍没有参数键时，`0x295fb5c` 跳 `0x295fae0`，返回 1。

本轮对用户给出的静态构造 listing 做有界单遍定位，并对 `.text` 的 `MOV #0x666` 引用只做一次全表索引，随后仅反汇编命中窗口：

- 同一产品支持初始化函数 `0x1646138..0x168db60` 内没有 `0x666` 枚举/布尔项注册。临近枚举注册从 `0x16599cc: param=0x65e` 跳到 `0x1659a24: param=0x669`，后备枚举与布尔构造也没有 `0x666` 注册。
- 范围映射在 `0x167f094..0x167f0bc` 以源区间 **`[0x37bd770,0x37c1b44)`** 构造；`0x295fe34` 的真实步长是 12 B `(param,min,max)`。独立枚举 1447 条原记录，没有 `param=0x666`，避免把“没见到 MOV”当作整张范围表不存在。
- 静态 `.text` 中其它早期 `MOV #0x666` 命中 `0x15ab668/0x1611018/0x163c960` 是名称、通用数值元数据及规则回调注册；它们调用的不是产品支持构造器。不能因这些位置存在四档描述就说产品支持为真。

**有限结论：本原件的产品支持静态配置中，四个模型值 0..3 的逐值产品查询无专用拒绝条目，走缺省允许；整参数查询却明确返回 0。** 静态候选只需修整参数 bool，不新增四个逐值支持条目。运行时规则可能继续更新 inhibition，本文没有以静态缺省替代动态读回。

参数状态身份也独立由活动 RELA 闭合：`0x40a9450` 的键为 `0x666`，其 `+8` 经 RELATIVE 指向描述 `0x40db768`；后者指向整参数禁止字节 `0x8321720`、count=4、逐值字节 `0x8321721..0x8321724`。不应粗暴清这些 BSS 字节。

## P-native-speed：最小候选与后续验收

| 层 | 证据 → 发现 → 处理路径 |
|---|---|
| 名称 | E-resource → 0=Hi+、1=Hi、2=Mid、3=Lo → 用原资源验收，不新增字符串 |
| 父项 | 已有父项报告 → item1 当前列 + Drive=1 支持 → 主线原两字节候选保持 |
| 子项显示 | E-child-filter → 四行 `+0x15=0` → 当前列四字节 `00→01` |
| 参数支持 | E-product-support → `0x666` 整参数 bool=0 → `0x37e0cd4: 00→01` |
| 逐值与提交 | E-value-support、E-validity → 四值产品查询缺省允许，原运行时禁止仍有效 → 保留原 callback、Backup 与 `0x16b0` 提交链，读回原 getter 验收 |

综上，基于同一原件的**静态最小候选共 7 字节**：`0x37a963c / 0x4315db2 / 0x4373295 / 0x43732e5 / 0x4373335 / 0x4373385 / 0x37e0cd4`，各 `00→01`。本 worker 没有应用它们，也未对派生物计算摘要。

主线最新来讯：2026-11-04 的六字节 v6 派生 SHA-256 为 `3217e1333cdd3647b84d316fff54d8aa24395dce66cd08562abb18931f3ff6d2`，四档 UI 在独立 VM 验收中。该摘要为主线提供；本文件不提前宣称 v6 已能提交速度，静态整参数门候选应交主线后续验证。

主线此前 run=`20261104-014601-fx30-speed-menu-open`、v5 导航到 item1 后 RIGHT 无变化、右侧空白，after12/13 只有左侧連続撮影图标；29 tests 通过。这是主线提供的动态负证据，与 E-child-filter 的静态拒绝吻合；不能由其单独推导整参数门已执行。

剩余未知限于：图像槽 `+0x18/+0x1c/+0x20/+0x24` 在不同页面中的具体选择、`+0x17/+0x38/+0x40` 完整用途，以及运行时四值 inhibition/Backup/命令实际消费。成片、速度帧率及 CP/CMOS 不在本轮验收范围。

## 可复核命令

以下均在项目根目录，仅读原件；依赖现有 `pyelftools`、AArch64 objdump 与 Kuna。不需要重新扫描全部反汇编。

```sh
APP=scratch/fx30-qemu-work/usr/lib/appFw.so
sha256sum "$APP"
aarch64-linux-gnu-objdump -d --start-address=0x1dd28d4 --stop-address=0x1dd293c "$APP"
aarch64-linux-gnu-objdump -d --start-address=0x168dafc --stop-address=0x168db28 "$APP"
aarch64-linux-gnu-objdump -d --start-address=0x295f20c --stop-address=0x295f28c "$APP"
kuna decompile "$APP" 0x29602b0 --addr --mode reliable
kuna decompile "$APP" 0x295fa9c --addr --mode reliable
```

```python
# Run with python3 from the project root. No files are written.
from pathlib import Path
from hashlib import sha256
from struct import unpack_from
from elftools.elf.elffile import ELFFile
p = Path('scratch/fx30-qemu-work/usr/lib/appFw.so')
assert sha256(p.read_bytes()).hexdigest() == '72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883'
with p.open('rb') as f:
    e = ELFFile(f)
    segs = [s for s in e.iter_segments() if s['p_type'] == 'PT_LOAD']
    def read_va(a, n):
        s = next(s for s in segs if s['p_vaddr'] <= a and a+n <= s['p_vaddr']+s['p_filesz'])
        f.seek(s['p_offset'] + a - s['p_vaddr'])
        return f.read(n)
    for i in range(4):
        row = read_va(0x4383280 + i*0x50, 0x50)
        assert row[0x0c:0x18] == bytes.fromhex('010001000101000101000100')
        assert row[0x15] == 0
        assert unpack_from('<III', row, 0x44) == (i, 0x666, 0x16b0)
    assert read_va(0x37e0cd0, 8) == bytes.fromhex('6606000000000000')
    scalar = read_va(0x37e0888, 0x758)
    assert [unpack_from('<II', scalar, o) for o in range(0, len(scalar), 8)
            if unpack_from('<I', scalar, o)[0] == 0x666] == [(0x666, 0)]
    ranges = read_va(0x37bd770, 0x43d4)
    assert all(unpack_from('<I', ranges, o)[0] != 0x666 for o in range(0, len(ranges), 12))
print('PASS: original child flags/values, whole-parameter support=0, no 0x666 range override')
```

## 验证边界

本轮只复核原件摘要、ELF 表/重定位和静态代码。既有固定 item2 的两字节派生 UI 结果属于父项报告；不将其移作 item1 速度子菜单通过证据。未进行任何 VM/真机操作，也未修改补丁工具。
