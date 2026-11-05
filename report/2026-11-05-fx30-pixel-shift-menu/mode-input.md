# FX30 像素位移验收：原曝光模式输入与 Shoot Mode 弹窗

**主线后续运行结果：** `raw0x71c7`已在原QEMU打开本页所述Shoot Mode画面，初始原getter为Movie5；`UP → ENTER`实际选择M4。随后4／16像素位移菜单及18个间隔原getter均通过，见[开发报告](README.md)。实体MODE按钮硬件映射仍未验证。下文保留静态调查阶段的来源与预测。

结论：主线可放行 **InfraInput raw `0x71c7`**，通过现有原 App callback 提交完整短按 `1 → 0`，让原厂转换器产生曝光模式事件，尝试从原拍摄页进入 Shoot Mode 引导，再由原导航键选择 P/A/S/M。原菜单 owner 为 **`0x485`**，包含 Intelligent Auto、P、A、S、Manual 等10行。

**本调查确认了输入接口中的曝光模式事件，未确认实体 MODE 开关到该 raw 的硬件映射。** 不应把它称为已验证的物理 MODE 键码；也没有足够证据排除 Touch Fn／可分配功能先被转换成同一个事件。QEMU 尚未发送此键，弹窗实际显示、选择成功及像素位移解禁仍由主线验收。

本次只读原件及已有调查产物；未改 `guest/ui/fx30-input.c`、`tools/run-ui.py`，未改排除规则、原参数或 setter，未运行 QEMU、未接相机、未提交。

## 原件与地址

- ELF：`scratch/fx30-qemu-work/usr/lib/appFw.so`，79,032,104 B。
- SHA-256：`72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`。
- 下文地址均为该 ELF 的 VA。第二个 LOAD 的 VA 与文件偏移相差 `0x10000`；数据地址不能直接作为文件偏移。
- 私有工件仅保存在项目根的 `scratch/fx30-qemu-work/pixel-shift-mode-key/`；本文不附固件或完整反编译。

## E1：原订阅、raw 到 canonical、动作表

| 环节 | 原 VA | 原内容／含义 |
| --- | --- | --- |
| 默认1086项导航订阅表 | `0x2f99440` | `{raw,event,condition}`，每项12 B |
| 该键订阅，第444项（从0计） | `0x2f9a910` | `{0x71c7,0x71c7,0x7ffffffe}` |
| raw → canonical | `0x2f9e0a8` | `{0x71c7,0x1c0}` |
| canonical名字记录 | `0x416a948` | 值`0x1c0`，名字指针`0x3bb61c6` |
| 名字 | `0x3bb61c6` | `UIBIZ_KEY_TACT_EXPOSURE_MODE` |
| 原16字节动作行 | `0x47d2000` | `{0x1c0,0x2c0001,0x5,0x1c0090}` |
| ON事件名字记录 | `0x4175630` | 值`0x2c0001`，名字指针`0x3c4575e` |
| ON事件名字 | `0x3c4575e` | `EVENT_INPUT_TACT_EXPOSURE_MODE_ON` |
| OFF事件名字 | `0x3c3ace9` | `EVENT_INPUT_TACT_EXPOSURE_MODE_OFF`，对应`0x1c0090` |

以上三张关键表的原字节：

```text
VA 0x2f9a910: c7 71 00 00 c7 71 00 00 fe ff ff 7f
VA 0x2f9e0a8: c7 71 00 00 c0 01 00 00
VA 0x47d2000: c0 01 00 00 01 00 2c 00 05 00 00 00 90 00 1c 00
```

原转换函数 `0x16ebd48` 的 `0x16ebe38..0x16ebee0` 根据事件 `+8` 的 status 与 `+0x14` 的 repeat，读取动作行的 `+4/+8/+0xc`。因此普通按下应为 status=1、repeat=0，释放为 status=0；无需注入任何业务事件号。已有32 B ABI、previous_status、from_type保持现有导航输入方式。

**F1 → P1：** 仅允许 `raw=0x71c7` 进入已识别的原导航 callback。`0x1c0`、`0x2c0001`、`0x301a7` 都不能代替 raw 填进 callback。

## E2：原消费者确实使用 owner `0x485`

实际原函数入口为 **`0x1d5ca98`**，其断言字符串 `0x3067fa0` 明确命名：

```text
void process_EXPOSURE_MODE_ON(T*, const ds_event&, ds_screen_id,
 i_caution_requester&) [with T =
 master_input_eventgp_mode_dial_screen_screengp_All_controller]
```

原调用包装 `0x2489f1c` 在 `0x2489f98..0x2489fa4` 取原 controller 子对象后直接调用 `0x1d5ca98`。同一消费者先执行多个模型／画面禁止检查；例如 `0x1d5cadc..0x1d5caf8` 走原 caution 回调，提示号 `0x648`。这些检查必须保留。

消费者 `0x1d5cf90..0x1d5cfa0` 调原特性查询 **`0x16f07e8`**，区分分支2和3。查询直接读取 `u32[product_column]`，表在 `0x2f9cea0`：

```text
[1, 2, 1, 1, 2, 1, 3, 3, 1]
```

主线已有的 FX30 product column 为7，其原值为3（column6也为3）。分支3在原消费者内的行为：

| VA | 原指令／调用 | 含义 |
| --- | --- | --- |
| `0x1d5cedc` | `mov w0,#0x485` | 以原菜单 owner 调可用性／已有界面检查 |
| `0x1d5cee0` | `bl 0x1dcb42c` | 原菜单查询；为真时继续原处理`0x1dcb4bc(0x485)` |
| `0x1d5cf08..0x1d5cf2c` | 查询原模型，准备原上下文 | 无直接写模式字段 |
| `0x1d5cf1c` | `mov w1,#0x485` | 传给原菜单动作包装`0x1d5ca50` |
| `0x1d5cf30` | `bl 0x1d5ca50` | 包装再调用`0x1d0e33c`，保留原逻辑 |
| `0x1d5cf44` | `mov w0,#0x485` | 取该 owner 对应的原 screen |
| `0x1d5cf48` | `bl 0x1dcafa8` | 原 owner/screen 映射查询 |
| `0x1d5cf4c..0x1d5cf6c` | 保存返回 screen，`bl 0x1d85214` | 交给原 controller 的 screen 切换路径 |

`0x1dcb42c` 与 `0x1dcafa8` 都使用原映射根 `0x431a888`，分别委托 `0x1dc5dec` 与 `0x1dc5c9c`。这给出了从曝光模式消费者到 **owner `0x485` 的原界面转换**，并非对某个 setter 的猜测调用。

**F2 → P1：** 静态证据支持此输入打开原 Shoot Mode 引导／弹窗；该键本身不等于“直接切Manual”，仍需原UI选择和确认。实际初始画面布局、焦点和屏蔽状态需QEMU截图确认。没有据此宣称实体MODE按钮、完整物理输入链或运行成功。

### 与原菜单数据交叉核对

原父记录：owner `0x485`，VA `0x439d0d8`，英文 Shoot Mode，10项，items VA `0x439f710`，parameter `0x648`，command `0x1c65`。

- 原 getter：`0x1df869c`。
- 原 setter：`0x1e465dc`。
- 原 command callback：`0x1e4fb08`。
- 原 validity：`0x1df8434`。

| 行索引 | 原item id | 原行VA | 原文案 | 原模型值 |
| --- | --- | --- | --- | --- |
| 0 | `0xfcc` | `0x439f710` | Intelligent Auto | 0 |
| 1 | `0xfcd` | `0x439f7a8` | Program Auto | 1 |
| 2 | `0xfce` | `0x439f840` | Aperture Priority | 2 |
| 3 | `0xfcf` | `0x439f8d8` | Shutter Priority | 3 |
| 4 | `0xfd0` | `0x439f970` | Manual Exposure | 4 |

以上记录来自已有 `hidden-menu/inventory.json`，此次未重新扫描全库。入口是独立拍摄模式UI，不能从MENU中只见MR Recall/Register便推导不存在PASM。

## P1：交给主线的最小接入与预期流程

主线只需在现有输入允许集合及宿主导航命令里增加 **`MODE → 0x71c7`**。该宿主标签是测试用途的曝光模式键别名，不代表已经证明实体按键布线。保持原 App 导航订阅识别、完整32 B事件、成对按下／释放和原消息队列处理。

**以下是预测，尚未在本次调查中运行：**

1. 从当前MENU退出，直到原拍摄主页面；避免在旧警告弹窗或菜单层上发送新事件。
2. 发布 raw `0x71c7` 的 `status=1`，待邮箱消费后发布 `status=0`；repeat=0。记录原回调日志及新原帧。
3. 预期出现 Shoot Mode 引导，当前值为 Intelligent Auto。先截图确认真实焦点和布局。
4. 若为纵向有序列表且焦点在第0行，预计 **DOWN ×4 → ENTER** 选择 Manual Exposure；若为横向引导，按原UI实际方向操作，不能把四次DOWN当成已验收事实。选择Program Auto预计只需向下一项，同样满足PASM前置条件。
5. 用原 getter `0x1df869c` 的只读结果确认模式值4，并保留最终原画面；关闭再重开Shoot Mode确认持久状态。原画面拒绝、getter未变或返回原caution都按失败记录。
6. 通过原MENU重新进入像素位移，继续4张／16张和间隔验收。若仍禁用，应读取原禁止原因，不修改排除规则或强制调用setter。

已有邮箱在guest内的两次请求内容分别为 `71c7 1` 和 `71c7 0`，继续沿用原子rename、单条待消费协议。必须由主线先放行该raw，否则现有桥会返回 `-EINVAL`；单看callback返回也不能宣称popup已打开。

## 最小 source-bytes 复核

本地只读自检已写入 `scratch/fx30-qemu-work/pixel-shift-mode-key/verify_source.py`，使用Python标准库，固定原件完整摘要；解析ELF64 PT_LOAD换算地址，对订阅行、转换行、动作行、名字及原owner分支调用执行精确字节断言：

```bash
python3 scratch/fx30-qemu-work/pixel-shift-mode-key/verify_source.py \
  scratch/fx30-qemu-work/usr/lib/appFw.so
```

输出包含每处VA、原字节与含义，并显式保存 `physical_mode_button_mapping_verified=false`、`qemu_verified=false`。最小需独立复核的字节为前三张表，以及：

```text
0x1d5cedc  a0 90 80 52   mov w0,#0x485
0x1d5cf1c  a1 90 80 52   mov w1,#0x485
0x1d5cf44  a0 90 80 52   mov w0,#0x485
0x1d5cf48  18 b8 01 94   bl 0x1dcafa8
0x1d5cf6c  aa a0 00 94   bl 0x1d85214
```

工件说明：`mode-consumer.c` 使用正确入口`0x1d5ca98`；早期`mode-functions.c`误选`0x1d5cabc`为反编译起点，存在缺失入口寄存器的恢复，不能用其参数声明下结论。ABI及分支结论以保存的原汇编为准。Kuna对字符串的xref返回0，本次通过已有汇编中确切ADRP/ADD确认`0x3067fa0`引用，不把0条xref当成未使用。

## 未闭合与边界

- 原曝光模式raw及菜单owner链已静态闭合；实体MODE、Touch Fn或其它物理生产端映射未闭合。
- 主线尚需确认QEMU实际product column、原状态允许此事件、原帧出现Shoot Mode及原getter读回Manual；本次不声称已完成这几项。
- 未试拍，未验证传感器位移或RAW文件输出；本调查只解决像素位移菜单验收前的合法PASM选择入口。
