# FX30 6.01：像素位移4／16张能否实现

**后续菜单成果：** [原菜单开发与QEMU验收](../2026-11-05-fx30-pixel-shift-menu/README.md)已验证4／16、两组18间隔、原格式联动和Off恢复。本文保留此前只读可行性调查；真实位移和RAW成片仍未通过。

日期：2026-11-05；CMOS入口续查更新：2026-11-06。

**CMOS续查：** [原IMX684驱动入口与PSMS连接边界](cmos-entry.md)确认曝光、读出和提交有真实参数消费者及原拍摄调用者；`4014`局部允许capture-mode `0x17`。PSMS事件订阅、参数复制、mode17到驱动分支及位移稳定同步尚未闭合，未确认专用PSMS CMOS mode／phase。新原件合同可用[CMOS验证器](verify-cmos-entry.py)和[证据清单](cmos-entry-evidence.json)复核。

**当前判断：原固件里有实际的像素位移软件实现路径，值得继续适配；但还不能确认FX30能完成真实像素位移拍摄，不能按“改菜单即可使用”交付。** 原AP的4／16张序列、计时、结束／取消和CP专用请求均有指令证据。尚未闭合的关键是**传感器受控位移及到位反馈**，以及**未压缩RAW和正确组元数据的实际写出**。目前也没有足够证据判定FX30硬件永久无法实现。

本轮没有写真机、启动QEMU或生成部署补丁。`pixel_shift_verified=false`、`capture_verified=false`保持。

## 已证到哪一层

| 层 | 原代码／数据结论 | 是否已经实际工作 |
|---|---|---|
| 原菜单 | Off／Shoot 4 Shots／Shoot 16 Shots；两活动模式各9档间隔，原资源和提交接口都在 | 后续QEMU菜单已验，见页首成果；不代表实拍 |
| 产品适配 | 父、主叶、间隔子项与3整参数合计25处已知拒绝；另3个RAW类型参数也拒绝 | 不是已验收补丁，更不是全部必要修改清单 |
| AP拍摄序列 | 明确4／16计数、逐帧进度、间隔timer、完成判断、取消／清理 | 原代码已核对，完整触发／capture订阅链未全部闭合 |
| AP→CP | `0x40ee`配置、`0x40ef`清理；原12B报文与CP原表能对应 | 仅静态接口证据，未执行CP RTOS |
| CP拍摄控制 | Trinity参数保存、特殊capture-mode约束、序号／结束／末帧条件及下游参数消费者 | 尚不等于执行器移动或曝光前已稳定 |
| CMOS控制 | 原IMX684共用SetExposure／SetRead／提交已接入拍摄代码，参数确实进入descriptor | 静态已核；PSMS到达条件、4／16帧与物理读出未验证 |
| 位移执行 | 尚未确认绝对XY／半像素目标、4／16两套轨迹及到位反馈与曝光许可的闭环 | **未验证，主要阻塞** |
| RAW／组信息 | 原MPR读MakerNote `0x202f`、原AP读组ID／当前帧／总数，RAW writer承载上游MakerNote | PSMS编码producer、4／16张实际ARW写出／解码尚未验证 |
| 合成 | 本轮不证明机内合成；若采用电脑流程，还需验证FX30文件识别和实际合成消费 | 未验证 |

专题：[AP序列](ap-sequence.md)、[CP／IBIS](cp-ibis.md)、[CMOS入口](cmos-entry.md)、[执行器最后消费者](actuator-boundary.md)、[RAW保存](raw-storage.md)、[产品原规则](product-rules.md)。关键字段与检查结果见[evidence.json](evidence.json)。

## 说明它值得继续研究的源证据

### 1. AP有专用4／16张状态机

原`sequence_still_record::run@0x2dc39bc`分别分派像素位移start、interval、cancel事件，使用独立于普通连拍的字段和handler。

- 原`start_proc@0x2db7d48`将mode1总数设为4、mode2设为16；当前序号初始化为1，序列字段为`+0xd28/+0xd2c`。
- 9档间隔对应`500/1000/2000/3000/4000/5000/10000/15000/30000 ms`，timer每次减100；Shortest为0.5秒的原调度值，不承诺实机吞吐一定达到它。
- capture通知推进序号；16次后current=17，data-entry比较total/current后进入end-proc并发布COMPLETE。
- 取消会按当前帧状态立即或延迟清理，停timer、unlock、恢复MSS，并在需要时发`0x40ef`。
- ready入口要求model `0x76a`为1，之后改为2；原inhibition及完整订阅关系没有被绕过。

原锁类selector4转换为wire20；每帧capture-end的selector1转换为wire10。它们不是同一种请求，不能用收到lock／capture应答代替机械到位。

### 2. AP协议真实接到CP的Trinity入口

原AP builder`0x2e33f20`发往`0x90030001`的12B body：

```text
+0 u8=5; +1 u8=0; +2 u16=0x40ee; +4 u32=token;
+8 u8=enable; +9 u8=count; +10 u8=interval_code; +11 u8=0.
```

正常模式：Off发0／0，4张发1／4，16张发1／16。test模式另发1／1，不能用单张test冒充4／16张。两组间隔wire码均为`0,1,2,3,4,5,10,15,30`。

原CP表`0x1036e40`把`0x40ee`指向Thumb处理器`0x312b70`。它读取请求`+8`，写入LiroSeq `0x011f70b4`，即参数区`+0x17c`。比较器`0x31d358`核对参数是否一致，**不是FX30型号／IMX684能力拒绝器**。

`0x40ef`在相邻表`0x1036e54`指向`0x312bbc`，通过原队列`0x4b3d84`提交含`TrinityShotEnd@0x428594`的描述符。这个转接已有原指令证据，尚未在本轮执行事件队列或物理回中。

接收处理器没有读取`count/+9`与`interval/+10`，但这不能单独证明4／16张后端不存在：AP本来就在调度，CP下游也消费current／total做末帧判断。仍需闭合总数来源及4／16两套轨迹的差异，不能把这些字节的局部未读当最终否定结论。

### 3. 软件限制是成组设计，不是单一可见位

原4／16模式共同限制为：**RAW、Uncompressed RAW、电子静态快门、普通照片SteadyShot Off、长曝光降噪Off、自动回放Off**等。16组主要目标×2模式的64条原规则已经独立核对。

普通SteadyShot关闭是原配置要求；这不证明整个传感器执行器被关闭，也不证明PSMS定位已经启用。正常防抖和像素位移的控制／校准必须分开验证。

已知25处产品拒绝为：1父项＋3模式叶＋18间隔子项＋3整参数支持。其中`0x435/0x676/0x677`的bool分别是`0x37e09ac/0x37e0d34/0x37e0d3c`，均0。三个RAW类型参数`0x387/0x38d/0x393`另在`0x37e0894/89c/8a4`为0。**只处理像素位移菜单，未压缩RAW联动仍可能受拒绝。** 原逐值枚举／布尔映射尚未全部闭合，25不是最小可部署补丁数。

原图同时包含旧`setting_shutter_type=Mechanical`与新`setting_still_shutter_type=Electronic`，属于两个参数域；不能根据旧域名字要求FX30有机械快门，更不能为消除名字冲突删除HAITA。电子静态快门的实际消费者还需沿原链验收。

启动动作另有16个直接拒绝来源，包括内置防抖错误、镜头初始化、媒体可写、日期状态和重复启动。**必须保留这些保护**，不能清BSS／强改validity来让动作通过。

## 仍决定“真机能否实现”的阻塞

1. **真实位移与稳定反馈。** CP的Trinity序号有实际下游消费者，但没有在本轮闭合成绝对XY／半像素目标、执行器移动、到位误差与曝光许可。没有把普通防抖、镜头IS、序号存储或ShotEnd名称当移动完成。
2. **正确capture-mode。** 原`0x429dac..0x429dc4`在候选capture-mode不是`0x17`时可能清该拍摄对象的Trinity标志。尚未证明在FX30／IMX684真实RAW参数下能选中并保持所需模式；这个检查本身也不是型号永久不支持的证据。
3. **未压缩RAW实际编码与组信息。** 上游原配置要求已经证实，编码器是否接受、每帧如何生成原`0x202f`及实际ARW仍未闭合。MPR读6B tag及RAW整体MakerNote透传只是其中一段。
4. **成片验收。** 必须读回一组真正由原拍摄链生成的RAW，独立解码后量出预计位移，确认group相同、帧号不重不漏、总数4／16，再由实际合成器消费。普通连拍4／16张、host生成图片或改EXIF均不算。

MPR的6B tag、AP的7B显示group字符串和16B UniversalGroupId是不同对象，不能直接互相复制。第三方ExifTool对`0x202f`的解释可作为格式对照，不能代替FX30编码producer及真实文件证据。当前也未证明14-bit强制或机内合成。

**下一步应先核CP执行器和capture-mode链，同时验证未压缩RAW输入；不建议先部署只露菜单的真机补丁。** 如果这些原后端实际可用，软件适配具备复用现成AP序列的基础；如果缺少位移目标／反馈或FX30编码端拒绝，工作量会明显超过产品门适配。

## 复核与成果状态

[只读验证器](verify.py)只读取用户自备的三份固定原件，拒绝错误版本／摘要，不加载或执行Sony代码：

```sh
python3 report/2026-11-05-fx30-pixel-shift/verify.py \
  --appfw /path/to/original/appFw.so \
  --cp /path/to/original/cpapp-b.bin \
  --mpr /path/to/original/libmpr.so
```

本机结果为**PASS_static_contracts**：25处产品拒绝、3个独立RAW类型拒绝、64条原固定规则、18条AP直接调用边、CP两命令表及参数写入、MPR实际`0x202f`读取调用均通过。另分别篡改AP／CP／MPR一个字节，三个身份拒绝检查通过。AP专项还核对9项间隔表、锁selector、ready模型及11段原代码摘要；这些都是源合同检查，不是固件执行测试。

调查中保留并排除了失败证据：Kuna对有效Thumb入口仍误按ARM解出SWI／baddata、错误函数内部入口、RAW tag `0x203b`误候选及非入口反编译资源上限。原Thumb汇编、原表和源SHA是最终依据，**不从反编译失败推断后端不存在**。

固定输入及范围见[scope.md](scope.md)，源片段／协议与结果见[evidence.json](evidence.json)。本轮保留原件、原运行profile及既有改动，没有真实SD／相机写入，没有部署、commit或push；实际像素位移能力继续标记未验收。
