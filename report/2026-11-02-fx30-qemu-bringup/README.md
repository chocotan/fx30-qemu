# FX30（ILME-FX30 6.01）QEMU 运行环境：本次成果与阻塞（2026-11-02）

## 目标与结论

**目标**：在本机隔离 QEMU 里跑起 FX30 原厂固件，目标是进拍摄页面、进菜单（不要求 CMOS）。

**结论**：**没有达到进拍摄页面/菜单的目标**。已经打通到"原厂应用启动、GLES 与 Sony UI 引擎
（Stella）初始化、并持续发出绘图/IPC 流量"；卡在固件等待若干 `uipc` 服务应答
（`0x86f` 轮询、`0x83f`/`0x8fc` 无接收方），且没有任何建屏/像素输出。这是本次的真实进展边界，
下面逐项给出可复核证据，未完成的部分不做成功表述。

| 阶段 | 结果 | 证据入口 |
| --- | --- | --- |
| 官方更新包解密 + 身份固定 | ✅ | `./start.sh prepare` → `IDENTIFIED model=0x11030082 version=6.01 region=0 crypter=CXD90057_k8` |
| 分区解包（FAT12/ext2）与根文件系统组装 | ✅ 4,353 个文件 / 605,024,256 B cpio | `runtime/analysis/native-assets.json` |
| 原厂内核在 QEMU 板级启动 | ✅ | `validation/evidence/shell-console.log`（`4.9.337-scel+` + `/ #`） |
| 相机自身 init 的模块链（20 个模块） | ✅ 全部 `rc=0` | `validation/evidence/app-evidence.json` |
| 原厂 `bootin.elf` → `im.elf` 启动 | ✅ 进程运行、库加载、GLES 上下文建立 | 同上，`CGL-VERSION: "20180404MCA"` |
| 原厂 UI 引擎（Stella）启动 | ✅ | `I/stella(...): Created HeapAllocator` + `mpMemoryHeap` 区段 |
| 显示/拍摄页面/菜单 | ❌ | 无建屏/像素输出；应用在 `0x86f` 轮询等待服务 |
| CMOS/取景/拍照 | ❌（本次范围外） | — |

## 关键事实（每条都能在本包里复核）

1. **更新包可用同一套 fwtool 解密**：crypter `CXD90057_k8`，模型 `0x11030082`、版本 6.01、
   region 0。包 SHA-256 `33f287f322990b20796cafcd968d130fac04228f5b620b823f407b09a02428f9`。
2. **内核不是 PIE**：DRAM 必须在 `0x400000000`，initrd 放 `0x440000000`，DTB 放 `0x400002000`，
   内核放 `0x400080000`；六个 Sony iomap 节点和 `kemco.txt` 的 `memrsv=` 缺一不可。
3. **启动期必须黑名单 6 个 UDIF 驱动**，但 **hwtimer 不能黑**（否则 `udm_utimer` 空指针崩溃）；
   QEMU 侧要开 `QEMU_SONY_TIMERS=1` 提供 `sony-hwtimer`。
4. **FX30 的设备 `/etc`、`/tmp` 在 nflasha10 上，更新包不含该分区**。因此必须自己种
   `0800_appli/tmp/*`（`toprc`、`nsswitch.conf`、字体、`passwd`…）到 `/tmp` 和 `/etc`，
   否则应用环境不完整。
5. **`/etc/ld.so.preload` 必须是 `libMWF.so` 再 `libObj.so`**：`libgpe.so` 的
   `GetLogicalAddress` 和 `libObj.so` 的 MWF 类型信息都靠全局命名空间解析。
6. **A7C2 的 libIMDB mask 补丁在 FX30 上无效**（表布局不同，实测清位后服务照样加载）。
   本包改成移除 `libUsbBusPower.so`（其内核驱动 `usb_buspwr.ko` 缺 USB IC 符号，无法加载）。
7. **`libUsbBusPower.so` 不删就会崩**：`im.elf` 的 `UsbBusPower` 线程在 `0x0` 取指
   （kernel DABT，进异常监视器）。
8. **2 vCPU 下 PL011 收不到输入**（`uart-pl011` 计数恒 0），所以运行时默认单 vCPU。

## 截图（2026-11-02 实拍）

`./start.sh app --window --seconds 120` 在本机 X11 上打开 QEMU 原生窗口，用
`import -window <id>` 抓的窗口图：

![QEMU 窗口](../../docs/images/qemu-window.png)

窗口/菜单正常，LCD 区域显示 QEMU 自己的 "Guest has not initialized the display (yet)." ——
这是**如实**的结果：固件没有建屏。`--screenshot` 走 QMP `screendump`，同样得到 640×480 的
空帧（全黑，只有 QEMU 这段提示文字）。

另外做了两个否定实验，确认"没有画面"不是抓帧方式的问题：
- 在应用运行时对 `0x410200000+190 MB`（GPE 保留区）和 `0x424000000+196 MB` 各做两次
  `pmemsave`（间隔 3 s）并逐页比较：**0 页变化**，即固件没有往这两块画。
- `0x410000000+32 MB` 与 Stella 堆（`0x410524000+9 MB`）的转储里，2 KB 窗口内的 16 位
  唯一值最多 49 个，远低于图像内容应有的量级。

## 运行与复核

```bash
cd final/fx30-qemu
./start.sh prepare --bodydata /path/to/BODYDATA.DAT
./start.sh status
./start.sh shell --command 'uname -a'
./start.sh app --seconds 60
python3 -m pytest runtime/analysis/test_fx30_import.py \
                  runtime/analysis/test_fx30_qemu.py \
                  runtime/analysis/test_fx30_session.py -q
```

2026-11-02 本机结果：

| 检查 | 结果 |
| --- | --- |
| `./start.sh prepare` | `FX30_PREPARED … cpio=menu-root.cpio (605024256 bytes) files=4353` |
| `./start.sh status` | 输出模型/版本/包 SHA/cpio SHA（见 README） |
| `./start.sh shell --command 'uname -a'` | `Linux (none) 4.9.337-scel+ … aarch64 GNU/Linux`，`[rc=0]`；`/proc/interrupts` 里 `uart-pl011` 计数 2 |
| `./start.sh app --seconds 45` | 20 个 insmod 全 `rc=0`；应用日志见下 |
| `./start.sh app --target sim` | 与 `target=qemu` 相同：仍在 `0x8fc` 停住（1,204 B 控制台输出） |
| pytest（3 个文件 12 个用例） | 12 passed |

对应日志：`validation/2026-11-02-{check-host,prepare,status,shell,pytest,app}.log`。

`app` 运行的控制台末尾（原文，未删改）：

```
FixedAreaTop  : 10268000
FixedAreaSize : 0007C000
Physical Addr : 102BB400
Logical  Addr : 0x7fb073b400
Mon Buf Size  : 00008000
liro: Unknown symbol pciatu_unmap (err 0)
liro: Unknown symbol pciatu_map (err 0)
[K]**UIPC ERROR** osal_snd_msg: No snd_msg registered. Skip snd to 0x83f
CGL-VERSION: "20180404MCA"
[K]**UIPC ERROR** osal_snd_msg: No snd_msg registered. Skip snd to 0x8fc
```

## 这次追加的观测手段：`--tap`（IPC 抓包）

`libosal_uipc.so` 在 A7C2 与 FX30 上字节相同，因此可以直接在用户态拦截 osal 收发。
`guest/fx30_ipc_tap.c`（`./tools/build-guest.sh` 交叉编译）把 SID 与消息前 16 字节打到串口；
`./start.sh app --tap` 启用。已看到的端点见
[事实清单 §8](../../docs/analysis/fx30-bringup-findings.md)。

它证明了：应用在停住之前**没有**任何显示/GUI 通道流量，也没走到建屏；最后一步是内核模块向
用户 SID `0x8fc` 投递失败（该队列应由 `libUsbControl.so` 注册，而它的 `/dev/usb/buspwric`、
`/dev/usb/portmon` 来自无法加载的 USB IC 驱动）。

## 为什么进不了界面（根因与后续路径）

FX30 的 AP 侧架构与 A7C2 同类：界面由用户态 `libgpe.so` 绘制，帧要经 `LIRO`/`uipc` 消息送到
显示消费者；多个服务（CP、DMM、显示）在同一条 IPC 总线上互相应答。本 VM 只起了内核侧驱动，
没有这些对端，于是：

- `osal_snd_msg` 报 `No snd_msg registered`（`0x83f`、`0x8fc` 无接收方）；
- `liro.ko` 因为缺 `pciatu_map/unmap`（PCIe ATU/CP 链路）只能部分工作；
- 应用在等待应答处停住，**不会调用建屏入口**。

要往前推进，最小的下一步是**服务应答层**（不是 CMOS、也不是显示驱动）：

1. 用 `LD_PRELOAD` 把 `osal_snd_msg` / `osal_reg_msg_queue_cb` 包一层（A7C2 的
   `menu-observe.c` 就是这么做的），对 `0x83f`、`0x8fc` 等端点按协议回包；
2. 端点协议要按 FX30 的 `appFw.so`/`lib*.so` 反推（A7C2 的 SID 与载荷不通用）；
3. 应答层跑通后才会出现 `view::create_screen`；再之后才需要软件 GPE/OSD 导出（画面）
   与按键注入（菜单操作）。

## 明确的否定结论与保留

- ❌ 没有拍摄页面、没有菜单、没有任何由固件产生的图像或文件。
- ❌ 没有虚拟 SD、没有设置持久化、没有输入注入。
- ❌ libIMDB mask 改写方案（A7C2 做法）在 FX30 上**实测无效**，已从实现中移除，
  仅保留"删除无硬件支撑的服务库"这一条有证据的做法。
- ⚠️ 2 vCPU 串口输入失效的原因**未定位**；已排除 DTB CPU 节点问题。
- ⚠️ 设备 `/etc`、`/tmp` 的真实内容（nflasha10）不可得，本包用更新包内的
  `0800_appli/tmp/` 近似；这属于"依据更新器行为推断"，不是真机读回。

## 证据目录

- `validation/evidence/shell-console.log`：内核启动到 shell（提交包内的副本）。
- `validation/evidence/app-console.log`：模块链 + 应用启动全过程（提交包内的副本）。
- `validation/evidence/app-evidence.json`：本次事实摘要（模块 rc、关键标记）。
- `validation/evidence/app-evidence-target-sim.json`：`--target sim` 的同一结论。
- 重新运行会在 `runtime/analysis/menu-runs/` 生成同样结构的新目录（不入库）。
- `runtime/analysis/native-assets.json`：输入身份、包 SHA、cpio 大小与 SHA。
- [启动链事实清单](../../docs/analysis/fx30-bringup-findings.md)。

## 参考

- `final/a7c2-qemu`：QEMU 板级补丁、固定地址 DTB 装配、串口事务协议、验收纪律的来源。
- `final/a7c2-re/report/2026-10-18-fx30-service-probe`：早在真机上确认 FX30 与 A7C2 同平台
  （`4.9.337-scel+`、Senser 协议级兼容）。本包的离线路线**不需要** USB 认证，只借用了平台结论。
- Sony 开源发布（`ILME-FX30_Ver600` 的 `linux-kernel.tar.gz`）：核对内存图、`qemu.dts`、
  `cxd90057-memmap.dtsi` 与驱动行为；不随包分发。
