# FX30 启动链事实清单（2026-11-02）

**最终更新：原厂拍摄页和MENU已在同次QEMU运行中验收并截图，见[最终报告](../../report/2026-11-02-fx30-qemu-bringup/README.md)。** 本文件按调查时间保留旧停点和否定结果；关于普通队列注册、utimer绘图、删除服务库等早期假设，以后续专题审计及最终报告的纠正为准。

本文件只记录**实际核对过**的事实：来源是官方更新包内容、Sony 开源内核源码（6.00 版本
`linux-kernel.tar.gz`，见 [SOURCES](../../SOURCES.md)）以及本包的实机（QEMU）运行。
未验证的推断一律标注"未验证"。

## 1. 更新包与分区

| 项 | 值 |
| --- | --- |
| 容器 | Sony `BODYDATA.DAT`（magic `\x89UFU\r\n\x1a\n`），FDAT crypter `CXD90057_k8` |
| 身份 | `model=0x11030082`、`version=6.01`、`region=0`（ALLLANG）、非 accessory |
| 包 SHA-256 | `33f287f322990b20796cafcd968d130fac04228f5b620b823f407b09a02428f9` |
| 更新包内分区 | `nflasha3` 31,688,704 B（FAT12, /system）· `nflasha7` 5,222,400 B（ext2, rootfs）· `nflasha8` 24,031,232 B（FAT12, /cp）· `nflasha15` 599,682,048 B（ext2, /usr） |
| 备份区 | `0110_backup/SYSIPSX-DSLR/LAX/CX96701_ALLLANG.bin` 2,253,564 B（同目录还有 10 个地区变体，`CX96700_*` 与 `CX96701_*` 只差 39 B） |

分区表来自包内 `0300_partconf/partinf.conf` 与 `0100_config/mount.conf`：`/setting`=nflasha2、
`/system`=nflasha3、`/cp`=nflasha8、`/tmp`=nflasha10（12 MiB）、`/usr`=nflasha15（ro ext2）、
`/rootfs`=nflasha7、`/log`=nflasha11、`/cert`=nflasha12、`/lens`=nflasha18。

**关键差异（相对 A7C II）**：FX30 的 `/etc` 与 `/var` 都挂在 **nflasha10**（`rootfs/sbin/initrc/fstab.ext`），
而 nflasha10 不在更新包里。所以从更新包组出来的根文件系统 `/etc` 是**空目录**，
`/tmp` 也不是持久分区。设备上这两个目录里的内容由更新器在刷写时写入
（包内 `0800_appli/tmp/` 就是这批文件：`toprc`、`nsswitch.conf`、`passwd`、`pam.d/`、
`ssh/`、`regroot.pem`、`images/`（两个中文字体 `.ltt` + `Sony_DI_Icons.ttf`）、`mtab→../proc/mounts`）。
本运行时在组根文件系统时把它们分别种到 `/tmp-seed` 和 `/etc`，并在 init 里把 `/tmp` 挂 tmpfs 后拷入。

## 2. 内核与启动参数

| 项 | 值 |
| --- | --- |
| 内核版本 | `4.9.337-scel+ #1 SMP PREEMPT Thu Dec 25 02:47:45 JST 2025`（aarch64） |
| 来源 | `/system/vmlinux.bin`（6,610,952 B，FAT 的 `nflasha3` 内） |
| initrd | `/system/initrd.img`（5,218,304 B，ext2，内容与 `nflasha7` 同） |
| 启动参数来源 | `0800_appli/setting/kemco.txt`（设备 bootloader 的真实参数表） |

内核不是位置无关的：DRAM 基址必须是 `0x400000000`（`arch/arm64/boot/dts/cxd/cxd90057-memmap.dtsi`：
`memory@400000000` / `reg = <0x4 0 0x2 0>`），工作区保留区来自 `kemco.txt` 的 `memrsv=`。
本运行时的装配（`fx30_qemu.py`）：

```
内存 -m 24576（覆盖 0x400000000 起的 5 GiB DDR）
DTB   → 0x400002000（libfdt 改写：bootargs、initrd 区间、内存节点 0x400000000/0x140000000、
                     memrsv 三个工作区、六个 Sony iomap 节点）
kernel→ 0x400080000
initrd→ 0x440000000
```

必须从 `initcall_blacklist` 里去掉的启动期驱动（否则在缺硬件的板子上挂死或崩溃）：

```
__udif_init_udif_wdt, __udif_init_udif_fusb_otg, __udif_init_udif_pcie,
__udif_init_udif_ddrc, __udif_init_pcidma, sony_usb_init
```

`__boottime___udif_init_udif_hwtimer` **不**在黑名单里：QEMU 侧用 `QEMU_SONY_TIMERS=1`
提供 `sony-hwtimer`（0xf1042000，IRQ 232..235）后，`utimer.ko` 才能初始化；否则
`udm_utimer` 内核线程在 `0x0` 上取指（DABT），实测崩溃。

## 3. Guest 侧：相机自己的 init

`nflasha7:/sbin/init` → `init2`。设备顺序：

1. `insmod_drv1`：`devno`、`dma330 phy_inst_area=0x4102E4000`、`crypt-emmc`、`emmc`
2. `mount -a -T fstab`（/setting /system /cp /log /cert /lens /tmp /usr）
3. `fstab.ext`（nflasha10 → /etc、/var）
4. `insmod_drv2`：39 个模块（pciedma、pci_ep_cp、pci_ep_zq、pcieatu、ldec、osal_utm、
   osal_uipc、pcie-if、utimer、backup、osal_ulogio、input、ioexp、indctr、udate、stream、
   stream2、dmm、icdt、usb_portMonitor、usbg_sen、usb_extcmd、kikilog、upm、nfc、grm_ma、
   grm_gles、accel、mag、compass、emg、mcmn_drv、nvme-core、nvme、ms_drv、mmc_drv、
   sata_drv、msen_drv、codec_drv）
5. `/usr/bin/bootin.elf &`（`/setting/mode/dmode` 决定模式；缺省 3）

本包按这个顺序加载，能加载的 20 个模块全部 `rc=0`。不能加载的在
`fx30_session.py::OMITTED` 里逐条写明原因，其中：

| 模块 | 实测现象 |
| --- | --- |
| `usb_portMonitor.ko` | 内核线程 `udm_usbprtm` 在 `0x0` 取指 → kernel DABT，整机停在异常监视器 |
| `usb_current.ko` | 内核线程 `udm_usbcur` 同样空指针崩溃 |
| `usb_buspwr.ko` | 缺 `usb_buspw_ic_start_watching_chg_state` 等符号（USB IC 驱动），insmod 返回 2 |
| `crypt-emmc.ko` / `emmc.ko` | 需要 CXD90057 eMMC 控制器；guest 根文件系统来自 initramfs，不需要它 |
| `pciedma` / `pci_ep_cp` / `pci_ep_zq` / `pcieatu` / `pcie-if` | CP 侧 PCIe 链路不存在；`liro.ko` 因此报 `Unknown symbol pciatu_map/unmap` |
| `nfc` / `grm_gles` / `accel` / `mag` / `emg` / `sata_drv` / `msen_drv` | 更新包里**没有**这些 `.ko`（设备上可能也不存在该硬件配置） |

## 4. `libIMDB.so`：FX30 与 A7C2 的表不同（否定结论）

A7C2 运行时通过清掉 `libIMDB.so` 服务表 `mask` 的低 3 位来禁用硬件服务。**这个做法在 FX30 上不成立**：

- FX30 的 `libIMDB.so` 是 75,632 B（与 A7C2 同尺寸但不同内容，SHA-256 `dd425502…`）。
- 用动态符号 `imdb_raw`（`0x1dbd0`）定位后，`IMDB_find_entry` 的遍历基址是 `imdb_raw+0x100`、
  步长 `0x48`、终止符 dword `0x28`；而 A7C2 代码假设的"`+8`=mask、`+16`=服务名指针"在这张表上
  并不对齐（`+0x10` 处是 `IMDB:default`/`IMDB:qemu` 这类 target 名，`+8` 是 `0xd025` 之类的桩指针）。
- 实测：按 A7C2 的做法清位后，`im.elf` 仍然加载并进入了 `UsbBusPower` 的初始化（线程名
  `UsbBusPower`），随后在 `0x0` 上崩溃。

结论：**本包不做 mask 改写**，改为把 `libUsbBusPower.so` 从根文件系统移除（`libIMDB` 的
`dlopen` 失败后应用继续走）。`libInfraUsbCmn.so` / `libUsbControl.so` 不能删：`libObj.so`
的 `DT_NEEDED` 直接依赖它们。

## 5. 动态链接：`/etc/ld.so.preload` 是必需的

FX30 的 `libgpe.so` 有未定义符号 `GetLogicalAddress`（`libObj.so` 提供），`libObj.so` 又需要
`libMWF.so` 的类型信息；两者都不是 `im.elf` 的 `DT_NEEDED`。设备上这些库由 nflasha10 的
`/etc` 配置/预加载进入全局命名空间（未验证具体文件，因为 nflasha10 不在更新包里）。
本包写入：

```
/etc/ld.so.preload
  /usr/lib/libMWF.so
  /usr/lib/libObj.so
```

顺序不能反：先 `libMWF`，否则 `libObj` 的 `_ZTIN3MWF13ObjActiveBaseE` 解析失败。

## 6. 应用前沿（当前阻塞）

`app` 子命令的实跑（提交包内的副本：`validation/evidence/app-console.log`）：

```
[udif] uipc: warning ret = -1020             ← 端点无接收方
open /tmp/kikilog.dat failed, start create mode.
FixedAreaTop : 10268000 / FixedAreaSize : 0007C000 / Physical Addr : 102BB400
liro: Unknown symbol pciatu_unmap / pciatu_map
[K]**UIPC ERROR** osal_snd_msg: No snd_msg registered. Skip snd to 0x83f  (×4)
CGL-VERSION: "20180404MCA"                    ← GLES 上下文已建
[K]**UIPC ERROR** osal_snd_msg: No snd_msg registered. Skip snd to 0x8fc
（此后 60 秒无新输出）
```

即：**原厂应用确实跑起来了，图形栈也初始化了，但它在等 `uipc` 端点 `0x83f`/`0x8fc` 的
应答方**。这和 A7C2 当年的阻塞同类（他们用 `menu-observe.c` 在 `LD_PRELOAD` 里实现缺失服务）。
没有这一步，`view::create_screen` 不会被调用，界面不可能出现。因此本阶段**没有**拍摄页面/菜单。

## 7. 单/双 vCPU

- `--smp 1`：串口交互正常；应用启动后会长期占用 CPU（`MPGRM_GPE0` 一类线程），shell 基本不可用。
- `--smp 2`：内核能启动两个 CPU、定时器中断在两个 CPU 上都有计数，但 **PL011 收不到输入**
  （`uart-pl011` 计数恒 0，`dd if=/dev/ttyAMA0` 也读不到字节）。根因未定位；这不是 DTB 的问题
  （用 QEMU `-machine dumpdtb` 重新生成的 2-CPU DTB 也一样）。

未验证：Sony SDK 的 IRQ 助手在 2-CPU 下是否把 SPI 目标改到了未使能的 CPU 上。继续排查应从
`sony-gic-alias`（0xf13a1000）读写的 GICD 目标寄存器入手。

## 8. IPC 观测层（`--tap`）与当前的真正阻塞点

`libosal_uipc.so` 在 A7C2 与 FX30 上**字节相同**（`09ebf598…`），所以用户态 IPC ABI 一致。
`tools/build-guest.sh` 用交叉编译器构建 `guest/fx30_ipc_tap.c` → `runtime/analysis/tap/fx30_ipc_tap.so`
（只用 `GLIBC_2.17` 符号，能进 glibc 2.25 的相机用户态）。`./start.sh app --tap` 会把它加进
`LD_PRELOAD`，拦截 `osal_snd_msg` / `osal_snd_sync_msg` / `osal_snd_sync_direct` /
`__osal_snd_sync_msg` / `osal_rcv_msg_tmo` / `u_osal_*` 注册，并把 SID 与消息前 16 字节打到串口。

实测（`--tap`）观测到的 im.elf 注册与发送：

| 事件 | ID |
| --- | --- |
| `u_osal_reg_sync_msg_queue_cb` 注册 | `0x803f6000` `0x803f6001` `0x811e02ec` `0x811e6002` `0x82dd08fa` `0x94016a` `0x94020a` `0x940270` |
| 同步发送 | `0x8f013a`（ulogio 日志，文本）、`0x3e014d`（内部周期性消息）、`0x14c0424`（握手/状态） |
| 异步发送 | `0x61003c`、`0x811006e9`、`0x8f013a` |
| `osal_snd_sync_direct` | `0x910042` |
| 接收等待 | `0x282078f`、`0x80bd017a`、`0x82cd08e0`、`0x94020a` |

结论与边界：

- 应用**没有**进入 UI 层：没有任何 `0x8280074d`/`0x8280084d` 一类的显示/GUI 通道流量，
  也没有建屏调用可观测。
- 内核侧 `[K]**UIPC ERROR** osal_snd_msg: No snd_msg registered. Skip snd to 0x8fc` 是**内核模块**
  发给用户 SID `0x8fc` 的消息；`0x8fc` 的注册方（`libUsbControl.so` 的 init，见其
  `mov w0,#0x8fc` 处）没有执行——因为它的硬件后端（USB IC / `usb_buspwr.ko`）不存在。
- 未加监视器垫片时，`--tap` 会让应用在 `libMWF.so+0x409d0`
  （`MonQueue::GetQueueRemain()`，`this==0`）上空指针崩溃。MonQueue 是 Sony 调试监视器
  的队列：板上没有它初始化的调试 UART，于是"应用报错 → 通过监视器报告"这条链本身会崩。
  在 tap 里给 `MonQueue::GetQueueRemain/IsEmpty/IsFull` 和 `MonDrv::Putchar/PutsNoCR`
  加空安全垫片后，崩溃消失，但**没有捕获到任何上报文本**——说明那次崩溃是时序副作用，
  不是应用的根因，也不该被当作"有错误发生"的证据。
- 稳定复现的终点仍是：内核侧向用户 SID `0x8fc` 投递失败（该队列的注册方不存在），之后
  应用不再产生任何 IPC 流量（观察窗口 40 s，串口 37 KB）。

### 关于完整 `kemco.txt` 参数

把 `kemco.txt` 的其它参数也转给内核会破坏启动，实测两条：

| 参数 | 现象 |
| --- | --- |
| `mem=4G` | `Memory: 244416K/4194304K available … 3949888K reserved`：3.9 GB 被 `memrsv=` 占走，ramdisk 装不下，`kernel_init` 空指针 panic |
| `cfg.uart=1` + `exception.stop=1` | 20 s 处 `kernel BUG at panic.c:191`（未逐条隔离，二者至少一个触发） |

因此本包默认只转发 `memrsv=`，其它参数通过 `--kemco-include` 显式选择。

## 9. 2026-11-02 追加进展：应用进入 Sony UI 引擎（Stella）

两处改动让原厂应用从"停在 0x8fc"推进到"UI 引擎在跑"：

1. **从镜像里移除 USB 内核模块**（`usb_current/usb_buspwr/usb_beets/usb_portMonitor/
   usbg_buspower/usbg_sen/usb_extcmd`）。实测：`usb_current.ko`/`usb_buspwr.ko` 需要
   CXD90057 的 USB IC 驱动符号；加载后内核线程 `udm_usbcur`/`udm_usbprtm` 在 0x0 取指崩溃。
   移除后 guest 侧不再 insmod 它们（`native-assets.json` 的 `removed_modules` 记录）。
2. **2 vCPU + init 自启动**（`--smp 2 --autostart`，现为 `app` 默认）。单 vCPU 下应用会把唯一
   CPU 占满（`MPGRM_GPE0` 一类线程），shell 不可用且应用自己推进很慢；两 vCPU 下应用能继续走。

实测控制台（`--smp 2 --autostart`，45 s 窗口）：

```
CGL-VERSION: "20180404MCA"
dosfsck 2.11, 12 Mar 2005, FAT32, LFN
open /dev/nflasha22:No such file or directory          ← AI 词典分区不存在（不致命）
I/stella(   251): Created HeapAllocator: 0x7f8c000920((nil))
I/stella(   251): Replaced log-hook: ...
    mpMemoryHeap  on 0x0000000410524000-0x0000000410924000 (4194304)
    mpMemoryHeap2 on 0x0000000410924000-0x0000000410C64000 (3407872)
    mpTextHeap    on 0x0000000410C64000-0x0000000410E64000 (2097152)
```

- `stella` 是 Sony 的 UI 引擎；它按 `kemco.txt` 的 `wbimem=` 地址建立堆（0x410524000…），
  说明 DMM 内存配置这条链通了。
- 应用保持运行（无 crash dump、无 abort），并对 SID `0x86f` 每约 31 s 重试一次：
  `[K] ... No snd_msg registered. Skip snd to 0x86f`。这是"某个服务没在跑"的轮询，不是崩溃。

`--tap` 抓到的活跃流量（同一配置，40 s）：

| 事件 | SID（次数） |
| --- | --- |
| `osal_snd_sync_direct` | `0x910042`(4823) `0x910041`(2278) `0x90013d`(95) `0x910040`(89) |
| 同步发送 | `0x8f0313`(811) `0x3e014d`(793) `0x8f013a`(日志 325) `0x80cf016d`(24) `0x80924127`(14) `0x14c0424`(11) |
| 接收等待 | `0x7a804c`(455) `0xa1e000`(48) `0x108e001`(48) |

`0x86f` 这个 SID 出现在 `libObj.so`（17 处）、`libInfraAvbbc.so`（5 处）、`libInfraFsys.so`、
`libmpr.so` 的立即数里，说明它是"对象/视图框架 + AV 后端"层的服务；但本次 tap 抓到的
8 个注册队列里没有它，也就是说**该服务的宿主进程没有启动**（bootin 在本 VM 里只拉起了 im.elf）。

`0x910041`/`0x910042` 的载荷前 4 字节是 `0x28`/`0x20`（40/32），是最可能的 GPE 绘图命令通道；
它们的发出方在 `appFw.so` 里（未在 `libgpe.so`/`libObj.so`/`libMWF.so` 中找到该常量）。
**下一步就是解码这条通道并实现消费者**，这与 A7C2 的 `0x8280084d` 像素提交是同一层。

注意：2 vCPU 下串口只能输出、不能输入（见 §7），所以自启动模式是必须的；
`--tap` 也是纯输出，因此照样可用。

## 10. 2026-11-02 第二批次：端点 `0x92b4086f` 的注册与投递失败

用 `--tap` 展开对停滞点的调查，得到的事实（都可复跑）：

1. **应用自己会注册这个端点**。`libObj.so` 在发送前调用
   `u_osal_reg_msg_queue_cb(0x92b4086f, &handle, cb, 0)`，返回 **0**，handle 是内核指针
   （`0xffffffc1146ec5c0`）。同一轮还注册了 `0x86f`、`0x904142`、`0x82ca08f4`、`0x829308f5`、
   `0x810204eb` 等十几个队列，全部 rc=0。
2. **发送仍然被内核丢弃**：`osal_snd_msg(0x92b4086f, msg)`，消息 1504 B
   （`osal_valloc_msg_wait(pool=0x92b4086f, &msg, 0x5e0, 1)`），首 16 字节
   `04 23 00 00 00 00 00 00 01 00 4b 00 00 00 0a 00`（请求类型 `0x2304`）。
   内核随后打印 `No snd_msg registered. Skip snd to 0x86f`，约每秒一次；应用不再继续。
3. 我们在 tap 里补注册（`osal_reg_msg_queue_cb` 与 `u_osal_reg_msg_queue_cb`、
   全 id 与低 16 位各一次，全部 rc=0）**同样不能让投递成功**。

加上 pid 后可以确认：注册与发送**是同一个进程**（pid 0xfb = 251 的 im.elf 线程），
注册返回 0 且拿到内核 handle `0xffffffc1146efb40`，紧接着同一进程的 `osal_snd_msg` 仍被丢弃。
所以问题不在"没人注册"，而在**内核侧的投递/查找条件**：注册成功却查不到。
可能与 uipc 的进程组（`u_osal_init` 时的 group/session）或发送方进程身份有关 ——
发送方未必是注册方本身（tap 被预载进每个进程，日志只按事件类型排序，不区分 pid）。
这一步需要反推 `libosal_uipc.so` 的注册 ioctl 结构（`osal_uipc.ko` 侧）与发送方进程，
是本轮之后的直接任务；在此之前界面不可能出现。

工具现状：`--tap` 会打印 `R/U`（注册 + 返回码 + 内核 handle）、`S/Y/D/y`（发送 + 前 16 字节）、
`V/v`（接收等待）、以及 `A/E`（本次新增的诊断端点注册与回调）。`E/e` 从未触发，与第 2 点一致。

## 11. `osal_snd_msg` 的 id 编码（反汇编事实，下一步的入口）

`libosal_uipc.so`（43,752 B）里发送与注册用的编码不同，这解释了"注册 rc=0 但投递失败"：

`osal_snd_msg`（`0x5e60`）：

```
5e6c  ands w23, w0, #0x7fff        ; w23 = id & 0x7fff       —— 查表键
5e78  ...
5eb8  tbz  w19, #15, 0x6050        ; id 的 bit15 决定走内核 ioctl 还是本地
5ecc  cmp  w23, #0x3f
5ed8  bl   0x50b8                  ; 按 w23 取队列项
5ef0  ldr  x25, [x20, #0x30]       ; 项里记录的 owner id
5ef8  and  w19, w19, #0xfffffff    ; id & 0x0fffffff        —— 比较键
5f00  lsr  w0, w19, #16
5f08  ccmp w25, w19, #4, ne
5f0c  b.eq 0x5f84                  ; 相等才投递
```

即：**查表键是低 15 位，命中后还要用 `id & 0x0fffffff` 与项里的 owner 比较**。
我们观测到的 id 是 `0x92b4086f`：低 15 位 = `0x086f`，而 `id & 0x0fffffff` = `0x2b4086f`。
若注册时存的是完整 `0x92b4086f`，这个比较必然不等 —— 与实测"注册成功、投递被丢弃"完全一致。

`u_osal_reg_msg_queue_cb`（`0x3cd8`）把我们传入的 id 原样写进 ioctl 结构
（`str w0,[x29,#0x30]`，cmd `0xFFFF0008`），并把返回的内核指针写回 `*handle`（实测
`0xffffffc1146efb40`）。所以下一步要么在注册时按内核期望的形式编码 id（需反汇编
`osal_uipc.ko` 的对应 ioctl 分支确认它是否也做 `& 0x7fff` / `& 0x0fffffff`），
要么绕开内核、在发送侧直接投递到本进程的回调（tap 已经能拦到那条 1504 B 请求）。

**已试过但没有效果**：在 tap 里把注册按 `id & 0x0fffffff` 镜像再注册一次（同一回调），
内核仍然丢弃发送（32 次 skip，回调 0 次触发）。所以问题不在"注册时用什么形式存 id"这一个点，
需要继续看 `osal_uipc.ko` 的 ioctl 分支（本轮未做）。

## 12. 应用其实一直在跑

同一轮 `--tap` 的统计（40 s，10,603 条 tap 事件）：`0x910042` 3927 次、`0x910041` 1545 次
（`osal_snd_sync_direct`，载荷首 dword 是 0x20/0x28），`0x8f0313` 798 次、`0x3e014d` 761 次。
也就是说 `0x92b4086f` 的失败**没有**让应用停下，UI 引擎仍在持续发绘图类命令；
真正缺的仍是"谁把这些命令变成像素"。这两条（端点投递 + 显示消费者）是本项目剩余的两块。

## 13. 端点 `0x92b4086f`：抓到请求内容，但它不是回环

`--tap` 抓到该端点上的完整请求序列（同一进程 pid 0xfb）：

| 顺序 | 内容 |
| --- | --- |
| 1 | 1504 B，`osal_valloc_msg_wait(0x92b4086f, &msg, 0x5e0, 1)` 后 `osal_snd_msg`，首 4 B = `0x2304` |
| 2..4 | 各 12 B，首 4 B = `0x2300` |

同时：应用**从不**在这个 id 上收消息 —— 40 s 内的接收等待全部在 `0x7a804c`（311 次）、
`0xa1e000`、`0x108e001`、`0x807a0020` 等队列上。也就是说 `0x92b4086f` 是它发请求的对象，
不是它自己的回环队列；它在等**对端**的回复，而对端在本 VM 里不存在。

用 tap 做的两个实验（默认关闭，`FX30_TAP_LOOPBACK=1` 才启用，避免改变基线行为）：

| 实验 | 结果 |
| --- | --- |
| 记住应用注册的 (id, callback, argument)，发送时直接在同进程回调 | 从未触发：该注册没有给出可用回调 |
| 在 tap 里做用户态队列：拦截发送入队并返回 0，在 `osal_rcv_msg_tmo(0x92b4086f)` 时出队 | 抓到 4 条请求（`Q` 行），但应用从不在此 id 上收，`G` 行 0 次；应用行为不变 |

**结论**：缺的不是"投递机制"，而是 `0x92b4086f` 对应的**服务进程/实现本身**。
这与第 9 节的观察一致：UI 引擎在跑、持续发绘图类命令，但没有对端把这些变成像素。
