# FX30 启动 10B 032d：ADF HDMI 音频格式配置

本次卡住的请求确认为 `adf_set_hdmi_format`，位于原冷启动 `model::sequence_cold_boot::init_hdmi()`。可用的最小功能模型是保存 HDMI 音频格式选择 0/1，返回原协议的 **12B `200d:132d` completion，状态 0**。这是配置状态的功能模拟，不代表 HDMI 音频输出、ASIC 配置或显示完成；原 AP 消费回复和 UI 出屏仍待主线验收。本调查仅静态分析用户指定的 FX30 AP/CP 原件，新增独立 helper 和 host 自测，未改主 observer/build、未运行 VM、未提交。`flavor=null`；本任务不是漏洞/恶意代码报告，不适用 ATT&CK。

## 立即接线

| 项 | 精确值 |
|---|---|
| 请求目的/source | `0x92840747` / 原请求 metadata 的动态 source，本次为 `0x81cf615f` |
| 请求长度与封套 | LE `u16 {0x200d,0x032d,10,0x8001}` |
| body | `u8 +8 = format`，合法 0/1；本 AP producer 的 `u8 +9 = 0` |
| 当前完整请求 | `0d 20 2d 03 0a 00 01 80 00 00` |
| 完成封套 | LE `u16 {0x200d,0x132d,12,0x8001}` |
| 成功完成字节 | **`0d 20 2d 13 0c 00 01 80 00 00 00 00`** |
| 完成状态 | `u32 +8 = 0`，与 request 的格式字段不同；不能回显 format 为 status |
| 完成目的/source | 目的取原请求 OSAL source；source 为 **`0x92840747`**，有 CP 发送器直接证据 |

外层完成码是 `0x132d`，不是 `0x832d`；flags 是 `0x8001`。不要套 A7C2 `adf_set_output` 的 26B 请求、20B 配置或其音频输入/输出状态机。

交付文件为 [fx30-startup-service.h](../../guest/ui/fx30-startup-service.h) 和 [fx30-startup-service.c](../../guest/ui/fx30-startup-service.c)：

```c
int fx30_startup_adf_reply(struct fx30_startup_service *state,
                           const unsigned char *request, unsigned int size,
                           unsigned char *reply);
```

`state={0}` 表示格式尚未配置。helper 只接受上述精确 10B 封套及 0/1 格式，保存 `hdmi_format` 并置 `configured=1`，写 12B completion。长度、header、reserved、selector 或指针无效返回 `-1024`，状态和输出不变。重复设置幂等，0→1→0 会更新同一状态；不生成 HPD/ready/画面/音频事件。输出必须至少 12B，helper 不分配、不发送、不释放。

主线只需将源文件加入已有构建，在 `destination == FX30_STARTUP_ADF_QUEUE` 的对应路由调用。先从原请求 metadata 读取 source，并准备 12B OSAL 回复和一个 state 副本；helper 对副本成功后，用 `0x92840747` 作回复 source、向原请求 source 发送，成功后提交 state 副本并按现有所有权约定释放原请求。分配/发送失败应释放自己的新回复，保留原请求/故障证据，不提交副本。调用者串行访问 state；不能在本请求发 completion 后又走旧 fallback。当前源 `0x81cf615f` 不能写死。

## Evidence → finding → path

AP 地址为对应 ELF VA，运行时加 load bias。FX30 CP 原件开头 ARM stub 的 literal 为 `0x0010800c`，这里以 `CPVA = raw + 0x108000` 映射；下表 CP 代码以 Thumb 解码。不能混用 A7C2 的 CP 文件/地址。

| Evidence | 原始位置与行为 | Finding |
|---|---|---|
| E1 | `appFw+0x2b7489c..0x2b74930`，函数名字符串 `+0x39215e8` 为 `void model::sequence_cold_boot::init_hdmi()`；`+0x2b748fc` 写输入 0，`+0x2b74908` 调 `+0x2dd00e4`，返回后检查结果为 0 | F1：当前 0 请求是原冷启动 HDMI 初始化配置，不是 set_output 数据面请求 |
| E2 | `appFw+0x2dede98..0x2dedf30`；`+0x396b2d0` 是 `adf_set_hdmi_format`，`+0x2dedeb8..0x2deded0` 写完整 8B header；`+0x2deded8` 仅当输入 enum==1 时置 body+8 为 1 | F2：请求固定 10B，body 是格式选择 0/1；AP 的其它 enum 统一编码为 0。原 request+9 由 `strh wzr` 保证为 0 |
| E3 | `appFw+0x2dedf00..0x2dedf14` 设目的 `92840747`，request bytes 10，reply bytes 12，调用 `+0x2de7244`；`+0x2dedf18` 读取 reply+8 并经 `+0x2de4710` 转换 | F3：完成需完整 12B，最后 4B 是状态，不是格式回读 |
| E4 | `appFw+0x2de73e8..0x2de74c4` 将新 dynamic ID 设为 request source，send 后在同 ID 无限等待，固定复制调用者要求的 12B，free 回复并释放 dynamic ID；`+0x2de4750/+0x2de4760` 的 0x00580000/0 路径到 `+0x2de4868` 返回 0 | F4：必须回原 metadata source；receiver 未校验回复 source/header/长度，不能利用这一宽松性省略协议。状态 0 被原 AP 明确接受 |
| E5 | `CPVA 0x1b5cc8..0x1b5d6a`，明文 `SendADF_OutSetHDMIFormat` 位于 `0x1b5d84`；取外包 `u8 +8`，构造内部 `u16 {2004,0304,12,1}` 和 `u32 +8=format`，送 `0x9058003f` | F5：外层 032d 是 HDMI audio-format 的 relay；内部 code 为 0304，非 26B set_output |
| E6 | `CPVA 0x164590` 从内部容器+0xa 取 MID；TBB 的 0304 项跳 `0x164624`→`0x164838`。handler 在 `0x16484c..0x164860` 限定 selector≤1；调用 `0x600c4a`/`0x600c84`，否则 status=`0xe002` | F6：真正源 handler 已定位；单一 0/1 配置是可用状态模型，无需解 ASIC 布局 |
| E7 | `CPVA 0x600c4a` 返回对象 `0xfc7b0c`；`0x600c84..0x600cac` 将内部格式的 4 个字节写到该对象+8..+11 并返回 0 | F7：合法配置有真实状态写入，不是空 ACK；功能模型以保存格式表示此配置消费。CP 原对象位于文件映射区，可读其静态数据，但本轮不以文件初始化值推断运行时状态 |
| E8 | `CPVA 0x164864..0x16486a` 调 `0x609546(owner,3)`；随后 `0x164872..0x1648bc` 构造内部 `2004:8304 / len12 / flags1 / status=setter result` 并发送 | F8：配置还通知原音频输出控制器；它可能比较/排内部 013d 工作。本最小模型只承诺配置存储，不实现其音频工作/AVIO 行为。原 handler 发完成时没有等待此异步工作作为本命令的完成条件 |
| E9 | `CPVA 0x1af8be` 调 HDMI-format relay；同步发送失败经 `0x1af8dc` 调 `0x632fc6` 返回错误；正常响应分发的 `0x1b00a0..0x1b00a6` 读取内部 completion+8，event selector `0xc1` 调同一个完成器 | F9：状态从内部完成透传；主线无需制造另一个 ready 通知 |
| E10 | `CPVA 0x632fc6..0x633018` 明确构造 `u16 {200d,132d,12,8001}`，写入传入的 32 位 status；`0x1b2750..0x1b27d4` 选择原接收者、alloc/copy，`0x1b279e..0x1b27a6` 明确设 source=`92840747`，最后 send | F10：外层完成码、长度、flags、状态位置与 source 均有原 CP 指令证据，不是由 request code 做 OR 推断 |

P1（`callflow`）：原冷启动 init_hdmi 输入 0 → AP wrapper `2dd00e4` → producer `2dede98` → generic `2de7244` → CP `SendADF_OutSetHDMIFormat` relay → 内部 `2004:0304` handler `164838` → 配置 owner+8 更新并通知音频控制器 → 内部 `8304` 状态 → 外层完成器 `632fc6` → `200d:132d` 回原 dynamic source → AP 复制12B、读取 status、原冷启动继续检查结果。E/F 适用性均为 `n/a_re`，局部静态结论置信度高；本轮没有原 VM 消费证据。

## 可复核结果与限制

host 自测通过：当前 0 请求的完整 12B 成功回复；0→1→重复1→0 状态；逐字节破坏封套/reserved；越界 selector、所有短包、长包、26B 同 MID 包、空指针全部拒绝，拒绝时状态/输出不变。strict C11 `-Wall -Wextra -Werror -pedantic`、ASan/UBSan 和 AArch64 对象编译通过。没有改现有服务、caller、observer、配置或 exports；本任务明确将接线留给主线。

AP 用 Kuna 定点反编译成功，结论与原 AArch64 指令交叉核对。CP 整 raw-image 的 12 秒调用超时（rc124）；有界 relocatable wrapper 初次因合成地址未映射失败（rc1），改为 executable 后虽 rc0，却输出 `halt_missing`/out-of-bounds，没有可用 CP 伪代码。这些失败均保留，CP 结论只引用原 bytes/Capstone Thumb 反汇编，未把失败反编译当成证据。技能引用的 `../tool-index.md` 与 `../field-journal/precedent-reverse.md` 在该安装层级缺失，本轮使用已安装的 `/usr/bin/kuna`、GNU binutils 和 Python Capstone，没有启动 IDA 服务或安装工具。

本地中间证据统一在 `scratch/fx30-qemu-work/derived/startup032d-audit/`：`ap-032d.c`、`selected.asm`、`source-pins.json`、CP 反编译诊断及独立测试二进制。原件未写入，未将固件/原始输出加入公开代码目录。

从项目顶层复现：

```sh
cc -std=c11 -Wall -Wextra -Werror -pedantic -DFX30_STARTUP_SERVICE_SELFTEST final/fx30-qemu/guest/ui/fx30-startup-service.c -o scratch/fx30-qemu-work/derived/startup032d-audit/service-selftest
scratch/fx30-qemu-work/derived/startup032d-audit/service-selftest
aarch64-linux-gnu-gcc -std=c11 -Wall -Wextra -Werror -pedantic -c final/fx30-qemu/guest/ui/fx30-startup-service.c -o scratch/fx30-qemu-work/derived/startup032d-audit/fx30-startup-service.o
aarch64-linux-gnu-objdump -d --start-address=0x2dede98 --stop-address=0x2dedf30 scratch/fx30-qemu-work/usr/lib/appFw.so
kuna decompile scratch/fx30-qemu-work/usr/lib/appFw.so 0x2dede98 --addr --mode reliable
python3 - <<'PY'
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN
p = Path('scratch/fx30-qemu-work/menu-root/cp/cpapp-b.bin').read_bytes()
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)
for lo, hi in [(0x1b5cc8, 0x1b5d6a), (0x164838, 0x1648e6),
               (0x600c4a, 0x600cc6), (0x632fc6, 0x633018),
               (0x1b2750, 0x1b27d4)]:
    for i in md.disasm(p[lo-0x108000:hi-0x108000], lo):
        print(f'{i.address:x}: {i.mnemonic:8} {i.op_str}')
PY
```

| 原件 | SHA256 |
|---|---|
| FX30 appFw.so | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| FX30 libObj.so（本轮只读身份核验，未作为 032d 协议证据） | `b8c1cd83c697bc849534f11cd96a898ce2fc72b4b16256de155c07b307a455c6` |
| FX30 libInfraAvbbc.so（本轮只读身份核验，未作为 032d 协议证据） | `87a2246084567abca0e43228b5289bc728839a13ab4251e92828ea4c463e3c26` |
| FX30 cpapp-b.bin | `2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247` |

当前剩余验收：主线注册此配置模型、原 AP 收取/释放 132d、原冷启动继续，以及原 GPE raster 的 UI 出屏证据。未证明 HDMI 线缆/音频 ready、物理 ASIC 兼容性或拍照录像，本 helper 不提升这些状态。
