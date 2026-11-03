# FX30 6.01 原 UI 设置四档连拍速度

日期：2026-11-04；`flavor=null`。[范围](scope.md) · [实现与失败对照](implementation.md) · [精确按键导航](navigation.md) · [机器可读证据](evidence.json) · [独立二进制调查](../../docs/analysis/native-burst-speed-binary.md)。

## 结果

**原 Drive Mode 菜单已能设置 Hi+、Hi、Mid、Lo。** 左右选择速度后按 ENTER 确认，原加锁当前值 getter 分别读到 speed=0/1/2/3，Drive 保持 1、general=still(0)；原拍摄页显示对应 HI+/HI/MID/LO 图标。四档均检查了退出重进，所选速度在当前会话保持；另在同一会话完成 Hi+→Hi，getter 从 0 变为 1。

| 原速度 | 模型值 | 重进后的原菜单 | 选择后的原拍摄页 |
|---|---:|---|---|
| Hi+ | 0 | ![原Hi+速度菜单](menu-hi-plus.png) | ![原Hi+拍摄页](shooting-hi-plus.png) |
| Hi | 1 | ![原Hi速度菜单](menu-hi.png) | ![原Hi拍摄页](shooting-hi.png) |
| Mid | 2 | ![原Mid速度菜单](menu-mid.png) | ![原Mid拍摄页](shooting-mid.png) |
| Lo | 3 | ![原Lo速度菜单](menu-lo.png) | ![原Lo拍摄页](shooting-lo.png) |

原选项横向滚动，边缘档位可能位于可视区域之外；左右键可到达，不是缺少选项。所有图都是原 QMP 截图，未修改像素或添加主机文字。

本成果证明的是原 UI、速度模型与图标的实际设置。**实际每秒张数、CMOS、编码、连续照片写卡没有验收，`capture_verified=false`。** 跨启动持久化未验收；此前较长多轮导航的 `vpool_alloc` 阻塞保持未解决，不把本次短流程通过外推成长时稳定。

## 验收矩阵

四个独立隔离 QEMU 使用同一派生 SHA。原代码、原输入与原提交实际运行，未注入派生 BK4，未强制调用 Drive/速度 setter，也未清除 inhibition。

| 目标 | 原当前值观测 `(Drive, speed, general)` | 重进 | 输入事件 | 工具返回 |
|---|---|---|---:|---:|
| Hi+，随后同会话改 Hi | `(1,0,0)`，随后 `(1,1,0)` | Hi+ 保持，之后修改生效 | 40 | 0 |
| Hi | `(1,1,0)` | 保持 Hi | 36 | 0 |
| Mid | `(1,2,0)` | 保持 Mid | 38 | 0 |
| Lo | `(1,3,0)` | 保持 Lo | 40 | 0 |

合计 **154 个按下/释放事件**，原输入请求返回均为 0，host 邮箱消费检查逐项通过；未见 `Exception>`、`Kernel panic` 或 `SEQUENCE FATAL`。四组收尾的主 AppFw 线程都回到 `osal_rcv_msg_tmo`。29 项 Python 回归通过；本次未改 guest 源码，沿用既有 6 项 ASan/UBSan 与 `GLIBC_2.17` ABI 检查，没有重复构建未变化的 guest。

大日志只保留在本地 `runtime/analysis/menu-runs/20261104-015321-fx30-speed-v7-value-{0,1,2,3}/`。公开的 `evidence.json` 绑定每次运行的全部按键、getter 序列、原输入请求、CPIO/preload/session 和原图/日志 SHA。终端读回夹有实时 OBS 输出，少数 callback 标签计数不完整；事件数以完整的请求返回与 host 消费记录交叉核对，不把两份日志相加。

## 七字节派生补丁

原件与派生文件大小均为 79,032,104 B。原件 SHA-256：

```text
72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883
```

profile=`appfw-native-burst-menu-v7-seven-byte-speed`，派生 SHA-256：

```text
ab0333be5f3b467ea80ed0b6eb1aa635b7103a10f5c18710941e5a2ff8b79886
```

只修改 7 个数据字节，均为 `00→01`：Drive=1 产品支持、速度参数 `0x666` 的整参数支持、带速度原连拍行的 FX30 产品显示位，以及四条速度子记录的同一产品显示位。原代码、图标文字、回调、RELA、modal 条件、逐值 inhibition 和其它产品列保持原样。完整偏移与消费者见 [implementation.md](implementation.md)。

原菜单用的是原固件已有 item1；旧固定速度 item2 不再被本 profile 放开。QEMU 仍使用既有真实 `model_api` still 事务桥进入 still，该桥不替菜单强制设置 Drive 或速度。这里没有生成可刷写的签名升级包，也没有真机部署。

## 操作与复现

先按主 README 准备自己持有的 FX30 6.01 ALLLANG 官方包。从仓库根目录执行：

```bash
bash tools/build-ui.sh
FX30_APPFW_BURST=1 python3 tools/stage-ui.py
```

在原 UI 中进入 **MENU → 拍摄 → Drive Mode → 连拍**，用 **LEFT/RIGHT** 选择 **Hi+ / Hi / Mid / Lo**，按 **ENTER** 确认。MENU 返回拍摄页后，左上连拍图标显示所选档位。默认日语界面名称为「ドライブモード」「連続撮影」。

以下从默认种子开始选择 **Mid**，返回拍摄页后重进，复现对应已通过运行：

```bash
python3 tools/run-ui.py --appfw-burst --seconds 25 --hold-ms 300 \
  --key ENTER --key MENU --key LEFT --key DOWN --key RIGHT \
  --key LEFT --key DOWN --key DOWN --key DOWN --key DOWN \
  --key RIGHT --key ENTER --key DOWN \
  --key RIGHT --key RIGHT --key ENTER --key MENU --key MENU --key ENTER \
  --name fx30-speed-mid
```

共同导航末尾的 DOWN 高亮连拍；它之后的 RIGHT 次数为 0/1/2/3 时，分别选择 Hi+/Hi/Mid/Lo。四档完整序列与截图编号见 [navigation.md](navigation.md)。运行器保留每键前后截图，收尾故障或未消费邮箱返回非零；参数是否设置成功仍需核对原 getter 与截图，不能只看退出码。

只生成派生库和静态清单：

```bash
python3 tools/patch-appfw-burst.py \
  --input runtime/analysis/ui-originals/appFw.so \
  --output runtime/analysis/appfw-burst/appFw.so \
  --manifest runtime/analysis/appfw-burst/manifest.json --force
```

工具对原 SHA、主行、四条子行、产品支持记录和回调做校验，并拒绝原地或输出别名覆盖原件。静态清单的 `selectable_verified=false` 表示构建本身未运行 VM；动态通过独立记录在本报告的 `evidence.json` 中。

恢复默认 UI：执行不带实验环境开关的 `python3 tools/stage-ui.py`，运行时不带 `--appfw-burst`。原件与派生 Sony 库、虚拟卡和完整运行日志均不纳入公开代码包。

## 否定结果与历史版本

- 两字节 v5：连拍行可见，但四条速度子记录的 FX30 产品显示位仍为 0，右侧为空，不能设置速度。
- 六字节 v6：四档 UI 可见可高亮，但 `0x666` 整参数产品支持仍为 0；原 getter 速度始终 0，Drive 回到单张。四次工具退出 0 均不标为设置通过。
- 七字节 v7：放开已定位的 `0x666` 支持位，原 UI/模型提交闭合，四档分别通过。本次没有清零 BSS 禁止状态或替换 validity 回调。
- 2026-11-03 的[固定连拍成果](../2026-11-03-fx30-native-burst-menu/README.md)保持其原证据；旧两字节版本可在提交 `0d09d9ca931076c18dada55833aba38d289c6328` 复核，不把本次四档验收倒填成旧版本已完成。

成片和实际帧率继续独立验收，较长多轮操作的问题见[消息池阻塞记录](../../docs/analysis/menu-vpool-wait.md)。
