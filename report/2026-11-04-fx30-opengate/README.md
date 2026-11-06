# FX30 Open Gate：原路径已定位，实现仍受阻

2026-11-04，基于ILME-FX30 6.01原件。**Open Gate录像尚未实现。** 已定位原3:2传感器模式、AP发布的确定拒绝点、普通编码表与输入对齐、原资源容量及当前QEMU的数据链缺口；随后按用户“能修改CP实现吗”的要求，完成了**8字节CP选模实验及局部原Thumb执行验证**。`opengate_verified=false`、`recording_verified=false`、`capture_verified=false`。

[CP修改与复现](cp-experiment.md)：派生分支实际查询／返回`5002`，保留原拒绝与`0820`回退，原patcher的154次写入使25项staged descriptor发生变化。此实验尚未由原菜单切换、未启动CP RTOS或连续出帧，不能当作可录制Open Gate补丁。

[深入代码review](review.md)新增确认了5项问题，其中CP kind23的后处理会把5002变为不存在的5004；当前候选不宜接入系统。review还给出独立writer尺寸／level转换、完整driver/timing和录像导出的具体后续清单；[反例证据](review-evidence.json)与旧局部验收分别保留。本轮review未改生产代码。

[普通拍照／REC实际测试](../2026-11-04-fx30-actual-capture/README.md)：确认still与movie原模式后，S1/S2和REC均被原App消费；本轮窗口没有新增fatal／保存画面错误弹窗，但未观察到捕获／编码工作，卡目录读回未通过。不能报告成片成功，失败与截图单独保留。

这里的完整画幅指FX30 APS-C传感器的完整有效区域和原始比例，不是把APS-C变成全画幅。目标、授权与成片内容判据见[scope.md](scope.md)。已有HEVC29.97p／25p成果验收的是菜单、原模型与参数转换；它没有提供可以直接改成3:2的已验收普通录像基线。

## 已经确认的事实

| 层 | 原件／源码结果 | 实际执行边界 |
|---|---|---|
| 传感器CP | IMX684软件控制器31项模式；`a000/a100`主帧6192×4128，`5002`为3096×2064；模式查表→154项patch→两组descriptor→P2S的静态路径已闭合 | 主帧记录不证明完整有效阵列、连续读出或帧率；raw CP没有在当前QEMU中执行 |
| AP比例 | 独立movie model `0x146`能表示0=3:2，原初始化1=16:9；still model `0x398`和FULL/APSC model `0xbc`是不同接口 | 原`set_movie_format`在`0x2e42094`仅接受aspect1/2；aspect0静态必达`0x2e420a8`断言，源行`0x2246` |
| 普通MPR | 原`g_videoParamComb`13×24B，没有3:2；原`SetEncOpenParam`确实把该表宽高写入普通EncOpen | 无现成3:2普通录像组合；不是修改显示比例或still菜单就会改变 |
| 编码器配置 | 原CreateCh固定689行、HEVC二级316项均无3:2；222条HEVC行的ID和几何均可唯一关联 | 通用6K/8K模板不证明FX30产品、原sensor或连续编码支持 |
| 输入／缓冲 | FX30 format5的canvas宽须32对齐；6192需算术padding到6208，3096需到3104。高分辨率类3有独立LD/Multi/ES容量记录 | visible、target、canvas、stride、plane和SPS需分别接通；容量记录不证明运行期分配、compressed CD／DPB或并发足够 |
| 当前QEMU | 原AP、原AP侧Avbbc及`8055001f`接收线程在既有运行中确实启动；RM/Fsys和有限DMM控制可以复用 | raw CP／avcam未执行；CMOS源码没有编入／调用；没有movie帧→codec→ES/PI→原MPR写卡的实际数据链 |

这些结果证明的是原软件的具体缺口，**没有据此断定FX30物理硬件绝对不能Open Gate**。也没有把未执行的补丁、发送返回0或已有3:2静态记录记作录像成功。

## 可复核交付

- [普通MPR真实几何与EncOpen消费者](mpr-geometry.md)，[完整13项机器清单](normal-movie-geometry.json)。
- [CP模式、CS/timing与descriptor发送路径](../../docs/analysis/opengate-sensor-binary.md)：含两组发送表、重复command0002的保留和原5002有序staged命令；不包含运行期曝光覆盖或伪造的最终wire packet。
- [AP比例、原断言与imager双向消息契约](../../docs/analysis/opengate-ap-binary.md)：movie消息共20B，aspect在payload+8／整包+16；原1/2分别转换为0/1。FULL/APSC仅是独立1B类别。
- [普通编码表、二级配置、输入布局与FX30实际DMM记录](../../docs/analysis/opengate-codec-binary.md)：修正row468/469/470的CD override为`0x46f`（4.75MiB），不套用A7C2的容量结论。
- [当前运行时消费者和ownerflow缺口](../../docs/analysis/opengate-runtime-gap.md)：区分原AP Avbbc接收线程和raw avcam执行，MPR外包48B和`count×0x98`payload，及当前实际启用的旧403d控制回复。
- [汇总证据及验收状态](evidence.json)。源码检查通过、host自测通过、原VM数据消费和成片分别记录。

## 复现只读调查

需要自己取得的同版本官方资产；本目录不包含Sony镜像或派生大库。以下命令从仓库`final/fx30-qemu/`执行，工具只读原件并将JSON输出到stdout，不加载Sony代码、不挂盘、不启动VM。sensor工具需要已安装的Python Capstone，其余使用标准库与仓库现有ELF读取器。

```bash
python3 tools/inspect-opengate.py --libmpr /path/to/original/libmpr.so
python3 tools/fx30_opengate_ap_probe.py /path/to/original/appFw.so
python3 tools/inspect-fx30-sensor.py --work /path/to/fx30-qemu-work
python3 tools/inspect-fx30-opengate-codec.py --work-dir /path/to/fx30-qemu-work
python3 tools/inspect-fx30-sensor.py --self-test
```

`fx30-qemu-work`采用原研究资产布局：`usr/lib/`、`menu-root/cp/`、`menu-root/system/`及`fw/0700_part_image/dev/`、`fw/0800_appli/setting/`。工具完整校验固定SHA；未知或修改过的原件拒绝，不把当前staging里的派生文件当原件。

可对原模式来源的尺寸做**显式条件核算**，但不能把算术通过提升为接受该模式：

```bash
python3 tools/inspect-fx30-opengate-codec.py \
  --work-dir /path/to/fx30-qemu-work \
  --candidate 6192 4128 --rate 24000 1001
```

此fps是调用方给出的假设，不是CP已验证的连续速率。原普通HEVC分支在numeric24/25/30下把6192×4128归类3，numeric50起超pixel-rate上限；3096×2064面积为其四分之一、条件归类2，但`5002`的full-FOV continuous尚未证明。

## 实现必须跨过的阻塞

1. **先建立实际录像基线。** 当前尚未固定FX30原REC输入及record-start数字ABI、完整响应和receiver消费；现有快门探针只证明callback返回。先让原AP发起一次普通录像，接明确的软件功能counterpart、真实时变CMOS帧和编码输出，再由原MPR/Fsys写虚拟卡并解码。
2. **完整画幅source契约。** 保留原5002或a000/a100的真实内容，核对有效区域、完整视场、周期单位、VSync／DMA／帧generation及ISP消费。SetMode与SetRead／提交分离；两组同尺寸模式也有95项staged差异，不靠改mode ID推断持续读出。
3. **隔离3:2功能profile的两端。** 可以明确规定新的3:2 wire byte并同时实现功能CP消费者，但不能只跳原断言。strict原1/2路径、非法值拒绝及原菜单模式保留。然后新增AP／MPR组合、原登记与查询、CreateCh及二级config，而不是改坏现有16:9行。
4. **输入／资源／文件实际消费。** 同步picture、target、padded canvas、plane/stride和全部config几何副本、时间基、RC／level／DPB／SPS；闭合`0x210/0→MC0x520→sfmc→resource`字段桥、真实DMM分配和frame／ES／PI所有权、背压与stop/drain。保存后从原虚拟卡读回整文件，独立解码核对尺寸、时间序列和四边内容。

当前没有完整Open Gate profile，没有原VM Open Gate截图、录制文件或真机兼容证明。已有独立的8字节CP选模实验，没有跳过原assert或强制能力成功；其影响面和原指令执行边界见[CP实验](cp-experiment.md)。整体目标仍未完成。

## 本轮验证

早期只读调查与后续CP实验分别记录在[evidence.json](evidence.json)和[cp-evidence.json](cp-evidence.json)。最新集中回归为**198 passed、5 subtests passed、0 skipped**，包含34项局部CP CPU检查与12项构建／canonical验收；原件前后摘要复核、四个检查器及脚本同步结果均保留。没有改变guest／QEMU运行代码、staging或既有HEVC／连拍派生库；没有对同一未变runtime重复构建或运行菜单VM。

失败记录保留：sensor检查器第一版曾按command去重，误拒绝原重复0002和第二发送表；已改为保留descriptor身份和顺序。部分raw Thumb反编译出现错误指令／跨函数结果，关键结论改用原指令比对。普通EncOpen最初追到delivery streaming，已排除并改到真实MPR主路。新FAT解析补充截断根目录拒绝测试。以上属于调查工具修正，没有把它们记成原固件运行故障。
