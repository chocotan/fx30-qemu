# 源码来源

| 内容 | 来源 | 说明 |
| --- | --- | --- |
| `runtime/analysis/vendor/fwtool-sdk/` | Sony-PMCA-RE（MIT）里的 fwtool `sony/dat.py`、`sony/fdat.py` 与 `io`/`util` | 解析 `BODYDATA.DAT` 容器与 FDAT；本包未改动其逻辑 |
| `runtime/analysis/vendor/fwtool/` | 同上，仅 `archive/fat.py` | 读 FAT12 分区（避免依赖 mtools） |
| `runtime/analysis/vendor/host-python/` | PyCryptodomex（Apache-2.0/BSD） | FDAT 解密需要 AES/SHA |
| `source/qemu-sony-native.patch`、`qemu-sony-usb.patch`、`qemu-directory-sd.patch` | 本项目 A7C2 运行时（`final/a7c2-qemu`） | 板级 UART/GIC 别名、`sony-ui-input` 窗口按键、目录卡 vvfat 补丁 |
| `runtime/analysis/native_smp.py` | 本项目 A7C2 运行时 | 单 CPU DTB → 双 CPU DTB 的 PSCI/PPI 改造，FX30 复用时未改 |
| `guest/ui/` 菜单观察器、GPE/OSD、设备模型 | 本项目 A7C2 运行时，菜单核心起点 `c0e7e72`；HDMI 状态等 helper 取自同项目已有实现 | FX30 重新核对函数布局、FrameBuffer、HDMI/音频协议、输入回调、DMM/ICDT、图形参数和RM拓扑；未复制A7C2相机固件 |
| `guest/ui/fx30-*.c`、`tools/*-ui.*` 与本次自检 | 本次 FX30 移植 | 对原件与实际VM消费分别留证；普通功能模型不是物理ASIC等价证明 |
| `runtime/analysis/qemu-virt-board/virt-packed.dtb` | 由 QEMU `-machine virt,dumpdtb=` 生成后用于固定地址装配 | 不是相机 DTB；相机 DTB（`cxd90057.dtb`）在更新包 `0800_appli/setting/` 内，未被使用 |
| 内核平台事实（内存图、`cxd90057-memmap.dtsi`、`qemu.dts`、驱动清单） | Sony 开源发布 `ILME-FX30 Ver.6.00` 的 `linux-kernel.tar.gz`（https://oss.sony.net/Products/Linux/B2B/ILME-FX30_Ver600.html） | 仅用于核对事实与写文档；**不随包分发**，构建也不需要它 |
| `tools/fx30_cp_cpu.py`、CP实验构建器与CPU验收 | 本项目对FX30 6.01原CP的独立分析；可选执行引擎为[Unicorn 2.1.4](https://github.com/unicorn-engine/unicorn/releases/tag/2.1.4) | 仅本地RAM中执行有边界的原Thumb方法；Unicorn不随仓库分发，不接入当前guest，不替代CP RTOS／成片验收 |
| 官方更新包 `BODYDATA.DAT` | 用户自备（Sony） | 仓库不提供固件，解包结果在 `.gitignore` 内 |
| FX30 隐藏连拍 BK4 方法 | [lincan19540/fx30-firmware-research](https://github.com/lincan19540/fx30-firmware-research)，核对的提交 `aa5507039e1bf93a109c7ee1d4b92ba5e3a5c850`，CC BY-NC-SA 4.0 | 仅采用两个属性/偏移、成对更新和校验和方法；`tools/fx30-burst-config.py` 为独立的离线虚拟镜像实现，不引入其 USB/真机写入路径，实机结论须由本QEMU另行验证 |

`tools/patch-appfw-burst.py` 的候选表、产品列及 Drive 逐值产品支持来自对 FX30 6.01 原 `appFw.so` 的独立 ELF/重定位/消费者分析，与上述 BK4 配置路线分开。仅交付补丁工具与证据；派生 Sony 库由读者用自己的原件在本地生成。补丁校验固定原件身份，并以精确字节白名单启用原连拍行、四档速度子项与产品支持，保留原菜单提交和运行时排除逻辑；具体偏移与派生身份见对应版本的报告。

HEVC30/25 的 `tools/fx30_elf.py` 和 `tools/fx30_elf_edits.py` 复用并适配 [chocotan/a7c2-re](https://github.com/chocotan/a7c2-re) 中 `report/2026-11-01-hevc30-ntsc-retest/source/implementation/development/` 的通用 ELF 追加与语义接线工具，许可为同作者 MIT（见本仓库 LICENSE）。保留段映射、BSS、活动 RELA 和原字节保护，去掉 A7C2 专属发布入口；FX30 原 SHA、菜单身份、模型编号、帧率/画质与消费者均重新从 FX30 6.01 原件核对，不使用 A7C2 的固件地址。原 NTSC/PAL 设置使用 FX30 自身的 BK4 属性表和原 `backup_get_ntsc_pal` 消费链，未导入真机私有配置。

紧凑ELF v4的初始化器、RVA32小表与白名单验证为本项目独立实现，加载器ABI依据FX30随包glibc 2.25及原源码核对，见[实现与审核报告](report/2026-11-04-fx30-hevc-compact/README.md)。可选的[Unicorn 2.1.4](https://github.com/unicorn-engine/unicorn/releases/tag/2.1.4)仅用于本机AArch64初始化器CPU测试，由读者自行安装，不随仓库或guest分发，也不是相机运行依赖。

## `runtime/sources/` 里的预编译产物

`runtime/sources/qemu-11.1.2/build-sony-ui/qemu-system-aarch64`、`qemu-tools/usr/lib/libfdt.so.1`
和 `qemu-tools/usr/bin/dtc` 是用 `source/` 下的补丁、按本仓库 `./build-qemu.sh` 的步骤构建的
（与 `final/a7c2-qemu` 的板级补丁完全相同，未加入任何 FX30 专属 QEMU 代码）。
`source/build-programs.sha256` 记录随包二进制的实际摘要；重新构建后该文件应随之更新。
`runtime/sources/` 不入库（`.gitignore`），需要时用 `./build-qemu.sh` 生成。

第三方许可摘要见 [THIRD-PARTY.md](THIRD-PARTY.md)。
