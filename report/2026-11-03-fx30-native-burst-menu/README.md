# FX30 6.01 原生连拍菜单与状态验证

**后续成果（2026-11-04）：** 原 UI 已支持 Hi+/Hi/Mid/Lo 四档速度设置，见[四档速度报告与截图](../2026-11-04-fx30-burst-speed/README.md)。本文保留固定连拍 v4 和早期 BK4 对照证据，不把新版本结果倒填为旧版本通过。当前补丁工具生成七字节速度版本；复核本文旧两字节实现请使用提交 `0d09d9ca931076c18dada55833aba38d289c6328`。

日期：2026-11-03；`flavor=null`。[派生 appFw.so 方案](appfw-selection.md) · [早期 BK4 方案](implementation.md) · [范围与授权](scope.md) · [机器可读证据](evidence.json)。

## 最新结果：派生 appFw.so 支持原列表选择连拍

原 Drive Mode 列表中的“連続撮影”已能高亮并通过 ENTER 提交；原加锁 getter 从 Drive=0 变为 1，拍摄页随后显示 HI+。该路线不注入派生 BK4，也不强制 Drive setter。菜单原有效性回调、禁止计数和运行时排除引擎保持完整。最终补丁只改 2 字节，单轮单张→连拍→单张及退出重进通过（原 getter 0→1→0、40 个输入全部消费）。较长多轮切换的 `vpool_alloc` 阻塞尚未解决，整轮扩展测试仍记为失败。

| 原连拍候选列表 | ENTER 提交后的原菜单 |
|---|---|
| ![原連続撮影可选择项](selectable-list.png) | ![原菜单显示已选連続撮影](selected-menu.png) |

![原菜单提交后拍摄页显示 HI+](selected-shooting.png)

[派生 ELF 报告](appfw-selection.md) 给出实际产品排除表、字节白名单、失败记录与复现命令。只验证本机 QEMU；固定连拍速度保持 0（HI+），四档速度选择、CMOS、编码和实际成片不在本次完成范围。

以下保留早期 BK4+原 setter 的状态图标里程碑；其中“未证明可选择”的结论仅针对该旧 profile，不能替代上述新路线的验收。

## 早期 BK4 对照结论

**本次“对接系统底层连拍并在原厂 MENU 显示”的目标已完成。** 在同一台隔离 QEMU、同一次原 AP 运行中：

1. 原 `model_api::boot_start_seq` 提供真实 `model_api` 对象，原 `change_exposure_mode` 被调用并返回；
2. 原加锁当前值 getter 最终读到 `setting_menu_drive_mode=1`、`setting_drive_mode_cont_shooting=0`、`general_shooting_mode=0`（still）；
3. 原厂 MENU 显示 **HI+ 连拍状态图标**，如下图所示；
4. 没有绘制独立覆盖菜单，没有改截图，也没有把默认值 getter 当作当前值。

![FX30 原厂 MENU 中的 HI+ 连拍状态](burst-menu.png)

退出 MENU 后，拍摄主界面左上区域（绿色相机图标下方）也显示原生叠片 **HI+** 图标；同次读回保持 `drive=1 / general=0`：

![FX30 原厂拍摄页左上区域的 HI+ 连拍图标](burst-shooting.png)

拍摄页来自 `20261103-131157-fx30-native-burst-shooting-screen/after-02.png`，SHA-256 `889e422638572589fb5dc72d510b5ca5d9cab797f9fe6b06028f1a165a38e850`。

这是由原模型状态驱动的 MENU 显示，**不是另外发明的可选列表项**。参考研究也明确说明：BK4 可开启隐藏连拍，但连拍不会出现在原来的选项列表中。本次没有证明该列表新增了可选择项。

## 实际底层链

```text
一次性虚拟 BK4（仅两个属性位置 0→1，重算 bank0 校验和）
  → 原 backup.ko / Backup_read 冷启动读取两个属性
  → 原 boot_start_seq 捕获真实 model_api receiver
  → 原 change_exposure_mode 请求 still
  → general_shooting_mode 原 getter 确认 still(0)
  → 原 +0x1e36a9c setter 写 Drive=1，执行 Backup/当前值同步及原通知
  → 原 +0x1e231fc / +0x1e25684 加锁 getter 读回 Drive=1 / Speed=0
  → 原 AP 菜单模型与 translator 显示 HI+
  → 原 bitmap 读锁 → OSD → QEMU ramfb → QMP 截图
```

关键地址均是 FX30 6.01 `appFw.so` 私有 RVA，使用前核对了原字节与调用约定：

| 用途 | 原函数 / 参数 |
|---|---|
| 启动时捕获 receiver | `boot_start_seq +0x285d924` |
| 原模式事务 | `change_exposure_mode +0x2859e50` |
| general 当前状态指针 | `+0x293c9e4` |
| Drive 当前值（加锁） | `+0x1e231fc` |
| 连拍速度当前值（加锁） | `+0x1e25684` |
| Drive 原设置、Backup 同步与发布 | `+0x1e36a9c` |
| Drive/速度默认值对照 | `+0x2884c10` / `+0x2895504` |

`+0x2884c10` 读到的是默认值，不是本次最终当前值。早期日志的 `drive=0` 与后来 MENU 的 HI+ 看似矛盾，改用原加锁当前值 API 后闭合为 `drive=1`。详细静态定点见 [continuous-native-menu-port.md](../../docs/analysis/continuous-native-menu-port.md)。

## BK4 来源与最小变更

方法来源为 [`lincan19540/fx30-firmware-research`](https://github.com/lincan19540/fx30-firmware-research)，核对的提交为 `aa5507039e1bf93a109c7ee1d4b92ba5e3a5c850`，许可为 CC BY-NC-SA 4.0。其真机结果没有被当成本 QEMU 证据；本报告只采用两个属性位置及校验和方法，并用独立离线实现复验。

| 项 | 值 |
|---|---|
| 原官方 BK4 SHA-256 | `e92ace0c72d9720691c3a997d02bc12f25982bcddfd0813dbb5ff580826656a6` |
| 属性 / 偏移 | `0x02cf013b / 0x8ef80`、`0x02cf02ae / 0x91690` |
| 变化 | 两者均 `0x00 → 0x01`，必须成对 |
| bank0 校验和 | `0x018b144b → 0x018b144d` |
| 一次性派生 BK4 SHA-256 | `4a9c6f33420f7c5bcf9012d242c654d43f0c209476ce08f41c1b70c0b0ba773d` |
| 原 Backup_read 读回 | 两个 ID 均 `datasize=1`、`read=1`、数据 `01` |

原始官方备份保持只读；没有真机、真实 SD、USB 或固件分区写入路径。默认 UI profile 不改变，只有 `FX30_BURST_CONFIG=1` 才生成并装载派生副本。

## 同次运行证据

运行目录（本机保留完整大日志）：`runtime/analysis/menu-runs/20261103-130022-fx30-native-burst-menu-acceptance/`。

| 证据 | 结果 |
|---|---|
| 原启动捕获 | `FX30_BOOT_MODE_CALL receiver=0x7f6a491490 mode=0 dial=0` |
| 原 still 请求 | `FX30_STILL_REQUEST_CALL ... mode=STILL dial=0 remote=0 priority=0`，随后返回 |
| 原 Drive 发布 | `FX30_DRIVE_PUBLISH_RETURNED value=CONT_SHOOTING original=setter+Backup+notify` |
| 最终当前值 | `setting_menu_drive_mode=1 setting_drive_mode_cont_shooting=0 general_shooting_mode=0 default_drive=0 default_speed=0 source=original-current-getters` |
| MENU | 640×480，106 色，SHA-256 `45459045886cbc762f819a844cbb311fd9e13e2064e888fdcc61a74b8b0b4e26` |
| 本次 UI cpio | 745,897,472 B，SHA-256 `5717173427afeac92ec5887a9ebcb13b9dc0a6ce73c75b3e3d085a23e7497352` |
| preload / session | `ed9f88b1b1f296664f513415d32f6b025657ef7ba3761ac4b57c0d355f65cb53` / `e9d2fd8e46f52619fb510dbe451699ec4177191cd94fba1bb9f90ddc95c097ab` |
| 异常 | 未见 `Exception>`、`Kernel panic` 或 `SEQUENCE FATAL` |

## 否定结果与保留的失败记录

- **仅有 BK4 不够**：`20261103-123506-fx30-native-burst-config` 中两个属性均为 1，但仍 `general=1(movie)`、当前 Drive=0；没有宣称成功。
- **启动未经过 change_exposure_mode**：`20261103-125131-fx30-native-still-burst-verified-hook` 安装了正确 hook，但没有捕获 receiver；改从实际执行的 `boot_start_seq` 捕获后解决。
- 两次入口常量转写错误分别由机器码白名单拒绝（`20261103-124748`、`20261103-124940`）；未打补丁、未执行切换，原 MENU 保持既有验收哈希。
- **发布后未观测到 `code=0x4008` 或 `sequence_set_drive_mode` 执行。** 因此本成果不是 CP/CMOS 已执行连拍的证明。
- 没有照片、编码、写卡、成片解码或连续帧计数验收；`capture_verified=false`。

## 复现

从 `final/fx30-qemu/` 执行，输入资产仍由用户自备官方包按主 README 准备：

```bash
bash tools/build-ui.sh
FX30_CAPTURE_INPUT_PROBE=1 FX30_BURST_CONFIG=1 python3 tools/stage-ui.py
python3 tools/run-ui.py --burst-config --seconds 25 \
  --key ENTER --key MENU --name fx30-native-burst-menu
```

ENTER 取消原首设提示；MENU 经原输入回调返回后触发原 still 事务及 Drive setter。`run-ui.py` 会拒绝默认 staging 与 `--burst-config` 不匹配，防止无意使用实验配置。恢复默认 UI 时重新执行不带 `FX30_BURST_CONFIG` 的 `tools/stage-ui.py`，并不带 `--burst-config` 运行。

测试：`python3 -m pytest runtime/analysis/test_*.py -q`（17 项）与 `bash tools/test-ui.sh`（音频、Pin、DMM、GPE、OSD、Drive Mode 共 6 项 ASan/UBSan 自检）。注入库只依赖至 `GLIBC_2.17`。
