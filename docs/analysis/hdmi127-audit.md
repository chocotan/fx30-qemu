# FX30 HDMI 0x127 有界核查

`0x127` 确认为 **HDMI MSGID_REG_INH_OBSERVER**。原 AP 正在等同步注册完成，不是在等 HDMI 出图、hotplug 或 ready。FX30 原请求/完成模板与已有 A7C2 `hdmi-video-state.c` 的注册分支一致。独立功能模型已交付；未改主 observer/build、未启动 VM、未提交。本文仅记录静态证据和 host 自测，不能据此声称原 AP 已消费回复或 UI 已出图。

| 项目 | 确定值/处理 |
|---|---|
| 请求目的 | `0x909a015a` |
| 请求体 | LE `u16 {0x2500,0x0127,12,1}; u32 +8=0x802a0116` |
| completion 体 | LE `u16 {0x2500,0x8127,12,1}; u32 +8=0` |
| completion 全字节 | `00 25 27 81 0c 00 01 00 00 00 00 00` |
| completion 目的 | **请求的 OSAL source**；本次实测为 `0x81cf618d`，不可写死 |
| completion source | 模型设为 `0x909a015a`；该同步 receiver 不校验 source |
| 未来抑制因素通知目的 | 请求 body 的 `u32 +8`，即 `0x802a0116` |
| 未来通知 source | `0x91ca0816`；原 `task_hdmi` 确实校验此值 |

`frame=0x2500`、`command=0x8127`、`bytes=12`、`flags=1` 分别位于 `+0/+2/+4/+6`，`+8` 才是 completion 状态。`flags=1` 不能解释成另一个 ACK 包。同步 completion 和异步通知使用不同目的/source，不能混发。

## Evidence → finding → callflow

地址均为对应 ELF 的 VA，运行时加 load bias。

| 证据 | 位置与内容 | 结论 |
|---|---|---|
| E1 | `appFw+0x2def6c8..0x2def738` 构造请求，同时预填 `{2500,8127,12,1,EFFFFFFF}` 返回模板 | F1：完成码确实为 `0x8127`，长度 12；不是根据 `command\|0x8000` 猜测 |
| E2 | `+0x2de720c` 建临时 dynamic ID；`+0x2de73e8` 将它写为请求 source；`+0x2de7490..0x2de74c4` 在同一 ID 以 timeout `-1` 接收，拷贝调用者要求的 12 字节、释放回复，回收 dynamic ID | F2：等的是同一临时队列上的同步完成；receiver 未验证 source/header/size，所以服务必须提供正确完整包 |
| E3 | `+0x2def73c` 只取 completion `+8`；`+0x2de58bc` 状态转换对 `0/1` 返回成功，`EFFFFFFF` 返回错误 `0x8a` | F3：模型用 `status=0`；不能保留 sentinel，也不能把通知 SID 回显为状态 |
| E4 | 字符串 `+0x3966a20/+0x3966a4a/+0x3966a77` 明文 `Send/Success/Failure HDMI MSGID_REG_INH_OBSERVER`；`+0x2de89e4` 经 `+0x2dd16e4` 调用 E1 | F4：确定注册语义。`+0x2de899c..0x2de89b4` 先创建 `task_hdmi`，再注册；`+0x2de8df0` 在 `resume` 路径重复注册 |
| E5 | `+0x2de5280` 为 `task_hdmi`，循环收 `0x802a0116`；`+0x2de52d4..0x2de52dc` 比较 source `0x91ca0816`，处理体中 `u32 +4` 因素 ID、`u32 +8` 状态，随后释放通知 | F5：这是独立长驻通知生命周期；注册 completion 不需要生成因素变化通知 |
| E6 | `libObj+0xdbdb8` 是独立的 `0x2500/0x100` 请求，不能当 `0x127` 证据；`libInfraAvbbc` 的 `midConvTableFromHdmi` (`0x16bca8`) 无 `0x8127`，通用转换器在 `0x14128c` | F6：这次注册由 appFw 自己同步处理，不能套用 Avbbc 的其它 HDMI response MID |

P1 (`callflow`)：初始化/恢复 → E4 → E1 构造注册 → E2 向命令队列发送并等待临时 ID → 服务保存 observer → 正确 completion 发回临时 ID → E2 复制/释放 → E3 读取状态。E5 的因素通知接收独立运行。F1–F6 均为 `n/a_re`、静态已核，置信度高；VM 消费未在本任务验证。

A7C2 权威对照：`final/a7c2-re/report/2026-10-17-qemu-native-camera/runtime/analysis/device-models/hdmi-video-state.c` 的 `full_hdmi_video_state_dispatch()`，`0x0127` 分支保存 `registered_condition_sid` 并写 13 个 condition destination，completion 同上。**FX30 以上三份 AP 库证明线格式和接收端一致，没有独立重证 FX30 CP 内部 13 槽布局。** 当前单 observer 字段足以表达全部通知的共同目的；不移植 strict/history/HPD/Connect 状态机，不虚构 13 条通知。

## 最小文件与接线

[fx30-hdmi-service.h](../../guest/ui/fx30-hdmi-service.h) / [fx30-hdmi-service.c](../../guest/ui/fx30-hdmi-service.c) 提供 `fx30_hdmi_register_reply(state, request, size, reply)`：仅接受上述精确 12 字节请求，保存 `state->inh_observer` 并生成 completion。重复注册幂等；其它长度、header、目标和空指针返回 `-1024`，状态与输出不变。仅保存注册，不制造 cable/ready/因素变化。

主线自行将源文件加入构建，在既有 `0x909a015a` 路由接 `0x2500/0x127`：从**请求 metadata** 取回复目的，先分配 12 字节回复，调用 helper，设置回复 source 为 `FX30_HDMI_COMMAND_QUEUE`，用原 send 发送。send 成功后按原约定释放命令请求；失败释放新回复并保留调用者请求，不能同时投递原请求造成重复消费。helper 不执行 send/free，caller 须串行访问 state。未来真实因素变化的通知必须另行实现并由 E5 验证，当前注册成功不能被报告为 HDMI output 已恢复。

## 验证与复现

host 自测已通过：精确 completion、登记与重复登记；逐字节损坏 12 个字段/字节均拒绝；短包/长包/空指针拒绝且不改状态/输出。AArch64 `-Wall -Wextra -Werror -pedantic` 对象编译通过。

从项目工作目录执行：

```sh
cc -std=c11 -Wall -Wextra -Werror -pedantic -DFX30_HDMI_SERVICE_SELFTEST final/fx30-qemu/guest/ui/fx30-hdmi-service.c -o scratch/fx30-hdmi127-audit/service-selftest
scratch/fx30-hdmi127-audit/service-selftest
aarch64-linux-gnu-gcc -std=c11 -Wall -Wextra -Werror -pedantic -c final/fx30-qemu/guest/ui/fx30-hdmi-service.c -o scratch/fx30-hdmi127-audit/fx30-hdmi-service.o
aarch64-linux-gnu-objdump -d --start-address=0x2def6c8 --stop-address=0x2def754 scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x2de7490 --stop-address=0x2de74e4 scratch/fx30-qemu-work/usr/lib/appFw.so
```

只读目标为用户指定本机 AArch64 ELF；授权范围仅静态核查、新建独立功能模型及本机编译测试，网络关闭，无真机/SD/VM操作。导入/导出锚点通过 `objdump -T` 核对：appFw 导入 OSAL send/receive/size/source/dynamic-ID 与 `uxengine_init2`；libObj 导出 UX，Avbbc 导出上述 MID 转换器。定向反汇编保存在 `scratch/fx30-hdmi127-audit/*.selected.dis`。本轮顺序为核 producer/receiver → 核生命周期与 A7C2 对照 → 新建 helper → 自测/交叉编译。

| 原样本 | SHA256 |
|---|---|
| appFw.so | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| libObj.so | `b8c1cd83c697bc849534f11cd96a898ce2fc72b4b16256de155c07b307a455c6` |
| libInfraAvbbc.so | `87a2246084567abca0e43228b5289bc728839a13ab4251e92828ea4c463e3c26` |
