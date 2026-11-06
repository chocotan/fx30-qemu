# Fn → 对焦模式：原首设恢复后已通过（2026-11-06）

**原 Fn 功能面板及 Fn → Focus Mode 五档已恢复。** 相同连拍＋六字节候选 `8d09a190…`，从官方未同意配置开始，原首设按钮完成隐私接受；随后真实 Fn 按键进入面板，AF-S／AF-A／AF-C／DMF／MF 均经原 Fn 提交、重开并双读回。最终无诊断插桩运行显式 QMP quit、退出0，无error。

![原Fn面板](fn-panel.png)

[机器证据](fn-recovery-validation.json) · [可复现步骤](first-setup-reproduction.md) · [明确选Movie后再Fn复核](movie-fn-verification.md) · [收集器](collect-fn-validation.py) · [早期失败](failures.md)

## 问题与根因

原 Fn 为 raw `0x7095`、canonical `0x8d`。早期 ON／OFF 都已进原 App 队列，输入门也放行，但 ON 没有进入打开动作。原事件转换器 `0x16f2274..0x16fcb40` 在 EE-start enable 非零、PID `0x132a`（`is_accepted_privacy_notice`）为0时，将 Fn ON `0x80000` 改写成 code5；OFF `0x80001` 仍直通。这是原隐私前置，不应修改过滤器或直接赋同意值。

原 getter 为 `0x294ddc0`，live/snapshot 起点 `0x8375c98`，Backup key `0x02cf1464`。MENU → Privacy Notice 是复阅路径：owner `0x358` 时隐藏接受按钮，不能用复阅完成首次同意。

原首设曾选择 Language `0xFA` 并完成 controller/presenter 构造，却在之后被 `0x30060` 相关媒体流程切到 `0x248 → rep_boot → rep_shooting`。关键缺口是：**每次启动都使用空白虚拟卡，丢失了原 AP 实际创建的数据库**。原 AP 会真实创建 `PRIVATE/DATABASE/DATABASE.BIN`（9,670,656 B）及 M4ROOT 目录；下次又给空卡，就再次触发媒体初始化并打断首设。保留这张原生卡后，同一官方未同意配置自然显示原 Language 页。

![原Language首设](first-setup-language.png)

## 实际修复

- **正确的 C3 硬件初态**：仅将已确证的 GPIO bank17 bit18，PA `0xf102e010`，初始化为 `0x40000`。QMP读回 `00 00 04 00`；其它复位零位不变，最终驱动不再发人工 C3 边沿。
- **保留原 AP 生成的虚拟卡**：只读导出 `/image_mmca`，要求原前后SHA相同、gzip CRC、128 MiB长度及host写后读回SHA一致，再将原字节用于独立root的下一次启动。FAT只读检查通过，11项文件/目录；没有在host独立生成 Sony 数据库。卡 SHA 为 `a421a865826469e1b5f10121347a4712edc692f9c3df50da834ba53d7cc3cfaf`。固件、CPIO、卡和原大日志不公开入库。
- **走原首设**：原 Language → Privacy Notice 的 “I understand” → 原 Delete 键选择在相机上设置 → 地区/日期 → 后续原提示。原隐私模型及原Backup依次读回 **0/0＋00 → 1/1＋01 → 2/2＋02**。Delete 为原 raw `0x1f8`／canonical `0x23`，经原 Infra20接收路径送入，不调用页面回调或直接开screen。
- **撤掉有干扰的诊断库**：相同配置的对照已证明 `fn-trace.so` 会造成MENU黑帧；最终全部撤除。局部 displaced prologue等价不代表整个C观察器透明。完整ABI核对暂未发现所查manager/Language/boot漏参，具体干扰机制仍未确定。
- **减少采样副作用**：纯内存读取 `menu-readmem` 不再链接无关 `libbackup/libosal_*`；Backup采样改为显式 `--backup`。首轮Fn成功后采样超时仍记失败，未改写其退出记录；后续干净完整运行才计通过。

原始 appFw 文件不增添任何新补丁：仍是七字节连拍v7上的六字节 Movie Focus Mode增量，设备部署/恢复身份不变。没有清BSS、inhibit、录制/镜头保护，没有把像素映射执行日期或状态伪写为校准成功。首设后出现的原周期Pixel Mapping提示用原Cancel延后，未执行校准；温控建议选择Set later，原保护保持。

## 最终内容型证据

最终运行：`menu-20261106-053324-burst-movie-focus-mode`。官方初始Backup SHA为 `e92ace0c72d9720691c3a997d02bc12f25982bcddfd0813dbb5ff580826656a6`，原隐私值为0；guest全文件appFw SHA与候选一致。全程无 `fn-trace.so`、无人工C3边沿。

![原隐私首设按钮](first-setup-privacy.png)

| 原Fn选项 | 提交后 live/snapshot | 经Fn重开 live/snapshot | whole inhibit |
| --- | --- | --- | --- |
| AF-S | 0/0 | 0/0 | 0 |
| AF-A | 1/1 | 1/1 | 0 |
| AF-C | 2/2 | 2/2 | 0 |
| DMF | 4/4 | 4/4 | 0 |
| MF | 6/6 | 6/6 | 0 |

![Fn AF-S](fn-focus-afs.png)
![Fn MF及列表下端](fn-focus-mf.png)

原Fn列表使用滚动视口，单张图不同时显示全部五项；[AF-A](fn-focus-afa.png)、[AF-C](fn-focus-afc.png)、[DMF](fn-focus-dmf.png)及上述两张图分别保留原画面，不合成“原LCD”。五档完成后恢复最初AF-A=1，原MENU再次正常显示，最终再次实按Fn且Backup仍02。所有状态均由原getter内存与原Backup API读回，不以邮箱删除、返回0或图片存在替代内容核对。

[原MENU后续对照](menu-after-fn.png)。最终29次请求、各原输入边及正常退出的数量/摘要以机器证据为准；历史超时、错误解析与旧HUD截图均保留。

## 验证与边界

本轮集中构建通过；原生UI自检、RM默认/显式有卡/无卡及资源失败的38个ASan/UBSan场景、C3启动5测试、导出反例与Backup解析反例通过。独立代码审查未发现P1/P2。原卡导出首次因 `SHA2-256` 名称及六条尾随UDIF告警被严格解析器拒绝；修正后仅重解析原保留字节，原SHA与CRC全通过，没有重造缺失数据。

可选无卡RM接口已在host及guest接收侧验证，但原UI仍报Slot1不可读；切换MediaCommon后端的对照同样失败。因此它**不属于本次Fn恢复所依赖的配置**。Initialize最终按钮未推进、观察器干扰、其它GUI model wire布局差异均另留证据，未标作已解决。

本次完成的是本机原 AP 的首设、Fn显示/输入和对焦参数路径。**物理AF、镜头运动、CMOS、实际拍照/录像成片仍未验证**，`autofocus_verified=false`、`capture_verified=false`。没有USB、真实SD或实机写入；不将此运行提升为 Sony 物理ASIC/RTOS兼容性证明。

## 早期结果保全

[fn-followup-evidence.json](fn-followup-evidence.json)与[早期Fn后仍HUD原图](fn-pressed-shooting-page.png)对应前一轮失败，保持原样，不用本轮成功覆盖。原按下包装 `0x23d3484/0x23de984/0x23e5930/0x26b4b74`、释放动作0和SCREEN_NONE的调查收窄，后来由隐私前置解释；相关私有源和失败字节保留于研究目录。当前成功结论仅采用新的干净运行和 `fn-recovery-validation.json`。
