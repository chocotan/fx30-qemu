# FX30 像素位移：RAW 保存与组元数据边界

2026-11-05；本机原件静态调查；`flavor = null`。

**结论：FX30 原 MPR 确实包含像素位移 MakerNote 的真实读取消费者，原 AP 也包含组 ID／当前张号／总张数的内容模型与消费者；但本轮没有闭合“真实 4／16 张位移拍摄 → 编码器填入每帧像素位移元数据 → 原 MPR 写出的 4／16 个 ARW”的链。** 现有普通 RAW writer 可以承载这类元数据，不能因此宣称 FX30 已能拍摄像素位移。本专题尚未证明机内合成、14-bit强制或完整的4／16张成组写盘协议。**主线后续已从[产品原规则](product-rules.md)独立证明4／16模式要求RAW及Uncompressed；这闭合的是上游配置约束，尚不等于FX30实际编码器已接受该格式并写出。**

## 范围与样本

用户授权调查 FX30 像素位移是否可实现。本文只覆盖 RAW／MPR／文件及组元数据，AP 拍摄序列参见 [AP 调查](ap-sequence.md)；CP 位移控制由另一路调查处理。本轮无设备 USB／SD 操作、无 VM、无补丁、无提交。

| 原件 | 大小 | SHA-256 |
|---|---:|---|
| `appFw.so`，`runtime/analysis/ui-originals/appFw.so` | 79,032,104 B | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| `libmpr.so`，本机 `scratch/fx30-qemu-work/usr/lib/libmpr.so` | 3,517,008 B | `2ba4e927c2f9eef19802c46adbce8de3902536af300a9827b22356658924e9ce` |

下文地址均为各自 ELF VA；不是运行时绝对地址。原件没有改写。普通 `Capture → RecordStill → FSYS` 链复用 [已有审计](../../docs/analysis/continuous-shooting-pipeline-audit.md)，不在本文重新展开。

## 已证明的字段和消费者

### MPR 读回端：MakerNote `0x202f` 的 6 字节

`libmpr+0x276a30` 是从 MakerNote 解析目录填充 `DefStruct::CamMetaInfo` 的真实函数；已保存的 `app1_exif::_get_caminfo@0x276f3c` 反编译明确调用它。其明确指令如下：

| 指令地址 | 实际行为 |
|---|---|
| `0x276dac` | 输出指针 `x4 = CamMetaInfo + 0x25d` |
| `0x276db4` | 最大复制长度 `w3 = 6` |
| `0x276dbc` | tag `w1 = 0x202f` |
| `0x276dc0` | 调原字节读取器 `0xc63d8` |
| `0x276dc4` | 将原读取结果存到 `u8 CamMetaInfo+0x25c` |

`0xc63d8` 调 `0xc636c` 找 tag，按原 tag 元素数量与调用方长度的较小值逐字节复制；存在时返回 1，找不到时返回 0。因此这里不仅有字符串或未调用声明，而有原解析器和上游调用。**`+0x25c` 是存在／有效结果，`+0x25d..+0x262` 是 tag 的原始 6 字节；不能仅凭有效位非零判定完整拍摄组。** 读取器自身也没有在此核定 tag 必须恰好为 6 字节。

安装于本机的 ExifTool `Sony.pm` 将同一个 tag 命名为 `PixelShiftInfo`：前 4 字节 group ID，后 2 字节 current index／total count；源张号为 `1..4 / 4` 或 `1..16 / 16`，0 表示合成结果。此命名是**第三方格式对照**，与原指令的 tag／长度吻合；没有把 ExifTool 在其他机型上的注释提升为 FX30 拍摄结果。

| `CamMetaInfo` 字段 | 原指令证明 | 语义来源及边界 |
|---|---|---|
| `u8 +0x25c` | 原 tag 读取结果 | 原代码已证有效标记 |
| `u8[6] +0x25d` | 原 tag 原样字节复制 | 原代码已证载荷和长度上限 |
| `+0x25d..+0x260` | 6 字节载荷前四字节 | ExifTool 对照为 group ID；本轮未闭合 FX30 编码 producer 的生成规则／字节序 |
| `u8 +0x261` | 载荷第 5 字节 | ExifTool 对照为当前张号；本轮未闭合到 AP 内容模型的逐字段转换 |
| `u8 +0x262` | 载荷第 6 字节 | ExifTool 对照为总张数；本轮未闭合 4／16 模式的原编码 producer |

### AP 内容模型：真实 group／index／count 消费者

原 AP 中以下内容模型不仅有名字，也有返回真实存储地址的 accessor 和实际 caller：

| 内容模型 | 原 getter / mutable getter | 已观察到的真实消费者 |
|---|---|---|
| `content_info_is_pixel_shift_multi_shoot` | `0x293dbd8 / 0x293dbec` | `0x282c304..0x282c35c` 读内容有效标记并控制后续组信息更新 |
| `content_info_pixel_shift_multi_shoot_group_id` | `0x293dc00 / 0x293dc14` | `0x282c370..0x282c398` 写 7 B 字符串，核末字节；`0x29b717c` 有长度 ≤7 的检查 |
| `content_info_pixel_shift_multi_shoot_current_number` | `0x293dc28 / 0x293dc3c` | `0x282c438..0x282c478` 从当前内容记录读取 `u32 +0x1068` 并写模型 |
| `content_info_pixel_shift_multi_shoot_num_of_images` | `0x293dc50 / 0x293dc64` | `0x282c488..0x282c4c0` 从同一内容记录读取 `u32 +0x106c` 并写模型 |

同一记录的 `u32 +0x1064` 送到 `appFw+0x2a50d2c`，原 helper 取输入的低 6 位、再取 `bits[6..11]` 和 `bits[12..16]`，用格式串 `%02d%02d%02d`、长度 7 的 `snprintf` 生成人类可读的 6 字符＋NUL 组 ID。**AP 的 `char[7]` 是显示字符串，不是 ARW tag 里 4 字节原始 group ID，也不是 MPR 的 16 字节 UniversalGroupId。** 不能把三种对象直接当作同一个结构复制。

这些调用证明 AP 有实际组信息显示／传播消费者。`0x282c2b8..0x282c2c4` 也复制一块 `0x2d8` B 的内容元数据，但本轮没有证明该块起点及每个字节与 MPR `CamMetaInfo` 完全对应；因此**MPR `0x202f → AP +0x1064/+0x1068/+0x106c` 的完整转换函数仍未闭合**。这点不能省略。

## 原 RAW 写入边界已证到哪里

`appFw+0x2e78ee8` 的原 `RecordStill` wrapper 将输入里的 RAW slot0／slot1 指针写入 `mpr::recordStillInParam`：

| AP wrapper 输入 | 原 `recordStillInParam` | 原指令 |
|---|---|---|
| `u64 +8` | `p_rawInfo[0]`，`u64 +24` | `0x2e78f8c..0x2e78f94` |
| `u64 +32` | `p_rawInfo[1]`，`u64 +32` | `0x2e78fb4..0x2e78fb8` |

这些是**两个媒体 slot 的图像信息指针**，不是像素位移“第 1／第 2 帧”，也不是 4／16 帧数组。随后调用原 `mpr::RecordStill@0xe9624`，使用既有每帧记录队列和异步 writer。

原 `stillrecord::_make_add_if_t@0xe3838` 的 RAW 分支选取真实 `DefStruct::RawInfo`。`+0xe3eec..0xe3f30` 用 EXIF source 描述符的 handle 和 offset 取得原数据地址；`+0xe3f4c..0xe3f88` 将各 EXIF 子区域的 offset／length 换算成输出 `still::add_if_t` 的真实指针。非编辑路径的 extended MakerNote 描述符还有以下原字段，已按 `0xe41fc..0xe4210` 核对：

| 被选中 RawInfo／EXIF source 字段 | 消费及输出字段 |
|---|---|
| `u32 +0x00`，主 EXIF source handle | `0xe3eec` 取值，`0xe3efc` 交原 DMM 地址解析器 |
| `u32 +0x04`，主 EXIF source offset | `0xe3f24` 取值，加原映射基址形成输出 `u64 add_if+0x00` |
| `u32 +0x84`，extended MakerNote offset | `0xe41fc` 取值，分别加逻辑／物理基址，写 `u64 add_if+0x70/+0x78` |
| `u32 +0x88`，extended MakerNote length | `0xe41fc` 取值，`0xe4204` 写 `u32 add_if+0x68` |

这里保留的是整个原 MakerNote 子区域，没有在这段写入参数构造器内逐项重建 `0x202f`。RAW 分支另有开发信息、RAW 主数据、缩略图等独立描述符，不能拿空结构或普通 JPEG 指针代替。

**因此已证有接收上游 EXIF／MakerNote 字节的原 RAW 写入参数消费者，但未证它会替像素位移自行生成 group ID／index／count。** 本轮 `recordStillInParam` 已核字段没有提供可直接认定为独立 PSMS mode／frame-index／total 的入口；不能把其他控制字、媒体 ID 或通用 grouping 字段强行命名为 PSMS 字段。

MakerNote `0x202f` 在读回端直接来自原 EXIF blob。要证明真实写盘，仍需从编码器／still-info 的 producer 闭合：生成或引用哪块带该 tag 的 EXIF source、生命周期如何延续到 MPR、输出 tag 与各帧位移身份如何对应。本轮没有实际 ARW 文件可用于读回佐证，故结论只到静态消费者。

### 4／16 张协议与分组状态

像素位移专属 `cap_data_entry_proc_pixel_shift_multi_shoot@0x2dba1cc` 的已保存原指令表明它构造一次 Capture 输入后调用 `0x2ddaca4`，成功分支又调用 `mpr_GroupingEnd` wrapper `0x2ddad24`（`+0x2dba300..0x2dba304`）。这证明它有专属登记分支；**不能把这里的 GroupingEnd 当作“全部 4／16 张已写完”，也不能仅凭调用一次 Capture 推定组身份协议。** 序列的详细模式／计数由 [AP 调查](ap-sequence.md) 承接。

MPR 的 `sidb::IssueGroupId`、`UniversalGroupId::CreateUniversalGroupId` 和通用拍摄分组均存在，但不具有已证 PSMS 专属性。本轮未将 SIDB 普通连拍组号与 `0x202f` 的 group ID 等同。

## RAW、压缩、位深和合成判定

| 问题 | 本轮可证明的结论 | 尚缺什么 |
|---|---|---|
| 原 MPR 能不能处理 RAW／ARW？ | 有 RawInfo、原 ARW 实现和异步 writer；属于既有普通链 | 真实 PSMS 数据是否实际到达 |
| 有没有 PSMS 组／序号／张数消费者？ | MPR `0x202f` 真实解析；AP 独立 group/current/count 实际消费 | 两端之间的完整逐字段转换及编码端 producer |
| 是否有原 MPR 一次写 4／16 张的专用 API？ | 本轮未证；已见 RAW slot0／1 是媒体槽，不是张数 | 原序列逐帧消息、每帧记录身份、最终落盘配对 |
| 是否强制 RAW？ | 原产品排除图已由另一专题核实4／16模式仅允许RAW；本专题没有执行编码器 | capture参数选择、CP实际帧及RAW成片 |
| 是否强制未压缩或某种 RAW 压缩？ | 原规则明确限制为Uncompressed，三个RAW类型PID的整体产品支持又为0；配置联动与实际编码须分验 | 原getter联动、实际压缩器输入和独立RAW解码 |
| 是否强制 14-bit？ | **未证** | 原采样／RAW 编码深度设置和 ARW 实际解析 |
| 是否在机内合成？ | 本轮没有闭合机内 4／16 帧融合消费者 | 原合成器输入、算法及输出来源关联 |
| 是否由电脑离线合成？ | 本轮源证据支持“逐帧 RAW 携带组信息”的数据形态；不能仅靠这些指令证明桌面软件流程 | Sony 桌面软件／官方流程的独立材料及 FX30 ARW 的兼容验证 |

本轮没有调用网络查询官方说明。ExifTool 对 `index=0` 的“composed”解释仅说明格式能够标记合成结果，**不说明合成发生于机内还是电脑**。后续若采用 Sony Imaging Edge 的离线流程，应独立核实其支持的机型／尺寸／RAW 压缩条件，不能把其他受支持机型的说明视作 FX30 已兼容。

建议实现目标先限定为：**真实位移 4／16 次 → 每次一份可独立解码的原 RAW → 共同原始 group ID、完整且不重复的 index、count=4／16 → 原 writer 成功与读回一致 → 桌面合成实际消费。** 机内合成不属于本轮已证能力。

## Evidence → Finding → Path

| Evidence | `source_ref` | 结论 |
|---|---|---|
| E-imports / E-exports | 两原件 `readelf -Ws`；MPR 导入 Fsys API、C／pthread 库；导出 RecordStill、Capture、`app1_exif::_get_caminfo`、`app_arw::get`、`libarw::get` | 存在真实库边界；导出名不替代调用证据 |
| E-tag | MPR `0x276dac..0x276dc4`、`0xc63d8`；`app1_exif::_get_caminfo` 的已保存反编译调用 | F1，`n/a_re`，高置信：像素位移格式 tag 的原读回消费者和有效位／6 B 载荷已证；字段生成未证 |
| E-content | AP `0x282c304..0x282c4c0`、`0x293dbd8..0x293dc74`、`0x2a50d2c` | F2，`n/a_re`，高置信：组／当前张号／总张数的内容模型有真实消费者；与 MPR 原 blob 的完整转换待闭合 |
| E-raw | AP `0x2e78f8c..0x2e78fb8`；MPR `0xe3eec..0xe3f88`、`0xe41fc` 附近 | F3，`n/a_re`，高置信：原 RAW writer 接收上游元数据；未证专属 PSMS tag 构造 |
| E-no-runtime | 本轮范围记录 | F4，`n/a_re`，状态：未验证；没有动态原帧／RAW 文件，不能认定成功 |

P1（`path_type=callflow`）：编码器／CP 的有效 RAW 与 EXIF producer（未闭合）→ 原 RawInfo 指针 → MPR RAW 写入参数 → 原 ARW／FSYS（普通链已有静态证据，PSMS 实际消费未验证）→ MPR `0x202f` 解析（已证）→ AP 内容 group/current/count（消费者已证，二者转换未闭合）→ 离线合成（未验证）。

## 复核方法与本机证据

本轮临时反汇编／反编译仅保存在项目根的 `scratch/fx30-qemu-work/pixel-shift-raw/`，不包含在公开交付中。关键文件为 `raw-exif-source.asm`、`ap-recordstill.asm`、`makernote-read.asm`、`makernote-group-read.c`、`metadata-getters.c`、`ap-metadata-producer1.asm`、`ap-group-id-format.asm`、`ap-psms-data-entry.asm`、`mpr-symbols.txt`、`appfw-symbols.txt`。Kuna 伪代码仅作导航，关键结论按 objdump 原指令核对。

在项目根可用以下命令独立复核关键边界：

```bash
sha256sum final/fx30-qemu/runtime/analysis/ui-originals/appFw.so scratch/fx30-qemu-work/usr/lib/libmpr.so
readelf -Ws scratch/fx30-qemu-work/usr/lib/libmpr.so | c++filt

aarch64-linux-gnu-objdump -d --start-address=0x276da8 --stop-address=0x276dc8 scratch/fx30-qemu-work/usr/lib/libmpr.so
aarch64-linux-gnu-objdump -d --start-address=0xc63d8 --stop-address=0xc6454 scratch/fx30-qemu-work/usr/lib/libmpr.so
aarch64-linux-gnu-objdump -d --start-address=0x282c300 --stop-address=0x282c4cc final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2a50d2c --stop-address=0x2a50d48 final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
```

时间线：原件 SHA／导入导出核对 → 原 RAW EXIF 参数消费核对 → MPR MakerNote tag 及字节读取器核对 → AP 内容组字段与格式化消费者核对 → 记录未闭合的 producer／写出／合成／强制 RAW 条件。尝试从非函数入口 `appFw+0x29b6c00` 反编译曾因 256 MiB 函数内存上限失败；未将该失败输出作为证据，改查保存的有界汇编。`0x203b` 的 15 B tag 也曾作为候选检查，随后没有认定为 PSMS；此处采用实际 `0x202f` 的 6 B 路径。

**收尾：本轮只产出静态报告。上游RAW／Uncompressed原配置要求已由产品规则专题闭合；真实4／16张ARW、实际编码器输入／位深、电脑或机内合成均未验，所有PSMS成片成功标志保持未验证。**
