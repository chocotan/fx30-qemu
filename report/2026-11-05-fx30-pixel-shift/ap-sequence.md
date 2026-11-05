# FX30 像素位移：原 AP 序列与 CP 请求边界

2026-11-05；本机只读 ELF 静态审计；`flavor=null`。**原 AP 确有 4／16 张、逐帧登记、间隔、取消和 CP 参数配置的实现，菜单后面有实际代码；本轮仍不能确认 FX30 的 CP／传感器端能完成像素级位移。** 已闭合的专用参数请求是 `PID_SET_TRINITY_MODE=0x40ee`，另有清状态 `0x40ef`。拍摄阶段保留 release-error 检查和真正的逐帧通知依赖。AP 事件发布到通用 capture-start 序列的订阅分派尚未全部闭合，不能把两端各自存在写成完整已运行链。

本委派范围：只读用户指定的 FX30 6.01 `appFw.so`，追参数、sequence 与 CP 请求；不调查 CP 固件内部、MPR 实际写盘或成片合成。未连接真机、USB、SD，未运行 VM，未生成固件补丁，未提交或推送。授权源为主会话对本机只读调查的委派，本文内嵌范围；没有另建 scope 文件。

## 样本、导入与地址约定

原件：本机私有`runtime/analysis/ui-originals/appFw.so`（读者自备，不随仓库分发）；79,032,104 B；SHA-256：

```text
72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883
```

地址全部为 **ELF VA**，运行时须加 load bias，VA 到文件偏移必须按 LOAD 转换；只读菜单所在后段通常 `FILE=VA-0x10000`，不能把这个差值套到全库。本轮机器证据保存在本机 `scratch/fx30-qemu-work/pixel-shift-ap/`，不公开复制 Sony ELF 或大表。

**E-imports／E-exports：** `.dynsym` 已检查，去重的未定义函数导入为279个。未定义导入包含 `osal_*` 分配／发送／接收、Dataflow、`mpr::Capture/RecordStill`、Fsys、`dlopen/dlsym` 和 libc 等边界；唯一具名已定义公开函数入口为 `Application_System_Init@0x16ef760`，另有两个无名已定义项。私有 sequence 不能通过 `dlsym` 名称调用。本轮只追原 AP 控制路径，没有把导入表或字符串存在当拍摄成功。与已有[普通 still 管线审计](../../docs/analysis/continuous-shooting-pipeline-audit.md)共享样本摘要；本文新增 PS 专用分支证据。

## 立即可用的 CP 交接

### `0x40ee`：真正的像素位移模式配置

原 `infra_wrapper_imaging::detail::set_trinity_mode` builder 为 **`0x2e33f20`**；对应原断言名在 `0x397cd10`。wrapper **`0x2dd8164`** 在 **`0x2dd818c`** 调它。原 sequence 日志明确称 **`PID_SET_TRINITY_MODE`**，不是对字符串缩写的猜测。

builder 接受5个 u32：

```text
input[0] = correlation/token
input[1] = Pixel Shift Multi Shoot mode，0/1/2
input[2] = 4-shot interval enum，0..8
input[3] = 16-shot interval enum，0..8
input[4] = test mode，0/1
```

**`0x2e34154..0x2e34170`** 实际设目的为 **`0x90030001`**、长度 **12 B**，进入原发送器 `0x2e32044`。body：

| 偏移 | 宽度 | 来源／值 | 原指令证据 |
|---|---:|---|---|
|`+0`|u8|5|`0x2e33f40`|
|`+1`|u8|0|初始化 `str xzr,[sp+64]`|
|`+2`|u16|`0x40ee`|`0x2e33f44/0x2e33f50`|
|`+4`|u32|input[0]|`0x2e33f34/0x2e33f3c`|
|`+8`|u8|enable，正常 off=0／4张=1／16张=1|`0x2e34040/0x2e34118`；off由原置零得到|
|`+9`|u8|正常 mode1=4，mode2=16|`0x2e34044/0x2e3404c`、`0x2e34108/0x2e34110`|
|`+10`|u8|interval wire code|`0x2e34070/0x2e3413c` 和跳转表|
|`+11`|u8|0|原 `stp w1,wzr,[sp+68]` 置 `+8..11` 为0后只覆盖前三字节|

正常 **`input[4]=0`** 时，mode=0发全零配置，mode=1选择4张及 input[2] 的间隔，mode=2选择16张及 input[3] 的间隔。**test=1 会发 enable=1、count=1、interval=0**（`0x2e34224..0x2e3422c`），不能把 test 单张误当正常4／16张实现。其它 mode／test 值有原 assert，未绕过。

9项间隔已经逐项读取两张原跳转表 `0x3978a4c/0x3978a58`，并核对各落点的原 MOV／STRB：

| AP interval enum | AP interval 数值（毫秒） | CP `u8+10` |
|---:|---:|---:|
|0|500|0|
|1|1000|1|
|2|2000|2|
|3|3000|3|
|4|4000|4|
|5|5000|5|
|6|10000|10|
|7|15000|15|
|8|30000|30|

两个表采用不同代码落点，但转换结果相同；wire 0 是0.5秒这一档的编码，不能按“0秒”理解。AP 的另一组间隔跳转表 `0x395ecf0/0x395ecfc` 独立产生500..30000的 u64 数值。

这项配置不由菜单 setter 直接发送。已固定三个直接 BL caller：

| 调用点 | 发送前取数 | 语义边界 |
|---|---|---|
|`0x2d16900`|当前对象token及缓存4个配置word|原模式进入／初始化路径；周边 `PID_SET_TRINITY_MODE` 日志|
|`0x2d252d8`|token及同一组配置word|`sequence_mode_transition::enter_rec_still_mode_proc` 的后段|
|**`0x2d9eea4`**|**对象 `+0x1bc/+0x1c0/+0x1c4/+0x1c8/+0x1cc` 的5个word**|**`sequence_set_trinity_mode::run@0x2d9ee1c`**，已核原断言字符串 `0x395a450`|

最后一条在 `0x2d9ee74..0x2d9eea0` 逐字段组参，随后检查 wrapper 输出 `u32+0`，有独立失败日志。这证明 AP 存在实际 CP 参数边界。**这些 fire-and-forget builder 最后会写 AP output=0，不能单靠这个零证明 CP 接受或执行了配置。**

### `0x40ef`：结束／取消后的 CP 状态清理

原 builder **`0x2e33eb4`**、wrapper **`0x2dd81a4`**、调用点 **`0x2dd81cc`**；目的 **`0x90030001`**，长度 **12 B**，send=`0x2e33f0c`。body 为 `u8+0=5, u16+2=0x40ef, u32+4=input[0], u32+8=0`。

`sequence_still_record::pixel_shift_multi_shoot_state_clear@0x2db5450` 的 **`0x2db5490`** 以 input[0]=0 调用该 wrapper；原日志明确 **`PID_SET_TRINITY_STATE_CLEAR`**。随后设置 sequence `u8+0xd43=1`，以免收尾重复发清状态。这是实际清理控制边，不是从函数名推测取消。

### `0x4040`：每次触发仍需原 CP release-error 检查

common-proc **`0x2db76d4`** 两次调用 `0x2dd6764`（BL=`0x2db773c/0x2db77d4`）；wrapper 在 `0x2dd678c` 调 builder **`0x2e35928`**。目的 **`0x90040193`**，12 B request，16 B reply：

```text
request: u8+0=5, u16+2=0x4040, u32+4=token, u32+8=translated_mask
reply:   原 consumer 检查 u32+8 是否为0xf000；u32+12为原释放错误位图
```

两次输入 AP mask 是 **1** 与 **`0xdce`**；原 builder 将它们分别编码为 wire **2** 与 **`0x02a22c40`**。完整 AP bit→wire bit 对照为 `0→1, 1→10, 2→11, 3→17, 4→19, 5→22, 6→25, 7→6, 8→21, 9→24, 10→13, 11→23`，对应原 `0x2e35954..0x2e35a0c`。consumer 在 `0x2e35a48..0x2e35b14` 反向转换状态／错误位图，失败发布 `MODEL_PIXEL_SHIFT_MULTI_SHOOT_CAPTURE_NG` 并走 end-proc。**因此“配置发出／菜单值已设”与“允许曝光”是独立阶段；不能给该接口空 ACK。**

## AP 参数、事件与逐帧序列

### 参数写入与启动 gate

已有菜单调查固定 param **`0x435`**；本轮没有重扫菜单。setter **`0x1e37d34`** 在 `0x1e37d7c..0x1e37da0` 更新这个参数并发布原通知。getter对 **`0x2936188/0x293619c`** 与后面的 sequence 读取一致。command **`0x1e4cc88`** 调 `0x2835008`，后者通过 `0x2834f44` 更新 mode及test状态并发布参数；这一步没有直接曝光。

实际 start 方法 **`0x2dc14d8`** 的唯一直接 BL caller 是 **`0x2835b88`**。它所在 **`0x2835b10`** 先检查 `*getter_293d2f0()==1`，不满足就返回0；满足才修改原状态、取得 sequence、排 start 事件。**这个 getter 的具体 model ID 已闭合为 `0x76a`，即像素位移拍摄状态，而不是参数0x435的“启用”值。** 原 accessor constructor **`0x27647bc`** 在 **`0x27647d4/0x27647dc`** 取得 `0x293d2f0/0x293d304` 这对读／写指针，**`0x27647e4`** 固定 model ID=0x76a，`0x27647f4` 放入同一descriptor。getter返回静态model槽 `VA0x83228a8`，写槽为紧邻的 `0x83228ac`。进入start后 **`0x2835b60..0x2835b70`** 把同一model改为2并发布；另有 `0x2835654` 在model0、其它ready条件成立时将它置1的原逻辑。**model1作为ready gate是原代码事实；初始状态为何能从0转1的全部inhibition来源本轮未展开。** 不能承诺只改支持表即可通过。

`pixel_shift_multi_shoot_start@0x2dc14d8` → `0x2dc14cc`（event25）→ `0x2dc1120`（队列）。原 `sequence_still_record::run@0x2dc39bc` 通过 **`s16 table@0x395ed2c *4 + 0x2dc3c68`** 分派：

| AP本地事件 | 实际BL | handler／用途 |
|---:|---|---|
|25|`0x2dc3ddc`|`0x2db7d48`，pixel_shift_multi_shoot_start_proc|
|26|`0x2dc3dec`|`0x2db7974`，measure_interval_proc|
|27|`0x2dc3df8`|`0x2db7c1c`，request_cancel_proc|
|7|`0x2dc3ca8`|`0x2dbf284`，cap-data-entry dispatcher；`+0xcf0!=0` 走 PS 专用分支|
|6|`0x2dc3c70`|`0x2dbe568`，capture-start 通知处理，含PS进度及失败分支|
|2|`0x2dc3cb8`|`0x2dc396c`，连续计数dispatcher；PS active时不走normal连拍计数|
|9|`0x2dc3d08`|`0x2dc2810`，still-info → 原RecordStill通路，见既有管线审计|

这些编号是 **AP内部事件**，不能当 OSAL wire opcode 投递。

### 4／16张和计时器不是菜单标签

`start_proc@0x2db7d48` 从原 model getter读取：

| sequence字段 | getter／producer | 已证用途 |
|---|---|---|
|`u32+0xcf0`|`0x2936188`|param0x435 mode|
|`u32+0xcf4`|`0x293b1d4`|4-shot间隔|
|`u32+0xcf8`|`0x293b1fc`|16-shot间隔|
|`u32+0xcfc`|`0x293d340`|test mode（model ID0x76c）|
|`u32+0xd28`|start_proc计算|mode1=4（`0x2db7f3c`），mode2=16（`0x2db8068`），test=1|
|`u32+0xd2c`|初始为1；capture-start通知推进|当前张数，同时发布model ID0x76b|
|`u64+0xd30`|start_proc间隔表|500／1000／2000／3000／4000／5000／10000／15000／30000|
|`u64+0xd38`|common-proc写，timer减|本次间隔倒计时|
|`u8+0xd40/+0xd41/+0xd42/+0xd43`|原状态|取消意图、延迟清理、等待本帧、是否已清CP状态（是按消费解释的名称，非恢复原C字段名）|

common-proc的两次release-error检查通过后，在 **`0x2db77ec..0x2db7808`** 发布 model事件 **`0x301a2 = MODEL_PIXEL_SHIFT_MULTI_SHOOT_REQUEST_CAPTURE`**；该事件数字与名字已用原数据记录 `FILE0x4167140` 交叉核对。还有 `0x301a1=READY_TO_START_CAPTURE`（`FILE0x4167130`）、`0x301a3=CAPTURE_NG`、`0x301a4=COMPLETE`、`0x301a5=CANCEL_COMPLETE`，没有把READY和REQUEST倒置。

当 current<=total 时，**`0x2db7840..0x2db7864`** 启动 timer ID **0x20**，周期输入 **100000**，周期标志1，callback对象指向sequence `+0xd00`；成功后 `+0xd38=+0xd30`。原 `measure_interval_proc@0x2db7974` 每次 **减100**（`0x2db79d4`），到0停止该timer；若本帧状态已经释放，重新进入common-proc，否则等待实际data-entry。两侧有会合条件，不能只让host定时重复“成功”。

### 逐帧通知、计数和结束

`cap_data_entry` dispatcher **`0x2dbf284`** 在 `0x2dbf2f8` 检查 sequence `+0xcf0`；PS非零分支最终进入 **`cap_data_entry_proc_pixel_shift_multi_shoot@0x2dba1cc`**。它实际执行：

1. **`0x2dba25c → 0x2ddaca4`**：复制原帧日期，调用原 `mpr::Capture` wrapper；`+0x2dba26c` 有独立返回错误检查。AP输入里有值2，不能只凭该数字命名为“4／16位移模式”。
2. **`0x2dba304 → 0x2ddad24`**：原 `mpr_GroupingEnd` wrapper；这与普通连拍的异步计数会合路径不同。
3. **`0x2dba328 → 0x2db9ef8`**：更新原writing-info。
4. **`0x2dba364 → 0x2dd87e4 → 0x2e35dec`**：真正的 capture-end，wire **`0x4039`** 发往 **`0x90040193`**，16 B。
5. 清 `+0xc3e/+0xd42`，随后检查取消意图和计数。取消则 end-proc并发布CANCEL_COMPLETE；总数<当前数则 end-proc并发布COMPLETE；否则等待timer或再次common-proc。

capture-start通知函数 **`0x2dbe568`** 的 PS分支在 **`0x2dbee2c..0x2dbee3c`** 将 current **加1**，若仍未超出total，则 **`0x2dbee50..0x2dbee80`** 发布model0x76b。它不是收到通用连续计数1007就自动完成。另一分支 **`0x2dbea00..0x2dbea14`** 识别mode1/2并调用 **`pixel_shift_multi_shoot_fail_proc@0x2db7b4c`**，后者发capture-end、end-proc及CAPTURE_NG。

**16张停止判据：** 初始current=1，total=16；每次原capture-start通知的上述分支推进current。第16次推进后current=17，最后一帧data-entry在 **`0x2dba430..0x2dba43c`** 比较total与current，只有 `total>=current` 才跳往继续／timer分支 `0x2dba460`；`16<17` 则在 **`0x2dba444`** 调end-proc，并于 **`0x2dba458..0x2dba45c → 0x2dba3dc`** 发布COMPLETE（0x301a4）。4张相同：最后一帧current=5、total=4。这个判据同时依赖原capture-start推进及最后一帧data-entry到达，不能只把count改为16就直接收尾；COMPLETE仍不是RAW已经写盘／可合成的证据。

**未闭合边：** REQUEST_CAPTURE（0x301a2）发布到通用capture-start序列的完整subscriber／handler绑定。本轮另核实原 `sequence_un_spinal_still_capture::run@0x2dcd404` 确有 **`0x2dcd4a0 → 0x2dd87a4 → 0x2e35f5c`** 发送 `0x4038`，但未证明它就是PS这条model事件的最终唯一接收者，不能把此处的selector推成PS专属selector。

### Still lock、end selector与取消

专用 **`sequence_start_pixel_shift_multi_shoot::run@0x2dae0c0`** 在 **`0x2dae198`** 调still-lock，AP selector=4；原 lock／unlock跳转表 `0x3978a8c/0x3978a80` 均编码为 **wire selector20**。该sequence暂停UPM MSS、等待真实拍摄状态，检查release-error，成功发布 **READY_TO_START_CAPTURE（0x301a1）**；失败清理并发布NG。

专用 **end-proc@0x2db733c** 在 **`0x2db73cc`** 调still-unlock，同为AP4→wire20，停止timer0x20、恢复UPM MSS，必要时发送0x40ef清状态，复位内部flag和mode，并将current model0x76b恢复为1。UPM／timer失败保留原fatal分支。

PS逐帧cap-data-entry的capture-end使用 **AP selector1→wire10**（不是still-unlock用的20）：`u8+0=5,u16+2=0x4039,u32+4=sequence token,u8+8=10,u8+9=0,u32+12=sequence原第三word`，其它字节由原置零产生。**`+12` 不是已证帧数，不能把4／16塞进去替代。**

取消入口 **`pixel_shift_multi_shoot_cancel@0x2dc153c`** → `0x2dc1530`（event27）→ `0x2dc1120`。handler **`0x2db7c1c`** 仅在 `+0xd40` 成立时处理，读取原 each-shot-state：

- state0：立即end-proc并发布CANCEL_COMPLETE。
- state1：若 `+0xc3e` 表示正在等待当前帧，就先清CP状态；否则设 `+0xd41` 延迟清理，等待真实通知。
- 其它state：原assert。

因此取消是有生命周期的控制过程；不能把“已经接受取消命令”提升为当前曝光／数据／资源均已释放。

## RAW、多帧组和DMM的本轮边界

AP的PS专用 data-entry 确实进入原Capture／GroupingEnd及writing-info，真正图像描述符仍经原still-info→RecordStill通路。**本轮没有发现PS sequence 自己合成RAW、自己创建DMM图像缓冲或把四帧拼成一张图。** 这只描述已看的函数，不能当作全库不存在该逻辑的否定结论。RAW强制格式、组ID／第几张／总张数的最终元数据与写盘验证，由同任务独立RAW链审计负责；本文不重扫、不以字符串替代文件证据。

本轮没有在上述AP局部sequence里看到第二个FX30产品列判断，但ready getter、参数支持、inhibition和原CP release-error仍是独立门。**不能据此断言“只需取消菜单过滤即可实拍”。** AP只负责模式／时序／控制包；CP是否接受0x40ee、是否发出真实像素级位移，以及传感器／IBIS校准是否完整，仍须下一层证据。

## Evidence → finding → path

| Evidence／source_ref | Finding（`severity=n/a_re`） | 置信／状态 | 后续path |
|---|---|---|---|
|E0：原件SHA、ELF LOAD及dynsym|样本身份及AP真实OSAL／MPR等边界固定|高，静态已核|P0，原件可复核|
|E1：`2e33f20/2dd8164/2d9ee1c`、两张interval表|F1：原CP模式请求明确包含使能、4／16张、间隔，不是纯UI值|高，静态已核，CP消费未验|P1：原model配置→sequence_set_trinity_mode→0x40ee→CP端|
|E2：`2dc39bc/395ed2c/2db7d48/2db7974`|F2：专用4／16计数与timer状态机存在|高，静态已核，未执行|P2：event25→common-proc→0x301a2→subscriber待闭合→真实拍摄|
|E3：`2db76d4/2dd6764/2e35928`|F3：真实release-error请求与失败处理仍保留|高，静态已核|P2每次曝光前的CP拒绝检查|
|E4：`2dbf284/2dba1cc/2dbe568`|F4：逐帧原通知推进MPR身份、capture-end、进度、timer会合|高，静态已核，成片未验|P3：真实帧通知→AP登记→原RAW保存审计|
|E5：`2db7c1c/2db733c/2db5450/2e33eb4`|F5：取消、timer停止、unlock和CP状态清理均有执行逻辑|高，静态已核|P4：取消→当前帧收尾→0x40ef→资源释放待运行验|

Timeline：样本／导入摘要核对 → 利用既有normal分支切入PS → 精确字符串xref只定位局部函数 → 原跳转表解码 → CP请求builder和caller逐字段核对 → 计数／timer／取消路径核对 → 静态assert检查及本文交付。未做动态测试，`capture_verified=false`、`sensor_shift_verified=false`。

## 复现与复核

从项目顶层运行下列只读命令，无真机、无VM、无固件写入：

```bash
aarch64-linux-gnu-objdump -d --start-address=0x2e33f20 --stop-address=0x2e34230 final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2db7d48 --stop-address=0x2db8148 final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2db76d4 --stop-address=0x2db7b4c final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2dba1cc --stop-address=0x2dba474 final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2db733c --stop-address=0x2db76d4 final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
```

本机 `pixel-shift-ap/verify.py` 用固定SHA守卫、18条原BL目标、Capstone指令、四张jump table、lock selector、ready-model0x76a及model事件名对照检查；**自检通过**，结果 `verification.json`。它只校验静态证据，不模拟CP接受或真实曝光。另有 **11个原代码窗口的逐字节SHA-256**，保存为 `source-fragment-hashes.json`，每条含ELF VA起止、文件偏移及长度。关键窗口：

| 原片段／ELF VA（结束不含） | SHA-256 |
|---|---|
|trinity builder `0x2e33f20..0x2e34230`|`6b336c4a4781a693647cc40c96ac3c0df390765a181b0cebd64b5fe5f535d87c`|
|start/count `0x2db7d48..0x2db8148`|`e051663246e66482755634040508830625a804f4374901194d88052b5d2bc6d4`|
|data-entry/停止 `0x2dba1cc..0x2dba474`|`d34c7dbc94c8bc90fd204fccf647ce8c274d2cd3b4ad27b254bd7c6e0dc1959e`|
|ready accessor `0x27647bc..0x2764808`|`1fc14fa9c0e1b63f79200724e0d13415491f1eb420414e1dc6ed549bc5baa714`|

Kuna用于少数局部函数辅助阅读，所有核心字段／分支再核原objdump；早期两处 interior-entry反编译（0x2db7d80、0x2dade28）已认定不是函数入口，保留原输出为调查过程，不采作结论。原helper索引路径缺失，已使用仓库实际工具与本机CLI；未启动IDA服务。

**剩余阻塞：** AP model0x301a2的完整订阅分派、ready／inhibition全部来源、CP0x40ee真实接受与运动执行、IBIS亚像素校准、RAW组元数据和独立成片验收。本轮已把CP请求号／布局及AP的真实计数和清理边界交接，未作硬件可用承诺。
