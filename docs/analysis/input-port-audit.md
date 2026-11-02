# FX30 原厂 UI 输入移植：MENU 与首设确认

本次为有界静态调查，按用户要求仅新增本文和 [`guest/ui/fx30-input.c`](../../guest/ui/fx30-input.c)。没有运行 VM、执行原厂二进制、修改已有文件或提交。主机测试使用自行编译的假库。拍摄页面、菜单截图和首设完成仍须由主会话在原 VM 中验收。

**最小路径**：截获 `InfraInput::SetCallback` 保存原回调与返回的 callback ID，再由 `SetEventKeyList` 的实际六键订阅识别 App 导航消费者；成功后 `pthread_once` 启动一个 AP 进程内轮询 worker，读 `/tmp/fx30-key.request`，调用 `fx30_input_submit(raw, status)`。它调用捕获的原回调，由原 App 分配并发送事件。整个接入不需要 appFw 基址、全局变量、扫描堆或改写机器码，也不直接调用 screen/controller。

FX30 的 raw 导航码与 A7C2 参考相同，**业务事件号不同**。不要把 A7C2 的 `0x0201000f`、回调 `+0x17988b4`、队列全局 `+0x910fa20` 或首设画面编号直接用于 FX30。

## 原件与调查边界

相对于项目根目录，原件为 `scratch/fx30-qemu-work/usr/lib/` 下的两份 AArch64 ELF64 小端共享库：

| 文件 | SHA-256 |
| --- | --- |
| `appFw.so` | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| `libObj.so` | `b8c1cd83c697bc849534f11cd96a898ce2fc72b4b16256de155c07b307a455c6` |

此目录中没有 `libInfraInput.so`；`InfraInput` 实现在 `libObj.so`。地址均为上述 ELF 的虚拟地址，即运行时 load bias 加上该值；`.data` 的文件偏移与 VA 不同，不能直接对文件按 VA seek。

调查只跟踪 InfraInput 导出/导入、SetCallback 的定点直接调用、输入对象构造、事件复制、导航表及动作选择小段。未全量反编译或枚举 appFw 函数。使用 `readelf`、AArch64 objdump、pyelftools/Capstone 和对 libObj 两个小函数的 Kuna 定点反编译。Kuna 对 `SendAttachEvent` 的参数恢复不正确，ABI 结论以汇编寄存器传参为准。技能中相对引用的 `tool-index.md` 等辅助文件不在对应路径，没有安装或修改分析工具。

## E1：导入、导出与回调 ABI

`appFw.so` 导入以下确切符号；`libObj.so` 导出相同符号。这也是新模块唯一的三个固件 hook：

| 方法 | 完整符号 | libObj VA |
| --- | --- | --- |
| 注册 | `_ZN10InfraInput11SetCallbackEPiPFviP16_InfraInputEventE` | `0xc93a4` |
| 订阅键表 | `_ZN10InfraInput15SetEventKeyListEiP18_InfraInputKeyListi` | `0xca63c` |
| 移除注册 | `_ZN10InfraInput10RmCallbackEi` | `0xc7c14` |

等价调用 ABI：

```c
struct _InfraInputEvent;
struct _InfraInputKeyList;
typedef void (*callback_t)(int callback_id, struct _InfraInputEvent *event);
/* C++ 实例方法的隐藏 this 为第一个参数。 */
int SetCallback(void *this_, int *out_id, callback_t callback);
int SetEventKeyList(void *this_, int id, struct _InfraInputKeyList *list, int count);
int RmCallback(void *this_, int id);
```

方法返回寄存器为 `w0`，这些路径使用 `0/1` 表示失败/成功；原 C++ 返回声明是否为 `bool` 不能仅由 mangling 确定，C 桥使用 `int` 保存观察到的 ABI 值。callback 无隐藏 this，其 `w0` 是注册 ID，不是状态码。

`SetCallback` 在 `0xc93c0/0xc93c8` 保存 `x1=out_id`、`x2=callback`，成功后 `0xc9418` 将 callback 写到内部节点 `+0x30`，`0xc9428` 写回 ID。派发助手 `0xc8dec` 在 `0xc8e1c..0xc8e2c` 读取节点 callback，将节点 `+0x24` 的 ID 放入 `w0`、事件地址放入 `x1` 后 `blr x2`。这些节点偏移只作证据，新模块不访问节点。

**F1 → P1**：可用已导出注册符号捕获真实函数和 ID，不需要跨机型移植私有全局。`RmCallback` hook 在转发原方法前使本模块的对应记录失效。

## E2：原 App 的注册链与真正回调

`appFw` 的注册包装在 `0x16eee70`；其构造器 `0x16eef14` 把传入 callback 保存到对象 `+0x18`。随后出现三次注册与对应订阅：

| SetCallback 调用点 | 保存 ID | 后续 SetEventKeyList |
| --- | --- | --- |
| `0x16eee8c` | 包装对象 `+8` | `0x2f992f0`，28 项 |
| `0x16eeeb4` | `+0xc` | `0x2f99440`，1086 项，含六个导航键 |
| `0x16eeee4` | `+0x10` | `0x2f9c728`，1 项 |

另有 `0x2e4fb30` 的其他注册。因此“捕获到的第一个 callback”并不是可靠的消费者选择规则。

`0x16f1e3c` 从 GOT `0x47cbe60` 取构造器 callback 参数；该槽的 `R_AARCH64_RELATIVE` addend 为 **`0x16f0b90`**，`0x16f1e48` 调用上述构造器。回调的错误路径引用原件字符串 `0x2fa18d0`：

```text
static void App::input_infra_callback(int, InfraInputEvent*)
```

`appFw+0x16f0b90` 的实际行为：

1. `0x16f0b94..0x16f0bbc`：对队列 `0x005503e0` 调用原 `osal_valloc_msg_wait`，长度 `0x20`，等待参数 `1`。
2. `0x16f0c64..0x16f0c74`：从 callback 的事件参数复制两个 16 字节块。
3. `0x16f0c78..0x16f0c80`：调用原 `osal_snd_msg(0x005503e0, message)`。

其 callback ID 参数在函数入口即被覆盖，当前这个 App 回调没有读取它。桥仍传递注册返回的真实 ID，避免把 `0` 当成约定。

**F2 → P1**：三个注册使用相同 App callback，但只有第二张表含全部六键。新模块同时检查 callback 的 `dladdr` 归属 basename 为 `appFw.so`，以及成功订阅的表含全部六条 `{raw, raw, 0x7ffffffe}`。若没有匹配或存在两个匹配，拒绝提交。它保留并原样转发原 callback，不替换为自己构造的业务消费者。

## E3：事件布局、raw 键码与原动作选择

`libObj+0xc8e50..0xc8f1c` 的读取及原日志字段给出 32 字节布局：

| 偏移 | 类型 | 含义 |
| --- | --- | --- |
| `+0` | u32 | event/raw code |
| `+4/+6` | i16/i16 | touch x/y；普通键置零 |
| `+8` | i32 | status；导航短按为 `1`，释放为 `0` |
| `+0xc` | i32 | previous status |
| `+0x10` | u32 | ex_info |
| `+0x14` | u32 | repeat |
| `+0x18` | u32 | from_type |
| `+0x1c` | u8 | inhibit，后续三字节补齐 |

原物理接收线程读取 `0x807a0020` 队列，入口接收调用为 `libObj+0xcb650`。`0xcb754..0xcb788` 读取入站前 16 字节的四个 word，并在 `0xcb78c` 把对应 `from_type` 强制写为 `1`。这独立于 App callback 的完整 32 字节复制协议。

App 附近的 raw→canonical 对表起点为 `0x2f9d2a8`。实际导航订阅表为 `0x2f99440`，每项 **12 字节** `{key,event,condition}`。它们共同给出下面六键；不是 Linux evdev 的 keycode：

| 控件 | 注入 raw | canonical/UIBIZ | raw 对表项 VA | FX30 ON 事件 |
| --- | --- | --- | --- | --- |
| MENU | `0x1ab` | `0x13` | `0x2f9d340` | `0x0006000f` |
| ENTER/首设确认 | `0x1ac` | `0x14` | `0x2f9d348` | `0x0006000c` |
| UP | `0x3` | `0x2` | `0x2f9d2b8` | `0x00060000` |
| DOWN | `0x30` | `0x6` | `0x2f9d2d8` | `0x00060003` |
| LEFT | `0x15` | `0x4` | `0x2f9d2c8` | `0x00060006` |
| RIGHT | `0x1af` | `0x16` | `0x2f9d358` | `0x00060009` |

FX30 动作表在 **`.data` VA `0x47d16f0`**，16 字节一行 `{canonical,on,repeat,off}`：

```text
0x47d16f0: 02  00060000 00060002 00060001
0x47d1700: 06  00060003 00060005 00060004
0x47d1710: 04  00060006 00060008 00060007
0x47d1720: 16  00060009 0006000b 0006000a
0x47d1730: 14  0006000c 0006000e 0006000d
0x47d1740: 13  0006000f 00000005 00000005
```

这里均为十六进制 word。`appFw+0x16ecb04` 从 GOT `0x47a0560` 获取表地址并构造索引。原转换方法 `0x16ebd48` 在 `0x16ebe38..0x16ebee0` 明确检查事件 `+8` 的 status 和 `+0x14` 的 repeat：status=1 且 repeat=0 取表项 `+4`，repeat 非零取 `+8`，释放分支取 `+0xc`。因此以上 ON 事件不是照抄 A7C2 的推测。

**F3 → P1**：提交 raw，让原厂转换器选业务事件。不要向 callback 填 canonical，也不要向它填 `0x6000f`。MENU 的释放表项是 `0x5`，也不能自行创造一个 MENU_OFF 编号。

新模块生成普通虚拟键：touch/ex_info/repeat/inhibit 全零，`from_type=1`，按下/释放的 previous status 分别为 0/1。这是明确的短按合成策略，不声称更新了物理键缓存、重复计数或省电状态。调用者须保证成对的 `1→0`，不能用它发送拨轮、触屏或模式档位。

## 接入与首设确认

生产入口：

```c
int fx30_input_submit(uint32_t raw, uint32_t status);
```

将新文件加入已有 preload observer 的编译源列表，在 `libObj.so`/appFw 加载及注册前装入即可；不必调用额外启动函数。匹配导航表后 `pthread_once` 仅尝试 `pthread_create` 一次，线程以 20ms 周期读取固定邮箱，退出随 AP 进程退出。线程创建失败或文件读取异常均留日志；不会自动反复创建线程。模块通过 `dlopen("libObj.so", RTLD_LAZY | RTLD_NOLOAD)` 的显式已加载句柄解析原导出，兼容该依赖位于 RTLD_LOCAL 加载组；不会另起 InfraInput 实例。

邮箱格式只有两个 ASCII 字段：**十六进制 raw**、**0 或 1**，例如 `1ac 1`，支持 `0x` 前缀。宿主经串口把内容先写 `request.new` 再 `mv` 原子发布到 `/tmp/fx30-key.request`；每次只保留一个未消费请求，等其被删除后再发布下一条。禁止直接截断写目标文件，否则 worker 可能读到半条。消费后删除文件，避免重复按键；删除不等于原 UI ACK。格式错误或非法导航键同样删除并记拒绝日志；文件 I/O 错误则停止 worker，保留具体错误码。旧 `/tmp/menu-key.request` 的三字段协议不能混用。

以下在 guest 串口 shell 上发布一次 ENTER。下一条释放必须在确认目标文件已被删除后再发布；此处不自动连按。代码只写本机虚拟 guest 的临时邮箱：

```sh
cat > /tmp/fx30-key.request.new <<'KEY'
1ac 1
KEY
mv /tmp/fx30-key.request.new /tmp/fx30-key.request
```

worker 调用原 `App::input_infra_callback`，原回调把 32B raw 事件投递 `0x005503e0`；随后由原 AP/UI 消费。**worker 位于 AP 进程，不能把它称为原 UI 线程**。这里并未直接改屏幕，尚待 VM 验证此线程提交路径的实际消费。若接线方要保持现有 UI 线程提交点，也可仅调用下述入口，不启动第二套请求发布路径。

先确认首屏可交互，再走一次 `ENTER 1→0` 确认当前首设焦点，方向键用于移动焦点；首设完成后再走 `MENU 1→0`。间隔和后续按键以原 UI 新帧为准，不能拿 A7C2 的 `0x12d`、`0x431` 或自动确认次数当作 FX30 的首设状态机。原 `start_live_key_worker` 的 A7C2 地址调用应保持禁用，不要同时运行两条自动输入。

可由已有 observer 通过符号取入口，调用片段上下文如下；`raw/status` 来自已校验的输入请求：

```c
/* 已在同一进程加载该模块；此段由现有 UI 输入处理处执行。 */
typedef int (*fx30_submit_fn)(uint32_t, uint32_t);
fx30_submit_fn submit = (fx30_submit_fn)dlsym(RTLD_DEFAULT, "fx30_input_submit");
int result = submit ? submit(raw, status) : -ENOSYS;
```

| 返回值/日志 | 含义 |
| --- | --- |
| `-EINVAL` | raw 不在六键范围或 status 不是 0/1 |
| `-EAGAIN` | 尚无已识别的 App 导航订阅 |
| `-EEXIST` | 有多个匹配，未任意挑一个回调 |
| `0` / `FX30_INPUT_CALLBACK_RETURNED` | 原 void callback 返回；不等于消息消费或 UI 接受 |
| `FX30_INPUT_REGISTER ... captured=0` | 本模块 16 项登记容量不足，没有捕获该注册 |
| `FX30_INPUT_UNAVAILABLE` | 已加载 libObj 句柄/原导出不可用，相应方法返回失败 |
| `FX30_INPUT_WORKER_START result=0` | 请求 worker 创建成功；不是画面就绪 |
| `FX30_INPUT_REQUEST ... result=...` | 邮箱消费后本次提交的结果 |
| `FX30_INPUT_WORKER_STOP` | 邮箱 I/O/类型错误，线程已停 |

正常 IPC 仍由原函数完成。模块锁住一次原 callback 调用，使注销失效操作等其返回；调用者仍须在 worker/回调可能使用期间保持 appFw 和本模块已加载，不能在 AP 存活时卸载 preload。导航表匹配只证明订阅存在，**不证明首设页面已可交互**。若业务屏蔽 MENU 或日期服务未初始化，不可把没有变化或后续断言改记为输入成功。

加载边界同样须由集成方核实：`RTLD_DEEPBIND`、独立 link namespace 或晚于原注册才装载模块都可能绕过 hook。已有 observer 的 `dlopen` 逻辑会去掉 DEEPBIND；本模块没有改动 loader，也不通过私有 GOT 偏移补救漏捕获。所有注册/键表调用都发生在现有模块的生命周期中；不单独启动原 `InfraInput` 实例。

## 原队列 inject-key 是否可用

静态合约支持两条对照路径，均不需 appFw 地址；本次未在 VM 发送：

- **Infra20**：`0x807a0020` 是本原件 `libObj+0xcb650` 实际接收队列，source 必须不等于它；`0xcb6dc..0xcb734` 的 source 相等分支会让接收线程退出。入站前四个 word 是 raw、sub、status、ex，随后原线程构造完整事件、更新原路径状态，from 被设为 1。已有 `inject-key` 使用五 word / 20B 容器可用于对照，第五 word 不是这个 from 的决定来源。source `0x92840747` 是旧工具的对照标签，本调查未重新证明它就是 FX30 的物理生产者身份。
- **App32**：`0x005503e0` 是原 App 接收队列（`appFw+0x16f1cac`）。`0x16f1900..0x16f1914` 仅把 source `0x00830128` 当作另一类内部事件；其他来源在 `0x16f1a18..0x16f1a40` 复制完整 32B 并交给原 raw 转换入口 `0x16edf40`。所以已有 `--app` 指定 queue/source 都为 `0x005503e0` 可作静态合约支持的对照，不能把 source 填成 `0x00830128`。

已有工具调用格式，以下只示例按下；释放把 status 的 `1` 改为 `0`：

```sh
# 原 App32 raw 输入；ENTER
/simulation/inject-key --app 0x005503e0 0x005503e0 0x1ac 0 1 0 1
# 经 Infra20；该 source 仅为与接收队列不同的对照标签
/simulation/inject-key 0x807a0020 0x92840747 0x1ac 0 1 0 1
```

若现有 `inject-key` 能正常分配和发送消息，App32 是更少接线的对照；本次新增 callback 邮箱是用户要求的进程内路径，保留原 App callback 的分配/发送行为并记录导航注册就绪。三者都不能仅凭发送返回 0 宣告首设或菜单成功。

## 验证与复现

本轮已通过：原件键表静态断言；C 内嵌主机自检，含六键按下/释放、拒绝业务码、未就绪拒绝、无关 callback、歧义拒绝、注册失败、注销失效、邮箱解析/删除/非法请求，以及只启动一次；ASan/UBSan；用假 `appFw.so` / 假 libObj 的独立宿主进程验证真实 `LD_PRELOAD`、显式句柄转发、RTLD_LOCAL 依赖和 `dladdr` basename 区分，实际轮询 worker 连续消费按下/释放两个原子发布的请求且仅启动一次；使用 FX30 自带 glibc 2.25 的 AArch64 交叉编译、四个导出和仅 GLIBC_2.17 版本需求检查。最终独立 `.so` 为 11,096 B。所有构建/假库测试产物只写临时目录并清理。

本轮 worker 首次交叉链接失败，原始错误为 `undefined symbol: fstat` 和 `undefined symbol: __isoc23_strtoul`。原因是主机新交叉头文件与 guest glibc 2.25 ABI 不一致。修正复用现有 `ramfb-viewer.c::view_stat` 的 AArch64 `__fxstat(0, fd, stat*)` 写法并断言 stat 的尺寸/偏移；原件 `libc+0xbbf20` 确认只接受 version=0。数值解析通过带 asm 名称的声明明确绑定 `strtoul`，不让新头文件把它重定向到 C23 导出。修正后重新通过主机自检与 guest 严格无未定义符号链接。

主机自检（在 `final/fx30-qemu` 执行；不执行固件）：

```bash
gcc -std=c11 -O1 -g -Wall -Wextra -Werror \
  -fsanitize=address,undefined -fno-omit-frame-pointer \
  -DFX30_INPUT_SELFTEST guest/ui/fx30-input.c -pthread -ldl \
  -o /tmp/fx30-input-selftest
/tmp/fx30-input-selftest
rm -f /tmp/fx30-input-selftest
```

对 FX30 guest glibc 交叉编译，不要直接链接主机交叉工具链的新 glibc：

```bash
lib=runtime/analysis/menu-root/lib
clang --target=aarch64-linux-gnu -fuse-ld=lld -nostdlib \
  -O2 -mno-outline-atomics -std=c11 -Wall -Wextra -Werror \
  -isystem /usr/aarch64-linux-gnu/include \
  -shared -fPIC -Wl,--no-undefined guest/ui/fx30-input.c \
  "$lib/libc-2.25.so" "$lib/libdl-2.25.so" \
  "$lib/libpthread-2.25.so" "$lib/ld-2.25.so" \
  -o /tmp/fx30-input.so
readelf -WsW /tmp/fx30-input.so
readelf -V /tmp/fx30-input.so
rm -f /tmp/fx30-input.so
```

静态证据复核（在项目根目录）：

```bash
readelf -WsW scratch/fx30-qemu-work/usr/lib/libObj.so | rg 'InfraInput.*(SetCallback|SetEventKeyList|RmCallback)'
readelf -Wr scratch/fx30-qemu-work/usr/lib/appFw.so | rg 'SetCallback|047cbe60'
aarch64-linux-gnu-objdump -d --start-address=0xc93a4 --stop-address=0xc9454 scratch/fx30-qemu-work/usr/lib/libObj.so
aarch64-linux-gnu-objdump -d --start-address=0x16f0b90 --stop-address=0x16f0ce8 scratch/fx30-qemu-work/usr/lib/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x16ebe38 --stop-address=0x16ebee4 scratch/fx30-qemu-work/usr/lib/appFw.so
```

读取键表需使用 ELF section VA 到 section 数据的换算：

```python
from elftools.elf.elffile import ELFFile
import struct

with open("scratch/fx30-qemu-work/usr/lib/appFw.so", "rb") as stream:
    elf = ELFFile(stream)
    rodata = elf.get_section_by_name(".rodata")
    data, base = rodata.data(), rodata["sh_addr"]
    rows = [struct.unpack_from("<III", data, 0x2f99440 - base + i * 12)
            for i in range(1086)]
    for raw, canonical, address in [
        (0x1ab, 0x13, 0x2f9d340), (0x1ac, 0x14, 0x2f9d348),
        (3, 2, 0x2f9d2b8), (0x30, 6, 0x2f9d2d8),
        (0x15, 4, 0x2f9d2c8), (0x1af, 0x16, 0x2f9d358),
    ]:
        assert struct.unpack_from("<II", data, address - base) == (raw, canonical)
        assert (raw, raw, 0x7ffffffe) in rows
    section = elf.get_section_by_name(".data")
    data, base = section.data(), section["sh_addr"]
    for i in range(6):
        address = 0x47d16f0 + i * 16
        print(hex(address), [hex(v) for v in struct.unpack_from("<4I", data, address - base)])
print("FX30_BINARY_KEY_CONTRACT_OK")
```

**尚未验证**：FX30 guest 中原调用是否绑定到 hook、实际 callback ID、原 App 消费、语言/日期等首设确认、从拍摄页打开 MENU、原帧变化和截图。`fx30_input_submit` 经过的是原 App callback；它绕过 InfraInput 之前的物理输入缓存/过滤，不能升级为全部硬件按键链已经恢复。P1 的最终验收应保留一次原请求、原消费者记录、按键前后原画面/截图以及失败原日志；在此之前，菜单与首设完成均为未验收。
