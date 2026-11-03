# FX30 6.01 派生 appFw.so：原 Drive Mode 列表选择连拍

**历史版本说明：** 本文对应固定速度 v4 两字节版本，源码与复现命令以提交 `0d09d9ca931076c18dada55833aba38d289c6328` 为准。当前 `tools/patch-appfw-burst.py` 已升级为七字节四档速度版本；最新设置方法与验收见[2026-11-04 四档速度成果](../2026-11-04-fx30-burst-speed/README.md)。旧运行摘要与截图保持原样。

日期：2026-11-03；`flavor=null`。[范围](scope.md) · [菜单表静态调查](../../docs/analysis/native-burst-menu-binary.md) · [补丁工具](../../tools/patch-appfw-burst.py)。

## 已验证结果

最终两字节版本在 `20261103-222118-fx30-appfw-two-byte-single-roundtrip` 通过原菜单 **单张→连拍→单张** 验收：40 个按下/释放事件全部消费，原加锁当前值 getter 记录 **Drive=0→1→0**，speed=0、general=still(0)。原列表出现“連続撮影”，确认后显示该值，拍摄页出现 HI+；退出重进后可选择“1枚撮影”，菜单和 getter 均回到单张，HI+ 移除。收尾时 AppFw 在正常 `osal_rcv_msg_tmo` 等待，工具返回 0。

![原连拍可选项](selectable-list.png)

| 选择连拍后的原拍摄页 | 再次选择单张后的原菜单 |
|---|---|
| ![连拍 HI+](selected-shooting.png) | ![回到1枚撮影](returned-single-menu.png) |

早期 8 字节 v3 对照 `20261103-220635-fx30-appfw-product-select` 已证明首次选择链；最终版本进一步限定到当前 FX30 产品一列并通过单轮往返。更长多轮测试仍会在 `vpool_alloc` 等待，**扩展稳定性未通过**，与本段单轮成功分别记录；根因与后续精确采样点见[消息池问题记录](../../docs/analysis/menu-vpool-wait.md)。

这是本机 QEMU 中的派生 `appFw.so` 数据补丁，没有生成可刷写、已签名的官方升级包，也没有进行真机验证。`capture_verified=false`；CMOS、编码、实际连续帧和照片写卡不由菜单结果推断。

## 原因与证据链

| 证据 | 原件内容 | 结论 |
|---|---|---|
| E-table | 两个 Drive 父项 `0x4323378/0x432dcc0` 均指向 20×`0x98` 候选表；固定连拍 item2=`0x4325e28`，value=1、param=`0x421`、command=`0x1e71` | 原固件已有连拍记录及原提交接线 |
| E-validity | item1/item2 原 `+0x78→0x1e2318c` 在原锁内读取 BSS `0x831ebe6` | ENTER 受 Drive value=1 的原禁止状态约束，可见性不是全部条件 |
| E-callers | 启动只读观察得到 `set_inh_value` LR=`0x275a138`，上级 `0x275a2f4→0x2702344→0x27023cc→0x16f12f0` | value=1 的启动禁止由产品能力适配循环产生 |
| E-product-map | `0x165339c..0x16533e4` 从 `0x37a9630` 读取 17 个 `(value,bool)` 对，调用 `0x295f5ec` 构造内层 map，再以 param=`0x421` 交给 `0x295f364`；最终外层 map 为 `0x8e2bf70` | 找到实际消费的 Drive 产品支持数据，不再搜索所有偶然的 `0x421` 常量 |
| E-value-support | `0x295fa9c` 查上述逐值 map，读取节点 `+0xc` 支持 bool；原 value=1 行 `0x37a9638` 的 bool 位于 `0x37a963c`，原值 0 | 单独把该字节改为 1，即允许原产品能力检查通过 |
| E-runtime | `0x27022a0` 先检查整参数支持，再对逐值支持为 false 的目标调用 `0x2701220`；后者维护禁止计数并通知原模型 | 修改支持表保留禁止计数、有效性回调及其它运行时排除规则 |
| E-select-v3 | 仅装载派生 ELF，原输入进入连拍列表并确认；原 getter Drive=0→1，原拍摄页显示 HI+ | 单条产品支持修改已被原 AP 实际消费 |

所有地址为 FX30 6.01 ELF VA。`0x37a9630` 所在只读 PT_LOAD 的文件偏移与 VA 相同；候选表所在 `.data.rel.ro` 的文件偏移为 VA−`0x10000`。两种映射不能混用。

原支持值为 `{0,5,9,11,12}`，其它值不支持。补丁只增加 value=1，不放开其它 11 个原不支持值，也不改速度参数 `0x666`。采用没有速度子列表的固定连拍 item2，速度保留原当前值 0（HI+）；不宣称四档速度可选。

## 最终白名单：两个字节

`20261103-221441-fx30-appfw-burst-roundtrip-diagnostic` 通过只读助手实际读到 `appFw+0x47d20b0 = 07 00 00 00`。子代理独立闭合的消费者 `0x1dd2838` 只读取 `row[0x1b+product_column]`；产品列映射合成后，合法索引与该运行时 u32 相同。因此 FX30 固定连拍 item2 只需修改 `+0x22`，不必复制其它产品列或 modal 字节。

| 文件偏移 | 原值→派生值 | 用途 |
|---|---|---|
| `0x37a963c` | `00→01` | Drive value=1 的产品支持 bool |
| `0x4315e4a`（VA `0x4325e4a`） | `00→01` | item2 的 FX30 产品列 7 可见性 |

原件及派生文件大小均为 79,032,104 B。最终 profile 为 `appfw-native-burst-menu-v4-two-byte`，派生 SHA-256 为 `e352e4c5fcf3d76dfcadc82b7568782d550b549f0562e493be3edda25fe8d2e3`。其它所有字节相同，包含原 inhibition callback、速度接口、父项与全部产品列。

最终 v4 的运行身份、40 个输入与 getter 读回、截图摘要、CPIO/注入库/session 摘要由 `evidence.json` 的 `appfw_selection` 单独绑定，未把 v3 的成功直接移作 v4 证据。

## 路径与实现边界

`tools/patch-appfw-burst.py` 校验完整原 SHA、父项布局、候选行身份/资源/回调/参数和完整 17 对支持表，再按字节白名单生成独立派生文件。输出读回比对；拒绝原地、符号链接、指向原件的硬链接及 manifest 覆盖固件。派生大文件保留在忽略的 `runtime/analysis/appfw-burst/`，不提交 Sony 库。

`FX30_APPFW_BURST=1 tools/stage-ui.py` 只改生成的 guest 树，保留原库于 `ui-originals/appFw.so`，并保存源/派生/CPIO 摘要。它与早期 `FX30_BURST_CONFIG=1` 互斥，当前路线不注入派生 BK4。

FX30 QEMU 仍通过已有 `FX30_NATIVE_STILL` 桥捕获真实 `model_api` receiver，并调用原 `change_exposure_mode` 进入 still；若当前 general 已为 0，则跳过重复的强制模式事务。该桥在本 profile 下明确跳过强制 Drive setter：`FX30_DRIVE_PUBLISH_SKIPPED ... native-menu-must-submit`。Drive 的变化必须来自用户通过原菜单确认。菜单的 getter、setter、validity 和 command 均保留；没有用于菜单可用性的运行时 hook。

取证期间的 `set_inh_value` 只读入口观察已移除。曾准备的 `FX30_INH_DIAG_CLEAR` 一次性清除诊断未执行，已移除；最终派生方案不依赖它，也不把 validity 永久改为返回 0。

## 已保存的失败与纠正

- `20261103-204425-fx30-appfw-burst-select`：item1 可见但确认弹出“現在この機能は無効です”，Drive=0。
- `20261103-204931-fx30-appfw-burst-fixed-select`：换为 item2 仍受相同 validity 约束，Drive=0。
- `20261103-211613-fx30-appfw-inh-trace`：启动时 value=1 被写 status=1；最初 `__builtin_return_address` 记录的是观察 trampoline 地址，不能当原调用者，后续传入原 LR/FP 纠正。
- console 的 `UI_LOG` 和最终诊断会重复收录同一启动日志。相同写入重复出现不能证明切 still 时再次执行了产品排除；该早期推断已撤回。
- `20261103-212252-fx30-inh-grandcaller`：真实 LR/FP 将路径定位到 `0x27022a0` 产品能力循环。一次地址转写把 `0x2702344` 写成 `0x2752344`，错误反编译结果未用于补丁；已按原始指令纠正。
- `20261103-221133-fx30-appfw-burst-roundtrip`：第二次打开列表后 UP 释放邮箱未消费，工具返回 1；无原固件异常记录，不能标为往返通过。
- `20261103-221441-fx30-appfw-burst-roundtrip-diagnostic`：有界等待并保存最终诊断后，记录到 Drive=0→1→0→1；末尾 MENU 释放仍未消费，原 AppFw 线程等待 `vpool_alloc`，原失败保留。不能仅因观察到该等待就宣称已经证明具体泄漏点。随后去掉 still 桥在每次 MENU 重复提交相同强制模式事务的行为。
- `20261103-221827-fx30-appfw-two-byte-roundtrip`：最终两字节 ELF 和只执行一次的 still 事务下，再次记录 Drive=0→1→0→1；第二轮连拍后的 MENU 释放未消费，AppFw 仍等待 `vpool_alloc`，返回 1。这个结果否定“只去掉重复 still 事务即可解决阻塞”的假设。扩展多轮稳定性保持未通过，不能把前半段功能成功覆盖整个运行的失败。

## 复现与内容判据

先按主 README 准备自己持有的 FX30 6.01 官方资产。从本仓库根目录执行：

```bash
bash tools/build-ui.sh
FX30_APPFW_BURST=1 python3 tools/stage-ui.py
python3 tools/run-ui.py --appfw-burst --seconds 25 --hold-ms 300 \
  --key ENTER --key MENU --key LEFT --key DOWN --key RIGHT \
  --key LEFT --key DOWN --key DOWN --key DOWN --key DOWN \
  --key RIGHT --key ENTER --key DOWN --key ENTER --key MENU \
  --name fx30-appfw-product-select
```

日语原厂界面的导航为：取消首设提示→MENU→拍摄分类→ドライブモード→打开原候选列表→DOWN 高亮連続撮影→ENTER→MENU 返回拍摄页。命令从默认种子状态开始，焦点不同则应按截图核对，不能只以工具退出码判成功。

单独生成派生库和审计清单：

```bash
python3 tools/patch-appfw-burst.py \
  --input runtime/analysis/ui-originals/appFw.so \
  --output runtime/analysis/appfw-burst/appFw.so \
  --manifest runtime/analysis/appfw-burst/manifest.json --force
```

恢复默认 profile 时执行不带环境开关的 `python3 tools/stage-ui.py`，随后不带 `--appfw-burst` 运行。原件 SHA 必须保持 `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`。

要复现已通过的完整单轮往返，在上面菜单选择命令的 `--key MENU` 后继续追加 `--key MENU --key ENTER --key UP --key ENTER --key MENU`，名称可用 `--name fx30-appfw-two-byte-single-roundtrip`。最终 20 个按键对应 40 个按下/释放事件；`after-18.png` 是“1枚撮影”菜单，`after-19.png` 是返回单张的拍摄页。

原固件验收时：Python 回归 **23 passed**，音频/Pin/DMM/GPE/OSD/Drive Mode **6 项 ASan/UBSan 自检通过**；guest 注入库最大依赖 `GLIBC_2.17`。

发布前复核修正了 host `run-ui.py` 的退出判定：最后一次按键后新出现的固件异常，以及收尾诊断超时/非零返回，都会使工具返回 1；最终截图与已有日志继续保留。新增 6 个无需启动 QEMU 的运行器用例，覆盖正常成功、两种晚期异常、诊断超时、诊断错误返回与邮箱未消费；发布前 Python 回归为 **29 passed**。此修正未改变 guest 源码或派生 `appFw.so`，没有把 host 测试替代原固件验收。

验收需同时检查列表/确认后菜单/拍摄页截图、原加锁 getter、profile 身份和未出现强制 setter/清除诊断的日志。静态补丁 manifest 的 `selectable_verified=false` 表示工具自身不执行 VM；实际动态验收独立记录，不能因为生成了补丁就自动设为 true。
