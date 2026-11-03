# FX30 QEMU 运行时（ILME-FX30 6.01）

在 Linux 电脑的隔离 QEMU 中启动 Sony FX30 6.01 原厂系统，显示原厂拍摄页面，并通过原输入回调进入 MENU。

**2026-11-02 已验收：拍摄页面、MENU 菜单、确认键、原 UI 像素经软件 GPE/OSD 到 QEMU ramfb 的截图。** 本次不要求 CMOS；取景区域保持黑色，没有验证拍照、录像或成片。

| 原厂拍摄页面 | 按 MENU 后的原厂菜单 |
|---|---|
| ![FX30 拍摄页面](docs/images/fx30-shooting.png) | ![FX30 MENU](docs/images/fx30-menu.png) |

两图来自同一次原固件运行的 QMP `screendump`。原 AP 绘制字体、图片和控件；菜单不是主机重新绘制的替代界面。截图摘要与输入/ramfb 消费记录见 [验收证据](validation/evidence/ui-acceptance.json)，原因与实现见 [技术报告](report/2026-11-02-fx30-qemu-bringup/README.md)。

## 原厂连拍状态与 MENU（2026-11-03）

显式实验配置已通过原 `model_api` still 事务、原 Drive setter/Backup/通知和原加锁当前值 getter，读到 `drive=1 / speed=0 / general=still(0)`；原厂 MENU 同步显示 **HI+ 连拍状态**，退出 MENU 后的拍摄页左上区域也显示该图标。不是独立覆盖菜单，也没有修改截图。

| 原厂拍摄页：左上区域的 HI+ | 原厂 MENU：HI+ 连拍状态 |
|---|---|
| ![FX30 原厂拍摄页中的 HI+ 连拍图标](report/2026-11-03-fx30-native-burst-menu/burst-shooting.png) | ![FX30 原厂 MENU 中的 HI+ 连拍状态](report/2026-11-03-fx30-native-burst-menu/burst-menu.png) |

```bash
bash tools/build-ui.sh
FX30_CAPTURE_INPUT_PROBE=1 FX30_BURST_CONFIG=1 python3 tools/stage-ui.py
python3 tools/run-ui.py --burst-config --seconds 25 --key ENTER --key MENU --name fx30-native-burst-menu
```

默认 UI profile 不变。该结果不是原选项列表新增项；发布后未观测到 `4008`，CMOS、实际连续拍摄、编码和成片仍未验收。[实施方案](report/2026-11-03-fx30-native-burst-menu/implementation.md) · [完整证据与失败记录](report/2026-11-03-fx30-native-burst-menu/README.md)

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

`run-ui.py` 支持重复 `--key MENU/ENTER/UP/DOWN/LEFT/RIGHT`。每个按键都提交按下和释放，检查 guest 邮箱已被取走，并保存前后截图。固件异常会保留截图和控制台，并返回非零。

首次 `prepare` 保存原始库到 `runtime/analysis/ui-originals/`；`stage-ui.py` 使用这些原库生成派生 UI 环境，无需研究用 `scratch/` 目录。`native-assets.json` 描述基线镜像，`ui-assets.json` 描述派生 UI 镜像及其 guest 文件摘要。UI 工具修改的都是生成树，原更新包保持只读。

## 已验证范围

| 功能 | 状态与内容证据 |
|---|---|
| 官方更新包身份 | `0x11030082`、6.01、region 0、`CXD90057_k8` |
| 原内核与模块链 | `4.9.337-scel+`，相机模块按原启动顺序加载 |
| 原 AP/UI | `bootin.elf → im.elf → Application_System_Init → uxengine_init2` |
| 拍摄页面 | 原 HD 50p、AF-C、曝光补偿、AWB 等叠加可见 |
| MENU | 原帧率、ISO、AWB、PP11、XAVC S 等项目可见 |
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

当前结果：6 项 ASan/UBSan 内容自检通过，Python 回归 **17 passed**；guest 注入库及辅助程序仅依赖至 `GLIBC_2.17`，可在原 glibc 2.25 中加载。

`./start.sh shell --command 'uname -a'` 和 `./start.sh app --tap` 保留为内核/基线应用诊断入口；上面的 UI 工具启用本次已验收的完整 UI 服务与显示配置。需要自行编译 QEMU 时使用 [build-qemu.sh](build-qemu.sh)。

## 运行边界与文档

- 仅本机虚拟机；不连接真机，不直通真实 SD 或物理磁盘，不刷固件。
- UI 使用单 vCPU。两 vCPU 下 PL011 串口输入不可用，因此不用该配置验收按键。
- 只默认转发 `kemco.txt` 的 `memrsv=`；原 `mem=4G` 和部分调试开关有已记录的 panic。
- 缺失的设备私有 `/etc`、`/tmp` 配置来自更新包种子，不是设备读回。
- 原固件、解包文件、虚拟卡和完整运行日志留在被忽略的运行目录，截图和脱敏摘要可单独复核。

[技术报告与失败记录](report/2026-11-02-fx30-qemu-bringup/README.md) · [机器可读进度](validation/2026-11-02-progress.json) · [源码来源](SOURCES.md) · [第三方许可](THIRD-PARTY.md)
