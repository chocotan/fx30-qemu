# FX30 CP：SetRead、提交与连续读出边界

2026-11-04；原CP SHA-256 `2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247`，地址为CP VA（raw+`0x108000`）。本页收录有界委派留下的原指令和主会话核对；委派到40轮上限已停止，主线接管记录。**没有发现需要为5002清除的SetRead模式限制，也没有因此验证连续读出。**

## 已证原路径

| 原位置 | 确认行为 | 对补丁的约束 |
|---|---|---|
| `C_Imager::SetRead@0x8e5b8e` | 校验请求，经`0x8e6788`记录／复制，调用控制器vtable+`0x38` | 不是选mode的入口 |
| `0x3532e8..0x353310` | 标记`controller+0x6e2=1`；唯一已见的mode特例早退为`mode==1`返回2 | 0880与5002本来都通过，不改这个判断 |
| 控制器参数读取 | `controller+0x690`的vtable+`0x1c`用`+0x540`模式index取得驱动记录，再消费`+0xca/+0xce` | 必须选真实mode及其整条参数，不只改宽高 |
| `0x8e9156` | gain转换；原日志标注AGC/AGD/ADnum/Mconv/FdBlm | 此函数的`0x1000`、lookup和除法不能当frame-period公式 |
| `0x35388c`提交 | 调`0x353b58/0x8e7e00/0x8e7efc`，随后在`0x3539d2/0x3539ea`发送原主表／后续表 | staged descriptor不是最终传感器包；还会被读出／曝光覆盖 |
| `0x8e6aa2` | 非零且signed(mode)<`0xa000`；0880与5002同分支 | 不能用该分类证明连续触发 |
| `0x8e6b0e/0x8e6b3a` | 分别识别a000与e000类，0880和5002都返回0 | 无证据不全局更改分类 |
| `0x8e6ab6/0x8e6b4a` | 分别识别非0/1且低于4000的mode、5000高半字节族 | 两族仍可能有上层不同调度，不能靠改门控合并 |

原提交中的`0x350cb8`调用受requested/current/history模式一致条件控制；已见内容包含计数和debug检查，尚不足以将它命名为连续采样启动器。真正时间基的既有证据仍是[sensor报告](opengate-sensor-binary.md)的`0x8e991a`及两组timing记录；物理单位和完整周期消费者未闭合。

## 本次采用的修改位置

本轮实际派生实验改[录像mapper](opengate-cp-selector.md)的模式生产者，原SetMode、SetRead、参数表、几何表、曝光及发送代码全部保留。能力查询和返回值一起由0880改5002，避免出现“查旧mode却交新mode”的不一致；不支持时保留原0820 fallback。局部原指令执行见[CP实验报告](../../report/2026-11-04-fx30-opengate/cp-experiment.md)，它没有执行SetRead或完整提交。

## 未完成实验与失败保留

私有`opengate-cp-readout/cpu_readout.py`是尚未交付的探针，曾对诊断、发送边界和等待做隔离替身；其结果不用于声称原完整SetRead／提交、P2S、RTOS或出帧已通过。原`cpu-all-attempt1/2`、`cpu-records`和stderr继续保存在`scratch/fx30-qemu-work/opengate-cp-readout/`；其中`IMG:SlvsecUpdate_Execute TimerOpenError!!`体现未建模的定时器前置，不能返回0伪装成功，也不把空stderr当整体成功。

仍需：VSync／DMA、真实时变full-FOV像素、ISP source/target/canvas/stride、帧lease与编码器消费，以及原MPR/Fsys保存后独立解码。`continuous_readout_verified`、`opengate_verified`、`capture_verified`、`recording_verified`保持false。原始CP未修改，未启动CP RTOS或真机。
