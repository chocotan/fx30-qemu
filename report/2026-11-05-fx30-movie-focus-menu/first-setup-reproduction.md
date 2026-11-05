# 从原首设恢复 Fn：复现与验收

2026-11-06 的干净运行已通过：**原语言首设 → 原隐私按钮 → 原 Fn 网格 → Fn 的 Focus Mode 五档提交与重开 → 原 MENU → 再次打开 Fn → 正常 QMP 退出**。Fn 不可用的直接原因是官方配置尚未完成隐私确认，原事件转换器会过滤 Fn ON。修复沿原首设完成确认，没有修改 Fn 过滤规则，也没有直接写入同意标志。

本页仅用于本机隔离 QEMU。需要自己合法取得的 FX30 6.01 ALLLANG 固件；不提供固件、Backup、CPIO 或虚拟卡。虚拟镜头能力上下文只用于菜单测试，`autofocus_verified=false`、`capture_verified=false`。实机对焦补丁仍是 **burst-v7 + 6 字节 Movie FocusMode**，没有增加设备部署改动；部署与恢复继续使用 [原配对脚本](device/README.md)，恢复目标为保留连拍的 v7。

## 先准备独立实验镜像

所有命令从 `fx30-qemu` 仓库根执行。Linux、Python、Pillow、Clang/LLD、AArch64 开发头、文件系统工具及 QEMU 来源见 [主 README](../../README.md#复现拍摄页面和菜单)。先按 [测试镜头上下文说明](test-fixtures/README.md#构建与单元自检)完成其自检与 AArch64 构建；下例使用该文档中的 `runtime/analysis/menu-runs/movie-focus-build/virtual-lens-context.so`。

**本页覆盖旧夹具文档中的人工 C3 释放步骤。** 使用本次修正后的运行代码和 `menu_console.py`：GPIO `0xf102e010` 初始值为 `0x00040000`，只有 C3 的低有效 bit18 被置为释放，不发送人工 C3 按下或释放边沿。不要加载 `fn-trace` 诊断库。`menu-readmem` 使用不链接 Sony IPC/Backup 库的新构建；Backup 采样仅在显式 `--backup` 时执行，`--state` 本身不读取 Backup。

先将环境变量 `FX30_BODYDATA` 设为自己的官方 `BODYDATA.DAT` 路径。以下步骤在生成树上 stage，再复制为独立 root；不要指向原固件、`ui-originals` 或物理块设备。

```sh
: "${FX30_BODYDATA:?请先设置自己的 BODYDATA.DAT 路径}"
./start.sh prepare --bodydata "$FX30_BODYDATA"
bash tools/build-ui.sh

env -u FX30_BURST_CONFIG -u FX30_APPFW_BURST -u FX30_HEVC30 \
  -u FX30_HEVC_COMPACT -u FX30_PIXEL_SHIFT -u FX30_NTSC \
  FX30_MOVIE_FOCUS=1 python3 tools/stage-ui.py

export FX30_EXPERIMENT="$PWD/runtime/analysis/menu-runs/first-setup-local"
test ! -e "$FX30_EXPERIMENT"
mkdir -p "$FX30_EXPERIMENT"
cp -a runtime/analysis/menu-root "$FX30_EXPERIMENT/root"
cp runtime/analysis/menu-runs/movie-focus-build/virtual-lens-context.so \
  "$FX30_EXPERIMENT/root/simulation/virtual-lens-context.so"
```

只在这个独立 root 的原 AP preload 行加上测试上下文，保留其它服务。下面同时拒绝错误的 appFw、已改过的 Backup、重复接线和旧诊断库；它不修改 Backup 内容。

```sh
python3 - <<'PY'
import hashlib
import os
from pathlib import Path

root = Path(os.environ['FX30_EXPERIMENT']) / 'root'
expected = {
    'usr/lib/appFw.so': '8d09a190c1eb3da9783f72fa5d1c638e5a3d5a50889b61498e56a34b8c4fe137',
    'seed-setting/Backup.bin': 'e92ace0c72d9720691c3a997d02bc12f25982bcddfd0813dbb5ff580826656a6',
}
for name, digest in expected.items():
    assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest, name
session = root / 'simulation/session.sh'
text = session.read_text()
old = 'export LD_PRELOAD="/simulation/menu-observe.so /simulation/file-media-config.so"'
assert text.count(old) == 1
assert 'fn-trace' not in text
new = ('export FX30_TEST_LENS_CONTEXT=virtual-af-a-dmf-v1\n'
       'export LD_PRELOAD="/simulation/virtual-lens-context.so '
       '/simulation/menu-observe.so /simulation/file-media-config.so"')
session.write_text(text.replace(old, new))
PY
```

生成 CPIO；后面替换虚拟卡后，用同一命令重新构建：

```sh
python3 - <<'PY'
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path('runtime/analysis').resolve()))
from fx30_import import build_cpio
experiment = Path(os.environ['FX30_EXPERIMENT'])
print(build_cpio(experiment / 'root', experiment / 'first-setup.cpio'))
PY
```

## 保留原 AP 创建的数据库卡

**不能每次都换回空白虚拟卡。** 原 AP 会在空卡上创建媒体数据库，原媒体重建流程 `30060` 可抢占 Language 页面；只保留 Backup 或取消像素映射提示不足以解决这次抢占。使用原 AP 实际生成的卡内容继续启动，不能用主机生成的 `DATABASE.BIN` 代替。

若已经有自己的原 AP 导出卡，可直接验证后复用。首次运行则先在终端一启动上面的独立镜像：

```sh
T=report/2026-11-05-fx30-movie-focus-menu/test-fixtures
python3 "$T/menu_console.py" "$FX30_EXPERIMENT/first-setup.cpio" \
  8d09a190c1eb3da9783f72fa5d1c638e5a3d5a50889b61498e56a34b8c4fe137 \
  --virtual-lens-context
```

终端二等待终端一输出 `MENU_CONSOLE_READY`，查看原 LCD/日志，让原 AP 的媒体初始化完成。随后导出 **guest 的 `/image_mmca` 文件**：

```sh
R=report/2026-11-05-fx30-movie-focus-menu/test-fixtures/menu_request.py
python3 "$R" card-progress
python3 "$R" preserve-original-ap-card --export-card
python3 "$R" card-export-normal-shutdown --quit
```

`--export-card` 对卡只读，通过 guest 的 gzip/base64 传回；必须核对导出前后原 SHA 一致、传输完整、gzip CRC、解压大小与主机 SHA 读回。若原卡仍在变化，保留失败证据，待原写入结束后重新导出，不拿不稳定快照继续验收。仅收到请求响应不等于数据库已正确建立。

将 `FX30_CARD` 设为导出响应 `card_export` 给出的本机 `.fat` 路径；这是读者本次运行生成的文件，不是仓库下载资产。检查其为 128 MiB 普通文件并执行只读文件系统检查，然后复制到独立 root：

```sh
: "${FX30_CARD:?请设置刚导出的原 AP 虚拟卡文件路径}"
test -f "$FX30_CARD"
test "$(wc -c < "$FX30_CARD")" -eq 134217728
fsck.fat -n "$FX30_CARD"
sha256sum "$FX30_CARD"
cp "$FX30_CARD" "$FX30_EXPERIMENT/root/simulation/ui-card.fat"
cmp "$FX30_CARD" "$FX30_EXPERIMENT/root/simulation/ui-card.fat"
```

本次参考卡包含原 `PRIVATE/DATABASE/DATABASE.BIN` **9,670,656 B**、`MEDIAPRO.XML` 等，`fsck.fat -n` 报告 11 个文件；完整卡 SHA-256 为 `a421a865826469e1b5f10121347a4712edc692f9c3df50da834ba53d7cc3cfaf`。这是本次证据身份，不要求其它机器的原 AP 生成相同摘要。卡内容不公开分发。

再次执行上一节的 `build_cpio` 命令。**独立 root 的 Backup 仍须是 `e92ace0c…` 原未同意配置**；不要把上一实例内的已同意 Backup 回填，也不要写 `0x02cf1464` 或 PID `0x132a`。卡的保留解决媒体重建，隐私确认由下面原首设完成。

## 走原首设，再打开 Fn

终端一重新运行 `menu_console.py`，参数同上；终端二重新设置 `R`。一次只运行一个 driver，不并行发送请求。每次请求保存原截图；如果实际页面与下表不符，先看截图再导航，不盲发后续键。

下列导航对应本次官方种子的默认位置。`DELETE` 是原 Delete raw `0x1f8`，工具经原 Infra20 接收路径发送按下/释放；其它键也成对提交。没有强制切 screen 或直接调用“接受”回调。

| 顺序 | 原页面与操作 | 请求命令 |
| --- | --- | --- |
| 0 | 初始 Language；隐私应为 `0/0`，Backup 为 `00` | `python3 "$R" initial-language --backup` |
| 1 | 选 English | `python3 "$R" language-english UP ENTER --state` |
| 2 | 隐私原 “I understand”；隐私变为 `1/1`，Backup 为 `01` | `python3 "$R" privacy-understand ENTER --backup` |
| 3 | Creators’ App 页脚 “Set on camera” | `python3 "$R" set-on-camera DELETE` |
| 4 | 地区设置提示 “Enter” | `python3 "$R" area-prompt ENTER` |
| 5 | 确认默认 UTC 地区 | `python3 "$R" area-confirm ENTER` |
| 6 | 日期格式选 Y-M-D | `python3 "$R" date-format UP UP UP ENTER` |
| 7 | 确认原默认 2022 年日期 | `python3 "$R" date-confirm ENTER` |
| 8 | 温控选 “Set Later” | `python3 "$R" temperature-later DOWN ENTER` |
| 9 | Home 页选 “Set Later” | `python3 "$R" home-later ENTER` |
| 10 | Creators 提示原 “Understand / Close”；隐私变为 `2/2`，Backup 为 `02` | `python3 "$R" creators-close ENTER --backup` |
| 11 | 原像素映射提示选默认 “Cancel” | `python3 "$R" pixel-notice-cancel ENTER` |
| 12 | 实按 Fn，原功能网格应出现 | `python3 "$R" original-fn-panel FN --state` |
| 13 | 右移到 Focus Mode 并进入 | `python3 "$R" original-fn-focus RIGHT ENTER --state` |

这是测试种子的原页面选择记录；保留默认日期不代表时钟准确，温控 “Set Later” 不代表高温模式或热行为已验证。像素映射选择 Cancel 只取消提示、可延后提醒，没有执行或证明 CMOS 校准。

不要走 `MENU → Setup → Privacy Notice` 来代替第 2 步：该入口是复阅页，原逻辑会隐藏接受按钮，不完成首次同意。

## 五档 Fn 验收与收尾

本次进入列表时初值为 AF-A。如下每档先提交回拍摄页，再通过 Fn 重开，检查原列表、HUD 与 `--state` 的 live/snapshot。其它初值须按当前页面调整方向键。

```sh
python3 "$R" fn-afs-commit UP ENTER --state
python3 "$R" fn-reopen-after-afs FN
python3 "$R" fn-afs-reopen ENTER --state
python3 "$R" fn-afa-commit DOWN ENTER --state
python3 "$R" fn-afa-reopen FN ENTER --state
python3 "$R" fn-afc-commit DOWN ENTER --state
python3 "$R" fn-afc-reopen FN ENTER --state
python3 "$R" fn-dmf-commit DOWN ENTER --state
python3 "$R" fn-dmf-reopen FN ENTER --state
python3 "$R" fn-mf-commit DOWN ENTER --state
python3 "$R" fn-mf-reopen FN ENTER --state
python3 "$R" restore-initial-afa UP UP UP ENTER --state
python3 "$R" menu-after-fn MENU --state
python3 "$R" final-fn-and-privacy MENU FN --backup
python3 "$R" complete-normal-shutdown MENU --state --quit
```

| 模式 | 本次提交 / 重开各自的 live、snapshot | 原 whole inhibit |
| --- | --- | --- |
| AF-S | `0/0`、`0/0` | 0 |
| AF-A | `1/1`、`1/1` | 0 |
| AF-C | `2/2`、`2/2` | 0 |
| DMF | `4/4`、`4/4` | 0 |
| MF | `6/6`、`6/6` | 0 |

最后恢复初值 AF-A `1/1`，原 MENU 正常显示，再次打开原 Fn，隐私仍为 `2/2`、Backup `02`。终端一输出 `MENU_CONSOLE_CLOSED` 后检查其 run 下的 `result.json`：无 `error`，`guest_appfw_sha256_verified=true`、`synthetic_c3_edge_sent=false`、`explicit_quit=true`、`diagnostic_rc=0`、`app_log_tail_rc=0`、`qmp_shutdown_rc=0`。方向键发送返回 0、邮箱消失、PNG 文件存在，都不能单独替代原画面与参数读回。

## 根因、证据与失败保留

最终干净 run 为 `runtime/analysis/menu-runs/movie-focus-context/menu-20261106-053324-burst-movie-focus-mode/`，已只读核对其完整 `result.json`、隐私读回及五档原内存字节。该目录和下表原日志仅为本地证据定位，不是其它机器的必需下载路径；公开结论与截图入口见 [Fn 补充报告](fn-followup.md)。

| 证据 | 核对结果 | 对应复现步骤 |
| --- | --- | --- |
| E1：原事件转换器、PID `0x132a` / `is_accepted_privacy_notice`，原模型偏移 `0x8375c98` | 值为 0 时将 Fn ON `0x80000` 改为无动作 code `5`，OFF 仍通过；旧 `SCREEN_NONE` 记录由此解释 | 保持官方未同意配置，走原首设按钮 |
| E2：最终 run 的 `00`、`02`、`10`、`27` 对应 `fn-operation-enable.log` 与 `backup-02cf1464.log` | 模型 `0/0 → 1/1 → 2/2`；原 Backup `00 → 01 → 02`，最终保持 `02` | 语言、隐私、Creators 提示及最后复核 |
| E3：`initial-gpio-c3-rdata.bin` 与 `result.json` | GPIO 原始字节 `00 00 04 00`；没有发送人工 C3 边沿 | 使用修正后的 QEMU 输入复位与新 driver |
| E4：原媒体重建 `30060`、原数据库文件与原卡导出 | 空卡反复启动会重建并抢占 Language；保留原 AP 生成卡后原语言首设自然显示 | 只读导出原卡、校验、回填独立 root 后重建 CPIO |
| E5：最终 run 的 `12`、`13`、`14..24`、`25..28` 原图与 `mode.log` | Fn 网格和五档逐一提交/重开通过；恢复 AF-A，MENU 正常，Fn 再开，QMP 退出 0 | 上面的原按键序列 |

最终镜像身份记录为：CPIO **743,668,224 B**、SHA-256 `8d70068dd547d17d866460734c9bcfccaef3ba4eb6c0fd63e81f04885b8f7dbe`；appFw SHA 为 `8d09a190c1eb3da9783f72fa5d1c638e5a3d5a50889b61498e56a34b8c4fe137`；原 Backup SHA 为 `e92ace0c72d9720691c3a997d02bc12f25982bcddfd0813dbb5ff580826656a6`。清单另记录 `fn_trace_loaded=false`、Backup sampling 为 explicit only。自己的重建镜像需记录实际摘要，不能仅凭参考 CPIO 名称认定一致。

以下反例保留，不纳入通过结论，也无需在正常复现中重做：

- 无卡 profile 的 host 协议测试通过后，原 UI 仍报 Slot 1 读卡错误；没有证明能解决首设。GUI wire ABI 的未知部分也没有因本轮 Fn 通过而解决。
- 删除 RTC 初始化曾导致原显示不起；只关闭像素映射通知偏好无效。原 Cancel 更新时间戳后，空卡仍会抢占首设。这些尝试不能替代保留原数据库卡。
- `fn-trace` 曾干扰 MENU 导致黑帧；已完全撤出最终镜像。旧局部 prologue 测试不等于整个观察器透明。
- `menu-20261106-051052-burst-movie-focus-mode` 的首次卡导出解析失败：原输出使用 `SHA2-256` 标签，六行base64末尾紧接UDIF告警。保留原始传输字节、修正解析器后直接重解析，未重跑覆盖原失败；`recovered-card-export.json` 记录双原 SHA、gzip CRC、128 MiB 与主机摘要核对通过。
- `menu-20261106-051622-burst-movie-focus-mode` 已实际完成隐私 `0→1→2`、打开 Fn、AF-S `0/0`，但后续 Backup 诊断采样超时，整轮仍是失败；QMP 退出 0 不消除这个失败。纯内存 helper 去除 Sony 库依赖、Backup 改显式采样后，才有本页最终干净验收。
- Initialize 路径虽已发送原ENTER并选中最终Execute，仍未推进或重启；原MENU实际返回Setting Reset页后才结束该测试，不声称已执行初始化。本页不依赖它恢复首设。

原固件与原件保持只读。Fn、原菜单和参数通过仅说明这条 UI 路径闭合；设置跨冷启动的完整持久化、实机镜头运动、合焦、CMOS、拍摄/录像成片仍未验收。
