# FX30 HEVC30：问题、原因与验证记录

本文件按问题保存原失败与修复，不把后续成功覆盖历史。原始控制台、CPIO、虚拟卡种子仅留本机被忽略的运行目录；公开报告提供精确目录、原现象和相关摘要。

## 启动脚本残留旧 profile 命令

旧 `stage-ui.py` 从上次生成的 `session.sh` 截取模块前缀，导致早期 BK4 的 `cp /simulation/Backup-burst.bin` 命令多次累积。当前源文件已被删，复制实际失败，但该脚本不能证明每次只有本次指定输入。

修复为从 `fx30_session.setup_commands()` 每次重新生成干净模块前缀，再添加本次明确的独立种子。NTSC只覆盖第一bank的 BKID `0x010704fd` 当前值，校验和同步；原 seed、reset、CP bank保持。`20261104-024311-fx30-ntsc-movie-format-menu` 与 `20261104-024517-fx30-ntsc-native-hs-rate-list` 经原Backup/AP实际显示NTSC59.94p，旧命令已不在生成脚本。

## 两套参数身份与观测 getter

FX30 菜单/model PID 和 exclusion 参数ID是两套空间。HS帧率model=`0x39c`，排除ID=`0xc2`；HS24画质model=`0x3a5`，排除ID=`0x7e6`。原 `PRM_` 名称数组真实基址为 `0x411b7b0`，不是先前猜测的 `0x411b6e0`；偏26项的推导已撤回，最终组件按原META与setter交叉验证。

早期只读日志误用 `0x1de7114` 作为文件格式getter，实际它属于另一model，因而日志 `format=1` 不能作为HS4K身份。原文件格式model=`0x399`、父项`0x43afa88`，加锁getter=`0x1de69f4`，在原锁内经`0x2934928`读取`0x831db70`。修复只改观测接线，不改原菜单值；旧运行仍以原画面和明确断言定位，不移作最终getter验收。

## 第一候选启动故障

完整候选 `ae2fa216491d12cbcb5d0568f2e801b579441ef20fd14638e6f45b6232150433`，101,963,344 B，89项语义修改，静态四组件检查通过。

- `20261104-030025-fx30-hevc30-first-select`：按键前出现内核 `BUG at mm/slab.c:2984`，`cache_alloc_refill`，原AppFw处于大量Backup同步请求之后。对应源码断言是 `BUG_ON(page->active >= cachep->num)`。工具返回1；没有标为30p选择失败或通过，因为尚未到达该选择。
- `20261104-030258-fx30-hevc-layout-only`：只追加存储、未应用原语义修改的诊断库也进入异常监视器，但未出现同一kernel BUG。独立核对其PC为内核 `find_get_entries+0x78`（`0xffffff800813d198`），当前任务 `get_finger_prin`，PID452；栈经进程退出、`__fput` 和 `shmem_evict_inode` 清理，未指向AppFw新增段或loader。此对照不能证明两种内核故障同根，也不能把它归为HEVC菜单执行错误。
- `20261104-030258-fx30-hevc-full-startup-recheck`：同一完整候选冷启动成功绘制原首设取消框，没有所查故障。它证明该候选并非必然无法加载，但不能推断启动稳定性已通过。

这些结果不支持直接将首个kernel BUG归因为菜单缓存或规则修改；原因须另有证据。没有通过扩大池、屏蔽断言或把故障当成功处理。

## 确认29.97p时共享查询断言

`20261104-030412-fx30-hevc30-native-select-retry`：原NTSC UI已进入XAVC HS4K，帧率列表新增29.97p，`after-14.png`高亮新项且旧选中点仍在59.94p。ENTER按下后原程序打印：

```text
assert at infra_wrapper_mpr.cpp:7972
function:void infra_wrapper_mpr::detail::convert2MovieMainParams(...)
```

AppFw进入`stop_all_threads_timeout`，ENTER释放邮箱未消费，工具返回1。该项保持 `hevc30_selected=false`，高亮不是提交完成。

原业务行7972=`0x1f24`，与静态定位的共享query HS raw2/3拒绝点完全一致。11个普通MPR生产者的补齐没有替代这个共享查询；新增匹配组件需把新帧率接到原HS24画质实参，并为原140M422查询建立完整原HS422入口，保持原raw寄存器、非法值guard和旧率行为。精确原字节与实现见[共享匹配调查](../../docs/analysis/hevc30-mpr-matching.md)。实际编码、帧率和MP4继续独立验收。

## 帧率可确认但画质ENTER无列表

v2共享查询修复候选 `9c7ccc0e1484f7ce5de89ddd1dff8905c7934ceab97f0054ed8a5fdb5dd7b679` 已实际通过29.97p确认、原getter和帧率往返/格式重入，但 `20261104-031408-fx30-hevc-v2-quality140` 等画质尝试未打开列表，原quality仍为24（50M42010）。工具返回0只表示未查到故障，不算画质设置通过。

只读对照 `20261104-031750-fx30-hevc-v2-quality-gate-memory`、`20261104-032213-fx30-hevc-v2-quality-gate-return` 和 `20261104-032426-fx30-hevc-v2-quality-inhibition` 证实：普通movie=1、格式6、HS率2，原画质父显示gate=1；父禁止字节 `0x831dcd4=0`，当前value24禁止字节 `0x831dced=0`。因此不能添加清禁止或改模式判定的补丁。

根因是独立功能 `EVENT_FUNC_MOVIE_SETTINGS_RECORD_SETTING_ON`（0x1c0008，对应功能3d2）经 `0x1dc082c→vtable+0x860→0x1dc0914` 选择画质父项。表 `0x3086a20` 仍将HS raw2/3送到 `0x1dc0984`，返回空父4ba；先前已改的setter API表、格式follow-up表与父显示gate没有覆盖这个入口。

v3只再改 `0x3086a22` 两项 `f3f3→0505`，让raw2/3复用原raw4返回parent2a的叶 `0x1dc09cc`。原格式/范围guard、旧率和非法值保持。新增执行原选择器的有限回归确认仅新两率的结果改变，禁止状态没有被修改。

## 正式资源身份检查拦截诊断树

首次v3集中回归在 `test_prepared_manifest_declares_identity_and_cleared_services` 失败（126 passed、1 failed），原因是只读gate诊断曾将新观察库放入生成树，但正式 `ui-assets.json` 仍属于旧观察库。该检查正确拒绝了摘要不一致，尚未启动该批VM。

恢复方法是按正式 `FX30_HEVC30=1 FX30_NTSC=1 tools/stage-ui.py` 重建同代镜像及清单，再执行完整检查；不修改旧运行的manifest，不跳过断言，也不把诊断镜像当正式验收。此后正式运行身份将独立绑定最终证据。

发布复核另识别两个工具缺口，当前实际文件未受损：staging的HEVC manifest未检查是否别名到固件；运行器只比较profile布尔值而未核对实际CPIO。现已在派生写入前拒绝manifest的符号链接/同路径/原件、派生库或guest库硬链接；运行前校验实际 `ui.cpio` 大小与SHA，失败在启动Guest前退出。新增host回归覆盖这些路径，不用工具自称的profile替代实际镜像身份。
