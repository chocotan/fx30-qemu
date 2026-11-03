# FX30 原生连拍状态与 MENU：实施方案

日期：2026-11-03。本文是实现方案与接线说明；实测证据见 [README.md](README.md)、[evidence.json](evidence.json)，授权边界见 [scope.md](scope.md)。

## 1. 目标与非目标

目标：不使用独立覆盖菜单，通过原 AP 的 still 模式事务、Drive 参数 setter/Backup/通知，使原当前值进入 `CONT_SHOOTING`，并在原厂 MENU 和拍摄主界面显示对应图标。

非目标：本阶段不实现 CMOS、镜头/AF、编码、写卡或照片解码；不承诺原选项列表新增连拍项；不把 CP `4008`、连续计数或实际连拍标成已完成。

## 2. 总体方案

采用“**虚拟冷启动配置 + 原模式事务 + 原参数发布 + 原 UI 显示**”四段接线：

```text
官方 BK4（只读原件）
  │  一次性派生：0x8ef80、0x91690 成对 0→1，重算 bank0 校验和
  ▼
原 backup.ko / Backup_read
  │
  ▼
原 boot_start_seq ──捕获真实 model_api receiver
  │
  ▼
原 change_exposure_mode(STILL)
  │  仅当原 general getter 已为 still(0)
  ▼
原 Drive setter +0x1e36a9c(1)
  │  原 Backup/当前值同步及通知，不直接改写 BSS
  ▼
原加锁当前值 getter：Drive=1 / Speed=0 / General=0
  │
  ▼
原 AP MENU 与拍摄页显示 HI+
  │  原 bitmap 读锁 → OSD → ramfb → QMP screendump
  ▼
内容型截图与日志证据
```

不使用独立绘制菜单、主机文字叠加、伪 ready、空 ACK、主机生成照片或真实设备写入。

## 3. 配置层：一次性虚拟 BK4

### 方法来源

两个属性位置及校验和方法来自 [`lincan19540/fx30-firmware-research`](https://github.com/lincan19540/fx30-firmware-research)，固定参考提交 `aa5507039e1bf93a109c7ee1d4b92ba5e3a5c850`，CC BY-NC-SA 4.0。其真机结论只作线索，QEMU 结果独立验收。

### 实现

`tools/fx30-burst-config.py`：

- 固定属性/位置：`0x02cf013b → 0x8ef80`、`0x02cf02ae → 0x91690`；
- 校验原镜像 SHA-256、bank 边界、原校验和和两个字节；
- 只修改派生 `bytearray`，成对置 1 后重算受影响 bank 校验和；
- 再次解析并验证所有 bank；
- 断言除两个目标字节和 checksum 字段外无任何变化；
- 返回派生身份和审计，始终 `capture_verified=false`。

`tools/stage-ui.py` 仅在 `FX30_BURST_CONFIG=1` 时生成 `simulation/Backup-burst.bin`，并在原 `backup.ko` 装载前复制到 guest `/setting/Backup.bin`。官方备份和 `seed-setting/Backup.bin` 均不修改。

## 4. 原模式与 Drive 参数接线

### 4.1 捕获真实 receiver

`guest/ui/fx30-drive-mode.c` 在 `Application_System_Init` 前，仅对实验 profile 安装两个入口观察 hook：

| 入口 | 用途 | 原始入口校验 |
|---|---|---|
| `change_exposure_mode +0x2859e50` | 观察原模式调用，保留真实调用约定 | 4 条原始指令，逐字匹配 |
| `boot_start_seq +0x285d924` | 在启动实际经过的位置捕获 `model_api` receiver、当前模式和拨盘 | 4 条原始指令，逐字匹配 |

hook 保存/恢复 ABI 参数寄存器、LR、SIMD 参数寄存器和 NZCV，重放四条原指令后继续。任一校验失败则拒绝打补丁，不尝试其他偏移。

只捕获 `change_exposure_mode` 不够：实测启动未调用它，receiver 一直为 0。增加 `boot_start_seq` 后才取得真实持久 receiver。

### 4.2 原 still 事务

原 MENU 输入 callback 返回后，`guest/ui/fx30-input.c` 才调用实验桥。调用点不持有输入注册锁。

`change_exposure_mode` ABI：

```c
change(receiver,
       force,                 /* w1 */
       shoot_mode_switch,     /* w2: STILL=0 */
       shoot_mode_dial,       /* w3: 保留 P/A/S/M，否则 M */
       remote_exposure_mode,  /* w4: 与 still dial 对应 */
       position_key_setting); /* w5: 保留原 CAMERA/REMOTE 优先级 */
```

不直接写 `general_shooting_mode`，不虚构 receiver，不把函数返回当作完成。

### 4.3 原 Drive 发布

模式事务返回后，先用原 `+0x293c9e4` 取得 general 地址并确认 `general==0`。只有 still 才调用：

```c
((void (*)(unsigned int))(appfw_base + 0x1e36a9c))(1);
```

该原 setter 对参数 `0x421` 执行原 Backup 接口、当前值/备份值同步、`+0x275a768` 和 `+0x2759b70` 发布。速度保留原值，不额外发明档位。movie 下记录 `FX30_DRIVE_PUBLISH_SKIPPED`，不强行设置。

### 4.4 当前值与默认值分开

`guest/ui/menu-observe.c` 使用：

- 当前 Drive：`+0x1e231fc`；
- 当前速度：`+0x1e25684`；
- 默认值对照：`+0x2884c10` / `+0x2895504`；
- general：`+0x293c9e4`。

前两个是原加锁当前值 API。早期 `+0x2884c10` 的 `drive=0` 是默认值，不能用来否定 MENU 所反映的当前 Drive=1。

## 5. 运行与默认回退

### 实验运行

```bash
cd final/fx30-qemu
bash tools/build-ui.sh
FX30_CAPTURE_INPUT_PROBE=1 FX30_BURST_CONFIG=1 python3 tools/stage-ui.py
python3 tools/run-ui.py --burst-config --seconds 25 \
  --key ENTER --key MENU --key MENU --name fx30-native-burst
```

- 第一个 ENTER 取消原首设提示；
- 第一个 MENU 后完成原 still/Drive 接线并进入原厂 MENU；
- 第二个 MENU 退出菜单，截图验证拍摄页左上区域的 HI+；
- `run-ui.py` 拒绝 staging 与 `--burst-config` 不一致，防止配置误用。

### 恢复默认

```bash
python3 tools/stage-ui.py
python3 tools/run-ui.py --seconds 25 --key ENTER --key MENU --name default-ui
```

默认路径不生成/装载 BK4 派生副本，不安装两个模式 hook，不调用 still/Drive 实验桥。

## 6. 验收判据

| 层 | 必须看到的实际证据 | 本次结果 |
|---|---|---|
| 虚拟配置 | 原 Backup_read 对两个 ID 均读回 `01`，bank 校验和自洽 | 通过 |
| 原模式 | 真实 receiver、原 still 调用返回、general=0 | 通过 |
| 原当前参数 | 加锁 getter 读到 Drive=1、Speed=0 | 通过 |
| 原 MENU | 原 AP 生成 HI+，QEMU ramfb/QMP 截图可见 | 通过 |
| 原拍摄页 | 退出 MENU 后左上区域显示 HI+ | 通过 |
| 默认回归 | 既有 UI 测试与 Python 回归通过 | 17 项 Python、6 项 ASan/UBSan 通过 |
| CP/拍照 | `4008`、连续计数、编码、写卡、独立解码 | **未完成；发布后未观测到 `4008`** |

函数返回 0、邮箱删除、BK4 文件生成或字符串存在均不单独算成功。最终判断同时使用原当前值和真实图像内容。

## 7. 代码与证据位置

| 内容 | 路径 |
|---|---|
| BK4 派生与校验 | `tools/fx30-burst-config.py` |
| staging / profile 身份 | `tools/stage-ui.py`、`tools/run-ui.py` |
| 原 receiver/mode/Drive 桥 | `guest/ui/fx30-drive-mode.c` |
| 原输入后触发 | `guest/ui/fx30-input.c` |
| 原当前值读回 | `guest/ui/menu-observe.c` |
| 单元与 UI 自检 | `runtime/analysis/test_fx30_burst_config.py`、`tools/test-ui.sh` |
| 实测报告 / 机器证据 | `report/2026-11-03-fx30-native-burst-menu/README.md`、`evidence.json` |
| MENU / 拍摄页截图 | `report/2026-11-03-fx30-native-burst-menu/burst-menu.png`、`burst-shooting.png` |

## 8. 剩余工作（不属于本阶段完成声明）

若后续要从 MENU 状态推进到硬件功能模型，必须另行接通并验证原 `sequence_set_drive_mode` 入队、16 B `4008` AP 请求、CP 成像参数消费、CMOS 帧、连续 `1007/1017` 通知、编码与 MPR/Fsys 写卡及读回解码。任何一步缺失都不得把 `capture_verified` 改为 true。
