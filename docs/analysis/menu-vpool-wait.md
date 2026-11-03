# FX30 菜单长时往返的 vpool_alloc 等待调查

现有文本确认长时菜单操作后 AppFw 等待 `vpool_alloc`、MENU 释放邮箱仍存在，**尚不能证明消息泄漏、池耗尽或无限事件洪泛**。可把后续调查缩小到 AppFw 的 `0x80920901` 同步调用、无人接收的 `0x92a208fc` 异步消息，以及高次数 backup 同步请求。已定位一处虚拟服务发送失败后缺少 reply 释放的源码分支，但本次该服务全部记录成功，不能把它当成当前阻塞根因。主线的短单 cycle 功能验收与长时稳定性应分别交付。

调查范围与授权

用户授权本次有界只读调查；唯一新增内容是本报告。未启动 VM、未改运行源码、未改池大小、未读二进制，也未派发其他代理。仅复核以下现有文本：

- 本地 `runtime/analysis/menu-runs/20261103-221827-fx30-appfw-two-byte-roundtrip/ui-log.txt`：81,794 行，7,469,917 字节。
- 同一本地目录的 `console.log`：189,858 行，17,564,405 字节。
- [menu-observe.c](../../guest/ui/menu-observe.c)：OSAL 包装、相关虚拟消息服务及事件注入路径；未展开外部模块实现。

原始大日志仅保留在研究工作区，不随 GitHub 分发。本文提供精确摘录、行号和 SHA-256，公开的运行状态另见[验收摘要](../../report/2026-11-03-fx30-native-burst-menu/evidence.json)。

主线提供的背景是两字节 AppFw 补丁已实现 Drive `0→1→0→1`；25 个导航键计划在第 24 个 MENU 释放时停止。v3 相似时长停止、重复 still 改为一次仍停止，属于主线提供的跨运行信息。

主线另提供 v4 单轮验收结果：`20261103-222118-fx30-appfw-two-byte-single-roundtrip` 的 40 个事件全部消费，Drive `0→1→0`，收尾 AppFw 的等待点为 `osal_rcv_msg_tmo`；扩展多轮仍失败。本次未额外读取 v3 或该单轮 v4 归档，这些结果准确标为主线提供，不冒充本调查的独立复测。单轮功能通过与长时阻塞待证可以同时成立，不阻塞主线交付。

现有证据

以下行号对应上述归档文本。`ui-log.txt` 是 guest 执行 `cat /tmp/menu-load.log; cat /tmp/im.log; cat /tmp/ramfb.log` 等命令的终端捕获（L1–14），夹有实时 `OBS` 输出；`console.log` 还包含原先实时输出与这些文件的读回。两份文件不能相加计数，读回排列也不能直接当跨文件时间线。下表中的次数只数 `ui-log.txt` 内以指定原始标签开头的记录；串口拆行/交错会造成不完整记录，这些次数不等于成功分配数、唯一事务数或真实发送速率。

| Evidence | 位置 | 内容与能支持的结论 |
| --- | --- | --- |
| E1：输入停顿 | console L106858–106915、L106926–107758；ui L81584–81585 | 最后 MENU press 的邮箱消失检查返回 0；MENU release 同类检查返回 1，最终读回邮箱内容 `1ab 0`。这证明释放请求仍待处理，不证明 press 已由 AppFw 消费或其 callback 已返回。console L106867–106868 另见 tid439 投递 32 字节 MENU ON 消息的入口记录。 |
| E2：线程快照 | ui L81650、L81665、L81774；console L189712、L189727、L189836 | `/proc/236/task/309 gps_main_thread`、tid326 `AppFw`、tid434 `BackupProxy` 均为 `vpool_alloc`。只证明采样时等待在该内核函数；没有池 ID、空闲块或调用栈，不能证明三者等待同一池。快照未证明 FX30 输入 worker 也在该等待点。 |
| E3：最后的 AppFw 消费窗口 | ui L79112–79120 | tid326 从 `0x5503e0` 成功收到 `code=0x70ec`、32 字节消息；随后最后一条该线程的原始调用记录是 `SND_SYNC_OTHER ... dest=0x80920901 ... bytes=20 ... caller=0x7f65123464`。它是调用入口，未记录该同步调用返回；不能断言 wchan 对应的就是这一次调用内部。 |
| E4：无接收端的重复发送 | ui L11290 起至 L79070；console L905 起至 L106787 | 原始 `SND_MSG_OTHER ... dest=0x92a208fc` 有 1,881 条，全部 tid326、96 字节；主要调用点 `0x7f65123be8`。console 有 1,890 条内核 `No snd_msg registered. Skip snd to 0x8fc`。数量接近但不是逐消息配对证据；内核丢弃路径是否释放块，本文本未给出。 |
| E5：backup 重复调用 | ui L63 起至 L79057 | 原始 `SND_SYNC_OTHER ... dest=0x3e014d` 有 16,806 条、112 字节；其中 tid434 为 8,778 条、tid364 为 6,671 条、tid326 为 292 条、tid309 为 168 条。证明高次数后台调用存在；没有每次返回码与释放记录，不能证明重试永久持续或每次都留下块。 |
| E6：虚拟订阅失败 | ui L228 起至 L77335 | `SUBSCRIPTION_UNHANDLED` 有 359 条；典型内容 `alloc_failed=-1024 source=0xa5a5a5a5; message left for the original path`。指向无效 source/原始发送回退，不能把失败分配算为活块。未找到 `SUBSCRIPTION_EVENT` 或 `SUBSCRIPTION_REPLY` 成功记录。 |
| E7：启动阶段队列释放错误 | console L10551、L12512 | 原样为 `free_dynamic_msgq_id: QID[81cf61c7] M=1 C=0 S=0 A=1` 与 `QID[1cfe13f] M=0 C=0 S=0 A=1`；内核时间分别约 223.49 与 244.83 秒。确有队列释放错误可追踪，但本次不解释未核对的字段语义，也不把两次早期错误外推成持续泄漏。 |
| E8：still 已受限、guest 无所查崩溃签名 | ui L81129–81131、L81185/81191/81209/81215；console 全文检索 | 一次 `FX30_STILL_REQUEST_CALL`/RETURNED，之后四次 `already-still` 跳过；有 48 条 `FX30_INPUT_CALLBACK_RETURNED` 和 48 条 `FX30_INPUT_REQUEST`。未找到 `Kernel panic`、`Oops:`、`BUG:`、`segfault`、`Unable to handle` 或 `Out of memory`。这支持“未见这些异常”，不保证 guest 所有内部状态正常。 |

E4 的时间分布也不支持“该路消息速率无限增长”：按 console 内核时间、从 200 秒到 2800 秒的完整 100 秒窗口，`Skip snd to 0x8fc` 每窗 62–78 条，最后几个窗口约 70 条。它更像持续周期负载；若没有正确归还资源，周期负载仍可能累积耗尽池，因此不能排除它。

源码核对与候选原因

| Finding / 状态 | 证据与源码位置 | 判断及下一条判据 |
| --- | --- | --- |
| F1：原始分配等待缺少所有权证据；高置信、原因待证 | E2/E3；`menu-observe.c` L637–642、L4474–4556、L4573–4630 | 默认 `osal_valloc_msg_wait` 直接转发 `real_allocate_msg`，默认 free 转发 `real_free_msg`；虚拟服务还直接调用 real 函数，不能仅在外层 wrapper 数调用就覆盖全部分配/释放。需在真实分配/释放边界和内核池层建立块地址账本。 |
| F2：无接收端路径是优先调查对象；现象高置信、泄漏待证 | E4；L259–310、L4954–4962、L5175–5210 | 源注释明确记载 guest 的“无 receiver 仍返回成功”问题；诚实路由只按显式列表拒绝。`0x92a208fc` 在本文件没有专用服务，通用路径经 `gui_model_service_send` 判定后可能转发真实 OSAL。日志实证它到达内核的无接收端路径。需验证失败/跳过分支是否消费并释放 request；仅凭返回成功或错误文本都不能认定资源已经归还。未展开 GUI 外部服务实现。 |
| F3：backup 重试或共有池压力；中置信候选 | E2/E5；L4506–4536、L4226–4255 | backup 的 malloc 替代与 inline 成功回复均由 `if (0 && ...)` 禁用；当前默认走真实同步路径。源码注释还记录过无 CP backup 时的历史高次数重试，但它是历史说明。应采样当前 `0x3e014d` 的分配/同步返回/free，先确认是失败重试、正常大量调用还是请求留存；还要证明与 tid326 等待同池。 |
| F4：现有注入点未显示可定位的无限自激循环；中置信、限本文件 | E6/E8；L2758–2791、L4338–4370、L5170–5173 | legacy live-key 是 pending 单条交接；receive 注入每次取走 pending 后只分配一条消息；sequence 注入按队列去重、最多 16 个；BB ready 先清 pending 再触发。各处不能由代码直接推出无限递归。归档未找到 `SEQ_EVENT`、`BB_OUTPUT_READY`、`PIPELINE_VREPLY` 的运行记录。FX30 当前邮箱是 `/tmp/fx30-key.request`，而本文件 legacy worker 使用 `/tmp/menu-key.request`，不得混认；FX30 worker 本体未在本次范围内读取。 |
| F5：发现一个发送失败时缺少释放的静态分支；源码高置信、本次因果不成立 | `cp_release_service` L4645–4676；E8 所属归档中的该服务记录 | 成功分配 reply 后调用 `real_send_msg(source, reply)`；非零时仅记 `CP_RELEASE_SERVICE_FAILED` 并返回，未像同文件多数服务一样调用 `real_free_msg(source, reply)`。按同文件失败发送仍由调用者持有消息的惯例，这是可定位的错误分支缺口；本次 9 条 `CP_RELEASE_SERVICE` 均 `result=0`，且无 FAILED，因此不能用它解释当前停顿。本次未修改。 |
| F6：旧借池映射存在容量边界，但当前运行未见命中；低优先级待证 | L101、L4538–4552、L4617–4621、L5126–5151 | lens/updater 借 `0x8f013a` 的映射只有 8 槽；满时只记录 `free will passthrough`。须确认满表时块是否最终归还到正确池。当前归档未找到 `LENS_POOL_ALLOC`；有 `map full; leak` 注释的 backup malloc 分支是禁用代码，不能当本次泄漏证据。 |

所有 Finding 均为 `severity=n/a_re`，这里记录功能阻塞与调查置信度，不定性为安全漏洞。外部 `native_*` / `full_*` 回复释放函数、原始 OSAL 的队列回调自动释放语义、kernel 跳过发送后的块归属，均没有在本次范围内证明；不能因为一个成功发送服务没有就地 free 就直接判泄漏。

建议精确采样点

建议下一次运行时只加一次定向采样，不增大池、不加伪成功，也不逐个服务反复启动。按以下优先级收集，使用有界环形记录或宿主侧输出，避免观测日志本身经 OSAL/ulog 分配而扰动池。

1. **先确定正在等哪个池。** 对 pid236 的 tid326、tid309、tid434，以及通过 `FX30_INPUT_WORKER_START` 关联到的真实输入 worker，保存同一时间的 `wchan`、`stack`、任务状态和完整用户栈/寄存器；在内核 `vpool_alloc` 的等待入口采样池地址/ID、块尺寸、空闲/总数及等待条件。不要从线程名或 `vpool_alloc` 字符串猜共享池。
2. **覆盖真实分配与释放。** 在 `real_allocate_msg` 对应实现的入口/成功返回、真实 free 的入口/返回记录单调序号、tid、请求 SID、实际池 ID、块地址、尺寸、count、返回码、调用者模块与偏移。池层再核对 free 回收与等待者唤醒。给同地址的重复使用区分代次；尚未返回的分配请求不计为成功分配。
3. **定向追 `0x92a208fc` 的 96 字节 request。** 保存 AppFw 调用者 `0x7f65123be8` 的模块归属/偏移；在 send 入口、返回、内核 `No snd_msg registered` 分支和最终 free 处关联同一块。该路需要的是“跳过发送后谁归还 request”的证据，而不是再确认一次缺 receiver。运行地址仅适用于本归档，下一次必须按模块偏移重新定位。
4. **定向追 backup 与最后同步请求。** 对 `0x3e014d`/112 字节、`0x80920901`/20 字节记录 valloc→sync enter→sync return→free 的完整链。backup 记录命令与真实返回码，区分相同请求重试及不同请求；对后者重点检查归档 caller `0x7f65123464` 之后的阻塞栈。调用者地址不能跨 ASLR 直接复用。
5. **同时追输入积压，而非用邮箱移除代替消费。** `/tmp/fx30-key.request` 检出、unlink 前后、原 callback 入口/返回、`0x5503e0` 的 send 成功、receive 成功、原消息 free 成功分别打同一请求关联号；记录 down/up、tid、块地址与队列深度。对已知 `0x70ec`/32 字节和 `reply_code=0x15`/28 字节周期消息按类型统计生产/消费/释放差额。只在 AppFw 停止后看到后台继续发消息，只能证明后果性积压，尚不能证明最初原因。
6. **保留队列释放失败和已知错误分支。** 采样 E7 两类动态队列的创建、消息入队/出队、块 free 与销毁结果；仅在 `cp_release_service` 实际出现非零发送返回时检查 F5，避免用未触发的缺口代替当前根因。

判定方式：成功分配后既不在队列、也不属于任何处理中的事务、且长期没有归还的块，才构成可核对的泄漏证据；队列深度随时间增加而消费者先停，应优先查首个消费停顿；池有空闲块却持续等待，应查池/尺寸选择、锁和唤醒语义。需要对照同样启动条件下的空闲停留与固定短菜单往返，才能区分按时间累积和按操作次数累积。

Evidence → Finding → Path

P1（`path_type=callflow`）：FX30 邮箱请求 → 原输入 callback → OSAL `0x5503e0` 队列 → AppFw 接收 → 原业务同步/异步消息 → 实际池分配、队列消费及归还。E1/E3 确认了输入停顿和最后接收窗口，E2 只定位池等待函数；F1–F3 指定下一次资源账本与调用栈采样位置。E4/E5 是候选生产来源，未闭合“成功分配→最终归还”的证据链。

调查时间线：先按用户要求建立本报告，明确 wchan 不等于泄漏；随后复核归档等待快照、输入失败返回和原始日志读回边界；再核对限定源码的 real OSAL 转发、虚拟回复与事件门控；最后给出上述候选与采样点。未执行动态验证。一次初版文本聚合遇到串口交错导致缺失 `dest=` 字段而返回 1，后续聚合显式跳过不完整字段并完成；所有归档保持原样。

只读复核方法

从 `final/fx30-qemu/` 执行，下面命令只复核证据，不启动运行环境：

```bash
rg -n 'vpool_alloc|FX30_PENDING_INPUT|FX30_STILL_REQUEST_(CALL|SKIPPED)' runtime/analysis/menu-runs/20261103-221827-fx30-appfw-two-byte-roundtrip/ui-log.txt
rg -n 'Skip snd to 0x8fc|free_dynamic_msgq_id|FX30_DONE_(1079f69f2dc2f986|336503a71f428dd8)' runtime/analysis/menu-runs/20261103-221827-fx30-appfw-two-byte-roundtrip/console.log
rg -n 'cp_release_service|CP_RELEASE_SERVICE_FAILED|osal_valloc_msg_wait|osal_free_msg|0x92a208fc|if \(0 && id == 0x003e014d' guest/ui/menu-observe.c
sha256sum runtime/analysis/menu-runs/20261103-221827-fx30-appfw-two-byte-roundtrip/ui-log.txt runtime/analysis/menu-runs/20261103-221827-fx30-appfw-two-byte-roundtrip/console.log guest/ui/menu-observe.c
```

| source_ref | SHA-256 |
| --- | --- |
| E1–E8 / `ui-log.txt` | `e257f46428fc3f464fb2586b8b279738beae38db658effa65fd4b503b3891215` |
| E1–E8 / `console.log` | `ec089d40e068d3acdf8df19dc12799b836f9d39bef19782414732542aadf5028` |
| F1–F6 / `menu-observe.c` | `22e59d88deefba4ed50da5df87da68c1112fdd0bb83394461fa1ee3a552fce5a` |

本次仅完成现有文本复核，未新增运行测试。主线提供的 v4 单轮 40 event、Drive `0→1→0` 验收已通过；扩展多轮阻塞继续标记为未解决，根因待证。本调查不阻塞该功能交付；单轮菜单成功不等同于长时稳定，也不等同于拍照/录像链完成。
