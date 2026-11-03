# FX30 的 XAVC HS 4K 30p／25p

日期：2026-11-04；目标为 ILME-FX30 6.01。[验收证据](evidence.json) · [实现](implementation.md) · [问题与失败记录](problems.md) · [范围](scope.md) · [静态候选检查](candidate-static.json)。

本成果给 FX30 原厂应用补齐 **XAVC HS 4K 的30p／25p菜单、画质和实际参数转换**。NTSC原界面显示 **29.97p**，即30000/1001；PAL对应25p。原HEVC编码器保留，没有另写软件编码器、修改CP/AV固件或生成替代媒体。

**原NTSC QEMU已实际确认29.97p、返回拍摄页、重开菜单、29.97p→59.94p→29.97p，以及切走／重新进入HS4K。** 新率可以选择140M 4:2:2 10bit、100M／50M／30M 4:2:0 10bit。原画质列表、原getter和提交消费者分别核对，不能只靠高亮或工具返回0判成功。

PAL原UI的25p→50p→25p及25p下140M422设置也已通过。同一v3候选的最终8组原VM验收共426个press/release事件，输入、原getter、画面及正常QMP收尾分别核对。

| NTSC：确认29.97p | 原四档合法画质 |
|---|---|
| ![原HS29.97确认](ntsc-29-97-confirmed.png) | ![原画质列表](ntsc-quality-list.png) |

| NTSC：原拍摄页29.97p | PAL：确认25p |
|---|---|
| ![原拍摄页29.97p](ntsc-shooting.png) | ![原PAL25p确认](pal-25p-confirmed.png) |

## 实际验收矩阵

| 流程 | 原模型读回与画面 | 结果 |
|---|---|---|
| NTSC29.97p确认/返回/重开 | format6、HS rate2、standard0、movie1 | 通过 |
| 29.97→59.94→29.97 | rate2→0→2，重新打开仍选29.97 | 通过 |
| 切S HD再回HS4K | format6→8→6，HS rate2保持 | 通过 |
| 新率画质 | quality14/17/24/27分别确认，原四项列表与getter一致 | 通过 |
| 140M退出重进 | rate2/quality14保持，原422提示确认 | 通过 |
| 与旧23.98p归一化 | `(rate2,q14)→(rate4,q16)→(rate2,q14)` | 通过 |
| PAL25→50→25 | standard1，rate3→1→3 | 通过 |
| PAL25p140M | format6、rate3、quality14，返回拍摄页 | 通过 |
| 实际编码／成片／真机 | 不以菜单或表匹配代替媒体证据 | 未验收 |

八组运行、精确输入、原日志与图片SHA、CPIO/preload/session身份见[evidence.json](evidence.json)；启动故障、原共享查询断言和v2画质路由漏项另列为失败。最终完整回归 **142 passed（提供固定私有原件，无skip）**，6项ASan/UBSan自检通过，canonical重建逐字节相同，发布前脚本同步检查通过。guest注入库最大GLIBC依赖2.17。

测试同时覆盖ELF追加的host loader、新段/RELA和原字节保护，原回调锁/ABI/NZCV、真实selector新旧值分派、NTSC源与CP bank保护、输出别名拒绝及运行前CPIO摘要拒绝。公开checkout须自行提供原固件，相应私有样本集成检查否则skip；源/host/原VM证据仍分别记录，静态组件PASS和原VM通过不合并成硬件编码通过。

实际CMOS、编码帧率、音画同步、MP4写卡与独立解码仍未验收，`recording_verified=false`、`capture_verified=false`。本成果达到参考A7C2方案的菜单／模型／参数链范围，不把它写成实际拍摄完成。此前QEMU已有的启动内核slab故障和较长多轮`vpool_alloc`等待也保留，长期稳定性未通过。

## 从原件生成

完整构建只需Python标准库。使用自己的FX30 6.01原`appFw.so`：

```text
原件大小：79,032,104 B
原件SHA-256：72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883
```

从仓库根目录执行：

```bash
python3 tools/patch-appfw-hevc30.py \
  --input /path/to/original/appFw.so \
  --output runtime/analysis/appfw-hevc30/appFw.so \
  --manifest runtime/analysis/appfw-hevc30/manifest.json
```

构建拒绝错误原件、错误布局、重定位/语义冲突和原件输出别名。重复生成自己的派生副本可显式加`--force`。原件保持只读，生成文件不随GitHub分发。

再从原件独立重新构建并逐字节验证：

```bash
python3 tools/patch-appfw-hevc30.py \
  --input /path/to/original/appFw.so \
  --verify runtime/analysis/appfw-hevc30/appFw.so
```

当前完整候选：

```text
profile：fx30-hevc30-menu-model-v3-quality-route
大小：101,963,344 B
SHA-256：8f3960ef9d1171ca5f2bb5354db59dea6f8f76d807ea5b26598757f67509e50b
语义修改：93项
静态校验：menu、quality、exclusion、consumers、matching均PASS
```

静态清单保留`runtime_verified=false`，因为构建器没有执行VM。实际UI证据必须绑定这份候选、当次镜像及原输入读回，不通过改manifest布尔值冒充验证。

## 在隔离QEMU中使用

先按主README准备自己的官方ALLLANG资产，再执行：

```bash
bash tools/build-ui.sh
FX30_HEVC30=1 FX30_NTSC=1 python3 tools/stage-ui.py
python3 report/2026-11-04-fx30-hevc30/reproduce.py ntsc-roundtrip
```

`FX30_NTSC=1`使用独立官方种子派生，经过原Backup/AP初始化。仅修改FX30本机型的制式属性及所属bank校验和，不导入设备私有配置，也不改原件。原Backup读回、制式模型0和原59.94/29.97界面共同证明消费。

手动原菜单路径为：**MENU → 拍摄 → 画质/记录 → 记录方式 → XAVC HS 4K → 视频设置 → 记录帧速率 → 29.97p**。记录设置中可选140M42210及100M／50M／30M42010。选择4:2:2 10bit时保留原播放兼容提示，按原ENTER确认，不跳过提示。

`reproduce.py`提供固定日语种子下的已核导航：

| 流程名 | 内容 |
|---|---|
| `ntsc-roundtrip` | 29.97p→59.94p→29.97p，返回拍摄页后重开 |
| `ntsc-format-reentry` | 已选29.97p，切到S HD后再回HS4K |
| `ntsc-140m / ntsc-100m / ntsc-50m / ntsc-30m` | 目标画质设置，422原提示继续确认 |
| `ntsc-24p-normalization` | 140M29.97→旧23.98p100M422→29.97p140M |
| `pal-roundtrip / pal-140m` | 使用PAL输入后的25p往返与140M选择 |

PAL使用原官方PAL种子，明确重新staging再运行：

```bash
FX30_HEVC30=1 python3 tools/stage-ui.py
python3 report/2026-11-04-fx30-hevc30/reproduce.py pal-roundtrip
```

运行器检查profile、实际CPIO大小和SHA；资源不符在启动Guest前拒绝。每键press/release、截图与原getter记录到`runtime/analysis/menu-runs/`。邮箱移除不等于原参数已接受，需核对实际状态和画面；按键/诊断/固件错误返回非零，失败日志保留。

HEVC、连拍应用和旧BK4 profile互斥：本profile从原movie模式启动，不调用still桥或强制帧率setter；此前连拍功能仍用其独立profile。恢复默认UI只需`python3 tools/stage-ui.py`，运行时不带`--hevc30`、`--ntsc`或其它实验开关。

## 实现与限制

菜单保留原6行并增加真实HS30/25身份，统一扩展登记/owner/cache，原锁内读取原逐值禁止状态；质量复用HS24模型并按新率限定四组合法值。原规则引擎完成制式和画质归一化，11处普通参数生产者、远端七项列表、共享MPR查询及原ENTER父选择器均接通。保留旧率、原模式/媒体限制、范围guard和非法值断言，不以空ACK或清禁止代替功能。

v1曾能高亮29.97p但确认触发`convert2MovieMainParams:7972`；v2能提交帧率但画质ENTER仍路由空父；v3补齐真实入口。原失败、源码证据及资源身份不一致时的拒绝记录见[problems.md](problems.md)。

原MP4、持续编码、真机稳定性与安装入口不在已验结果中。`appFw.so`是运行应用，派生库不等于有效Sony签名更新包，不应在真实相机运行中热覆盖。本仓库不提供固件或可刷镜像，也没有真实设备/SD写入路径。
