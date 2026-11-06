# FX30 open gate：AP aspect 与 imager frame size 契约

**原 AP 能表达 movie 3:2，但原 movie→CP serializer 明确拒绝该值。** `setting_aspect_ratio` 与 `movie_image_aspect` 是独立模型；只开放 still aspect 菜单不会接通 movie。原 `movie_image_aspect` 初始化为 16:9；把它改成 3:2 后，原 `PID_SET_MOVIE_FORMAT` 会在 `infra_wrapper_imaging.cpp:0x2246` 断言。原 `PID_SET_IMAGER_FRAME_SIZE`／对应通知只有 FULL/APSC 两值，没有任意宽高、rect 或 native sensor mode 字段。

本轮交付 [fx30_opengate_ap_probe.py](../../tools/fx30_opengate_ap_probe.py) 和 [test_fx30_opengate_ap_probe.py](../../runtime/analysis/test_fx30_opengate_ap_probe.py)。只读证据工具核对原件摘要、raw/活动 RELATIVE、模型、枚举、原指令与实际分支目标；**3 项宿主测试通过**。这些结果不证明连续 CMOS 帧、编码或成片，`native_cmos_mode_verified=false`、`capture_verified=false`。

## 1. 范围、原件与首轮未知的处理

日期：2026-11-04；`flavor=null`。授权范围见 [scope.md](../../report/2026-11-04-fx30-opengate/scope.md)。本 worker 只做原 AP／MPR 的离线静态分析及证据工具：不接真机，不启动或操作 VM，不改原固件、生产源码、HEVC 工具，不提交。后续依主线分工聚焦 **setting aspect 的 movie 行为、movie aspect→CP 参数与 imager 通知契约**。EncOpen、编码输出 size/rect 由主线调查；传感器原模式见 [opengate-sensor-binary.md](opengate-sensor-binary.md)，编码链见 [opengate-codec-binary.md](opengate-codec-binary.md)。`capture6k` 不预设具体像素尺寸。

本文在前 15 轮内先落“已证／未知”：当时仅确认四项 aspect 菜单、FULL/APSC 名称和函数字符串的实际代码引用；movie 固定值、CP 字段与通知写回尚未知。以下结论由后续原指令、表项和调用链补齐；没有把首轮猜测提升为证据。

| 原件，相对项目根 | 字节数 | SHA-256 |
|---|---:|---|
| `scratch/fx30-qemu-work/usr/lib/appFw.so` | 79,032,104 | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| `scratch/fx30-qemu-work/usr/lib/libmpr.so` | 3,517,008 | `2ba4e927c2f9eef19802c46adbce8de3902536af300a9827b22356658924e9ce` |

地址均为原 ELF VA／`appFw+offset`。appFw RX VA=file offset，RW 文件偏移为 VA−`0x10000`；BSS 没有文件内容。本轮没有读取运行时 BSS。使用现成 `fx30_elf.Elf`、pyelftools、capstone、kuna、`aarch64-linux-gnu-objdump` 及 `scratch/fx30-qemu-work/derived/startup032d-audit/appFw.asm`，没有加载或执行 Sony ELF。

**E-imports／E-exports：** appFw UND 包括 `mpr::SetMovieRecParam(mpr::movieRecParam const&)`、`sidb::ConvVideoParamToStreamProfile`／`ConvVideoParamToQualityLevel`，以及 `C_DataflowInfra_Entry_ImageSizeInfo::SetData_Aspect`、Valid／Target／Canvas size 与 offset setters。后者是 dataflow ABI，不能仅凭名字当成 CMOS active rectangle。libmpr 导出 `GetVideoParamComb`、`GetVideoResolution`、`GetVideoAspect`、`ConvertVideoAspectForAspectRatio`、`CheckMovieRecParam`。导入导出视图已读回，不以“只有字符串”代替调用证据。

## 2. 四个模型与三个命名空间

| 对象 | model PID | exclusion ID | model-name metadata 与独立证据 |
|---|---:|---:|---|
| `setting_aspect_ratio` | `0x398` | `0x489` | 指针槽 `0x417df70` → suffix name `0x39b91a0`，前16字节 `(kind0,0x398,type21,0)`；PRM 名称 `0x39b919c`，META=`(0,0x398)`。 |
| `movie_image_aspect` | `0x146` | 未定位 | 指针槽 `0x417a7c0` → `0x3c25bad`，前16字节 `(kind4,0x146,type19,0)`；getter／初始化及 movie CP 参数来源另行闭合。 |
| `imager_frame_size` | `0xbc` | `0x1fd` | 指针槽 `0x4179ad0` → suffix `0x39b10e2`，前16字节 `(kind0,0xbc,type18,0)`；PRM 名称 `0x39b10de`，META=`(0,0xbc)`。 |
| `extern_menu_movie_rec_aspect_xavc` | `0x10a5` | 未定位 | 指针槽 `0x41918a8` → `0x3bf3693`，前16字节 `(kind0,0x10a5,type34,0)`；是独立外部菜单模型，不能当传感器 mode。 |

**metadata 的 kind/type、model PID、exclusion ID、CP PID/NID、AP event 均为不同编号域。** 真实名称数组基址 **`0x411b7b0`**；exclusion META 基址 **`0x31bbd50`**。以 `PRM_*` 名称索引查询 META 才得到 `(kind,model)`，不能用 model-name metadata 的 kind4 或某个字符串地址充当 exclusion ID。名称数组还含 `VAL_*` 记录，其索引不是 model PID，也不是碰巧同数值的 CP 消息号。表中“未定位”不宣称不存在。

原 model→decl 描述符为 `0x40a2df0 + model*16` 的 `{model,ptr}`：

| model | 描述符 | flags／逐值项数 | 解释边界 |
|---|---:|---|---|
| `0x398` | `0x40c7d18` | flags `0x831db68`，count4 | 四个真实 per-value inhibition 项。 |
| `0x146` | `0x40c5040` | flags `0x822ae08`，count0 | 不能因 count0 就把它当只有值0，或当开放任意 CP 值的许可。 |
| `0xbc` | `0x40c4018` | flags `0x82282a4`，count2 | 与 FULL/APSC 两值相符。 |
| `0x10a5` | `0x40dca28` | flags `0x8369d58`，count3 | 未将其三项解释成 CMOS 的三种读出。 |

## 3. still 与 movie 的 3:2 值：能共用类型，不能自动共用来源

原 aspect 父项 **`0x4391528`**，owner `0x1d`，rows **`0x432e3c0`**，count4，行 stride `0x98`，IDs `0x64..0x67`，四行 model 都是 `0x398`，value为0..3。父 getter=`0x1e2fb70`，setter=`0x1e349cc`，command=`0x1e4c888`。setter 经原 Backup、current／decl同步、`0x275a768(0x398)` 和 `0x2759b70(0x398)` 发布，不能用永远清零 inhibition 或直接改 BSS 代替。

枚举绑定 **`0x31baae0`** 由原 constructor **`0x1610288..0x16102b0`** 以 count4 登记到 model398，真实 pair 顺序为 `(2,0x308f),(1,0x3090),(0,0x3091),(3,0x3092)`。通过名称数组逐项解引用：

| 比例 | `setting_aspect_ratio` raw | `image_aspect` raw（movie 使用） |
|---|---:|---:|
| 3:2 | **0** | **0** |
| 4:3 | **1** | **2** |
| 16:9 | **2** | **1** |
| 1:1 | **3** | **4** |

右列由真实消费者 **`0x2d892b8`** 证明：对象 `+0x1c0` 的 mode=2 时，在原锁内读 `0x2934900()`；setting raw0走默认0，raw1..3通过 **`0x3953b98 = 02 01 04`** 转换。mode=3时在原锁内读独立 **`0x292fec8()`**，直接返回 movie `image_aspect`；其它 mode返回0。其唯一直接 caller **`0x2c7df60`** 将结果写对象 `+0x1e4`，并在同一构造过程中另存 still raw于 `+0x1dc`。**二者连在同一对象里也仍是两个字段，不能互相重命名。**

movie current getter **`0x292fec8 → 0x822ae00`**；相邻 companion/decl getter **`0x292fedc → 0x822ae04`**。原初始化函数 **`0x282a954`** 内有两次显式给 model146 current传值1：

- **`0x282afe8: mov w1,#1`** → `0x282b000: bl 0x2818608`。
- **`0x282b608: mov w1,#1`** → `0x282b61c: bl 0x2818608`。

`0x2818608` 调原 Backup，再写记录所指的 current u32并标记变化；不能据此声称两个 BSS cell都写了1。另有原通用恢复路径 **`0x29756d8..0x2975744`** 从 model map读值、写 movie current并发布146，故**“默认16:9”不等于证明整个生命周期永远常量1**。本轮没有找到由 still菜单选择自动写 movie146的路径。

结论：AP 的共享 `image_aspect` 类型已有0=3:2，movie数据来源独立。开放still菜单不解决movie来源，改变movie来源又会撞下一节的原CP断言。

## 4. 关键阻塞：movie aspect 的实际 CP serializer

原公开包装 **`0x2dd4964`** 调实际 **`infra_wrapper_imaging::detail::set_movie_format` `0x2e41d8c`**；其精确函数名字符串为 `0x397ca78`。mode mask `input+0x2c==1` 会跳过发送，不能用其返回0充当CP接收证据。

**movie aspect 在该输入的 `+0x10`，不是 still model398，也不是 model0xbc。** 以下为完整的 getter→snapshot→input来源：

| 原读取／缓存 | 原生产者 | CP wrapper caller |
|---|---|---:|
| `0x2c24420` 读 `0x292fec8`；`0x2c24428` 存对象 `+0x83c` | `0x2d1352c` 读该字段；`0x2d13530` 存 `[x29+0x70]`，输入基址 `x29+0x60` | `0x2d13580 → 0x2dd4964` |
| `0x2ca1d5c` 读同getter；`0x2ca1d64` 存对象 `+0x378` | `0x2d81940` 读该字段；`0x2d81944` 存 `[x29+0x70]`，输入同为 `x29+0x60` | `0x2d819ac → 0x2dd4964` |
| constructor `0x2c58988` 的 `0x2c589f0/0x2c589f8` 读同getter并存对象 `+0x1c4` | `0x2d8f3ec/0x2d8f3f4` 读并存 `[x29+0xa8]`，输入基址 `x29+0x98` | `0x2d8f778 → 0x2dd4964` |
| 同类输入使用对象 `+0x1c4` | `0x2d92880/0x2d9288c` 读并存 `[x29+0x90]`，输入基址 `x29+0x80` | `0x2d92e58 → 0x2dd4964`；本行未独立追该对象constructor |

第三项constructor身份还由函数内字段拷贝与原画质、格式快照确认；没有把第四项假装成已独立闭合全部构造路径。

原 serializer的关键代码：

```asm
0x2e42094: ldr  w0,[x19,#0x10]     // movie_image_aspect
0x2e42098: cmp  w0,#1
0x2e4209c: b.eq 0x2e42230
0x2e420a0: cmp  w0,#2
0x2e420a4: b.eq 0x2e422e8
0x2e420a8: ...                    // 原断言块
0x2e420c0: mov  w2,#0x2246
...
0x2e42230: strb wzr,[x29,#0x68]   // input aspect1 → wire0
...
0x2e422e8: mov  w0,#1
0x2e422ec: strb w0,[x29,#0x68]    // input aspect2 → wire1
```

证据工具直接解码上述原20字节 guard：raw0/3/4/`0xffffffff`均到 **`0x2e420a8`**；raw1到 `0x2e42230`，raw2到 `0x2e422e8`。因此AP 3:2=0在本层被确定拒绝。**不能把 still 16:9 raw2填入 movie字段冒充同一语义。**

实际命令在栈 `x29+0x58`，总长 **`0x14`（20 B）**；头 `+0=5`，u16 PID `+2=0x4000`，session `+4`；payload从 `+8` 开始，长12B。上面写入的 `x29+0x68` 是**payload `+8`／整个消息 `+0x10` 的一字节**。原aspect1/2分别编码成0/1。`0x2e42330` 调 `0x2e32044(0x90030001, message,20,PID,response,12)`，最终走 `osal_snd_msg`；原响应字段与 `0xf000` 比较决定返回值。

这证明具体AP→imaging消息的发布契约，不证明CP物理硬件接受任何新码。此原函数没有任意width/height输入，也没有直接发布sensor mode ID；其其余输入包括帧率等，本轮未重新调查已经证实的HS帧率／制式／画质内容。

## 5. imager frame size：裁幅类别请求与 CP 回报闭环

### 5.1 原两值与请求

真实枚举绑定 **`0x31b7760`** 为 `(0,VAL-name-index0x2057),(1,index0x2058)`，名称分别为 **`IMAGER_FRAME_SIZE_FULL`**／**`IMAGER_FRAME_SIZE_APSC`**。这里的VAL-name索引不是CP NID，不能因数值相近混用。model0xbc current getter **`0x292e938 → 0x8228298`**，companion/decl getter=`0x292e94c → 0x822829c`。

`sequence_set_imager_frame_size_info::run()` 真实入口 **`0x2d8b30c`**，函数名字符串 `0x39549a0`。它在锁内从 `0x292e938` 取值到对象 `+0x1c0`，将 session和该值组成两个u32，调用 **`0x2dd6f64 → 0x2e39dfc`**。后者的精确函数身份是 `set_imager_frame_size`，字符串 `0x397d2b8`。

| 请求字段 | 原值／指令证据 |
|---|---|
| 输入 `+0` | session u32；`0x2e39e10` 的 `ldp w1,w0,[x0]` |
| 输入 `+4` | model0xbc的裁幅类别；0直接通过，1由 `0x2e39e40` 写byte，其它到 `0x2e39eb4` 原断言，源行 **`0x489a`** |
| 消息 | 长12B；`+0=5`，u16 **PID `0x40a3`** 位于 `+2`，session位于`+4`；`+8`为 **一字节0/1**，`+9..11`为0 |
| 发布 | `0x2e39e98 → 0x2e32044(0x90030001,message,12,0,NULL,0)` |

该serializer没有response buffer，投递后直接将包装out置0。**out=0只说明这段AP包装流程走到尾部，不能代替CP状态回报、传感器模式改变或实际帧验收。** sequence 后续调用 `mpr_SetStillRecParam`；这也不等于建立原movie编码链。

### 5.2 回报与模型写回

**NID `0x2054`** 的精确判定由原dispatcher范围闭合：`0x2e2d7f8` 分到 `>0x2053`，`0x2e2d948..954` 使 `<0x2055` 进入 **`0x2e2f5b8`**；唯一值是2054。它引用 `NID_IMAGER_FRAME_SIZE_INFO`（`0x397af9d`）及 `uc_imager_frame_size_info` 日志（`0x397afc1`）：

1. `0x2e2f5e0` 分配 **8B** AP事件；`0x2e2f5ec` 写事件号 **`0x7d`**。
2. `0x2e2f610` 从原CP消息 **`+8`取u8**；只接受0/1，写AP事件 `+4` u32。其它值调用 **`0x2e1e5fc`**，原断言行 **`0x351`**。
3. 原AP总分派入口 `0x2a7a304`；表 **`0x3800f90`** 以event索引signed32，base=`0x2a7a3f8`，倍率4。`event0x7d`槽 **`0x3801184`** 的delta=20254，准确落 **`0x2a8e070`**。
4. `0x2a8e078` 读事件`+4`，`w2=0`，经 **`0x2a8e084 → 0x2847690`**，即原注册的 `imager_frame_size_change_seq`（API ID `0x191a`；名字记录 `0x4ad27d8 → 0x3c070ac`）。
5. 实际实现 **`0x28475c0`** 在原锁／Backup内更新model **`0xbc`** 的current／decl，经 `0x275a768(0xbc)` 发布；随后保留原派生更新与sequence调度。

```text
model0xbc (FULL/APSC)
  → sequence 0x2d8b30c → wrapper 0x2dd6f64
  → serializer 0x2e39dfc → PID0x40a3 / byte0或1
  → imaging queue 0x90030001

CP NID0x2054 / byte0或1
  → converter 0x2e2f5b8 → AP event0x7d {u32 event,u32 value}
  → jump-table slot0x3801184 → 0x2a8e070
  → imager_frame_size_change_seq 0x2847690
  → 0x28475c0 → model0xbc / 原Backup与通知
```

这条闭环传的是裁幅类别，**未承载像素几何**。将FULL解释为“全高3:2”，或在这里加值2并假定CP理解native mode，均没有原证据；原请求与回报两侧都会拒绝第三值。真正sensor mode／active rectangle必须沿原CP模式选择器或明确的功能硬件模型接通。

## 6. 给主线的具体接线边界

| 工作项 | 可实施位置／要求 | 原证据边界 |
|---|---|---|
| AP movie 3:2 来源 | 在隔离派生profile下使**独立model146**的current进入原 `image_aspect` 0；保留原锁、Backup、发布及切换恢复 | 修改still model398菜单不会自动改146；两处原初始化给1，通用恢复路径可能覆盖当前值。 |
| movie→CP aspect | 共用拒绝点 **`0x2e42094`**；保留原 `1→wire0`／`2→wire1` 及其它非法值断言，对AP0新增明确功能协议分支 | 原Sony协议没有已证3:2 wire码。仅放宽比较或跳过断言会留下未初始化／旧payload字节。 |
| 功能profile候选接口 | 例如**明确规定新wire byte2代表该profile的3:2模式**：新分支先执行原load，再对raw0写 `[x29+0x68]=2`，回原 **`0x2e42234`** 完成后续字段；CP功能消费者必须同时实现此约定 | 这是可实施的派生功能协议建议，**不是Sony物理CP格式或硬件能力结论**。strict profile保留原拒绝。 |
| 所有原movie参数生产者 | 四个原wrapper callsite是 `0x2d13580/0x2d819ac/0x2d8f778/0x2d92e58`；共用serializer修复可保留各自原模式／帧率来源 | 第四项对象constructor未独立闭合；集中验收应记录真实调用者、input+10和最终wire字段。 |
| imager FULL/APSC | 保留model0xbc与原NID两值语义；通过真实回报更新，不用out=0代替状态 | 此接口不负责选择6192类像素尺寸、rect或连续native imager mode。 |
| CMOS、ISP、EncOpen、MPR保存 | 由sensor／codec主线接实际来源、帧backing、编码消费、虚拟SD及独立解码 | 本worker未验收。不得把AP0被接受或新通知ACK记为open gate完成。 |

**准确的原边界是“共享AP类型可表达3:2，现成movie CP发布不接受3:2”，不是“整机绝对不可能”。** 新功能协议必须与主线实际CP／传感器模式、编码尺寸和保存链一起实现；否则只能报告AP参数扩展。

## 7. Evidence → Finding → Path 与验证

所有二进制证据的content hash见§1；`source_type=file/command`，地址为原件VA。下面E项均可由只读工具和本节命令复核。

| Evidence／source_ref | Finding（`n/a_re`，静态） | Path |
|---|---|---|
| **E-model**：四组model-name metadata；PRM names/META；decl descriptor | **F-model**：四个模型与各编号域独立；`status=validated, confidence=high`，限静态结构 | 名称→真实model→独立getter／原规则 |
| **E-aspect**：`31baae0`原绑定、四原菜单行、`3953b98`与`2d892b8` | **F-aspect**：setting0=3:2；movie image0=3:2、1=16:9；movie selector使用146；`validated/high` | still菜单398与movie146分开→实际consumer字段 |
| **E-producer**：两次原初始化、三条完整getter→snapshot→CP input来源；通用恢复写入 | **F-default**：原movie默认16:9，但不宣称全生命周期恒定；`validated/high` | 原初始化/恢复→146→serializer input+10 |
| **E-guard**：原20字节guard、原store、PID4000发布 | **F-block**：AP3:2原值0必达0x2246断言；`validated/high` | 146=0→`2e42094`→`2e420a8`，原movie发布被挡 |
| **E-imager**：31b7760、2e39dfc、2e2f5b8、3801184、28475c0 | **F-imager**：FULL/APSC请求／回报为0/1类别，第三值原拒绝；`validated/high` | 0xbc→PID40a3；NID2054→event7d→0xbc |
| **E-runtime-absent**：本轮授权及执行范围无VM／设备 | **F-runtime**：CMOS/成片未证；`status=unverified` | AP／host静态结论不延伸到实际拍摄 |

P-aspect（`path_type=callflow`）：E-aspect/F-aspect → E-producer/F-default → E-guard/F-block；终点是确定的原断言，不是成功录像。P-imager（`callflow`）为§5的双向闭环；其终点仅为原模型类别更新。两条路径的residual risk均为未执行原VM、未证明CP物理新mode和帧数据消费。

仓库根运行：

```sh
python3 final/fx30-qemu/tools/fx30_opengate_ap_probe.py scratch/fx30-qemu-work/usr/lib/appFw.so
python3 -m pytest final/fx30-qemu/runtime/analysis/test_fx30_opengate_ap_probe.py -q
kuna decompile-all scratch/fx30-qemu-work/usr/lib/appFw.so --addr 0x2d892b8 --addr 0x2818608 --addr 0x2e39dfc --addr 0x2847690 --mode fast --max-fn-seconds 12
aarch64-linux-gnu-objdump -d --start-address=0x2e42094 --stop-address=0x2e42350 scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2e2f5b8 --stop-address=0x2e2f640 scratch/fx30-qemu-work/usr/lib/appFw.so
```

工具只接受原件SHA，使用原segment映射核对活动重定位，不支持把派生ELF当成原证据。pytest在缺少私有原件时明确skip；通用guard解码测试仍可运行。单元检查包括负相对分支、u32边界和错误指令拒绝；原件测试包括setting枚举、movie0进入原断言、原FULL/APSC及各未验证标志。拒绝修改过的原件有独立测试。

Kuna对这些私有入口提示其自动边界包含在大型 `Application_System_Init` 内，报告使用原prologue／机器指令校准入口。误把 `0x2e39ed0` 的函数名引用当入口、把 `0x2d8b2b0` 当run入口的早期查询已由 **`0x2e39dfc`／`0x2d8b30c`** 校正；这些错误查询没有成为调用证据。对 `0x29756c4` 的一次反编译超12秒，保留此负结果，最终通过 `0x29756d8..5744` 原指令建立通用恢复写入证据，不把超时当成功。

MPR旁证只保留局部边界：`GetVideoParamComb` `0xc9e84` 的输入为codec/resolution/color/bitdepth/GOP，没有独立aspect参数；`GetVideoAspect` `0xd0d1c` 对组合0..7、9..11返回1，对12返回5，其余返回`0xff`。这些是MPR自己的枚举值，不直接等同AP的`image_aspect`，也不宣称已找到MPR的3:2录像组合。详细输出尺寸链由codec主线负责。

未运行VM／相机／SD／完整构建／录像，未提交。原始ELF保持原摘要，工作区其它并行调查与实现保持原样。
