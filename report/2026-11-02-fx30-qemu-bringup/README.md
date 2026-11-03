# FX30 6.01 原厂 UI 在 QEMU 中的移植与验收

分析及验收日期：2026-11-02。普通固件逆向报告，`flavor=null`。工具：Kuna、GNU AArch64 binutils、Clang/LLD、Python、QEMU、ASan/UBSan。范围与授权见 [scope.md](scope.md)。

**本次目标已完成：原厂系统启动，进入拍摄页面，按 MENU 显示原厂菜单，并保存 QEMU 实际显示截图。** 原 AP 处理按键、加载字体/图片、生成 GPE 操作；软件功能模型消费绘制命令和真实像素，OSD 在原 bitmap 读锁下捕获，ramfb 提交后由 QMP 截图。没有要求或实现 CMOS，取景区域为黑色。UI 验收时改动尚未提交；验收完成后，用户另行授权更新 README 截图并提交推送。

后续独立实验已完成原 still/Drive 当前参数与原厂 MENU 的 HI+ 连拍状态验证；不包含实际拍照。见 [2026-11-03 原生连拍菜单报告](../2026-11-03-fx30-native-burst-menu/README.md)。

## 直接查看结果

| 原厂拍摄页 | 原厂 MENU |
|---|---|
| ![FX30 拍摄页](../../docs/images/fx30-shooting.png) | ![FX30 MENU](../../docs/images/fx30-menu.png) |

拍摄页可见 HD 50p、AF-C、卡槽 1、曝光补偿、AWB；MENU 可见帧率、ISO 125、AWB、PP11、XAVC S HD 等原控件。菜单语言来自原 ALLLANG 配置种子，本次为日文。

同次验收目录：`runtime/analysis/menu-runs/20261102-231328-shooting-and-menu-acceptance/`。`after-00.png` 是取消原像素映射提示后的拍摄页；`after-01.png` 是随后按 MENU 的菜单。原始大日志留在被忽略的运行目录；脱敏输入与消费摘录在 [ui-acceptance.json](../../validation/evidence/ui-acceptance.json)。

| 截图 | 尺寸 / RGB 颜色数 | SHA-256 |
|---|---|---|
| 拍摄页 | 640×480 / 61 | `0cb934963aa4c09d997e25eb640195f7b0648f707dec5de55e3ab25ebb1dfc48` |
| MENU | 640×480 / 90 | `90ec438acdb86a51227efbb953d14bf4f4aaf438960079849243c023af51071c` |

## 复现

从 `final/fx30-qemu/` 运行，输入须为自己合法持有的官方包：

```bash
./start.sh prepare --bodydata /path/to/BODYDATA.DAT
bash tools/build-ui.sh
python3 tools/stage-ui.py
python3 tools/run-ui.py --seconds 25 --key ENTER --key MENU --name shooting-and-menu
```

原启动提示要求像素映射，默认选中“取消”；ENTER 通过原回调取消。随后截拍摄页，再按 MENU。`--key` 支持 MENU、ENTER、UP、DOWN、LEFT、RIGHT，按下/释放均经原 callback；没有直接切 screen 或改 UI 业务字段。

导入器把原始 `libIMDB.so`、`libUsbBusPower.so` 留在 `runtime/analysis/ui-originals/`，UI 拼装不再依赖研究目录。派生树只使用官方包资产和显式生成资源。`native-assets.json` 的基线 cpio 与 `ui-assets.json` 的 UI cpio 分别留摘要；不能用基线原库摘要检验已派生的同名 guest 文件。

## 身份与实施范围

| 项 | 已核事实 |
|---|---|
| 型号 / 版本 / 区域 | `0x11030082` / 6.01 / 0 ALLLANG |
| 更新包 SHA-256 | `33f287f322990b20796cafcd968d130fac04228f5b620b823f407b09a02428f9` |
| 解密器 | `CXD90057_k8` |
| 内核 | 原 `4.9.337-scel+` |
| 固定装载地址 | DRAM `0x400000000`，DTB `0x400002000`，kernel `0x400080000`，initrd `0x440000000` |
| 原启动链 | `bootin.elf → im.elf → Application_System_Init → uxengine_init2` |
| 复用来源 | A7C2 QEMU 板级补丁与 `c0e7e72` 菜单 observer 核心；FX30 地址和协议逐项适配 |

导入/导出证据：原 `libInfraInput` 提供 SetCallback、SetEventKeyList、RmCallback；`libObj` 提供 framebuffer、bitmap 读锁与物理地址 API；`libgpe` 提供 GpermBitBlit、FillRect、Flush；`libInfraInterchipDatatrans` 提供 interchip_transfer_async。原 appFw 导入这些接口以及 OSAL 消息、pthread/C++ future。注入只跨这些已核边界，未用主机绘制替代控件。

## 主要问题、修复与实际消费

| 问题 | 原因与代码 | 验证 / 剩余限制 |
|---|---|---|
| 原 app loader 跳过 App Init | 内部 dlsym 探测污染 dlerror；修正符号解析副作用 | 原 Application_System_Init、uxengine_init2 实际执行 |
| libIMDB 补丁无效 | FX30 表项名称指针在 +0x10，旧布局不适用 | `tools/port-baseline.py` 固定原摘要、229项终止位置及10处低字节，原→派生摘要 `dd4255… → 7b05de…`；保留库文件 |
| UPM/HDMI 首启停住 | power-on seed 顺序、FX30 HDMI 0x127 与 ADF 0x032d 合约不同 | seed 在 upm.ko 前；原注册/完成被消费；032d 真实保存格式并返回132d |
| ADF→HDMI audio Connect 无响应 | Get-only owner 不接64B Connect | 双向 pin peer/state 实际保存；HDMI audio byte记录；原 AP 收56B并释放，未发 BB fake ready |
| 初始媒体门 | 需要 RM config、订阅与首次状态 | 原 opcode9/3、7B状态通知消费后 IMD worker 正常 idle |
| sequence await 无法结束 | 原任务发送 FX30音频32e/33d/325，旧模型只认A7C2编号 | 映射6条已核命令并保留wire completion；原音量、能力、声表回复消费；不按全表“减2”猜映射 |
| 静态声表 owner 缺失 | FX30资源不同、没有独立reservation | 原33920B声表SHA `10e6e39d…`，写入/逐字节读回；原 AP注册9个静态切片 |
| 动态beep导致Abort | 缺单元70817、原句柄bit15、物理PCIe DMA及动态声表owner | 原CP表unit@97bc→extente7，1778起6项、每项c800；独立buffer/句柄；向原AP DMM查源段后实际复制、读回、交原ICDT完成线程；动态PCM再由原ADF表注册消费 |
| 首帧后 observer SEGV | 遗留A7C2 OptionInstall诊断读取FX30未映射+44048 | 移除错误诊断；保留原失败日志，未改固件断言 |
| UI持续运行但截图黑 | GPE完成位0x79、mask/tile字段位置不同；OSD复用首张空帧 | 按原libgpe寄存器装配适配参数；图片与字体实际写像素；每次OSD更新重新取得原bitmap读锁和当前像素 |
| 首槽读卡错误提示挡住UI | FX30首槽是RM3，旧模型仅RM2且initial notify固定RM2 | 原RM拓扑、GetType及通知统一RM3；原Fsys挂载 `/nondev/rm3`，创建数据库与媒体目录；提示消失 |

UI profile 的虚拟资源互不重叠：DMM `0x41c000000+0x160000`，静态声表 `0x41d000000+0x20000`，ramfb `0x41e100000+0x500000`，Pin控制 `0x500000000+0x2000`。Pin owner 同时由 cmdline 和 DTB 声明；无法校验则拒绝绑定。

## 判据与纠正的旧结论

- `0x92b4086f` 走 public/PCIe 路由。普通队列反复注册不能解决；“owner比较失配就是根因”的早期结论已撤回，见 [IPC审计](../../docs/analysis/ipc-routing-audit.md)。
- `0x910041/42` 是 utimer 服务，不是绘图。旧计数只证明应用活动，不能证明生成像素。
- 堆栈窗口里残留旧 LR 不能作当前调用链。沿真实 FP 链区分了 IMD 的历史启动门与当前 sequence await；详见 [媒体/sequence审计](../../docs/analysis/media-detect-wait-audit.md)。
- BB `2003:8201/subtype3` 是 encoder-start完成，不是任意显示ready；本次没有发送它，见 [BB审计](../../docs/analysis/bb-ready-audit.md)。
- 初期空窗口、原声表DMM拒绝、ICDT ChipType错误、动态owner范围拒绝、单buffer耗尽、错误诊断SEGV和黑截图均留在各次运行目录。新的成功不修改原失败记录。

## Evidence → Finding → Path

所有路径相对本仓库；大日志只在本机存在，需要原包复跑。原件函数/协议的静态定位见上面链接的专题报告。

| Evidence | source_ref | repro_command | content_hash |
|---|---|---|---|
| E1 身份/原接口 | 上表官方包身份、原 appFw/libObj/libgpe/InfraInput及专题报告 | `./start.sh prepare --bodydata /path/to/BODYDATA.DAT`；`aarch64-linux-gnu-readelf -Ws <原库>` | 包摘要见上表；原件不公开 |
| E2 音频/媒体/序列合约 | `docs/analysis/media-detect-wait-audit.md`、`bb-ready-audit.md` | 报告内有界objdump/Kuna命令 | n/a，文本报告含原件完整摘要 |
| E3 内容自检 | `tools/test-ui.sh`及guest/ui/test-fx30-*.c | `bash tools/test-ui.sh` | n/a，源码工作树可复跑 |
| E4 同次原UI运行 | `validation/evidence/ui-acceptance.json`，内链231328运行目录 | 上述build/stage/run命令 | JSON内记录验收cpio、kernel、preload及两图摘要 |
| E5 拍摄页 | `docs/images/fx30-shooting.png` | `sha256sum docs/images/fx30-shooting.png` | `0cb934963aa4c09d997e25eb640195f7b0648f707dec5de55e3ab25ebb1dfc48` |
| E6 MENU | `docs/images/fx30-menu.png` | `sha256sum docs/images/fx30-menu.png` | `90ec438acdb86a51227efbb953d14bf4f4aaf438960079849243c023af51071c` |

| Finding | severity | evidence_ids | confidence / location / status |
|---|---|---|---|
| F1：FX30原拍摄页已显示 | n/a_re | E1,E4,E5 | high；原AP/软件GPE/OSD/ramfb；validated |
| F2：原MENU按键已进入原菜单 | n/a_re | E1,E4,E6 | high；InfraInput callback→005503e0；validated |
| F3：原声表/动态PCM被实际消费 | n/a_re | E2,E3,E4 | high；audio-device、DMM、ICDT、sound-table；validated；物理DMA/音频输出未验 |
| F4：虚拟首槽实际挂载 | n/a_re | E2,E4 | high；RM3→原Fsys与数据库文件操作；validated；跨次持久化未验 |

P1，`path_type=callflow`：官方包身份固定(E1) → 原内核/模块/AP启动(E1/E4) → 已核服务实际消费配置和资源(E2/E3/E4) → 原UI生成GPE命令、加载字体与图片(E1/E4) → 软件GPE写bitmap、原bitmap读锁保护OSD捕获(E3/E4) → ramfb消费 → QMP截图(E5/E6)。

P2，`path_type=callflow`：ENTER按下/释放经原callback取消像素映射(E4) → 原拍摄页(E5/F1) → MENU按下/释放(E4) → 原AP/UI菜单绘制与QMP截图(E6/F2)。未手工写screen/future、未重绘替代界面。

## 验证与时间线

- 原失败阶段：内核/模块可启动，原app未建屏；保全最早空窗口及IPC抓包。
- 原AppInit、HDMI、音频Connect推进；最初媒体候选后以FP链纠正，定点四任务await。
- 音频ABI、静态/动态声表、DMM/ICDT与资源owner集中修复；自检发现并修正一处新增日志的释放后读取。
- 原UI首帧出现；移除错误OptionInstall诊断；再修GPE参数与当前OSD像素消费。
- 23:07同次原UI显示首槽错误；23:11原RM3/Fsys成功，确认后出现拍摄页。
- 23:13同次最终验收：确认进入拍摄页，再按MENU进入原菜单；无固件异常、无RAMFB_FAIL；截图与摘要固化。
- 最后只修复现路径/派生资产清单、更新文档；运行时逻辑及已验收输入序列未变，未重复启动不变VM。

5项 ASan/UBSan 内容自检通过；Python importer/QEMU/session回归 **14 passed**；注入库及helper要求的最高GLIBC版本为2.17；`git diff --check`通过。曾有一次回归发现基线清单与派生UI库摘要失配，现以独立ui-assets身份链解决；没有删除失败断言来掩盖失配。

## 剩余范围

CMOS、实时取景、镜头/AF、真实编码/拍照录像、成片、完整按键/拨盘、语言切换和设置/卡跨次持久化都没有验收。`capture_verified=false`；物理ASIC格式、硬件调度、实际PCIe DMA和音频输出独立保持未验证。虚拟卡只是本机文件，每次启动复制干净模板。显示采用明确的RGBA4444/alpha/缩放模型，不能据此宣称与Sony物理GPE逐像素等价。
