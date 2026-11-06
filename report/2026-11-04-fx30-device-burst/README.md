# FX30真机：WBI失效与7字节连拍部署（2026-11-04）

> **任何固件修改后，上实机测试前必须清理 WBI，部署和恢复都适用。** 下文记录的是本次清理实证，不是以后可以省略该步骤的凭据。每次都须按 FX30 对应版本流程保留原头、确认目标、清理并读回验证旧镜像失效，防止重新制像带回旧状态；之后完整冷启动并核对实际加载。仅文件写入成功、`image_mode=0` 或清理命令返回 0 均不足以证明新固件已运行。此要求适用于全部固件改动，不限于本页七字节连拍补丁。

当前目标按用户最后要求为**先只加连拍**。**真机七字节写入和完整USB读回已通过**：设备文件与已通过QEMU原菜单、四档getter及154个输入事件验收的v7候选逐字节完全一致，长度79032104B不变。HEVC及双功能合并部署暂缓。不采用`/log`软链接、不修改init2、不格式化或改分区。

## 固定文件身份

| 对象 | 长度 | SHA-256 |
|---|---:|---|
| FX30原appFw.so | 79032104 | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| QEMU已验收连拍v7 | 79032104 | `ab0333be5f3b467ea80ed0b6eb1aa635b7103a10f5c18710941e5a2ff8b79886` |

目标仅为七处`00 → 01`：`0x37a963c`、`0x37e0cd4`、`0x4315db2`、`0x4373295`、`0x43732e5`、`0x4373335`、`0x4373385`。它们开放原Drive=1、速度参数及四档菜单；不改代码、原图标、提交回调或运行时排除引擎。原QEMU证据见[四档速度报告](../2026-11-04-fx30-burst-speed/README.md)。

## 本轮已完成的设备证据

设备为`ILME-FX30 / 054c:0e0e`，通过既有libJit入口进入`0336`服务，实测Uid与Gid均为`0 0 0 0`，版本`31182_15.2025122501`、内核`4.9.337-scel+`。改路径版5328B载荷（SHA `b1ab293b27d73d1e541e643312a01d3be951455c86380680e5272455116e658e`）此次已在FX30实际执行。

原库已用现有分包文件读取协议完整读到本机，长度79032104B、SHA为上表原值，并与本机官方原件逐字节一致。备份仅保存在私有`analysis/output/fx30-device-20261104/original-appfw-readback/`，不分发Sony二进制。

**旧WBI已实际失效并读回。** 清头前保存了CN逻辑视图和PN原始视图各512B；当时mode=2、backend=`*wbi4`。固定原逻辑头SHA后请求内核drop，再设mode0并读回；CN首512B全部为0，PN视图也发生变化。未擦整个300MiB分区。

| WBI视图 | 清头前SHA-256 | 清头后SHA-256 |
|---|---|---|
| `/dev/cnflasha5`逻辑头 | `99dd864e6176571de4ef81a789e0ff55d0ae878ba9e6936705273c34ba7861ad` | `076a27c79e5ace2a3d47f9dd2e83e4ff6ea8872b3c2218f66c92b89b55f36560`（512B全零） |
| `/dev/pnflasha5`原始头 | `26fb99d704f6777de4d31339b43c908a87637a26614690b6d710f178a93e17d9` | `c91826d12e1462e540e1f2df83d94621cc834cf9dc259deb445cb8a74ce3cc5e` |

PN视图为加密数据，不要求它全零。原头与后头均保存在本机私有证据目录。`image_mode=0`是本次运行状态，不能写成永久修改了冷启动默认参数；后续启动仍须单独核对。

## 方案收窄的原因

实际卡在B槽，只有exFAT的`mmcb1`；约定的`mmca2`不存在，挂卡返回255。没有改这张卡。原`/usr`空闲8338个1KiB块，即8.14MiB；相同长度的7字节修改不需要容纳第二份大库。

HEVC候选比原件大22931240B，主要因为复制了完整ELF重定位表并追加新记录及段；不是菜单文字占了22MB。它不适合直接放进当前仅余8.14MiB的`/usr`。曾考虑的`/log`入口方案也未采用：FX30原init2虽先挂`/log`再启动bootin，但BIS分支会格式化`/log`，必须考虑启动生命周期。用户随后选择先部署同长度连拍v7，因此上述扩展都不进入本次变更。

## 写入与验收状态

事务脚本的首版通过15类主机模拟，但相机实际`dd --help`没有`notrunc`能力。真实运行在`ERROR=DD_NOTRUNC / PATCH_FINAL_RC=20`处保护性退出，尚未进入目标写入；原hash仍为72d，`/usr`恢复只读返回0且读回确认。相机上的首版脚本已按退出路径自删，原始失败输出保留。随后改为固定七偏移的原生`pwrite`工具；不把主机GNU dd模拟当作相机BusyBox能力证明。

此前第一次上传脚本也发生过USB等待超时：大量存储认证已通过，30秒内未见服务身份；其后实际出现0336，重连第二阶段后上传及完整脚本读回成功。首次失败发生在文件上传之前，不抹去、不把它改记成功。

原生工具已完成：`fx30-burst-pwrite`为2120B的AArch64静态ELF，无动态加载器、NEEDED或未定义符号，SHA `eab2baf539c0ba0bf535930c5f5cc3f7033d72e285b6fcfeef8caa24f43a4fdf`。工具固定原文件与七处偏移，`O_RDWR|O_NOFOLLOW|O_CLOEXEC`打开、不带O_TRUNC，先检查文件类型/大小及全部预像，再逐字节pwrite、fsync和七处读回。回滚允许0/1，尽力处理剩余偏移并保留失败。shell在remount前另核对helper SHA，仍做完整文件hash、失败回滚和只读恢复。

[源码](fx30-burst-pwrite.c)、[构建](build-pwrite.sh)、[构建身份](BUILD.txt)、[事务脚本](apply-burst-v7.sh)及[模拟测试](test_apply_burst.py)自包含保存；43项host测试通过，详见[host-test-results.json](host-test-results.json)。该测试报告不表示已在相机执行。

主机模拟依赖`cc`与OpenSSL，以本机私有的`analysis/output/fx30-device-20261104/original-appfw-readback/appFw-original-from-fx30.so`为只读输入，复制到临时目录后测试。公开checkout不含这份Sony原库，缺少它时相关测试会明确skip，不能把skip称作43项通过。测试只使用模拟挂载、凭据和syscall桥，不访问USB或真实相机。

**原生工具已在相机实际执行成功。** 原始输出依次包含：

```text
PWRITE_PHASE=apply-verified OFFSET=-1 RC=0
APPFW_SHA_AFTER=ab0333be5f3b467ea80ed0b6eb1aa635b7103a10f5c18710941e5a2ff8b79886
USR_REMOUNT_RO_RC=0
USR_RO_VERIFY_RC=0
PATCH_VERIFIED=1
PATCH_FINAL_RC=0
```

随后通过既有分包文件协议把完整设备文件重新读取到主机。独立计算SHA、比较全部79032104字节，均与QEMU v7候选相同；与先前从这台设备完整备份的原库相比，差异**正好七处**，各处原值0、新值1，没有长度变化。不是只信命令返回0或相机自报hash。

最终只读状态采证再次确认mode0、CN头512B零摘要、`/usr`为`ro,sync`、完整目标hash及本次事务脚本/helper/临时目录已不存在，并保存了当前boot_id与uptime作为下次冷启动的代际基线。libJit五个固定状态/载荷路径随后也逐项验证消失，最终`remaining=[]`；服务会话正常结束，USB回到`054c:0e0e / ILME-FX30`。

完整脱敏回执见[evidence.json](evidence.json)。原库、改后库和两视图WBI原头/后头只保留在本机私有证据目录。

## 下一步：完整断电后验证菜单和实际拍摄

本轮没有替相机断电重启，未证明新进程重新加载，未通过真实连拍／帧率／成片验收。文件已写好不等于当前旧进程已重算产品规则。

完成工具清理后，需要关机、拔USB、取下电池，再装回开机；单纯重新插拔USB不是完整冷启动证明。进入拍照模式，在原Drive Mode中检查连拍及Hi+／Hi／Mid／Lo，再实拍验证。下次连接应先核对boot_id改变、设备文件仍为v7及实际加载/设置状态。`image_mode=0`只记录本次运行状态；冷启动默认参数仍由原固件决定。

本轮数据路径为：完整原库备份 → 固件/UidGid/原hash/WBI零头守卫 → 精确七字节原生pwrite和窗口读回 → 完整相机hash → `/usr`只读读回 → 完整USB读取及主机全字节比较 → 最终状态与工具清理。真实故障注入回滚只在host模拟中通过，没有把它写成相机上的破坏性回滚试验。

## 参考实现

用户提供了[QAQLeonard/a7c2-fl23-research](https://github.com/QAQLeonard/a7c2-fl23-research)。本轮只读核对固定提交`ef7db116e13e37be91e9af20360dc9bba8d64a9b`：其[`src/fl23/native/installer.c`](https://github.com/QAQLeonard/a7c2-fl23-research/blob/ef7db116e13e37be91e9af20360dc9bba8d64a9b/src/fl23/native/installer.c#L48)用openat的O_RDWR打开原inode、syscall 68定点pwrite、fsync和窗口/全hash读回，失败反向回滚并恢复只读；[`wbi.c`](https://github.com/QAQLeonard/a7c2-fl23-research/blob/ef7db116e13e37be91e9af20360dc9bba8d64a9b/src/fl23/native/wbi.c#L48)采用drop后mode0。该项目的A7C2尺寸、偏移、CP窗口和机型限制不移植到FX30，也未在相机上执行其安装器。本轮借鉴原生定点I/O方法，继续使用FX30独立验证的七处字节与完整原件/候选身份。

原始命令、输出、返回码、原头和文件副本保留在`analysis/output/fx30-device-20261104/`；公开报告只包含摘要与判据，不含私有设置或完整固件。当前没有commit/push。
