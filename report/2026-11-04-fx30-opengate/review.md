# 深入代码Review：CP实验与Open Gate剩余工作

2026-11-04。**当前8字节CP实验存在一个已复现的后继选模缺陷，修复前不应接入完整CP运行。** 另确认输入结果回传、发送失败回复所有权、未接入CMOS模块的尺寸边界与checksum共4项代码问题；并找到此前清单未具体列出的MPR writer尺寸／格式／level转换。

本次变更做了什么：派生CP在一个mapper分支查询并返回5002，局部原Thumb执行证明该结果及descriptor写入。此次review从mapper继续追原caller、后处理和下游，同时检查输入、CMOS、消息、编码及存储代码。按本机单owner、单个隔离VM的预期使用审查，没有以多用户服务器规模制造额外问题。

本轮**未修改被审程序或原固件、未启动VM、未重复198项完整测试或guest构建**。只做定向原指令执行、原C模块的host复现和短窗口原字节核对。九个被审源文件摘要及反例结果见[review-evidence.json](review-evidence.json)，摘要`7b5aaf75f351e29c5b4a62d7dbbd86151cd0315db2002efa713fb62f7074d1a1`。上一轮198项通过是已有局部覆盖的历史结果，不包括本轮新发现的完整后处理场景。

**发布范围：**本次仅发布review报告、脱敏证据及索引，不包含CP实验实现、候选镜像或私有固件。未发布工具以本地仓库相对路径和证据摘要定位；已发布运行时代码可直接从下列链接核对。报告中的CP反例属于本地审查快照，不代表当前公开checkout已经集成该实验。

## 必须先修

### R1 · P1：kind23后处理把5002改成原模式表不存在的5004

**代码／证据：**本地未发布快照的`tools/patch-cp-opengate.py:19`、`runtime/analysis/test_fx30_cp_cpu.py:219`及`report/2026-11-04-fx30-opengate/verify-cp.py:39`。补丁在CP VA`0x46bd64`／raw`0x363d64`将`4ff408614ff40866`改为`45f2020145f20206`，同时将查询r1与返回r6的0880改为5002。原CP的`0x46b466`调用mapper后，`0x46b46a`跳到`0x46b5f6`，再于`0x46b5fa`调用`0xa7be90`；该后处理在`0xa7bf08`将5002映射到5004。

**触发与问题：** kind23、`p_params+0x3e8==2`，四个mapper输入为`(1,2,0,0)`。原件mapper返回0880，派生件返回5002；当前验证器直接把返回值交给下一次局部staging，跳过这段真实后处理。主线已在Unicorn执行**原后处理指令**并用**原lookup指令**验证：

| 镜像 | mapper结果 | `a7be90(1,mode)` | 原最终lookup |
|---|---|---|---|
| 原件 | 0880 | 0880 | index4 |
| 派生件 | 5002 | **5004** | **0xff，不存在** |

这不是仅缺少成片验收，而是确定输入条件下产生不支持mode。`a0=1`实际对应哪种UI／运行状态尚未闭合，**不据此声称普通MENU一定触发或相机会死机**。已测原31项表没有5004，不能用为它添加虚构宽高的方式掩盖问题。

**最小处理：**限制实验入口，使这一路保留原模式，或在所有原转换完成后重新执行原能力检查并明确回退／拒绝。不能全局删除`a7be90`。正式Open Gate profile还应在回退为16:9时明确失败，不能只以“最终mode合法”当3:2成立。

**必须增加的测试：** kind23的mapper→原后处理→最终lookup，正反两类`a0`及旧模式往返。完整选模、driver record和输出profile须属于同一请求。原局部`cp_patch_cpu_verified=true`不扩展为这条后继链已通过。

**若跳过：**后续真实CP可能拒绝选模或进入其它错误／回退路径，不能按5002建立完整读出。

### R2 · P2：桥已经拒绝输入，runner仍可能以成功结束

**代码：** [run-ui.py:18](../../tools/run-ui.py#L18)、[run-ui.py:73](../../tools/run-ui.py#L73)、[fx30-input.c:175](../../guest/ui/fx30-input.c#L175)、[consume_request:249](../../guest/ui/fx30-input.c#L249)。默认stage没有启用capture probe；runner却允许`SHUTTER/SHUTTER_HALF`。

**触发与问题：** 默认staging发送`a7 1`。原桥先unlink邮箱，再调用submit；submit返回`-EINVAL`，结果只写日志。runner仅检查邮箱消失，未检查这次桥结果，因此只要其它诊断成功就可能退出0。这比“callback返回不等于UI接受”更早：callback根本没有被调用。

主线直接编译包含原`fx30-input.c`的host探针，实际输出：

```text
FX30_INPUT_REQUEST raw=0xa7 status=1 result=-22
consume_result=1 mailbox_removed=1 app_callback_calls=0
```

`-EAGAIN/-EEXIST`及格式拒绝同样没有关联的host结果。这是已有输入工具问题，不是8字节CP修改引入。

**最小处理：**给请求加唯一关联ID，回传bridge结果，runner对非零结果失败；capture probe的启用状态进入staging清单并由runner核对。receipt只证明桥调用结果，不能当录像序列或业务完成。

**测试与后果：** 用默认capture键拒绝、无callback、重复注册、格式错误及成功导航覆盖；跳过会把未提交的快门／未来REC测试误记为入口已执行。

### R3 · P2：release-inhibit回复发送失败会丢失回复块所有权

**代码：** [cp_release_service:4675](../../guest/ui/menu-observe.c#L4675)分配12B回复，[4685](../../guest/ui/menu-observe.c#L4685)发送，[4691](../../guest/ui/menu-observe.c#L4691)失败后仅日志并返回。调用方`4992`只拿错误码，拿不到reply指针。相邻HDMI服务在[4918](../../guest/ui/menu-observe.c#L4918)对同类发送失败明确释放。

**触发与问题：**回复队列失效或`real_send_msg()`失败。已分配reply未投递，又没有free或保存owner；重复失败会逐次占用消息池。原请求仍由原caller持有，不应为补这个泄漏擅自释放request。

**最小处理：**发送失败按原allocation owner释放本方reply；若释放失败，保留指针、owner和最初send错误，不能丢失所有权。可沿用现有回复lease／失败释放方式。

**测试与后果：**注入发送失败，验证本方reply只释放一次、原request不释放、错误原样返回；再测free失败保全。跳过会在错误恢复时消耗消息池。**本review没有证据把它归因为已记录的长时vpool_alloc阻塞。**

## 接CMOS前修复

### R4 · P1（当前未接入）：尺寸溢出被接受为零字节帧

**代码：** [row_stride:27](../../guest/ui/device-models/cmos-source.c#L27)、[init:37](../../guest/ui/device-models/cmos-source.c#L37)、[frame_bytes:58](../../guest/ui/device-models/cmos-source.c#L58)、[fill:84](../../guest/ui/device-models/cmos-source.c#L84)。

**触发与问题：**隐式stride的`width*bpp`先以32位计算，再用于64位total；init只在显式stride非零时校验minimum。另一个边界是只拒绝`total>2^32`，等于2^32仍可通过，随后frame_bytes再次32位回绕。

主线对**原C实现**直接调用，仅查询尺寸、刻意不执行危险fill：

| width／height／bpp | init返回 | frame_bytes返回值／输出 |
|---|---:|---|
| 2147483648／1／2 | 0 | 0／**0B** |
| 65536／65536／1 | 0 | 0／**0B** |

第一例中fill的capacity检查也会看到total0，但像素循环仍按原width写入，接入后可能越界；第二例至少导致分配长度错误。`fill`用int返回字节数，也要求上限与返回类型一致。

**最小处理：**先以64位算row bytes与total，检查可表示范围后再缩窄；按当前int返回契约将总帧长限制为`INT_MAX`以内，拒绝零长／溢出。不要只改`>`为`>=`，那不能修复前面的行宽回绕。

**测试与后果：**正常3096×2064、显式padding、巨大width、恰好4GiB、超过int上限与短capacity。当前模块未编入observer，**不作为现有菜单VM故障原因**；不能原样接入新的frame producer。

### R5 · P2（当前未接入）：第1帧起producer与probe的checksum不同

**代码：** [fill:107](../../guest/ui/device-models/cmos-source.c#L107)清头16B后先写frame index，再在[111](../../guest/ui/device-models/cmos-source.c#L111)计算FNV；[probe:145](../../guest/ui/device-models/cmos-source.c#L145)却把头16B全部当零。

**触发与问题：**8×2 RGB888，stride24。主线编译原C模块，在真实内存上调用fill/probe：

| frame index | stored checksum | probe checksum | 一致 |
|---:|---|---|---|
| 0 | `07caec58072f05a2` | `07caec58072f05a2` | 是 |
| 1 | `6acbadaa45f606d3` | `950e167cd0b73e5e` | 否 |
| 2 | `6649a65819feb88f` | `baaf86fb779c952d` | 否 |

**最小处理：**统一哈希输入域；保留producer现有行为时，probe保留原前8B frame index，只把checksum字段8..15置零，并同步修注释。保护frame index比无意忽略它更符合身份验收。

**测试与后果：**覆盖非零连续帧、frame index损坏、像素损坏及checksum损坏，消费者必须实际比对。跳过会令帧身份／内容校验从第1帧起不一致；该模块同样尚未接入当前VM。

## 还需要实现的主链，不计作上述代码bug

### A · 绑定原调用条件、AP／CP比例和独立运行profile

当前mapper四个输入不是已恢复的UI参数：`a1/a2/a3`来自`p_params+0x3f4/+0x424/+0x468`，`a0`来自上层caller栈。**先闭合a0 caller**，它直接控制R1；其次还原决定进入补丁分支的`+0x3f4` producer。

AP model146=0的3:2仍会在`appFw+0x2e42094`进入`0x2e420a8`断言。CP的PID4000 receiver又只对size8/9复制wire aspect，其他size写固定值。因此要同批定义model→serializer确定字节→CP状态→最终mode，而不是只跳AP断言。旧模式返回时须恢复原行为。

[stage-ui.py](../../tools/stage-ui.py)当前没有Open Gate或CP执行profile；QEMU只启动AP、没有raw CP运行链。新profile必须绑定实际消费者或明确的软件counterpart、所用CP身份、参数与内存，验证真正收到请求。原REC数字ABI仍需独立定位；原callback返回或8055001f接收线程存在，不是movie start已消费。

### B · 完整驱动记录、两组时序与最终提交

原`0x46c268`复制的不止mode：`[sl+0]→EE+0x4b8`，还从`sl+0xfc`复制**0x160B**到`EE+0x4bc`，以及`sl+0x10c→EE+0x1074`。应经原`0x8e587a→vtable+0x24→0x8e8d98`取对应完整记录，核宽高3096/2064、采样2/1和限制，而不是仅检查mode/index。没有证据证明现有记录必然stale，本项是未覆盖的检查。

原0880与5002在两个timing bank的**总周期恰好相同、行参数不同**：

| bank | 0880：L／V | 5002：L／V | L×V |
|---|---|---|---|
| 0 | `3575/756`／3528 | `5005/1104`／3680 | `50050/3` |
| 1 | `2000/423`／4230 | `625/138`／4416 | `20000` |

因此只核总周期会掩盖旧行周期／曝光行数。应经原bank选择和记录构造验证曝光限制`+0xe4/+0xc6/+0xc2`及切模往返；物理单位和bank与制式的对应仍未证明，不据此宣布FPS。

现在的154次写／25项变化发生在mode staging。原提交前还由`0x353b58/0x8e7e00/0x8e7efc`覆盖，再送261＋4项表。必须核对**最终**有序命令及packet、保留定时器前置失败，之后才谈连续full-FOV帧。SetRead本来接受5002，不需要为它清guard。

### C · MPR新组合不止一张表，writer还有独立默认尺寸

这是本轮新增的重要消费者定位。原`GetVideoParamComb@0xc9e84`是硬编码分类，不扫描组合表；13是`CheckMovieRecParam`两处明确拒绝的sentinel。各codec／resolution／aspect／color／depth／chroma getter又各自限制≤12，新条目不能仅追加24B。保留13非法语义，为新ID逐个接生产者与查询；原表后已有非零数据，搬表及消费者要一起处理。

**独立writer私有helper `libmpr+0x115fec`**由`0x11d928/0x11fde8`调用。对新索引>12，原指令会：

- `0x11602c/30→0x116084`：写默认格式码3，原HEVC分支为5；
- `ConvertVPCToLevel@0x115e78`经`0x115e7c→0x115fe8`直接返回，**不写level输出**；
- `0x116274/27c→0x1164d0`：宽高默认写**1920×1080**，不从新组合几何取值。

主线已独立解码这些原分支。故即使EncOpen／CreateCh显示3:2，writer仍可能填旧格式和尺寸。这里尚未生成实际错误MP4，不把静态默认分支写成已观察文件故障。

必须同步writer格式、色彩／bitdepth、level、尺寸、MediaProfile aspect映射和`GetMetaStrFromVideoParamComb@0x181094`默认名称分支。验收直接比较writer输出，最后用原MPR信息与独立解码读回核对。

### D · 真实输入布局、codec tuple与资源分配

3096不能原样作为所有YC输入canvas：FX30 format5要求32对齐→3104，行字节7760；format13要求64对齐→3136，行字节3920。visible／target仍为3096×2064，offset、plane、stride、SPS裁边要一起定义。`area×15/8`的host packed420算式不能替代这些ASIC布局。

新CreateCh row须满足format/rate/scan/quality/chroma/bitlen/geometry/input-rate/usecase的精确匹配；原689上限、config ID关联、316配置sentinel及二级config三份尺寸`+4/+6、+0x34/+0x38、+0x8a/+0x8c`都要同步。RC／level／DPB／VUI／SPS必须核实，`config+0x4c`不能猜成stride。

资源使用现场explicit input rate与coding-rate转换值的较大者，不能只看输出fps。先核原类2的真实CD/LD/Multi/ES地址、容量及owner，再判断要不要改DMM；不要先扩池。现有FX30 DMM服务只允许显示／声音unit，不能直接拿它承接视频帧。

### E · 真正帧、编码、原文件与可留存虚拟卡

CMOS源目前未编入／调用；修R4/R5后还需generation、有效backing、lease、背压及实际encoder消费。A7C2参考adapter明确限制1920×1080、AVC1/H.264并固定30/1；要接3:2／HEVC／29.97，须一起修改ABI、编码、参数集、ES/PI及时间戳，不能只放宽尺寸上限。

原ES/PI消费者推进read之前不可回收buffer。原Stop／Drain／Close、mux与Fsys flush完成后才能导出卡，并保留短写／错误／CANCEL与owner释放；现有普通Fsys_Write只记录失败／短写，没有Close完成观察，不能从无日志推断没有写入。

当前每session从模板复制`/image_mmca`，runner退出直接QMP quit，不会持久化录制文件。已有`sd-window-export.c`可复用，但FX30未构建exporter，也没保留其0x41e600000／4MiB窗口；不能只补一条调用。flush含self-SIGSTOP，需同时接CANCEL／CONT恢复及导出生命周期。最终必须从原虚拟卡读回并独立解码。

## 建议下一批顺序与验收

1. 集中修R1～R5，给输入结果、失败owner、CMOS非零帧／尺寸边界补最小回归；R1先覆盖真实后处理再扩大CP场景。
2. 固定原REC和四个CP实参来源，建立带资产／内存身份的独立profile；把一次普通原录像的帧、ES/PI、原文件、Stop/flush/导卡链接通。
3. 只选一个3096×2064的3:2目标，帧率服从已验证读出契约；同批接AP/CP gate、完整driver/timing、MPR新ID／writer、codec和canvas，不先扩6K／多画质／S&Q。
4. 集中构建及一轮原固件综合验收，逐阶段比较同一请求的model、wire、最终mode、driver record、ISP、EncOpen、CreateCh、writer、文件；验证切回普通模式与失败/CANCEL。未消费阶段保持false。

**Verdict：先修R1、R2、R3；R4、R5必须在启用CMOS前修复。当前CP实验不能作为完整CP/Open Gate方案交付。** 没有发现需要额外抽象、迁移框架或增加依赖的理由。

未检查：真实CP RTOS／完整caller现场、硬件寄存器语义、物理传感器、持续full-FOV、原编码成片及真机加载／认证。未为这些未知给出“已支持”或“物理不可能”的结论。
