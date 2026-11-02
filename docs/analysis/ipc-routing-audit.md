# FX30 OSAL IPC 路由与回调 ABI 核查

本次静态核查确认：`0x92b4086f` 的异步发送走 **AP 用户库 → `/dev/uipc` → 内核 public handler → PCIe 传输实现**。它不会先查普通内核消息队列表。注册完整 ID、低 16 位或去掉高四位，均不能给这条 public 路由安装接收者。此前关于 owner 比较导致丢弃、服务宿主必定未启动、`0x910041/42` 是绘图通道的结论需要撤回。

注册函数的四参数顺序本身正确；真正发现的 ABI 错误是 **callback 的参数应为 `(message, argument)`**，现有 tap 多处按 `(argument, message)` 使用。`0x910041` 是 utimer sleep/udelay 接口，`0x910042` 是 utimer 系统计数器/调度时钟查询接口；`0x28/0x20` 是 synchronous-direct 封包的总字节数。

## 1. 范围、样本与证据等级

授权范围为本次用户明确指定的有界、只读静态逆向；只新增本报告。不运行 VM、不连接设备、不改原库、模块或 tap、不构建、不提交。本报告不声称菜单、拍摄页或真实截图已恢复。用户的后续显示验收目标仍须由主任务继续完成。

工作目录为 `/home/choco/Downloads/20261009sony7c2`。下文路径除特别说明外相对于该目录；`W = scratch/fx30-qemu-work`。用户库地址为 ELF VA，本样本 `.text` 的 VA 与文件偏移相同。`.ko` 是 ET_REL：下文代码地址均为 **`.text` 内偏移**，三个所查 IPC/PCIe/utimer 模块的 `.text` 文件偏移都是 `0x68`，不能把这些地址当运行时绝对地址。模块数据指针必须结合重定位表读取。

| 标识 | 样本 | SHA-256 |
| --- | --- | --- |
| SO | `W/usr/lib/libosal_uipc.so`，43,752 B，AArch64 ELF64 little-endian ET_DYN | `09ebf5980237fc473077dc844763dcb00cba423f431646e3be7c0ca49ea70ff3` |
| IPC | `W/usr/kmod/osal_uipc.ko`，AArch64 ET_REL | `92583d5a1f2021da1524a163afe7b1ef404571f3e99463604202324b0bda6332` |
| DEV | `W/rootfs/kmod/devno.ko`，AArch64 ET_REL | `cca1d9acd87a718c7742d168ea0de402b01a7c04cd40433ff2ca4071150dbc23` |
| TM | `W/usr/kmod/utimer.ko` | `4274003013e03caf83bd1e6108209566a97d417d09812daebc31519c01c18d5c` |
| PCI | `W/usr/kmod/pcie-if.ko` | `26f376a9025f0b56b5ede7ebabdbf5dd8a5235d6627abe2abfd1430e2af578bc` |
| OBJ | `W/usr/lib/libObj.so` | `b8c1cd83c697bc849534f11cd96a898ce2fc72b4b16256de155c07b307a455c6` |

`SO` 与本地 A7C2 对照 `scratch/devmode/usr/lib/libosal_uipc.so` 的完整 SHA-256 相同。相同的是该用户库，不能据此认为不同机型所有内核数据偏移、端点业务和显示协议相同。

**E-imports / E-exports（已检查）**：SO 的导入包含 `open/ioctl/mmap/munmap`、pthread、内存分配、`snprintf/write`，导出 `osal_*`、`u_osal_*` 及部分低层 callback 操作。IPC 导入 `__arch_copy_from_user/__arch_copy_to_user`、锁、调度、UDIF 及内存分配，导出内核 OSAL API。PCI 导入 `osal_reg_public`；TM 导入 `osal_reg_sync_msg_queue_cb` 及 `hwtimer_*`。OBJ 导入 `osal_reg_msg_queue_cb`，**没有 `u_osal_reg_msg_queue_cb` 导入**。DEV 的 `.text` 长度为 0，主要内容是导出的 `udif_devnodes` 表。本次未发现需解包后才能分析的障碍。工具为 GNU readelf / AArch64 objdump 2.47；未使用反编译器猜测参数名。

下文“确认”指静态指令、重定位和实际数据流一致；没有新增动态投递证据。旧日志计数和 handle 地址只作为待解释的历史记录，不升级为本轮验证结果。

## 2. `0x92b4086f` 的字段与实际发送路径

### E-01：用户库 bit15 分流

SO `osal_snd_msg @ 0x5e60`：

```asm
5e6c  ands w23, w0, #0x7fff
5eb0  mov  w19, w0
5eb8  tbz  w19, #15, 0x6050
...
6050  bl   u_osal_snd_msg@plt
```

因此 bit15=0 走 `u_osal_snd_msg` / ioctl；bit15=1 才进入该函数后面的用户态队列逻辑。不能看见函数开头计算了 `id & 0x7fff`，就认为后续一定查用户态表。`u_osal_snd_msg @ 0x3a10` 在 `0x3a34` 将 **完整 w0** 写入 ioctl 信封，在 `0x3a38` 写消息指针；没有先清除 ID 高位。

| 字段运算 | `0x92b4086f` 的值 | 此次可证明的用途 |
| --- | --- | --- |
| `id >> 31` | `1` | 内核异步发送进入 public 条件判断的必要条件 |
| `(id >> 28) & 7` | `1` | 对 `0x70000000` 测试非零；不据此给 Sony 全部 CPU/domain 编号命名 |
| `(id >> 16) & 0xfff` | `0x2b4` | 12-bit 标签字段；普通队列部分诊断会提取它，未独立恢复其业务枚举名称 |
| `(id >> 15) & 1` | `0` | 用户库转内核 |
| `id & 0x7fff` | `0x86f` | 非零的低位索引 |
| `id & 0xffff` | `0x86f` | 普通内核表索引及部分日志显示值 |
| `id & 0x0fffffff` | `0x02b4086f` | 普通表路径的诊断比较值；不决定本端点的 public 投递 |

bit31 不能单独叫作“CP 位”：内核还测试 bits28..30，且其他 OSAL 代码也使用 bit31。这里可以确认的是完整条件和 PCIe public 路径。

### E-02：内核先分 public，再查普通表

IPC `osal_snd_msg @ .text+0x3bf8` 的关键控制流：

```asm
3c10  tst  x19, #0x7fff              // 先检查低索引非零
3c40  tst  x19, #0x8000              // 内核路径拒绝 bit15=1
3c4c  and  w24, w0, #0xffff          // 保存低16位；尚未改完整 w0
3c5c  tbnz w0, #31, 0x3d78
3c60  cmp  w24, #0x3f               // 普通队列路径从这里开始
...
3d78  tst  x19, #0x70000000
3d7c  b.eq 0x3c60
3d80  ldr  x2, literal_3e08
3d84  ldr  x2, [x2, #0x458]         // public ops 指针
3d88  cbz  x2, 0x3de4
3d8c  ldr  x2, [x2]                // public ops 的第一个函数指针
3d90  cbz  x2, 0x3de4
3d94  blr  x2                      // 参数仍是 full id 和 message
```

`0x3e08` 的重定位为 `.bss+0x2840`，故本 FX30 模块的 public ops 槽为 **`.bss+0x2c98`**。`0x3de4..0x3dfc` 是缺少 public ops/首函数时的分支；`0x3e18` 重定位到 `.rodata.str1.8+0x570`，内容是：

```text
[K]**UIPC ERROR** %s: No snd_msg registered. Skip snd to 0x%x
```

该日志打印的是 w24，即低 16 位。因此 `Skip snd to 0x86f` 不表示发送方只传了 `0x86f`，也不表示普通队列 `0x86f` 的 callback 查找失败。尤其是 `0x3df8` 明确 `mov w0,#0` 后返回：**本条 skip 路径返回 0，却没有调用消息消费者。**

在低索引非零、bit15=0、消息有效的前提下，核心路由可写成：

```c
/* 仅为已核异步发送控制流的表达，不是完整可替换实现。 */
if ((id & 0x80000000u) && (id & 0x70000000u)) {
    if (public_ops && public_ops->snd_msg)
        return public_ops->snd_msg(id, message);  // 完整 ID
    log_skip(id & 0xffffu);
    return 0;                                    // 历史实现的空投递成功码
}
/* 否则才走普通内核队列表，索引为 id & 0xffff。 */
```

**P-01，path_type=callflow**：OBJ `0x18d5a8..0x18d5b0` 构造完整目的 ID并调用 `osal_snd_msg` → SO `0x5eb8/0x6050` → `u_osal_snd_msg` 封包完整 ID → IPC ioctl 外层解包 → IPC `0x3c5c/0x3d78` → public ops。证据为 E-01、E-02、E-03、E-06；本路径终点是可确认的静态传输实现，未声称 CP 实际消费。

### E-03：public ops 来自 PCIe 模块

IPC `osal_reg_public @ 0x3ba8` 在 `0x3bb8` 把传入 ops 指针存入上述 public 槽。PCI `pcieif_reg_public @ 0x3c88` 在 `0x3c94` 调用它，参数来自 `0x3ca8` 的重定位 `.data+0xb8`。PCI 数据重定位继续给出：

| public ops 数据位置 | 指向代码 | 静态行为 |
| --- | --- | --- |
| `.data+0xb8` | `.text+0x3c70` | 设 w2=0，调用共同发送体 `0x34c0` |
| `.data+0xc0` | `.text+0x3c58` | 设 w2=1，调用共同发送体 `0x34c0` |

共同发送体 `0x34dc` 保存完整 w0，`0x352c` 将完整目的 ID写入传输描述，`0x3530..0x3534` 另读消息 source，随后可进入 `pcieif_send_request`。这说明 **普通 AP 消息队列注册与面向 CP/PCIe 的发送是两个不同注册域**。它不是“在 AP 多注册几种 ID 就能接收到 CP 请求”。

SO 的同名 `osal_reg_public @ 0x5e20` 仅写用户进程内的 `0x1b080`，没有 ioctl；调用它不能替代 IPC 内核 public ops 注册。是否已加载 PCI 模块、初始化是否成功、当时 public 槽是否为空，须由后续运行证据确认；旧 skip 字符串本身只支持上述缺 handler 分支。

## 3. 注册 API 与 callback 原型

### E-04：实际四参数 API

以下是按 AAPCS64 寄存器和使用方式恢复的 ABI 表达，类型名是本报告命名，不冒充原厂头文件：

```c
#include <stdint.h>

typedef void *osal_cb_handle_t;
typedef void (*osal_msg_cb_t)(void *message, unsigned long argument);

int osal_reg_msg_queue_cb(uint32_t id, osal_cb_handle_t *handle_out,
                          osal_msg_cb_t callback, unsigned long argument);
int u_osal_reg_msg_queue_cb(uint32_t id, osal_cb_handle_t *handle_out,
                            osal_msg_cb_t callback, unsigned long argument);
int osal_reg_sync_msg_queue_cb(uint32_t id, osal_cb_handle_t *handle_out,
                               osal_msg_cb_t callback, unsigned long argument);
int u_osal_reg_sync_msg_queue_cb(uint32_t id, osal_cb_handle_t *handle_out,
                                 osal_msg_cb_t callback, unsigned long argument);

/* IPC 内核低层接口；第二参数是已分配的内部记录，不是 handle_out。 */
struct osal_cb_record;
int reg_msg_queue_cb(uint32_t queue_index, struct osal_cb_record *record);
int reg_sync_msg_queue_cb(uint32_t queue_index, struct osal_cb_record *record);
```

最后一个参数在本样本是 64-bit 不透明值，可以承载指针；不能凭汇编分辨原头文件究竟写了 `void *` 还是 `unsigned long`。callback 的返回寄存器在所查普通 trampoline 中不被作为业务返回值使用，因此以 `void` 表达消费契约。

SO `osal_reg_msg_queue_cb @ 0x6b78`：`0x6bb0..0x6bb8` 保存 x2=callback、x1=handle_out、x3=argument；`0x6be0` 将 callback/argument 存在新记录 `+0x20/+0x28`，`0x6bec` 将记录指针写入 `*handle_out`。bit15=0 时 `0x6ce0` 原样调用 `u_osal_reg_msg_queue_cb`。同步版 `0x5b88` 的 `0x5bd8/0x5bec` 给出同样参数顺序。**没有证据支持将 handle_out 与 callback 两个 API 参数交换。**

应区分上面的四参数用户 API/高层内核 API，与 IPC `reg_msg_queue_cb @ 0x5278` 这种仅接收索引和内部 callback 记录的二参数接口。它们不是同一个原型。

### E-05：callback 实际是 message 在前

SO 普通 callback trampoline `0x4d38`：

```asm
4d5c  ldp x2, x1, [x20, #0x20]    // x2 = callback; x1 = argument
4d60  add x0, x21, #0x18          // x0 = message payload
4d64  blr x2
```

IPC 的对应 trampoline `0x28c0` 在 `0x28e4..0x28ec` 做同样操作。用户态内核回调接收线程还有独立调用点：SO `0x32e8` 从返回记录取 callback/argument，`0x32ec` 取 message 到 x0，`0x32f0` 调 callback。两条路径一致地支持 `callback(message, argument)`。

现有 [tap](../../guest/fx30_ipc_tap.c) 的 `serve_callback`（约 225 行）、`monitor_callback`（约 271 行）、`endpoint_callback`（约 351 行）均把第二参数当 message。注册时 argument=0，真实投递时它们会把第二参数 0 当作消息指针；结果可能丢失消息内容、误报空消息，或者在错误非零 argument 上读取无关内存。`selftest_callback/probe*` 只累加计数，未消费参数，**即使 hit 计数增加也验不出这类 ABI 错误**。

`deliver_local()` 约 344 行进一步用 `callback(argument, message)` 主动调用原 callback，也违反该 ABI。转发注册的四参数 `reg_t` 在本样本的寄存器布局是正确的；错误位于 callback 契约及其调用，不能笼统声称“所有注册函数原型都错了”。

### E-06：ioctl 布局与普通表索引

SO `u_osal_reg_msg_queue_cb @ 0x3cd8` 的栈布局还原如下。外层和内层相邻放在栈上，但指针关系不能省略：

| 外层 16B，SO x29+0x30 起 | 值 |
| --- | --- |
| `+0x00 uint32_t id` | 完整 w0，写于 `0x3d04` |
| `+0x04` | 对齐填充，不作有效数据解释 |
| `+0x08 void *inner` | 指向 x29+0x40，写于 `0x3d08` |

| 内层 32B，SO x29+0x40 起 | 值 |
| --- | --- |
| `+0x00 handle_out` | 原 x1；与外层 inner 指针一起由 `stp x4,x1,[x29,#56]` 写入 |
| `+0x08 callback` | 原 x2，`0x3d0c` |
| `+0x10 argument` | 原 x3，`0x3d0c` |
| `+0x18 uint32_t sync` | async=0；同步注册版 `0x3da0` 写 1 |
| `+0x1c` | 填充 |

注册 ioctl request 的实际 x1 为 **`0xffffffff80000008`**，低 32 位 **`0x80000008`**。`0x3cec` 的 `mov x20,#-65528` 之后还有 `0x3cf4` 的 `movk x20,#0x8000,lsl#16`；不能只读前一条就写成 `0xffff0008`。同理异步发送 request 低 32 位是 `0x80000004`，sync-direct 是 `0x80000006`。

IPC 外层 ioctl 入口 `0x4d8..0x58c` 拷贝 16B，`0x538` 去掉 **request** 的 bit31 后以低值索引函数表，不能把这步误认成清除消息 ID 的 bit31。`.rodata+0x3a0` 重定位为 `.text+0xe90`，正是 request index 8 的内层注册处理。

内层注册 `0xe90` 拷贝 32B，分配 callback 记录，把 callback/argument 存到 `+0x20/+0x28`，把 ID 低 16 位存到记录 `+0x1a`，在 `0xf7c` 把不透明内核记录指针复制到调用方 handle_out。**handle 的复制早于最后的注册函数返回，单独拿到非空 handle 也不是完整成功证据。**

`0xf90` 或 `0xfa8` 明确执行 `uxth w0,w19`，再调用 `reg_sync_msg_queue_cb @ 0x3928` 或 `reg_msg_queue_cb @ 0x5278`。因此普通内核 callback 表按 **低 16 位** 注册，绝非按完整 32-bit ID 查找：

```text
register(0x92b4086f) ─┐
register(0x02b4086f) ├─ 普通内核 callback 索引均为 0x086f
register(0x0000086f) ─┘

send(0x92b4086f) ──── public ops；不经过这三个普通表注册
send(0x02b4086f) ──── 普通内核表；已经改变了路由
```

重复注册并不保证都是无害的别名；内层记录、同步/异步和广播约定仍有各自生命周期。当前 tap 的镜像注册会改变状态，不是只读观察。

### E-07：owner 比较不是投递拒绝条件

SO `0x5ef8..0x5f80` 的确存在 `id & 0x0fffffff` 与 queue 标签的比较，但这是 **bit15=1 用户态普通表路径**。不等时进行日志输出，`0x5f80` 之后顺序落入 `0x5f84` 的锁与入队操作；相等的分支只是跳过日志。它不是“相等才投递”。

IPC 普通表路径 `0x3c88..0x3cb4` 同样如此：比较不等则在 `0x3cb0` printk，然后仍到 `0x3cb4`；也不能用它解释 public 路由的 skip。之前“完整 ID 存在 owner 中，发送清高位，因此必然不等且被丢弃”的推断同时混淆了控制流、表域和日志语义。

## 4. `0x910041/0x910042` 的真实服务

### E-08：注册方和 callback 重定位

TM `utimer_open_interface @ 0x1e08` 的实际注册如下：

| ID | 注册调用偏移 | callback 指针来源 | callback 行为 |
| --- | --- | --- | --- |
| `0x00910042` | `0x1e2c` | `0x1ec8 → .text+0x1d90` | body cmd=0 调 `utimer_get_syscnt @ 0x16f0`；cmd=1 调 `utimer_get_schedclock @ 0x1668` |
| `0x00910040` | `0x1e48` | `0x1ed8 → .text+0x1cb0` | timer 分配、初始化、修改、取消、释放分发 |
| `0x00910041` | `0x1e68` | `0x1ee0 → .text+0x1c48` | body cmd=0 调 `utimer_usleep @ 0xe98`；cmd=1 调 `utimer_udelay @ 0x1898` |

这些注册调用的 relocation 均为 `osal_reg_sync_msg_queue_cb`。`0x1d90` 查询 callback 把返回码写 body+4，把 64-bit 时钟值写 body+8。`0x1c48` sleep callback 也把操作返回码写 body+4。**其服务身份由原模块注册和实际调用闭合，不需要用调用频率或载荷长度猜测。**

### E-09：`0x20/0x28` 是封包长度

SO `osal_snd_sync_direct @ 0x7e30` 在 `0x7e4c` 读取传入 buffer 的首 dword，检查它大于 16；`0x7e74` 用该值减去 `0x10` 得到 body 长度。内核 ioctl 处理 `0x1140..0x116c` 同样从 16B 头之后复制 body。上述服务 callback 接收的是 body，不是带该头的 buffer。

可用于静态解码的最小已核布局：

| buffer 偏移 | 含义 |
| --- | --- |
| `+0x00 uint32_t` | 包含 16B direct 头的总字节数；`0x20`=32B、`0x28`=40B |
| `+0x10 uint32_t` | utimer 命令选择值；`0x42`/`0x41` callback 都处理 0 或 1 |
| `+0x14 int32_t` | utimer 操作返回码，调用完成后读取 |
| `+0x18 uint64_t` | `0x42` 的返回时钟值；`0x41` 的时间参数 |
| `+0x20 uint32_t` | `0x41` 的相对/绝对模式选择；`utimer_usleep` 的 `0xeb8`、`utimer_udelay` 的 `0x18a4` 读取 body+16 |

不能给 direct 原始 buffer 套 `osal_msg_size()` 的普通堆消息头约定。高频获取时间、等待和轮询不能作为 UI 正在绘图的证据。`0x910041/42` 与 A7C2 的 LIRO 像素提交端点 `0x8280084d` 不在同一功能层。

## 5. 对既有结论及 tap 的纠正

| 位置/旧陈述 | 审计结论 | 证据与对后续工作的影响 |
| --- | --- | --- |
| `fx30-bringup-findings.md` §9/§12：`0x910041/42` 是 GPE 绘图类命令，应该实现像素消费者 | **错误** | E-08/E-09：原 utimer 同步接口；不能从这些调用统计推导绘图活性 |
| 同文 §11、tap 的 mirror 注释：owner 比较不等阻止投递 | **错误** | E-01/E-02/E-07：该 ID 绕过普通表；比较不等本身也只诊断 |
| 同文 §11：注册 ioctl 为 `0xffff0008` | **错误** | E-06：完整构造后低 32 位为 `0x80000008` |
| 同文 §10：注册成功却内核按完整 ID 找不到，可能是同进程/group 问题 | **不支持该归因** | E-02/E-06：普通注册截低 16 位；public handler 分支另行选择，原 skip 有明确含义 |
| 同文 §10：`libObj.so` 自己调用 u_osal 注册完整端点 | **现有日志不足以证明** | OBJ 无 u_osal 注册导入；tap 自行补注册，见下文。不得以同 PID当作原应用调用来源 |
| 同文 §13：完整端点没有 receive 日志，因此服务宿主进程没启动 | **结论过度** | E-02/E-03：它是外向 public 路由；缺 public ops 不等于缺某个 AP 服务进程。是否等待回复及回复协议需按具体调用者证明 |
| tap 文件头：`Observation only (no behaviour change)` | **与实现不符** | `arm_endpoint()` 默认补注册；镜像注册、loopback/pending、monitor 注册和 monitor 库 shims 都改变状态或行为 |
| tap：注册四参数中的 handle/callback 顺序可能反了 | **四参数顺序正确；callback 两参数顺序错误** | E-04/E-05：应分别核对，不可把两类错误混在一起 |
| A7C2 `menu-observe.c` 约 546–550 行：内核按 full ID找普通表、需同时注册低位和完整形式 | **不能沿用，且与本样本指令冲突** | E-02/E-06：public 路由和低 16 位普通表是不同路径 |
| A7C2 同文件约 449 行：bits28..30 判断“FIRST” | **需补齐前提** | E-02：先做参数/bit15检查，且必须先满足 bit31=1；随后才在普通表查询前检查 `0x70000000` |
| A7C2 `pipeline_endpoint_callback(argument,message)` | **不得当作正确 ABI 模板复用** | E-05：同 SHA 的用户库证明这处命名及使用顺序也有问题；本轮不修改该代码 |

**E-10（源码证据）**：tap `osal_snd_msg()` 对 `FX30_ENDPOINT` 默认调用 `arm_endpoint()`，后者用 full ID 与 `0x86f`、`osal_*` 与 `u_osal_*` 自造多次注册。`osal_*` 的内核分流还可再次经过被 interpose 的 `u_osal_*`，所以 `R/U/A` 不独立、也不是来自不同原厂组件的三份证据。tap 的 `u_osal_reg_msg_queue_cb()` 又会对高位非零 ID新增 `id & 0x0fffffff` 注册。基于这些日志得出“固件本来注册了所有形式”是不成立的。

作为内容来源的独立核查，OBJ `0x18d520..0x18d5b0` 可确认 1504B 分配、body[0]=`0x2304`、设置 source 并向 `0x92b4086f` 发送；`0x18d58c` 还把相同完整 ID设置为 source。它证明有该业务请求，**不证明该处注册了 callback，也不自动证明它在等待对端回复**。最近导出符号 `geo_res` 是 objdump 的显示锚点，不能拿这个相对标签当精确 C++ 函数身份。

本次读到的 tap SHA-256 为 `2aee972a5e99cece4968e2a21469d7266503cd79893c2482dfeed7669c08da69`；源码行号随后续主任务改动可能变化，应同时按函数名定位。

## 6. 发现状态与后续接线边界

| Finding | severity | evidence_ids | confidence | location | status |
| --- | --- | --- | --- | --- | --- |
| F-01：完整 `0x92b4086f` 异步发送属于 public/PCIe 路由 | n/a_re | E-01、E-02、E-03 | high | SO 0x5eb8；IPC 0x3d78；PCI 0x3c88 | 静态确认，实际 CP 消费未验 |
| F-02：普通内核注册截为低 16 位，镜像不修复 public 路由 | n/a_re | E-04、E-06、E-02 | high | IPC 0xf90/0xfa8/0x5278 | 静态确认 |
| F-03：callback 为 `(message,argument)`，tap 调用/解释反序 | n/a_re | E-05、E-10 | high | SO 0x4d5c/0x32e8；tap callback/deliver_local | 静态确认，未修代码 |
| F-04：`0x910041/42` 是 utimer，首字为 direct 包长 | n/a_re | E-08、E-09 | high | TM 0x1e08/0x1c48/0x1d90；SO 0x7e4c | 静态确认 |
| F-05：tap 的默认探测与原生注册来源混淆 | n/a_re | E-10、E-04、OBJ 导入表 | high | tap arm_endpoint/u_osal wrapper | 静态确认；历史调用归属需重取证 |

后续实现应先把消息观察恢复为可信：纠正 callback ABI；将自造注册、镜像、loopback 与日志观测分开；保留完整 send ID、调用来源和原始返回码。若要实现功能模型，应明确在 public/传输边界接管指定目的，并依据真实请求/回复或明确授权模型推进，不能把普通 callback 注册成功当作 CP 服务恢复，也不能默认 echo 任意 `0x2304` 请求。

显示调查应沿原 `notifyDraw → drawFramebuffer → GPE/资源解码 → LIRO 提交 → scanout/QMP 消费` 逐层取证。对照 [A7C2 显示说明](../../../a7c2-qemu/docs/tech/05-display.md) 可获得分层和判据，但 FX30 的端点、布局及实际消费者需要分别核对；本轮没有将 A7C2 的像素协议提升为 FX30 已证实事实。指定对照路径中没有独立 `menu-observe.h` 文件，本轮实际对照的是 `menu-observe.c` 和显示文档。

未完成项包括：FX30 public ops 当次运行状态、CP 接收业务实体与回复格式、原始注册调用者归属、FX30 显示提交和菜单/拍摄页真实截图。本报告只消除当前几条错误因果链，不承诺这些阻塞已解除。

## 7. 只读复核命令与验证记录

以下均在工作目录运行；命令不启动 guest、不创建分析数据库。需有用户自己的固件提取目录。证据 content_hash 见 §1；源码类 E-10 的 hash 见 §5。

```bash
W=scratch/fx30-qemu-work
readelf -h -S -W "$W/usr/lib/libosal_uipc.so"
readelf -s -W "$W/usr/lib/libosal_uipc.so"
readelf -s -W "$W/usr/lib/libObj.so" | rg 'osal_.*(reg|snd|rcv)'
sha256sum "$W/usr/lib/libosal_uipc.so" scratch/devmode/usr/lib/libosal_uipc.so

# E-01 / E-07：bit15 与普通表诊断路径
 aarch64-linux-gnu-objdump -d --start-address=0x5e60 --stop-address=0x6110 "$W/usr/lib/libosal_uipc.so"
# E-02：public、低位表与返回0的skip；-r 保留数据指针重定位
 aarch64-linux-gnu-objdump -dr --start-address=0x3bf8 --stop-address=0x3e30 "$W/usr/kmod/osal_uipc.ko"
 readelf -p .rodata.str1.8 "$W/usr/kmod/osal_uipc.ko"
# E-03：public 注册与 PCIe ops 内容
 aarch64-linux-gnu-objdump -dr --start-address=0x3ba8 --stop-address=0x3bf8 "$W/usr/kmod/osal_uipc.ko"
 aarch64-linux-gnu-objdump -dr --start-address=0x3c58 --stop-address=0x3cb0 "$W/usr/kmod/pcie-if.ko"
 readelf -r -W "$W/usr/kmod/pcie-if.ko"
 aarch64-linux-gnu-objdump -dr --start-address=0x34c0 --stop-address=0x35e0 "$W/usr/kmod/pcie-if.ko"
# E-04 / E-05 / E-06：四参数、callback顺序及两层ioctl
 aarch64-linux-gnu-objdump -d --start-address=0x6b78 --stop-address=0x6d00 "$W/usr/lib/libosal_uipc.so"
 aarch64-linux-gnu-objdump -d --start-address=0x3cd8 --stop-address=0x3e00 "$W/usr/lib/libosal_uipc.so"
 aarch64-linux-gnu-objdump -d --start-address=0x4d38 --stop-address=0x4d80 "$W/usr/lib/libosal_uipc.so"
 aarch64-linux-gnu-objdump -d --start-address=0x3260 --stop-address=0x3318 "$W/usr/lib/libosal_uipc.so"
 aarch64-linux-gnu-objdump -dr --start-address=0xe90 --stop-address=0xfd0 "$W/usr/kmod/osal_uipc.ko"
 readelf -r -W "$W/usr/kmod/osal_uipc.ko"
# E-08 / E-09：时间接口的真实注册、处理函数及包长
 aarch64-linux-gnu-objdump -dr --start-address=0x1c48 --stop-address=0x1ef8 "$W/usr/kmod/utimer.ko"
 aarch64-linux-gnu-objdump -d --start-address=0x7e30 --stop-address=0x7ec0 "$W/usr/lib/libosal_uipc.so"
 aarch64-linux-gnu-objdump -dr --start-address=0x1128 --stop-address=0x11a0 "$W/usr/kmod/osal_uipc.ko"
# OBJ 的实际0x2304发送，以及 E-10 自造注册
 aarch64-linux-gnu-objdump -d --start-address=0x18d520 --stop-address=0x18d5b8 "$W/usr/lib/libObj.so"
 rg -n 'arm_endpoint|remember_local|real_u_reg\(id &|callback\(' final/fx30-qemu/guest/fx30_ipc_tap.c
```

DEV 也完成了独立复核：`readelf -r -W` 显示 `.data+0x70` 的名字指针重定位到 `.rodata.str1.8+0x58`，即 `uipc`；`.data` 文件偏移 `0x3b0`，该条记录的后 8B 为 `00 00 fb 00 cf 00 01 00`。配合 OSS `include/linux/udif/devnode.h` 的 `name,type,major,first_minor,nr_minor`，即 char、major=251、minor=207、count=1。SO `do_init @ 0x33e8` 打开 `.rodata @ 0x8c70` 的 `/dev/uipc`。**设备节点号是字符设备编号，不是 IPC SID，不存在把 `0x86f` 换算为 `/dev` minor 的依据。**

本次验证记录（嵌入式 timeline）：

1. 先读项目 AGENTS，确认本轮只读单文件范围，记录既有 tap 源码和 `.so` 处于修改状态；保留其更改。
2. 用 ELF 元数据、导入/导出、重定位和发送分支核对 E-01 至 E-03，确认 public 路由及 skip 返回 0。
3. 对照用户/内核 callback 和 ioctl 两层布局，确认 E-04 至 E-07；记录 owner 诊断分支误读、request 常量误读。
4. 由 utimer 注册和 callback 交叉核对 E-08/E-09；对照 tap 和 OBJ 调用点识别 E-10 的证据污染。
5. 内存中执行 29 个指令字断言（SO 13、IPC 10、TM 6）及 ID 字段/路由运算断言，全部通过；A7C2 对照 SO 摘要一致。仅写本报告，未进行 VM 测试、构建、代码修改或提交。
