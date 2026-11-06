# FX30 QEMU 运行时（ILME-FX30 6.01）

> **实机测试前必须清理 WBI：任何固件修改后（包括补丁部署、更新和恢复），上实机测试前都必须清理 WBI（Warm Boot Image，快速启动镜像），避免从旧快照恢复并继续运行旧代码。** 清理前保留原始值和恢复方案；按目标机型、固件版本已验证的流程操作，并读回确认旧镜像已失效，再完整冷启动并核对实际加载的新代码。不能只看命令返回成功，也不能因为以前清过就跳过本次检查。FX30 6.01 的已验证失效与读回步骤见[实机连拍部署记录](report/2026-11-04-fx30-device-burst/README.md)，机制与误判边界见[WBI 兼容性报告](report/2026-11-04-fx30-libjit-wbi/README.md)。现有部署／恢复脚本只检查 WBI，不会自动清理；其它机型不可照搬 FX30 的分区号、偏移或命令。

在 Linux 电脑的隔离 QEMU 中启动 Sony FX30 6.01 原厂系统，显示原厂拍摄页面，并通过原输入回调操作 MENU。实验 profile 已支持 **XAVC HS 4K 29.97p／25p**，也保留原 Drive Mode 的四档连拍速度设置。

**基础菜单验收（2026-11-04）：原 HS4K 菜单可确认29.97p／25p，帧率往返、格式重入与四档记录画质通过；原连拍菜单的Hi+、Hi、Mid、Lo也已验证。** 拍摄页面、MENU 和原输入链已于 2026-11-02 通过验收。取景区域保持黑色，CMOS、拍照、录像和成片尚未验证；较长多轮菜单切换仍存在消息池等待。

[Open Gate代码review（2026-11-04）](report/2026-11-04-fx30-opengate/review.md)：确认5项缺陷，并列出CP、AP、编码与保存链的后续工作。Open Gate录像尚未实现，CP实验不能直接接入完整系统；本次仅发布审查文档与脱敏证据。

[真机连拍文件部署（2026-11-04）](report/2026-11-04-fx30-device-burst/README.md)：已清WBI旧头并读回512B全零，以原生pwrite只改7个数据字节；完整79032104B设备文件已读回，与QEMU v7候选逐字节一致（SHA `ab0333be…`）。`/usr`恢复只读，工具清理验证通过；完整断电后菜单及实际连拍尚待验收。HEVC和合并库未写入真机。

[libJit/WBI兼容性（2026-11-04）](report/2026-11-04-fx30-libjit-wbi/README.md)：FX30同款root已于2026-10-18实机走通，后续直接复用。已完成FX30发布内核及官方清头工具核对；后续实机写入及读回见上方部署记录。

| 原厂拍摄页面 | 按 MENU 后的原厂菜单 |
|---|---|
| ![FX30 拍摄页面](docs/images/fx30-shooting.png) | ![FX30 MENU](docs/images/fx30-menu.png) |

两图来自同一次原固件运行的 QMP `screendump`。原 AP 绘制字体、图片和控件；菜单不是主机重新绘制的替代界面。截图摘要与输入/ramfb 消费记录见 [验收证据](validation/evidence/ui-acceptance.json)，原因与实现见 [技术报告](report/2026-11-02-fx30-qemu-bringup/README.md)。

## Open Gate（2026-11-04，尚未实现）

已从FX30原CP确认6192×4128及3096×2064的3:2主帧记录，但完整有效区域和连续读出尚未证实。原AP的movie 3:2值会触发CP发布断言；普通MPR、固定CreateCh及HEVC二级配置也没有现成3:2项。当前虚拟CMOS→编码→原MPR/Fsys录像数据链尚未接通，Open Gate录像未实现。另已完成[8字节派生CP选模实验](report/2026-11-04-fx30-opengate/cp-experiment.md)：原Thumb代码实际查询并返回3:2候选`5002`、原能力拒绝与0820回退保留，原patcher实际写入后25项descriptor内容改变。局部CPU验证不代表CP系统启动或持续出帧。[深入review](report/2026-11-04-fx30-opengate/review.md)另复现了kind23路径5002→不存在的5004，当前候选须先修后继选模；其余输入回传、消息owner和CMOS问题也已列明。

[调查结果、复核工具与具体阻塞](report/2026-11-04-fx30-opengate/README.md) · [机器证据](report/2026-11-04-fx30-opengate/evidence.json)。所有Open Gate／capture／recording验收标志保持false；原静态尺寸不代表物理硬件不可能，也不算功能已完成。

## 视频对焦模式（2026-11-05，QEMU设置链通过）

现用七字节连拍v7上再增量六字节，原视频菜单的 AF-S／AF-A／AF-C／DMF／MF 已逐项提交、重开并由原live/snapshot读回。两套对照使用相同的显式测试镜头能力输入；原镜头禁止由原引擎自行重算，未支持能力的负例保留。Area／Tracking不改，恢复脚本回到保留连拍的v7。物理AF、真实镜头兼容、实机部署和冷启动仍未验证。

[原菜单证据、六字节实现与复现](report/2026-11-05-fx30-movie-focus-menu/README.md) · [部署与恢复脚本](report/2026-11-05-fx30-movie-focus-menu/device/README.md) · [区域只见两项的条件调查](report/2026-11-05-fx30-movie-focus-menu/area-two-items.md) · [Fn原首设恢复与五档实测](report/2026-11-05-fx30-movie-focus-menu/fn-followup.md)

## 像素位移原菜单（2026-11-05，QEMU设置链通过）

独立28字节等长派生，原QEMU的4／16张、两组18个间隔值、原RAW／未压缩／电子快门联动、会话重进和Off恢复通过，168个输入由原callback消费。保留原规则；自然快门尝试仍停在Idle，真实位移和成组RAW未验收。本机集中工作集305项及5个subtests通过；公开复现所需原件由读者自备。

[菜单实现、原PNG与复现步骤](report/2026-11-05-fx30-pixel-shift-menu/README.md) · [像素位移源调查](report/2026-11-05-fx30-pixel-shift/README.md) · [其它原生隐藏菜单清单](report/2026-11-05-fx30-hidden-menu/README.md)

## HEVC紧凑ELF（2026-11-05，本机验收）

已消除旧v3重复存放的22.5MB原RELA表。新v4为 **79,349,864B**，比原库仅增加 **317,760B（约310KiB）**；原表地址/长度及LOAD/BSS保留，新增指针改由80B DT_INIT代码和33,856B只读计划初始化。237项回归及5项子测试通过，原固件QEMU的NTSC29.97p/140M和PAL25p/140M两个会话、106输入通过。原v3按旧默认仍可逐字节重建；小版通过`--compact`及`FX30_HEVC_COMPACT=1`显式选择。

[体积原因、实现、构建命令与原VM证据](report/2026-11-04-fx30-hevc-compact/README.md)。本轮没有写真机；小文件不等于可对运行中的库热改，实际编码/MP4仍未验收。

## XAVC HS 4K 30p／25p（2026-11-04）

已补齐原HS4K菜单、画质、限制规则和下游参数转换。NTSC原界面显示 **29.97p（30000/1001）**，不是30.00p；PAL对应25p。同一派生库的8组原QEMU验收共426个按下/释放事件，原getter、原图和退出状态分别核对。

| 原NTSC确认29.97p | 原画质列表 |
|---|---|
| ![FX30原HS29.97p确认](report/2026-11-04-fx30-hevc30/ntsc-29-97-confirmed.png) | ![FX30原HS30画质选项](report/2026-11-04-fx30-hevc30/ntsc-quality-list.png) |

已通过29.97p→59.94p→29.97p、切走／重入HS4K、返回拍摄页和重新打开列表；新率可选 **140M 4:2:2 10bit、100M／50M／30M 4:2:0 10bit**。与旧23.98p切换时，原规则正确将140M转换为100M422，再切回恢复140M。PAL25p往返和140M也已通过。

从自己的FX30 6.01官方资产准备环境后，从本目录执行：

```bash
bash tools/build-ui.sh
FX30_HEVC30=1 FX30_NTSC=1 python3 tools/stage-ui.py
python3 report/2026-11-04-fx30-hevc30/reproduce.py ntsc-roundtrip
```

原菜单路径：**MENU → 拍摄 → 画质/记录 → 记录方式 → XAVC HS 4K → 视频设置 → 记录帧速率 → 29.97p**。4:2:2 10bit的原播放兼容提示保留，按ENTER确认。PAL配套测试用`FX30_HEVC30=1 python3 tools/stage-ui.py`后运行`reproduce.py pal-roundtrip`。

独立生成及完整逐字节验证派生应用：

```bash
python3 tools/patch-appfw-hevc30.py \
  --input runtime/analysis/ui-originals/appFw.so \
  --output runtime/analysis/appfw-hevc30/appFw.so \
  --manifest runtime/analysis/appfw-hevc30/manifest.json --force
python3 tools/patch-appfw-hevc30.py \
  --input runtime/analysis/ui-originals/appFw.so \
  --verify runtime/analysis/appfw-hevc30/appFw.so
```

原件保持不变；完整候选为101,963,344 B、93项语义修改，SHA-256：

```text
8f3960ef9d1171ca5f2bb5354db59dea6f8f76d807ea5b26598757f67509e50b
```

构建器检查固定原SHA、原字节/LOAD/BSS保护、新重定位与五组组件，原guard和动态禁止保留。复用A7C2的构建方法，FX30菜单身份、模型编号和地址独立核对。HEVC与连拍profile分别运行，不叠加到旧派生固件；恢复默认时重新执行不带实验开关的`tools/stage-ui.py`。

**实际HEVC编码、持续帧率、音画同步和MP4成片未验收，`recording_verified=false`。** 已发现的冷启动kernel slab/shmem故障及较长多轮消息池等待保留为未解决环境问题，菜单通过不代表长期稳定或真机兼容。本成果不含固件、签名更新包或真机安装流程。

[完整HEVC报告与全部证据](report/2026-11-04-fx30-hevc30/README.md) · [机器可读验收](report/2026-11-04-fx30-hevc30/evidence.json) · [实现](report/2026-11-04-fx30-hevc30/implementation.md) · [原失败与修复](report/2026-11-04-fx30-hevc30/problems.md)

## 原 UI 选择连拍速度（2026-11-04）

进入原 **Drive Mode → 连拍**，用 **LEFT/RIGHT** 选择 **Hi+ / Hi / Mid / Lo**，按 **ENTER** 确认。四档的原加锁当前速度 getter 分别读到 **0 / 1 / 2 / 3**，Drive 保持 1，拍摄页显示对应 HI+/HI/MID/LO 图标。四个独立 QEMU 会话、共 **154 个按下/释放事件**通过；四档均验证退出重进，另验证了同会话 Hi+→Hi 修改。

补丁仅改 **7 个数据字节**，保留原图标、文字、提交命令、有效性回调和运行时排除引擎：

| `appFw.so` 文件偏移 | 修改 | 用途 |
|---|---|---|
| `0x37a963c` | `00 → 01` | 允许 Drive=1 的产品能力检查 |
| `0x37e0cd4` | `00 → 01` | 允许原速度参数 `0x666` |
| `0x4315db2` | `00 → 01` | 显示原带四档速度的连拍项 |
| `0x4373295 / 0x43732e5 / 0x4373335 / 0x4373385` | 各 `00 → 01` | 显示四条速度子项的 FX30 产品列 |

| 原速度菜单：选择 Mid，四档可见 | 原拍摄页显示 MID |
|---|---|
| ![原四档速度菜单选择Mid](report/2026-11-04-fx30-burst-speed/menu-mid.png) | ![原拍摄页显示MID](report/2026-11-04-fx30-burst-speed/shooting-mid.png) |

按下文先准备官方资产，再从本目录选择 **Mid** 并退出重进：

```bash
bash tools/build-ui.sh
FX30_APPFW_BURST=1 python3 tools/stage-ui.py
python3 tools/run-ui.py --appfw-burst --seconds 25 --hold-ms 300 \
  --key ENTER --key MENU --key LEFT --key DOWN --key RIGHT \
  --key LEFT --key DOWN --key DOWN --key DOWN --key DOWN \
  --key RIGHT --key ENTER --key DOWN \
  --key RIGHT --key RIGHT --key ENTER --key MENU --key MENU --key ENTER \
  --name fx30-speed-mid
```

该序列从默认日语种子状态开始：取消首设提示→进入 Drive Mode→高亮連続撮影→RIGHT 两次选择 Mid→ENTER→返回拍摄页→重进速度菜单。高亮连拍后的 RIGHT 次数为 0/1/2/3 时，分别选择 Hi+/Hi/Mid/Lo。每步保存截图；本例 `after-16.png` 为 MID 拍摄页，`after-18.png` 为重进后仍选中 Mid 的原菜单。

本 profile 不注入派生 BK4，不强制 Drive setter；QEMU 的原 still 模式事务桥用于进入 still，已在 still 时跳过重复事务。原件保持只读，派生库位于 `runtime/analysis/appfw-burst/appFw.so`，大小为 79,032,104 B，SHA-256：

```text
ab0333be5f3b467ea80ed0b6eb1aa635b7103a10f5c18710941e5a2ff8b79886
```

只生成派生库与补丁审计清单时执行：

```bash
python3 tools/patch-appfw-burst.py \
  --input runtime/analysis/ui-originals/appFw.so \
  --output runtime/analysis/appfw-burst/appFw.so \
  --manifest runtime/analysis/appfw-burst/manifest.json --force
```

工具校验原件完整 SHA 和布局，拒绝原地覆盖及指向原件的输出别名，并读回校验派生文件。恢复默认 UI 时重新执行 `python3 tools/stage-ui.py`，运行时不带 `--appfw-burst`；实验 staging 与运行开关不匹配会被拒绝。

**已知限制：** 较长多轮切换仍可在 `vpool_alloc` 处阻塞，扩展稳定性未通过，原因尚未闭合，见[消息池问题记录](docs/analysis/menu-vpool-wait.md)。本次验收的是速度参数和原图标的实际设置；实际每秒张数、跨启动设置持久化、CMOS、连续拍摄、编码和成片未验收，`capture_verified=false`。本成果不包含可刷写的签名升级包。

[四档速度报告与全部原图](report/2026-11-04-fx30-burst-speed/README.md) · [机器可读验收](report/2026-11-04-fx30-burst-speed/evidence.json) · [原速度表及支持规则](docs/analysis/native-burst-speed-binary.md) · [此前固定连拍与 BK4 对照](report/2026-11-03-fx30-native-burst-menu/README.md)

## 复现拍摄页面和菜单

需要 Linux x86_64、Python 3.12+、Clang/LLD、AArch64 glibc 开发头、e2fsprogs、dosfstools、cpio、find，以及 PNG 转换所需的 Pillow。QEMU、libfdt 和 fwtool 的来源见 [SOURCES.md](SOURCES.md)；本仓库不提供 Sony 固件。

使用自己的 **ILME-FX30 6.01 ALLLANG BODYDATA.DAT**，从本目录运行：

```bash
./start.sh prepare --bodydata /path/to/BODYDATA.DAT
bash tools/build-ui.sh
python3 tools/stage-ui.py
python3 tools/run-ui.py --seconds 25 --key ENTER --key MENU --name shooting-and-menu
```

启动时原固件可能显示“执行像素映射”的提示，默认高亮“取消”。上述 ENTER 通过原输入回调选择取消；随后截下拍摄页，再按 MENU 截下菜单。

输出位于 `runtime/analysis/menu-runs/<时间戳>-shooting-and-menu/`：

- `after-00.png`：拍摄页面。
- `after-01.png`：MENU 菜单。
- `screen.png`：最终 QEMU 显示内容。
- `console.log`、`ui-log.txt`：原控制台、输入、资源和 ramfb 消费记录。
- `ui-assets.json`：本次运行使用的 profile、派生文件与镜像摘要。

`run-ui.py` 支持重复 `--key MENU/ENTER/UP/DOWN/LEFT/RIGHT`。每个按键都提交按下和释放，检查 guest 邮箱已被取走，并保存前后截图。邮箱消费不等于原 UI 已接受操作，需同时核对画面与原 getter。运行前校验实际CPIO大小与SHA，拒绝与资源清单错配的镜像。固件异常（含最后一次按键后发生的异常）、邮箱未消费或收尾诊断失败会保留失败证据，并返回非零。

首次 `prepare` 保存原始库到 `runtime/analysis/ui-originals/`；`stage-ui.py` 使用这些原库生成派生 UI 环境，无需研究用 `scratch/` 目录。`native-assets.json` 描述基线镜像，`ui-assets.json` 描述派生 UI 镜像及其 guest 文件摘要。UI 工具修改的都是生成树，原更新包保持只读。

## 已验证范围

| 功能 | 状态与内容证据 |
|---|---|
| 官方更新包身份 | `0x11030082`、6.01、region 0、`CXD90057_k8` |
| 原内核与模块链 | `4.9.337-scel+`，相机模块按原启动顺序加载 |
| 原 AP/UI | `bootin.elf → im.elf → Application_System_Init → uxengine_init2` |
| 拍摄页面 | 原 HD 50p、AF-C、曝光补偿、AWB 等叠加可见 |
| MENU | 原帧率、ISO、AWB、PP11、XAVC S 等项目可见 |
| HEVC30/25原菜单与参数 | HS4K29.97/25确认、帧率往返、格式重入和四档合法画质；实际编码/MP4未验收 |
| 原列表选择连拍 | 原连拍菜单与提交可用；此前固定连拍版本已通过单张→连拍→单张 |
| 四档连拍速度 | 七字节派生 `appFw.so`；Hi+/Hi/Mid/Lo 分别读回 speed=0/1/2/3，原图标、退出重进与同会话改速通过 |
| 多轮菜单稳定性 | 未通过；较长操作后 AppFw 可等待 `vpool_alloc`，已保留失败记录 |
| 输入 | 原 InfraInput callback → 原 AP `0x005503e0` 队列；确认和 MENU 实际改变画面 |
| 显示 | 原 GPE 请求实际写像素，OSD 在原 bitmap 锁保护下读当前像素，ramfb 消费后 QMP 截图 |
| 虚拟卡 | 独立 128 MiB FAT 文件；原 Fsys 挂载 RM3，并创建原数据库/媒体目录 |
| 声表 | FX30 官方静态声表、原 AP 动态 PCM，经真实复制和逐字节读回后注册 |
| Open Gate | 录像尚未实现；已完成8字节CP选模及局部原Thumb执行实验，实际full-FOV／编码／成片仍未验收 |
| CMOS、真实镜头、AF、拍照录像 | 本阶段没有实现/验收 |
| 设置与虚拟卡跨次持久化 | 未验收；每次启动复制独立的空虚拟卡 |

软件 GPE 使用明确的 RGBA4444、alpha 合成和缩放功能模型；没有验证 Sony 物理 ASIC 的逐像素等价性。此包复用 A7C2 的板级补丁和菜单观察器核心，函数位置、消息协议、帧对象及图形参数按 FX30 原件重新适配，不混用 A7C2 固件。

## 检查

```bash
bash tools/test-ui.sh
python3 -m pytest runtime/analysis/test_*.py -q
```

2026-11-06 提交前的 Python 集中回归为 **418 passed、5 subtests passed，0 skipped**（78.05 秒，本机提供固定原件与可选 Unicorn 2.1.4）；传感器检查器的10项自检及 CMOS 入口的76处字节、18个虚表槽、7条 descriptor 命令、2张命令表、10段 AP 摘要复核通过。既有6项 ASan/UBSan 内容自检结果保留；guest 运行代码本轮未改，未重复构建或运行菜单 VM。注入库及辅助程序仅依赖至 `GLIBC_2.17`，可在原 glibc 2.25 中加载。

公开 checkout 缺原固件或可选 CPU 工具时，相关集成项明确 skip。AP 原件可由 `FX30_APPFW`／`APPFW_ORIGINAL` 指定；CP 补丁测试读取 `FX30_CP`，CP CPU 测试读取 `FX30_CPAPP`，MPR 测试读取 `FX30_LIBMPR`。组合库测试另需本仓库 `runtime/analysis/ui-originals/appFw.so` 与 `runtime/analysis/appfw-hevc30/appFw.so`；codec 测试仍需研究工作区的私有 `scratch/fx30-qemu-work/` 原件布局。环境变量不能代替这些固定路径前提。Unicorn 安装与 `PYTHONPATH` 设置见[CP实验复现](report/2026-11-04-fx30-opengate/cp-experiment.md)。

`./start.sh shell --command 'uname -a'` 和 `./start.sh app --tap` 保留为内核/基线应用诊断入口；上面的 UI 工具启用本次已验收的完整 UI 服务与显示配置。需要自行编译 QEMU 时使用 [build-qemu.sh](build-qemu.sh)。

## 运行边界与文档

- 仅本机虚拟机；不连接真机，不直通真实 SD 或物理磁盘，不刷固件。
- UI 使用单 vCPU。两 vCPU 下 PL011 串口输入不可用，因此不用该配置验收按键。
- 只默认转发 `kemco.txt` 的 `memrsv=`；原 `mem=4G` 和部分调试开关有已记录的 panic。
- 缺失的设备私有 `/etc`、`/tmp` 配置来自更新包种子，不是设备读回。
- 原固件、解包文件、虚拟卡和完整运行日志留在被忽略的运行目录，截图和脱敏摘要可单独复核。

[技术报告与失败记录](report/2026-11-02-fx30-qemu-bringup/README.md) · [机器可读进度](validation/2026-11-02-progress.json) · [源码来源](SOURCES.md) · [第三方许可](THIRD-PARTY.md)
