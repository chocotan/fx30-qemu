# FX30 6.01：libJit与WBI的A7C2兼容性结论

**FX30使用同一套libJit方案取得root，已经在2026-10-18走通，不是本轮待验证项。** 既有记录包含Uid与Gid均为`0 0 0 0`，版本与本次6.01官方资产一致。后续直接复用该入口；本轮新增调查只核对WBI语义、原件差异及补丁加载边界。

用户所说的“已经走通”指这项既有FX30 root实证。主线此前把它理解为“WBI清头→补丁完整冷启动”，扩大了问题范围，在此更正。WBI内核和工具机制已经完成FX30独立核对，实际boot选择及所改AP/CP的消费另列状态。

本轮是本机只读调查，未连接相机、访问物理SD、清WBI、刷写或重启。两条并行调查均已完成；未修改运行时代码，也未提交或推送。本轮的机器证据为[evidence.json](evidence.json)，专题原始定位分别见[内核调查](../../docs/analysis/fx30-wbi-kernel-compat.md)与[updater/loader调查](../../docs/analysis/fx30-wbi-loader-compat.md)。

**后续实机进展：** 用户接入FX30后，已实际清WBI旧头并读回全零，再只改连拍v7的七字节。完整设备文件已读回，与QEMU候选逐字节一致；只读恢复和工具清理也已通过。实际记录以[真机连拍部署报告](../2026-11-04-fx30-device-burst/README.md)为准；本页以下内容和JSON保留较早调查时点，不能当作仍未连接设备的当前状态。冷启动与真实拍摄仍未验收。

## 哪些结论通用

| 项目 | FX30自己的证据 | 结论 |
|---|---|---|
| libJit执行入口 | 历史FX30真机成功记录；当前6.01库的写入与加载分支独立核对 | 同款root已走通，直接复用；当前改路径版载荷未重新实机测试 |
| WBI内核机制 | 两平台12项原源码及.config相同；FX30发布Image中属性→store→drop→backend写请求闭合 | 机制可复用；当前设备mode/backend未知 |
| 官方清头工具 | FX30首个FDAT filesystem内有自己的ud_wbi_drop.elf | 存在且独立核对；不能把A7C2工具摘要/地址直接移植 |
| 首512B失效 | 内核写请求及FX30工具实际指令均支持 | 不是全分区擦除；返回0不足以证明持久化 |
| WBI保存旧AP内容 | FX30包内WBI匹配3页bootin及appFw首页 | 修改文件不证明当前已执行新字节；未把匹配扩大为VMA/inode身份 |
| im与UPM边界 | im.elf逐字节相同；UPM的48B WBI_DROP函数逐字节相同 | WBI_DROP函数本身只填动作描述，不是已经写p5的证据 |
| 清头后的完整启动、失败回退 | 未取得FX30自身active B0 | 未验证；A7C2的active B0不能代替 |
| AP/CP补丁实际生效 | 缺实际加载源、执行内存与功能消费证据 | 未验证；QEMU菜单通过不能补齐 |

## libJit：既有真机记录与本次字节核对

6.01官方资产的`rootfs/version.txt`为`31182_15.2025122501`，与[2026-10-18 FX30真机记录](../../../a7c2-re/report/2026-10-18-libjit-exec/README.md)一致。该历史记录包含`A7JITE01 v1 pid=534 euid=0 status=0`，并从`/proc/$$/status`读到Uid与Gid均为`0 0 0 0`。本轮没有重新连接该设备，不能把历史成功写成此次已运行。

| 原件 | 字节数 | SHA-256 |
|---|---:|---|
| A7C2 libJiritsu.so | 233416 | `87dc24912938be8dd59965e62306e79fdd8c672e10ed6f9734c88454b1d144a8` |
| FX30 libJiritsu.so | 233416 | `563573d0a3286b3a76a7d5d8c1b9d53aab0895906e5dd89cbcdc588a6f0f555b` |

两库尺寸相同但内容不同；`.text`分别为46656B、46712B。FX30的`adj_cmd_set_file2`为`0x9858/1120B`，A7C2为`0x986c/1120B`。用各自真实dynsym、PLT重定位与AArch64指令核对，该函数的37个直接调用目标名称及顺序相同。以下是各自库内VA，**不能当作进程绝对地址**：

| 步骤 | A7C2 | FX30 |
|---|---|---|
| CFileAccess::write | `0x9bdc` | `0x9bc8` |
| CFileAccess::fsync | `0x9be8` | `0x9bd4` |
| CFileAccess::close | `0x9bf0` | `0x9bdc` |
| strcmp固定路径 | `0x9c24` | `0x9c10` |
| dlopen(path,1) | `0x9c4c` | `0x9c38` |
| dlclose(handle) | `0x9c6c` | `0x9c58` |

FX30原指令把`x25`设为`0x32000`，`+0x5c2`指向`/tmp/jiritsu/libJit.so`；后续`strcmp`和`dlopen`使用同一指针。写入长度相等才进入加载分支，`w1=1`即RTLD_LAZY，非空handle才进入dlclose。原fsync与close返回值没有成为成功门控，仍须区分加载消费与文件持久化。原jbusy检查保留。

现有[载荷源码](../../../a7c2-re/report/2026-10-18-libjit-exec/scripts/payload/libjit_exec.c)在服务进程内执行`_init`，再用不带CLONE_VM的clone启动shell子进程；服务侧随后dlclose。由此得到两项实施约束：

- shell可执行文件操作，但修改子进程自己的内存不会自动修改父服务/AP内存；还需核实实际宿主、PID、映射与对象。
- 一次性载荷不会自动成为常驻hook；不能在dlclose后留下指向其代码的回调。

当前改路径载荷为5328B，SHA为`b1ab293b27d73d1e541e643312a01d3be951455c86380680e5272455116e658e`；历史报告已明确其未再实机执行。本轮不提升该状态，也不把libJit执行权限解释为已完成CP镜像安装/认证。

## WBI：哪些操作会造成误判

FX30发布内核的实际分支已确认：mode=0、默认backend不存在、或工作缓冲不存在时，`_wbi_drop`均可直接返回0；sysfs store随后把0转换为输入长度。**先把mode设0，再请求drop，会出现未写存储却报告成功。** 包内`warm.mode=2`只是默认配置，不能代替当前设备读数。

FX30官方`ud_wbi_drop.elf`为10304B、SHA `4cfc8f979a4289915e2a3db6cd7e96bb97b35645149977619c04b0d9c5fbc7b3`，与A7C2有2208个字节位置不同。本机独立反汇编确认它按FX30分区配置选p5，O_RDWR|O_SYNC打开目标，从偏移0写512个零；它不检查非负短写、close结果，也不读回。它不走sysfs的mode/backend守卫，但仍需正确对象与内容型读回，不能仅看返回码。

FX30包配置中的p5容量为300MiB；包内p5 payload为210587712B，**不能把包内payload当成某台设备的完整分区备份**。官方更新在清头后还会写回包内WBI2，正常制像也可重新生成有效头。因此“曾经清过”不代表下次启动前仍保持失效。

包内NOR与A7C2 NOR相同，但其已查谓词比较WBI0；A7C2另一个active B0中的WBI2谓词不能直接归给FX30。FX30自身active B0及失败回退仍缺证。本轮另有界查得`wb_register_device`导出地址，但未找到Image中对它的直接BL或所查模块目录中的注册符号引用；这项否定结果不能证明实际backend不存在，也不能绑定当前默认对象。

## 对“先清WBI，再改字节”的回答

要先确定“字节”属于哪个对象，再安排WBI与启动验证：

| 要修改的对象 | 与WBI的关系 | 必须补的证据 |
|---|---|---|
| 正在运行的AP内存 | 清p5不会改变当前映射；改过的RAM也可能被后续制像保存 | 宿主PID、load bias、原字节、实际读回、退出前回滚及制像状态 |
| /usr上的AP文件 | 原/usr只读；改文件不代表旧进程和旧快照已重新加载它 | 原件/候选摘要、独立恢复、实际启动路径、新进程消费的字节 |
| CP镜像或CP RAM | AP侧libJit和AP WBI不自动完成CP安装、认证、重载 | FX30实际CP启动源、加载后内存、完整下游选模与真实出帧 |

因此当前不能给出已验证的真机“清头→改字节→重启”安装流程。推进真机前，下一项应是只读核实实际版本、服务宿主与映射、mode/backend/分区身份和原头，并建立独立于被改AP/CP的恢复证据；候选先在本机验证和保全。内存修改也不能仅凭“断电会回滚”来保证一次性，必须核实是否又生成了快照。

已有8字节CP候选另有[确证R1缺陷](../2026-11-04-fx30-opengate/review.md)：kind23路径会把5002变成不存在的5004、lookup得到0xff。该候选在修复完整后继链前不能接入系统或作为真机候选。本轮没有修复R1，也没有把Open Gate、capture或recording标为通过。

## 执行前设备与候选检查

用户随后明确要求复用已走通的root，清理WBI后修改appFw。主线只读检查主机USB sysfs，当前唯一Sony设备为`8-5 / 054c:0e8a / ILCE-7CM2`，即A7C2；FX30未接入。没有认证该设备、进入服务模式、卸载它的卷或执行任何设备命令，更没有把FX30候选写到A7C2。实际FX30执行状态保持未开始，阻塞是目标设备未接入，不是root可用性。

本机现有三个appFw文件已重新核对固定摘要：

| 对象 | 字节数 | SHA-256 |
|---|---:|---|
| FX30原库 | 79032104 | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| 四档连拍菜单v7候选 | 79032104 | `ab0333be5f3b467ea80ed0b6eb1aa635b7103a10f5c18710941e5a2ff8b79886` |
| HEVC29.97p/25p v3候选 | 101963344 | `8f3960ef9d1171ca5f2bb5354db59dea6f8f76d807ea5b26598757f67509e50b` |

后两项仍是两个独立profile，原验收是QEMU菜单及参数消费，不是FX30实机拍摄。后续沿既有root通道推进原件保全、正确WBI对象及失效读回、避免新制像、appFw写入/回滚和新代码消费核对；本次没有生成或执行绕过设备身份的写入脚本。

## 验证与本地证据

本轮完成：历史FX30权限/版本记录核对；两库固定SHA、ELF符号及PLT调用解析；FX30固定路径与dlopen参数/分支核对；im全文件比较；UPM的48B动作描述函数比较；两份独立报告的源码、内核、工具、WBI与更新顺序核对。数据摘要和有限指令断言见`evidence.json`。

本机复核脚本在`scratch/fx30-qemu-work/wbi-libjit-compat/verify-evidence.py`；只读取本机文件并写本报告的脱敏JSON。kernel文档附有可直接复制的只读复核代码；loader分支的两份离线检查器和较大派生副本保留在`scratch/fx30-qemu-work/wbi-compat-loader/`。这些scratch路径不是公开仓库自带的工具，不随报告分发原固件或完整转储。

原件SHA与有限指令断言、JSON字段和本地链接检查通过。未改运行时代码，没有重跑菜单/编码功能集；未运行原updater脚本或ELF，未做真机清头、完整冷启动、CP重载或补丁拍摄验收。
