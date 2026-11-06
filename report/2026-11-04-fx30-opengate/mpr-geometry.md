# 普通MPR录像几何：原表与实际消费

这是open gate调查的原件检查结果，**不是open gate补丁或实现通过**。本轮没有修改固件、运行真实设备或把静态表解释为传感器能力。

## 已证的普通录像边界

FX30原`libmpr.so`：3,517,008 B，SHA-256 `2ba4e927c2f9eef19802c46adbce8de3902536af300a9827b22356658924e9ce`。ELF导出对象`mpr::g_videoParamComb`位于VA `0x2cb138`，大小312 B，共13×24 B，字段为：

```text
codec:u32, width:u16, height:u16,
aspect:u32, color:u32, bitdepth:u32, gop:u32
```

独立读取`.dynsym`确认该名字、对象类型、VA和长度后，完整枚举13项；没有使用全文件宽高盲搜。尺寸全集为：

| 像素尺寸 | 实际像素比例 | 原组合索引 |
|---|---|---|
| 3840×2160 | 16:9 | 0、2、5、7、9 |
| 1920×1080 | 16:9 | 1、3、6、8、10 |
| 7680×4320 | 16:9 | 4（generic HEVC条目，不证明FX30硬件支持8K） |
| 1280×720 | 16:9 | 11 |
| 4096×2160 | 256:135 | 12 |

此普通录像组合表中没有3:2条目。索引8虽然存在几何字段，原`GetVideoResolution`对它返回`0xff`；不能仅因数组有一行就说全部13项都可正常使用。

## 原函数真正使用这些字段

原导出`mpr::SetEncOpenParam@0xd13f8`（628 B）从`execEncOpen_t+0x764`取得VideoParamComb，索引`g_videoParamComb`，明确将行`+4/+6`的u16宽高写到`AvbbcApi_EncOpen+0x68/+0x6a`。`+0x80/+0x81`由原帧率转换填入，`+0x82`为画质，`+0x83`经过比例查询和转换，`+0x94/+0x95`为chroma/bit长度。这里的尺寸不是静态照片aspect参数，也不是显示overlay。

`mpr::GetVideoParamComb@0xc9e84`接收codec、resolution、color、depth和GOP，没有单独宽/高或3:2读出参数。其无法匹配分支返回13；`CheckMovieRecParam@0xcc4d4`把13作为非法VideoParamComb检查。若新增组合，至少要共同处理索引/合法性边界、多个属性查询表及原writer/编码匹配消费者，不能把原表的一行宽高改大就宣称完成。

原`GetVideoResolution@0xd0c74`索引VA `0x2cbbf8`的13B，原字节为：

```text
03 02 03 02 04 03 02 03 ff 03 02 01 06
```

原`GetVideoAspect@0xd0d1c`对组合0..7及9..11返回1、组合12返回5、组合8及其它值返回`0xff`。原`ConvertVideoAspectForAspectRatio@0xd0800`用`0x2cbbf0`的6B映射`02 03 00 01 00 04`。这些数值分别记录为原aspect code，检查器不靠名称猜测把某一代码叫作完整CMOS画幅读出。

## 消费者范围摘要

以下为RX VA等于文件偏移的完整原范围SHA-256，可独立复核：

| 原范围 | SHA-256 |
|---|---|
| `GetVideoAspect [0xd0d1c,+196)` | `c96953ea4713ba27d61b0313d15134e06444e44f287a013e45c328529af0fcb4` |
| `GetVideoResolution [0xd0c74,+168)` | `6b75e4ea9d4610c2cd82e7fbecc3dbf400f5b892ed30a106073eb7cd66cacec5` |
| `SetEncOpenParam [0xd13f8,+628)` | `b8327b24208d883d6381d0e5d118b5ae64542a04c61ac61a79ea464601e23887` |
| `g_videoParamComb [0x2cb138,+312)` | `5ce088a5cedd468cbf3ebd997449a3ca5d7ce3795ef3d3b9ceabca835d25176b` |

分析负结果保留：主线最初追到appFw `mc_avsc_enc_open_i@0x2de7500`，它的尺寸来自`setting_delivery_image_quality_set_resolution`，是delivery/streaming构造路径，不当作普通MP4主路。真正普通几何消费由上述libmpr导出函数和原av-cam表继续核对。

## 复现

在`final/fx30-qemu/`运行：

```bash
python3 tools/inspect-opengate.py --libmpr /path/to/original/libmpr.so
python3 -m pytest runtime/analysis/test_fx30_opengate_inventory.py -q
```

固定原件的结构化结果见[normal-movie-geometry.json](normal-movie-geometry.json)。工具只读，校验完整原SHA和导出对象，没有写入或加载Sony库；输出的`opengate_verified/capture_verified/recording_verified`均为false。

本段不能证明物理encoder不支持3:2，也不能证明完整传感器模式不能持续读出；它确定的是**当前原普通录像AP→MPR几何没有现成3:2组合**。传感器、ISP实际full-height帧、CreateCh、DMM、时间基、原文件写回与独立解码仍须分别接通。
