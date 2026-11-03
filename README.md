# FX30 QEMU 运行时（ILME-FX30 6.01）

在 Linux 电脑的隔离 QEMU 中启动 Sony FX30 6.01 原厂系统，显示原厂拍摄页面，并通过原输入回调操作 MENU。可选的两字节 `appFw.so` 补丁已支持在原 Drive Mode 列表选择连拍。

**最新验收（2026-11-03）：原菜单单张→连拍→单张，原 getter 读回 Drive=0→1→0，拍摄页同步显示或移除 HI+。** 拍摄页面、MENU 和原输入链已于 2026-11-02 通过验收。取景区域保持黑色，CMOS、拍照、录像和成片尚未验证；较长多轮菜单切换仍存在消息池等待。

| 原厂拍摄页面 | 按 MENU 后的原厂菜单 |
|---|---|
| ![FX30 拍摄页面](docs/images/fx30-shooting.png) | ![FX30 MENU](docs/images/fx30-menu.png) |

两图来自同一次原固件运行的 QMP `screendump`。原 AP 绘制字体、图片和控件；菜单不是主机重新绘制的替代界面。截图摘要与输入/ramfb 消费记录见 [验收证据](validation/evidence/ui-acceptance.json)，原因与实现见 [技术报告](report/2026-11-02-fx30-qemu-bringup/README.md)。

## 原厂列表选择连拍（2026-11-03）

派生 `appFw.so` 在原 Drive Mode 列表显示 **連続撮影**，ENTER 后由原菜单提交，原加锁当前值 getter 读到 `drive=1 / speed=0 / general=still(0)`，退出菜单后的拍摄页显示 **HI+**。再次进入列表选择 **1枚撮影**，菜单和 getter 均回到单张，HI+ 随之移除。完整单轮共 40 个按下/释放事件全部消费，工具返回 0。

补丁仅改 **2 字节**，保留原图标、文字、提交命令、有效性回调和运行时排除引擎：

| `appFw.so` 文件偏移 | 修改 | 用途 |
|---|---|---|
| `0x37a963c` | `00 → 01` | 允许 Drive=1 的产品能力检查 |
| `0x4315e4a` | `00 → 01` | 显示 FX30 产品列 7 的原固定连拍项 |

| 原 Drive Mode 列表：连拍可选择 | 原菜单确认后的拍摄页 |
|---|---|
| ![FX30 原列表中的連続撮影](report/2026-11-03-fx30-native-burst-menu/selectable-list.png) | ![原菜单选择后拍摄页显示 HI+](report/2026-11-03-fx30-native-burst-menu/selected-shooting.png) |

按下文先准备官方资产，再从本目录复现已通过的完整单轮：

```bash
bash tools/build-ui.sh
FX30_APPFW_BURST=1 python3 tools/stage-ui.py
python3 tools/run-ui.py --appfw-burst --seconds 25 --hold-ms 300 \
  --key ENTER --key MENU --key LEFT --key DOWN --key RIGHT \
  --key LEFT --key DOWN --key DOWN --key DOWN --key DOWN \
  --key RIGHT --key ENTER --key DOWN --key ENTER --key MENU \
  --key MENU --key ENTER --key UP --key ENTER --key MENU \
  --name fx30-appfw-two-byte-single-roundtrip
```

该序列从默认日语种子状态开始：取消首设提示→进入 Drive Mode→选择連続撮影→退出并重进→选择1枚撮影。每步保存截图；`after-12.png` 为连拍候选，`after-13.png` 为确认后的菜单，`after-14.png` 为 HI+ 拍摄页，`after-18.png` 为切回单张后的菜单。

本 profile 不注入派生 BK4，不强制 Drive setter；QEMU 的原 still 模式事务桥用于进入 still，已在 still 时跳过重复事务。原件保持只读，派生库位于 `runtime/analysis/appfw-burst/appFw.so`，大小为 79,032,104 B，SHA-256：

```text
e352e4c5fcf3d76dfcadc82b7568782d550b549f0562e493be3edda25fe8d2e3
```

只生成派生库与补丁审计清单时执行：

```bash
python3 tools/patch-appfw-burst.py \
  --input runtime/analysis/ui-originals/appFw.so \
  --output runtime/analysis/appfw-burst/appFw.so \
  --manifest runtime/analysis/appfw-burst/manifest.json --force
```

工具校验原件完整 SHA 和布局，拒绝原地覆盖及指向原件的输出别名，并读回校验派生文件。恢复默认 UI 时重新执行 `python3 tools/stage-ui.py`，运行时不带 `--appfw-burst`；实验 staging 与运行开关不匹配会被拒绝。

**已知限制：** 较长多轮切换仍可在 `vpool_alloc` 处阻塞，扩展稳定性未通过，原因尚未闭合，见[消息池问题记录](docs/analysis/menu-vpool-wait.md)。固定连拍使用原当前速度值 0（HI+），没有启用四档速度子列表；跨启动设置持久化、CMOS、实际连续拍摄、编码和成片未验收，`capture_verified=false`。本成果不包含可刷写的签名升级包。

[派生 ELF 方案与复现证据](report/2026-11-03-fx30-native-burst-menu/appfw-selection.md) · [机器可读验收](report/2026-11-03-fx30-native-burst-menu/evidence.json) · [早期 BK4 对照与失败记录](report/2026-11-03-fx30-native-burst-menu/README.md)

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

`run-ui.py` 支持重复 `--key MENU/ENTER/UP/DOWN/LEFT/RIGHT`。每个按键都提交按下和释放，检查 guest 邮箱已被取走，并保存前后截图。邮箱消费不等于原 UI 已接受操作，需同时核对画面与原 getter。固件异常（含最后一次按键后发生的异常）、邮箱未消费或收尾诊断失败会保留失败证据，并返回非零。

首次 `prepare` 保存原始库到 `runtime/analysis/ui-originals/`；`stage-ui.py` 使用这些原库生成派生 UI 环境，无需研究用 `scratch/` 目录。`native-assets.json` 描述基线镜像，`ui-assets.json` 描述派生 UI 镜像及其 guest 文件摘要。UI 工具修改的都是生成树，原更新包保持只读。

## 已验证范围

| 功能 | 状态与内容证据 |
|---|---|
| 官方更新包身份 | `0x11030082`、6.01、region 0、`CXD90057_k8` |
| 原内核与模块链 | `4.9.337-scel+`，相机模块按原启动顺序加载 |
| 原 AP/UI | `bootin.elf → im.elf → Application_System_Init → uxengine_init2` |
| 拍摄页面 | 原 HD 50p、AF-C、曝光补偿、AWB 等叠加可见 |
| MENU | 原帧率、ISO、AWB、PP11、XAVC S 等项目可见 |
| 原列表选择连拍 | 两字节派生 `appFw.so`；单张→连拍→单张、退出重进及原 getter 0→1→0 已通过 |
| 多轮菜单稳定性 | 未通过；较长操作后 AppFw 可等待 `vpool_alloc`，已保留失败记录 |
| 输入 | 原 InfraInput callback → 原 AP `0x005503e0` 队列；确认和 MENU 实际改变画面 |
| 显示 | 原 GPE 请求实际写像素，OSD 在原 bitmap 锁保护下读当前像素，ramfb 消费后 QMP 截图 |
| 虚拟卡 | 独立 128 MiB FAT 文件；原 Fsys 挂载 RM3，并创建原数据库/媒体目录 |
| 声表 | FX30 官方静态声表、原 AP 动态 PCM，经真实复制和逐字节读回后注册 |
| CMOS、真实镜头、AF、拍照录像 | 本阶段没有实现/验收 |
| 设置与虚拟卡跨次持久化 | 未验收；每次启动复制独立的空虚拟卡 |

软件 GPE 使用明确的 RGBA4444、alpha 合成和缩放功能模型；没有验证 Sony 物理 ASIC 的逐像素等价性。此包复用 A7C2 的板级补丁和菜单观察器核心，函数位置、消息协议、帧对象及图形参数按 FX30 原件重新适配，不混用 A7C2 固件。

## 检查

```bash
bash tools/test-ui.sh
python3 -m pytest runtime/analysis/test_*.py -q
```

当前结果：6 项 ASan/UBSan 内容自检通过，Python 回归 **29 passed**；guest 注入库及辅助程序仅依赖至 `GLIBC_2.17`，可在原 glibc 2.25 中加载。

`./start.sh shell --command 'uname -a'` 和 `./start.sh app --tap` 保留为内核/基线应用诊断入口；上面的 UI 工具启用本次已验收的完整 UI 服务与显示配置。需要自行编译 QEMU 时使用 [build-qemu.sh](build-qemu.sh)。

## 运行边界与文档

- 仅本机虚拟机；不连接真机，不直通真实 SD 或物理磁盘，不刷固件。
- UI 使用单 vCPU。两 vCPU 下 PL011 串口输入不可用，因此不用该配置验收按键。
- 只默认转发 `kemco.txt` 的 `memrsv=`；原 `mem=4G` 和部分调试开关有已记录的 panic。
- 缺失的设备私有 `/etc`、`/tmp` 配置来自更新包种子，不是设备读回。
- 原固件、解包文件、虚拟卡和完整运行日志留在被忽略的运行目录，截图和脱敏摘要可单独复核。

[技术报告与失败记录](report/2026-11-02-fx30-qemu-bringup/README.md) · [机器可读进度](validation/2026-11-02-progress.json) · [源码来源](SOURCES.md) · [第三方许可](THIRD-PARTY.md)
