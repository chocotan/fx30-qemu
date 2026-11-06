# FX30 6.01：现用 burst-v7 叠加六字节视频 FocusMode v3

> **任何固件修改后，上实机测试前必须清理 WBI；apply 与 restore 两个方向都适用。** 本目录脚本只检查 WBI，不会自动清理。必须按[已验证的 FX30 流程](../../2026-11-04-fx30-device-burst/README.md)先完成旧镜像失效及读回，再满足下文脚本守卫；写入后至实机测试前还须确认没有重新生成有效旧快照，并完整冷启动核对实际加载。不能用历史清理记录、单独 `image_mode=0` 或脚本返回成功代替本次验证。

**状态：同一 `8d09a190…` 组合已通过原 Sony AP 的 QEMU 菜单验收，五项均由原菜单提交并重开读回。** 证据见上级[主报告](../README.md)及 [validation.json](../validation.json)。本目录同时保留设备脚本的构建与隔离 host 测试；本轮没有 USB、真实 SD、实机写入或物理 AF 验收。profile 固定为 `appfw-native-burst-v7-movie-focus-mode-v3`。用户已撤回的 23B Tracking/Area 候选不属于本交付。

这里只补视频 FocusMode。对焦区域、Tracking、其它文件字节及现有七字节连拍均保留；恢复脚本返回当前已部署的 burst-v7，不返回 stock。脚本沿用[旧 burst 设备交付](../../2026-11-04-fx30-device-burst/README.md)的固定设备路径、版本、root 判据、WBI 冷载前提和原生定点 I/O。完整备份须由宿主机在执行前读出并校验，helper 不在内部创建大文件备份。

## 固定身份与唯一写点

文件均为 `/usr/lib/appFw.so`，长度固定 **79032104 B**，版本文件必须为 `31182_15.2025122501`。

| 对象 | SHA-256 |
| --- | --- |
| apply 输入 / restore 输出：现用 burst-v7 | `ab0333be5f3b467ea80ed0b6eb1aa635b7103a10f5c18710941e5a2ff8b79886` |
| apply 输出 / restore 输入：FocusMode v3 组合 | `8d09a190c1eb3da9783f72fa5d1c638e5a3d5a50889b61498e56a34b8c4fe137` |
| 已撤回 23B 组合，两脚本均拒绝 | `8fcddf1a80b9facaf8c69f3281cb1f9b2fd8cd0cec72f7711dda3b54cfcb2f39` |
| 原生 helper，2664 B | `f32d4aafdd132da0f03f97e7ce81d7a33b01f2adf552e8b131c48312243464f1` |

[主线六字节身份快照](mode-only-v3-identity.json)及其自动生成的[固定 C 表](fx30-focus-bytes.h)保留全部原值。以下是 **file offset**，不能换成 VA：

| file offset | burst-v7 原值 | FocusMode v3 值 |
| --- | --- | --- |
| `0x000c0da0` | `50` | `68` |
| `0x03da7a70` | `50` | `68` |
| `0x03da7a78` | `04` | `01` |
| `0x043695d1` | `00` | `01` |
| `0x04369669` | `00` | `01` |
| `0x043698c9` | `00` | `01` |

连拍偏移 `0x37a963c`、`0x37e0cd4`、`0x4315db2`、`0x4373295`、`0x43732e5`、`0x4373335`、`0x4373385` 在两端均为 `01`。helper 对它们只作前后读回检查，从不写入。整文件比较还必须确认除六处外的所有字节完全相同。

## 在宿主机复现构建与测试

依赖 Python 3、pytest、宿主机 `cc`/OpenSSL，以及 `aarch64-linux-gnu-gcc`/`aarch64-linux-gnu-readelf`。从本目录运行：

```sh
python3 build.py
python3 -m pytest test_apply_focus.py -q
```

[build.py](build.py)严格检查六字节身份和固定表，使用裸 syscall 的静态 AArch64 构建，无 libc、动态加载器、NEEDED 或未定义符号。它自动生成 header、helper、两个脚本及 [BUILD.txt](BUILD.txt)，将实际 helper SHA 同时写入两个脚本；不要手工只更新一侧。相同工具链下构建应逐字节可复现，换工具链后必须重新核对输出、脚本 pin 并测试。[transaction.sh.in](transaction.sh.in)是两脚本唯一事务模板。

测试默认只读本机私有 `analysis/scratch/fx30-focus-movie/burst-base-appFw.so`，也可在宿主机通过 `FX30_FOCUS_BURST_FIXTURE` 指定自己已保存且 SHA 正确的 burst-v7 备份。测试复制到临时目录后才修改；缺少私有固件时对应案例明确 skip，不能将 skip 算作通过。撤回候选负例另外只读本机私有 `burst-focus-appFw.so`，缺少时该负例 skip。公开交付不包含 Sony 库。

测试中的 `FX30_FOCUS_TEST`、`APP_PATH` 与 [syscall bridge](pwrite-test-bridge.h)仅存在于宿主机编译；生产源码拒绝 `APP_PATH` 覆盖，没有 argv 目标路径、偏移或值接口。测试将所有设备路径替换为临时文件，将 mount、UID/GID、dd 和 syscall 指向隔离模拟；不会 remount 宿主机 `/usr`。

本轮实际结果为 **153 passed，0 failed，0 skipped，50.62 秒**，见 [host-test-results.json](host-test-results.json)。隔离测试产生的六字节输出与主线独立生成的 `burst-movie-focus-mode-v3.so` 已在宿主机全文件逐字节相同，长度与 SHA 同表；`analysis/sync_repo_scripts.sh --check` 也已通过。未重复运行无关旧全集。host 测试不构成原 Sony 内核 QEMU、原 AP 消费或实机功能证据。

## 怎样使用成对设备脚本

以下仅说明后续部署接口，本轮没有执行这些设备命令。

1. 本次同一 `8d09a190…` 身份的 QEMU 原 AP 验收已保存于上级报告。执行 apply 前，以既有分包读回协议将当前完整 `/usr/lib/appFw.so` 保存到宿主机，独立确认长度和 `ab0333be…` SHA；执行 restore 前同样保存当前完整组合文件并确认 `8d09a190…`。保留原始输出与 SHA，不在相机内部复制 79 MB 库。
2. apply 与 restore 均须先按旧交付已经验证的冷载准备流程清理 WBI，并读回确认旧镜像已失效，再检查脚本前提。要求 `/sys/power/image_mode` 为 `0`、`/sys/power/image_dev` 为字面量 `*wbi4`，`/dev/cnflasha5` 首 512 B 的 SHA 必须为 `076a27c79e5ace2a3d47f9dd2e83e4ff6ea8872b3c2218f66c92b89b55f36560`。**本脚本只读取这些状态，不清 WBI，不擦 boot 分区，也禁止回写旧 WBI 快照。** mode0 只说明当前状态，不证明冷启动默认值永久改变；细节参考旧报告的 WBI 步骤与冷启动要求。
3. 使用既有已验证 root 服务会话，仅上传 `fx30-focus-pwrite` 与本次所选的一个脚本到 `/tmp/jiritsu/`。helper 为 2664 B，事务脚本为千字节级；脚本只创建并清理 512 B 头读回文件。所有输出由宿主机保存，不在内部写日志。没有任何卡大写入；后续如需向卡写 bulk 数据，必须先按项目约定验证 ext2 及可用空间，算不出就不写。
4. 在相机 shell 中选择且只运行本次需要的方向：

```sh
# Apply: burst-v7 -> burst-v7 + FocusMode v3
sh /tmp/jiritsu/apply-movie-focus.sh
```

```sh
# Restore: burst-v7 + FocusMode v3 -> burst-v7
sh /tmp/jiritsu/restore-burst-v7.sh
```

两者均要求 `/usr` 初始是 `/dev/nflasha15` 的 ext2、唯一挂载记录且为 ro，`/proc/$$/status` 的四项 Uid/Gid 全为 0，helper 为普通非软链接文件且 SHA 正确。成功或失败退出时都会尝试删除所执行脚本及 helper，所以再次执行另一个方向前须重新上传匹配的 helper 和对应脚本。不要预先留置两个脚本后假设它们都会被一次操作清理。

5. 成功必须同时出现正确的 `APPFW_SHA_AFTER`、`USR_REMOUNT_RO_RC=0`、`USR_RO_VERIFY_RC=0`、`PATCH_VERIFIED=1` 与 `PATCH_FINAL_RC=0`。再用独立完整读回协议把目标库取回宿主机，与主线对应候选或 burst-v7 备份全文件逐字节比较。只看到 helper 或 shell 返回 0 不能代替完整读回。
6. 服务会话正常结束、工具清理完成后，按旧交付要求关机、拔 USB、取下电池，再装回开机；下次以 boot_id 改变与实际加载状态核对冷启动。脚本不重启、不杀 `im`、不热加载。当前文件更新不承诺已在运行的旧进程立即生效。视频 FocusMode 的实机菜单选择、AF/镜头实际消费仍需之后独立验收。

## 事务与失败处理

普通 `--apply` 必须六处全为 before，普通 `--restore` 必须六处全为 after。helper 以固定 `O_RDWR|O_NOFOLLOW|O_CLOEXEC` 打开原 inode，不 truncate；fstat 检查普通文件/长度，全部预像通过后逐字节 pread/pwrite，每次 EINTR 重试且要求恰为 1 B，再 fsync、六处及七个连拍字节读回。close 错误会保留；Linux close 的 EINTR 不重试。SHA 由 shell 的 `/usr/bin/openssl dgst -sha256` 在入口及终点负责，helper 无新增密码库。

进入 DIRTY 后发生错误，apply 使用 `--rollback-apply` 将每处合法 before/after 混合恢复为 burst-v7；restore 使用 `--rollback-restore` 恢复为调用前的 v3 组合。两种 rollback 都先检查全部六处及连拍字节，遇 unknown 就拒绝写入，避免盲目覆盖。回滚写点失败时尽力继续其它固定点，并保留 write/fsync/close 错误；shell 另核对调用前的完整 SHA。仅固定字节混合可自动回滚，异常外部改动须停下保全，不以其它库冒充恢复。

退出 trap 保留 `PATCH_ORIGINAL_RC`，有既有错误时 `PATCH_FINAL_RC` 不被后续错误覆盖；同时输出独立 `HELPER_ROLLBACK_RC`、`ROLLBACK_RC`、RO 与清理错误标签。原操作已通过、但 RO 恢复或清理失败，仍返回失败并在 helper 可用时回滚调用前版本。清理 header/脚本在删除 helper 前完成。已知挂载身份下任何退出都尝试恢复并读回 `/usr` ro；挂载源/文件系统/记录不可信时拒绝对未知挂载 remount，并报告 `USR_RO_UNTRUSTED_MOUNT=1`。内核持续拒绝 RO、回滚或清理失败均不能宣称干净或成功。

| 返回码 / 标签 | 含义 |
| --- | --- |
| 11–21 | 版本、Uid/Gid、文件/长度/SHA、WBI、挂载或 helper 守卫拒绝 |
| 24 / 25 | rw 挂载读回失败 / 完整输出 SHA 不符 |
| 31–41 | helper open/fstat/类型/长度/预像/read/write/fsync/close/连拍校验失败 |
| 64 | helper 参数无效 |
| 92 | 原操作完成后恢复只读失败 |
| 94 / 95 / 96 | 临时文件 / 脚本 / helper 清理失败 |
| `ROLLBACK_RC=1` | 自动恢复未获完整成功，保留原错误并停止 |
| `USR_RO_RESTORE_FAILED=1` | 无法确认恢复 ro，需保留证据，不可继续普通部署 |

外部命令原始非零返回码也可能直接保留。退出状态与 stdout/stderr 要一起保存；SHA 已恢复但 fsync/close 或资源清理报错时，也仍然是失败。

## 证据、结论与后续路径

| 证据 | 可支持的结论 | 后续路径 |
| --- | --- | --- |
| E1：`mode-only-v3-identity.json`、`fx30-focus-bytes.h` | F1：唯一写点为六处，恢复目标为现用 burst-v7 | P1：主线核对当前 patcher 输出与完整差异 |
| E2：`BUILD.txt`、脚本 helper pin、host 确定性构建测试、上级 `validation.json` | F2：双向脚本绑定同一构建；同SHA组合的原菜单五项已提交/重开读回 | P1：执行前核对当前设备完整SHA与备份 |
| E3：`test_apply_focus.py`、`host-test-results.json` | F3：隔离 host 的往返、守卫及故障处理按实际结果报告 | P2：满足备份/WBI 前提后由主线安排设备部署与独立读回 |
| E4：旧 burst 设备报告 | F4：前一交付已验证设备接口，可作为复用依据 | P3：冷启动后另验实机 FocusMode 和 AF 消费 |

本目录覆盖设备脚本/helper 的生成与 host 测试；QEMU 条件、截图和原 AP 读回由上级报告记录。物理 AF、真实镜头兼容、冷启动和实机部署仍未验证；不能用 host 或 QEMU 菜单结果替代。
