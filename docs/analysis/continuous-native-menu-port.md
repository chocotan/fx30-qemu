# FX30 原厂 Drive Mode／连拍底层接入：静态路径与剩余门

> **2026-11-03 动态结果**：主线已用 `boot_start_seq` 捕获真实 receiver、原 still 事务与原 Drive setter，加锁当前值读到 `drive=1 / speed=0 / general=0`，原 MENU 显示 HI+。见 [最终验收](../../report/2026-11-03-fx30-native-burst-menu/README.md)。下文保留静态调查时的未闭合项；发布后未观测到 `4008`，实际连拍仍未验收。

2026-11-02；有界只读静态调查；`flavor=null`。本文只使用 FX30 6.01 原件和本地参考证据，不启动 VM、不改固件、不改 `menu-observe`、不提交。当前结论是：**可以复用原参数 setter、原事件发布和原 `sequence_set_drive_mode` 队列，不应做独立覆盖菜单；但原菜单的连拍允许值/隐藏门和 still 切换尚未闭合，不能把方案称为已验收。**

## 范围、身份与证据边界

目标原件为 `scratch/fx30-qemu-work/usr/lib/appFw.so`，AArch64 ELF64 shared object，79,032,104 B，SHA-256 `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`。地址均为 **appFw ELF VA**；运行时须加 appFw load bias，不能直接当文件偏移或宿主机绝对地址。

E-imports/E-exports：原库导入 `osal_snd_msg`、OSAL 分配/接收/释放、`mpr::Capture/RecordStill` 等，唯一具名公开定义为 `Application_System_Init@0x16ef760`；本文的 model/controller/sequence 函数均为私有实现，不可直接 `dlsym`。Kuna 1.892 对多数私有函数只报告为 `Application_System_Init` 的 interior，故关键 ABI、字段和调用边均另用 GNU objdump／ELF RELATIVE 重定位核对。没有动态执行，因此下文“可调用”只表示原代码路径存在，不表示本 VM 已成功运行。

参考仓库 `/tmp/pi-github-repos/runtime-NEKTQI/be3f23502c93cc5de91b966200bbb53e976b78ad18b6077a2c58d3285c2c9acc` 的 README 和 `code/fx30_burst.py` 报告：实机 BK4 `0x8ef80`（属性 `0x02cf013b`）与 `0x91690`（属性 `0x02cf02ae`）成对 `0→1`，冷启动后可连拍，但**菜单列表仍没有连拍项**。这与主线“QEMU 原 Backup_read 已回读两者为 1，而 drive=0、speed=0、general=1(movie)”兼容：BK4 是持久化值，不是当前菜单允许值，也不是拍摄模式。本文没有复跑该实机结果。

## 已确定的原生底层路径

### 参数当前值、备份值与默认值不是同一个字段

| 参数 | 原接口与字段 | 已核语义 |
|---|---|---|
| `setting_menu_drive_mode`，参数 `0x421` | 当前值指针 `+0x2935e68 → 0x831ebd8`；备份值指针 `+0x2935e7c → 0x831ebdc`；默认值对照 `+0x2884c10 → *(u32 *)0x831ebe0`；加锁当前值应使用 `+0x1e231fc` | `+0x2884c1c(w0)` 写 `0x831ebd8`；`+0x2884c34(w0)` 写 `0x831ebdc`。`+0x2884c4c` 把备份值送入另一运行态字，`+0x2884c60` 再复制到两个字段。不能只改其中一个 BSS 字。 |
| `setting_drive_mode_cont_shooting`，参数 `0x666` | 当前值指针 `+0x293af54 → 0x8321714`；备份值指针 `+0x293af68 → 0x8321718`；只读当前值 **`+0x2895504 → *(u32 *)0x832171c`** | 速度 getter 是 `0x2895504`，不是返回指针的 `0x293af54`。 |
| 通用拍摄模式 | `+0x293c9e4 → 0x83224fc`；`is_current_shooting_mode_still +0x279198c` | `0=still`、`1=movie`；其他值走原断言。主线观察到 `general=1`，因此当时不是 still。 |

`0x421` 方法表记录从 `+0x4045690` 起，参数 ID 在 `+0x40456a0`；其中 `+0x4045690 → +0x2884bfc` 返回 `0x831ebcc`，`+0x40456b0/+0x40456c0/+0x40456d0` 分别指向 `+0x2884c10/+0x2884c1c/+0x2884c28`。这是方法表，不是允许值数组。`+0x2907940` 返回 4（值宽度），`+0x2907948` 返回 1；后者只证明该函数常量返回值，尚无足够调用语义把它命名为“FX30 默认连拍”。

### 可复用原 setter 和 getter

| 用途 | 原函数 | 调用约定与副作用 |
|---|---|---|
| 读 drive 当前值 | `+0x1e231fc()` | 原锁内读 `*(u32 *)0x831ebd8`。 |
| **写 drive 并发布** | **`+0x1e36a9c(w0=value)`** | 原锁/Backup 接口 `+0x2f71754` 写参数 `0x421`，同步当前值与备份值，再调 `+0x275a768(0x421)` 和 `+0x2759b70(0x421)`。不是伪造状态。 |
| 读连拍速度 | `+0x1e25684()` | 原锁内读 `*(u32 *)0x8321714`。 |
| **写速度并发布** | **`+0x1e36b28(w0=value)`** | 对参数 `0x666` 做同样 Backup/当前值同步与通知。 |
| 写 drive 的原命令核心 | `+0x27cd02c(a0=command-context, w1=value)` | 构造原 value-setter，经 `+0x27ccfd8` 和 `+0x27acbe8` 提交，再发布 `0x421`。 |
| **写连拍速度的原命令核心** | **`+0x27cd124(a0=command-context, w1=speed)`** | 先经同一 value-setter 把 drive 置 **1**，再写 `0x666`，发布速度，最后发布 `0x421`。若只要“连拍 Hi/Mid/Lo”并保持底层一致，这个原函数比分别写两个字更合适。 |

对应原命令输入转换/执行边为：

```text
Drive 命令：  +0x1e4cc48(command)
              → +0x1dcab1c → +0x1dbe034 解出 value
              → +0x27cd090 → +0x27cd02c
Speed 命令：  +0x1e51d88(command)
              → +0x1dcab4c → +0x1dbe0a4 解出 speed
              → +0x27cd1d4 → +0x27cd124
```

这些是原 AP 的 setter/命令路径；目前没有把它们做成菜单项，也没有证明可从宿主直接安全调用，因为锁、命令上下文和线程生命周期必须保留。

### 原序列对象、字段和入队函数

`sequence_set_drive_mode` 的 vtable 基址为 `+0x46f2498`，address point 为 `+0x46f24a8`，`run` 槽 `+0x46f24b8 → +0x2d7fa98`。GOT `+0x47b9500` 的 RELATIVE addend 为 `+0x46f2498`；构造器在 `+0x2c2c3f0` 加载该 GOT、加 `0x10` 后写入对象头。这闭合了“类只有 run、没有构造”的表面缺口。

| 项 | 已核地址／值 |
|---|---|
| 完整原构造入口 | **`+0x2c2c3d8(this=x0, context=x1)`**：先 `+0x286050c` 构造基类，再从 `+0x2c2c3f0` 起设置 vtable并读当前参数快照。 |
| 分配大小 | **`0x1f8`（504 B）**；删除析构 `+0x2d7fde8` 最后也以 `0x1f8` 调 sized delete。不要把前一个类的 `0xf708` 当成此对象大小。 |
| 原分配并入队 | **`+0x2c2c924(manager=x0, sequence_id=w1, context=x2, mode=w3, completion=x4)`**；分配并构造，必要时 `+0x2c02780` 接 completion，再以 `a4=0` 调 `+0x2c0d2f4`。 |
| 另一原入队变体 | `+0x2c2c740(manager, sequence_id, context, mode)`；分配/构造后以 `a4=1` 调 `+0x2c0d2f4`。 |
| 已有同类序列时替换 | `+0x2c2c640(manager, sequence_id, context)` 和 `+0x2c2c7f4(...)`；保留原列表与锁，不应在 observer 里复制其逻辑。 |
| 序列 ID 的函数表 | `+0x472fd08` 的 RELATIVE addend 指向表 `+0x4116fb8`，由 `sequence_id` 以 8 B 索引；`+0x4759150` 指向线程类别表 `+0x390bf28`。 |
| 最终入队/唤醒 | `+0x2c0d2f4` 写对象 `+8=sequence_id`、`+0x10/+0x18` 原上下文数据、`+0x20=manager`，插入类别对应原 list，并 `condition_variable::notify_one`。 |

**建议优先复用 `+0x2c2c924`，不要直接 `run()`，不要手工分配后只写 vtable。** 但 `manager` 的真实单例取得和 `sequence_id` 对应 `0x421` 的注册记录仍需核，不能凭“函数存在”猜实参。

`run()+0x2d7fa98` 实际读取：

| 对象字段 | 来源／用途 |
|---|---|
| `+0x1bc` | `+0x2e2c2b8()` 的句柄/上下文；具体业务名未恢复。 |
| `+0x1c0` | 当前 general shooting mode。 |
| `+0x1c4` | 当前 drive，进入 `PID_SET_DRIVE_MODE` 的第一参数。 |
| `+0x1c8` | 当前 continuous speed。 |
| `+0x1cc/+0x1d0/+0x1d4` | self timer/bracket 相关值。 |
| `+0x1d8/+0x1dc/+0x1e0` | 其余 bracket 参数。 |
| `+0x1e8/+0x1e9` | 两个 byte 型开关。 |

因此 run 中 `PID_SET_DRIVE_MODE` 的输入确实来自对象内保存的 **drive + speed**，而非仅 drive。发送链为 `+0x2d7fb3c → +0x2dd5c24 → +0x2e3ec30 → +0x2e1b1e0`，最终 `+0x2e32044(destination=0x90030001, size=16)`。drive=1 在转换器中写 wire `+8=1`、`+12=0`，并经 `+0x2e16044` 转换 speed；速度 AP 枚举 `{0,1,2,3}` 映射 wire `{3,0,1,2}`。这只是 AP 请求构造证据，不是 CP/CMOS 已执行。

### 参数变更如何进入原事件队列

`+0x2759b70(param_id)` 是 `+0x27599ac(param_id, 1)` 的薄包装。它查原订阅表 `0x8220078`，通过已注册的回调生成事件并放入 `0x821ffe8` 队列。`0x421` 的静态注册位置在 `+0x1638224`；关联记录由 `+0x275b284` 建立，两个事件工厂分别为：

| 工厂 | 产生对象 |
|---|---|
| `+0x270c9d8`，GOT `+0x4756840` | 0x70 B，首 word **0x3f**，`+4=kind`，`+8=context`，`+0x10` 可带 byte payload。 |
| `+0x270ca30`，GOT `+0x47cff10` | 同布局，首 word **0x40**。 |

这证明 `+0x1e36a9c` 不是“只写变量”，但也**不证明事件已必然映射到 Drive Mode 序列**。仍需核队列消费者对 `0x3f/0x40` 的映射、manager 单例及 sequence ID，不能把事件号当 OSAL SID 或直接注入。

## 原厂菜单允许值／隐藏门：目前能排除什么

| 数据 | 地址 | 判定 |
|---|---|---|
| `0x421 → +0x40cbec8` 的描述 | 参数映射 `+0x40a7000`；头指针 `0x831ebe4`、数量 17、逐值指针 `0x831ebe5..0x831ebf5` | 是 17 个逐值状态入口；**不是已证 FX30 菜单允许值表**。Bool 极性及初始化者未闭合。 |
| `0x666 → +0x40db768` | 参数映射 `+0x40a9458`；头 `0x8321720`、数量 4、逐值 `0x8321721..0x8321724` | 四种速度的状态入口；不是当前值，也不能据数量宣告菜单可选。 |
| 枚举字符串指针 | 单张 `+0x4130f98`，连拍 `+0x4130fa0` | 只是名称词典；没有型号过滤语义。 |
| `set_drive_mode_seq` / `set_drive_mode_cont_shooting_seq` | 字符串指针 `+0x4a94d50/+0x4a94ee8`；命令 ID 区域 `0x16af/0x16b0` | 原命令存在；不是 UI 可见性或允许值证明。 |
| `scr7140_0001_controller::set_recall_shoot_setting_value_item_drive_mode` | 函数从 `+0x253c200` 起，签名 `+0x3176008` | 是 recall-shoot 设置显示，不是普通 Drive Mode 选择页。不能拿它当添加连拍菜单的入口。 |
| BK4 两字节 | 参考实机报告；本 worker 未实机复验 | 可改变持久化 drive 值，**不能证明菜单列表新增连拍**；参考报告反而明确菜单仍无项。 |

目前没有找到可以诚实标为“把允许值 count 加一并插入 drive=1”的 FX30 原表。**不建议把 17 改成 18、把第 2 项直接置 1 或修改字符串表**。这些做法分别可能破坏布局、绕过型号条件或只改显示，而不接通底层。剩余关键是定位菜单项的 candidate/enabled 列表消费者及其型号/模式门；在这项闭合前，不报告“原菜单已加连拍”。

## 最小原生接入顺序（尚待主线实现和动态验收）

1. **先走原模式切换**：通过 `model_api::change_exposure_mode +0x2859e50` 的原调用包装进入 still，使 `*(u32 *)0x83224fc == 0`。其 ABI 为 `x0=this, w1=bool, w2=shoot_mode_switch_position, w3=shoot_mode_dial_position, w4=remote_exposure_mode, w5=position_key_setting`。它是复杂模式事务，不应只写 general=0。具体哪个原包装表达“切到 still”正在核，不能先猜 w1/w2/w3。
2. 在 still 的原 Drive Mode 命令边界选 **drive=1**；优先走 `+0x27cd124` 让 speed 与 drive 同步，或在既有命令上下文走 `+0x27cd02c`。
3. 保留 `+0x2759b70(0x421)` 的原订阅发布，沿事件消费者调用原 sequence 入队函数；不要在 UI 回调里直接调 `run()`。
4. 验收分开记录：原 getter 读到 drive=1/目标 speed；菜单由原厂 translator 显示连拍；原 sequence 被分配、入队并执行；16 B `4008` 请求内容由 AP 实际消费/发送。当前无 CMOS，拍照和成片不在本次验收中。
5. 若菜单仍不显示，记录命中的候选/enable gate；只允许在原菜单框架中增加指向同一命令的项，不允许独立绘制“Virtual Continuous”页面冒充系统菜单。

## Evidence → Finding → Path

| Evidence | Finding | Path |
|---|---|---|
| E-accessors：方法表、当前/备份字段、`+0x1e36a9c/+0x1e36b28` 原指令 | F1：底层 setter 可复用，不能只改 BSS | P1：原命令 → 参数提交 → Backup/当前值 → 原发布 |
| E-event：`0x421` 注册、`0x3f/0x40` 工厂、`0x821ffe8` | F2：有原事件发布，但到 sequence 的映射未闭合 | P2：参数通知 → 订阅事件 → 原消费者（待核） |
| E-sequence：`+0x2c2c3d8/+0x2c2c924/+0x2c0d2f4` 与 vtable | F3：可复用原构造和队列，无需伪造对象或直接 run | P3：manager + sequence ID → 构造快照 → 入队 → run |
| E-wire：`+0x2e1b1e0/+0x2e3ec30` | F4：drive=1 与 speed 会进入 16 B `4008` AP 请求 | P4：run → wrapper → imaging 请求；CP 执行未验 |
| E-menu：17/4 状态描述与名称词典，参考 BK4 报告 | F5：尚无已证的菜单允许值修改点；BK4 不会自动产生菜单项 | P5：原 Drive Mode 页 → candidate/enabled gate → 同一原命令（待核） |
| E-mode：`is_still` 与 general 值 | F6：仍处 movie 时不能把 drive setter 的结果当 still 连拍 | P6：原模式事务 → general=0 → Drive Mode（具体包装待核） |

## 复核命令与未验证项

```sh
APP=scratch/fx30-qemu-work/usr/lib/appFw.so
kuna decompile "$APP" 0x1e36a9c --addr --mode reliable
kuna decompile "$APP" 0x27cd124 --addr --mode reliable
kuna decompile "$APP" 0x2c2c3d8 --addr --mode reliable
kuna decompile "$APP" 0x2c2c924 --addr --mode reliable
kuna decompile "$APP" 0x2d7fa98 --addr --mode reliable
kuna decompile "$APP" 0x2859e50 --addr --mode reliable
aarch64-linux-gnu-objdump -d --start-address=0x27cd124 --stop-address=0x27cd1d0 "$APP"
aarch64-linux-gnu-objdump -d --start-address=0x2c2c3d8 --stop-address=0x2c2c4d8 "$APP"
aarch64-linux-gnu-objdump -d --start-address=0x2d7fdd4 --stop-address=0x2d7fe10 "$APP"
readelf -rW "$APP" | grep -E '047b9500|046f24a0|046f24b8'
```

验证范围是原字节、定点反汇编、Kuna 伪代码和 ELF RELATIVE 重定位交叉核对。没有 QEMU/真机运行、没有菜单截图、没有 CP 应答、没有拍照/编码/写卡，也没有修改生产代码。剩余阻塞是：still 原包装、事件到 sequence 的准确映射、manager/sequence ID 注册，以及原菜单允许值/隐藏门。这些未完成项不能写成“连拍已接通”。
