# FX30 6.01：保留连拍 v7，补齐视频对焦模式

本次交付是 **现用七字节连拍 v7 上再增量修改六字节** 的 appFw 补丁。相同 QEMU 对照中，原连拍版视频列表仍为 AF-C／MF；组合候选已实际显示 AF-S／AF-A／AF-C／DMF／MF，五项均通过原菜单提交、关闭后重开，并由原 live／snapshot 读回。对焦区域与 Tracking 不修改。

**验收范围是原 AP 菜单与参数。物理镜头运动、合焦、录像中行为、实机冷启动尚未验证；本轮没有实机部署。** `autofocus_verified=false`、`capture_verified=false`。本次新增测试镜头上下文只声明输入能力，不是完整镜头或 CP 协议模拟。

| 身份 | SHA-256 |
| --- | --- |
| 用户现用 burst-v7；apply 输入、restore 输出 | `ab0333be5f3b467ea80ed0b6eb1aa635b7103a10f5c18710941e5a2ff8b79886` |
| burst-v7 + Movie FocusMode v3；apply 输出、restore 输入 | `8d09a190c1eb3da9783f72fa5d1c638e5a3d5a50889b61498e56a34b8c4fe137` |
| 对照原厂 6.01 appFw，仅作只读研究 | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |

三者长度均为 **79,032,104 B**。profile 固定为 `appfw-native-burst-v7-movie-focus-mode-v3`。恢复到现用连拍版，不恢复原厂；撤回的 23B 区域／Tracking 组合不接受为输入。

## Fn 路径恢复（2026-11-06，已通过）

保留原AP实际生成的虚拟卡数据库、修正C3硬件初态后，官方未同意配置自然进入原首设。原隐私按钮使live/snapshot及Backup依次0→1→2，随后实按Fn打开功能面板；从Fn逐项提交并重开五档，原双读回为0/1/2/4/6，whole均0，原MENU及正常QMP退出通过。固件仍为同一六字节候选，没有直接写同意flag或改Fn过滤。[原截图与根因/边界](fn-followup.md) · [复现步骤](first-setup-reproduction.md) · [机器证据](fn-recovery-validation.json)。下面原MENU五档证据保留，早期Fn失败另存原样。

## 原 AP 实际验收

[validation.json](validation.json)记录原字节、五项原 getter 读回、三次正常 QMP 退出、同一 counterpart 的指纹及原 LCD 摘要。源输入是原菜单事件，未直接写 FocusMode、其 snapshot、禁止输出或 exclusion 计数。

| 视频模式 | 原 value | 提交并重开后的 live / snapshot | whole inhibit |
| --- | --- | --- | --- |
| AF-S | 0 | 0 / 0 | 0 |
| AF-A | 1 | 1 / 1 | 0 |
| AF-C | 2 | 2 / 2 | 0 |
| DMF | 4 | 4 / 4 | 0 |
| MF | 6 | 6 / 6 | 0 |

候选逐值禁止结果（value 0..6）为 `[0,0,0,1,0,1,0]`；原连拍版为 `[1,1,0,1,1,1,0]`，且原版 MF 提交／重开读回 6 / 6。相同测试镜头能力下，二者的菜单差异来自六字节 appFw 增量。

原连拍版两项：

![连拍v7原视频AF-C/MF](baseline-two-modes.png)

候选选择 DMF 后重开，五项来自原 LCD：

![候选原菜单五项与DMF读回](candidate-dmf.png)

AF-S、AF-A、AF-C、MF 的原截图分别为 [AF-S](candidate-afs.png)、[AF-A](candidate-afa.png)、[AF-C](candidate-afc.png)、[MF](candidate-mf.png)。没有主机重绘菜单或独立生成页面。

### 镜头前置与负例

最初原模型实际报告 E-mount=2、AF possible=1、AF/Contrast AF 支持=0，但 `LensAF_ASupported`／`LensDMFSupported` 均为 1（不支持）。该上下文下，候选仍被原 Lens 保护拦住，whole inhibit=1；不是“没有镜头”的证据。原警告保留于 [candidate-unsupported-lens.png](candidate-unsupported-lens.png)。

为比较菜单，两个 image 使用完全相同的显式 `virtual-af-a-dmf-v1` **AP 输入模型上下文**：只将 PID `0xf7`／`0xf8` 声明为 0（支持），其余镜头输入不变。使用原 16B 模型上下文、原变更记账、原 getter 与原通知序列；whole/value inhibit 由原排除引擎自行重算。没有改 AF possible、FocusMode、Area、inhibit、计数器或 ACK。

[输入 fixture 源码](test-fixtures/virtual-lens-context.c)不是 Sony CP wire 包，也不调用未完整初始化的 200B 镜头事件／全状态快照；没有把未知 native 字段清零后发送。它只为 UI 条件测试声明两项能力，不交付到相机，不证明 AF-A／DMF 的物理算法或真实镜头兼容。

## 六字节改动与边界

权威构建器为 [patch-appfw-movie-focus.py](../../tools/patch-appfw-movie-focus.py)。固定点与原值见 [device/mode-only-v3-identity.json](device/mode-only-v3-identity.json)。

- 三个视频 modal 字节：file `0x43695d1`、`0x4369669`、`0x43698c9`，各 `00→01`，对应 AF-S／AF-A／DMF。
- 原 Movie 排除头：file `0x3da7a70` 的指针低字节 `50→68`，指到原有 AF-C op3 行 `0x324e068`；file `0x3da7a78` 的 count `04→01`。去掉 Movie 对三项的 op0 限制，保留原 AF-C 行。
- 对应唯一活动 RELA addend：file `0xc0da0`，`50→68`。不遗漏运行装载后的真实指针。

原 setter／通知、镜头保护、其它排除表及七个连拍字节保留；相对原厂总差异为 13B。构建器检查完整输入 SHA、原指针／RELA／表及差分白名单，拒绝 stock、撤回组合、误源与输入输出别名。恢复必须完整返回 `ab0333be…`。

视频 modal 字节与 S&Q 共用；原 S&Q 排除头与规则保留，S&Q 可能额外显示灰项。此次未运行 S&Q 或真实录像中负例，不把静态规则保留提升为这两类运行验收。

## 构建、部署与恢复

在 `final/fx30-qemu/` 仓库根运行，输入为自己保存且 SHA 正确的当前连拍版备份：

```sh
python3 tools/patch-appfw-movie-focus.py \
  --input /host/burst-v7-appFw.so \
  --output /host/burst-focus-v3-appFw.so \
  --manifest /host/burst-focus-v3.json

python3 tools/patch-appfw-movie-focus.py --restore \
  --input /host/burst-focus-v3-appFw.so \
  --output /host/restored-burst-v7-appFw.so \
  --manifest /host/restored-burst-v7.json
```

主线已实际构建、全文件逐字节比较候选，并验证离线 restore 与输入连拍版完全相同。派生 Sony 库不随报告发布。

设备交付入口：**[部署与恢复说明](device/README.md)**。两方向共用同一事务模板、同一 2,664B 裸 syscall helper：

- [apply-movie-focus.sh](device/apply-movie-focus.sh)：`ab0333be… → 8d09a190…`。
- [restore-burst-v7.sh](device/restore-burst-v7.sh)：`8d09a190… → ab0333be…`，保留连拍。
- [build.py](device/build.py)／[BUILD.txt](device/BUILD.txt)：确定性构建、helper 与脚本摘要。

执行前须保存当前完整库到宿主机并确认 SHA；严格检查版本／四项 Uid/Gid／WBI 冷载状态／固定 ext2 挂载身份。固定 inode 定点写入、不 truncate，fsync、定点及全文件 SHA 读回，失败回滚到调用前版本并恢复 `/usr` ro。最终仍须独立完整取回比对。脚本不会重启或热加载；实际使用步骤和失败标签以设备说明为准。

QEMU 的正式 stage 接口为 `FX30_MOVIE_FOCUS=1`，run 对应 `--movie-focus`；该 profile 内部先产生七字节连拍基线再叠六字节，不与 `FX30_APPFW_BURST` 同时设置。带能力输入的原菜单对照复现见 [test-fixtures/README.md](test-fixtures/README.md)。

## 验证记录与剩余项

- 最终 mode-only 修改器模块：98 passed；设备事务隔离 host：153 passed、0 skipped，见 [host-test-results.json](device/host-test-results.json)。最后补的 stage/run 调用方集成集 **42 passed**；源码／脚本主体绑定见 [checks.json](checks.json)。早期广回归包含撤回候选，不用它替代本次最终候选验收。
- 新输入 fixture 的主机正例／无镜头前置／AF impossible／非法枚举／幂等反例经 ASan、UBSan；AArch64 fixture 最大依赖 `GLIBC_2.17`，兼容 guest glibc 2.25。
- 原 AP QEMU：基线两项与 MF 往返、候选五项逐一往返、未支持镜头能力负例；三次全部明确 QMP quit、退出 0。原件不改。
- [collect-validation.py](collect-validation.py)严格检查完整读回、相同对照与正常收尾，含附加内核告警／缺字节／重复行自检；[审查记录](review.md)无 P1/P2。[原始失败与处理](failures.md)保留否定结论。

[区域只显示两项的调查](area-two-items.md)仅说明充分条件与原菜单核查方法；用户已确认区域齐全，最终补丁不改区域或 Tracking。

物理 AF、真实镜头兼容、S&Q／录像中行为、实机部署及冷启动仍未验证。没有将菜单通过提升为合焦、连拍、照片或录像成片。全部本地运行结束，未接真机或真实 SD；发布只包含本次对焦、原首设/Fn恢复与保留的历史失败证据，原件、CPIO、虚拟卡、原大日志及其它研究不入包。
