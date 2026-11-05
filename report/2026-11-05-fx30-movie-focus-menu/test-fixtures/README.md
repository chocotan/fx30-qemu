# 原菜单测试镜头输入上下文

这些文件**只用于本机隔离 QEMU 的 UI 测试，不上传相机**。固件改动仍只有六字节；本目录不实现物理 AF、镜头运动、CMOS 或 Sony CP wire。

`virtual-lens-context.c` 对既有 E-mount=2、AF possible=1 的虚拟上下文，只声明 `LensAF_ASupported`（PID F7）和 `LensDMFSupported`（PID F8）为0=支持。它不把其它 ready 状态改为成功，不改 FocusMode／Area／禁止输出／exclusion计数或 ACK。

## 原入口与调用边界

固定 FX30 6.01 原件SHA为 `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`；burst与六字节候选的这些代码入口完全相同。运行前检查十个入口的16B前像；主驱动另在guest读回整个appFw SHA。

| 功能 | appFw VA |
| --- | --- |
| 16B原模型上下文构造／析构 | `0x179d208`／`0x16ea208` |
| 原变更记账／通知 | `0x2f71754`／`0x275a768` |
| AF-A能力live／snapshot accessor | `0x292f270`／`0x292f284` |
| DMF能力live／snapshot accessor | `0x292f298`／`0x292f2ac` |
| 镜头类型／AF possible accessor（只读） | `0x292e870`／`0x292f248` |

构造上下文后，按原 native producer 使用的顺序记账、更新已知能力输入的 live/snapshot、原通知，最后析构。Scope类型16B由原代码足迹确认；不把 switch 内部标签当函数入口调用。不构造未知字段的200B native镜头事件或全量状态快照。

原输入无镜头、AF impossible、枚举非法或版本前像不匹配时拒绝，不修正这些前置。支持声明仅用于两套相同 counterpart 的对照；这不是 LensAFPossible 或 AF算法已实际运行的证明。

## 构建与单元自检

在仓库根运行；guest glibc2.25库取自己已生成的 `runtime/analysis/menu-root/lib/`，不链接宿主机新glibc：

```sh
T=report/2026-11-05-fx30-movie-focus-menu/test-fixtures
O=runtime/analysis/menu-runs/movie-focus-build
L=runtime/analysis/menu-root/lib
mkdir -p "$O"
cc -std=c11 -O1 -g -Wall -Wextra -Werror \
  -fsanitize=address,undefined -fno-omit-frame-pointer \
  -DFX30_LENS_CONTEXT_SELFTEST "$T/virtual-lens-context.c" -o "$O/context-selftest"
"$O/context-selftest"

clang --target=aarch64-linux-gnu -fuse-ld=lld -nostdlib -O2 \
  -mno-outline-atomics -isystem /usr/aarch64-linux-gnu/include \
  -Wall -Wextra -Werror -shared -fPIC -Wl,--no-undefined \
  "$T/virtual-lens-context.c" "$L/libc-2.25.so" "$L/libdl-2.25.so" \
  "$L/libpthread-2.25.so" "$L/ld-2.25.so" -o "$O/virtual-lens-context.so"
aarch64-linux-gnu-readelf -V "$O/virtual-lens-context.so"
```

本次实跑fixture SHA为 `9e8c27377b4d10e8e7fe88373c0c48ef990502542a090dfd566b4fa2aaf2f83a`，最大依赖 `GLIBC_2.17`。selftest验证正常声明、前置拒绝、非法枚举、幂等及能力输入之外的哨兵保留；host mock不是原AP执行证明，后者另见主验收。

## 准备相同对照

先按仓库主README产生自己的官方固件 menu-root。只复制到独立实验root后操作，不改 `ui-originals`、原固件或原dump。两套镜像须使用同一内核、observer、session、虚拟卡及本fixture；只替换 `/usr/lib/appFw.so` 为当前burst-v7或其六字节候选，完整SHA分别为主报告所列 `ab0333be…`／`8d09a190…`。

在**两套实验root**的 `/simulation/` 放入相同fixture，启动AP前设置：

```sh
export FX30_TEST_LENS_CONTEXT=virtual-af-a-dmf-v1
export LD_PRELOAD="/simulation/virtual-lens-context.so /simulation/menu-observe.so /simulation/file-media-config.so"
```

其它原有服务和启动配置保持相同，尤其原输入注册／callback接线；`Backup_save=0`。原AP/CP请求不加通用成功回复。使用现有 `fx30_import.build_cpio(root, output)` 生成本地CPIO；不得传物理块设备或真实SD。将两套 observer/session/fixture SHA及appFw SHA保存为pair JSON，字段与两行数组结构见 [image-pair.json](../image-pair.json)。

本机实际已准备的镜像与pair清单留在项目研究目录，未公开打包：`analysis/scratch/fx30-stock-fn/{burst-v7-lens-context.cpio,mode-v3-lens-context.cpio,lens-context-image-pair.json}`。需要复核现有证据可直接使用它们；其它机器必须用自己的合法固件和实验root构建，不能把本地私有CPIO路径当作公开资产。

## 原事件、读回与收尾

[menu_console.py](menu_console.py)是最终有界驱动，依赖仓库现有 `fx30_qemu.Guest`。它验证guest完整appFw SHA；等待原输入注册后读回已确证C3 GPIO初始释放位，**不发送人工C3边沿**；以明确请求启用能力输入上下文。它不写FocusMode或其禁止输出。原Delete键用于Creators App首设页脚，按已核对raw `0x1f8` 经原Infra20接收路径成对发送。`--state` 只读内存，`--backup` 才另读原Backup；内存helper不链接无关Sony IPC/Backup库。

一次只运行一个driver。运行输出写入已忽略的 `runtime/analysis/menu-runs/movie-focus-context/`。例如在第一个终端启动自己的候选CPIO：

```sh
python3 report/2026-11-05-fx30-movie-focus-menu/test-fixtures/menu_console.py \
  /host/mode-v3-lens-context.cpio \
  8d09a190c1eb3da9783f72fa5d1c638e5a3d5a50889b61498e56a34b8c4fe137 \
  --virtual-lens-context
```

**当前Fn已通过**：须保留原AP实际生成的数据库卡，再让官方未同意配置走原首设。详细构建、只读 `--export-card`、原隐私按钮及Fn五档输入见[首设复现](../first-setup-reproduction.md)，结果见[恢复报告](../fn-followup.md)和[机器证据](../fn-recovery-validation.json)。以下MENU顺序保留用于前一轮对照；不要用每次空白卡启动代替已准备的原数据库卡。

```sh
R=report/2026-11-05-fx30-movie-focus-menu/test-fixtures/menu_request.py
python3 "$R" mode-v3-supported-lens-focus-mode MENU MENU LEFT LEFT DOWN DOWN DOWN RIGHT RIGHT ENTER --state
python3 "$R" mode-v3-afs-roundtrip UP ENTER ENTER --state
python3 "$R" mode-v3-afa-roundtrip DOWN ENTER ENTER --state
python3 "$R" mode-v3-afc-roundtrip DOWN ENTER ENTER --state
python3 "$R" mode-v3-dmf-roundtrip DOWN ENTER ENTER --state
python3 "$R" mode-v3-mf-roundtrip DOWN ENTER ENTER --state --quit
```

此导航依赖本次官方种子的初始菜单位置／Pixel Mapping对话框；实际页面不同须先看原LCD再适应导航，不能只以邮箱删除当成功。原receipt保留每次事件返回码、原getter和PNG。最终必须显式 `--quit`，确认 `result.json` 无error、`qmp_shutdown_rc=0`。

基线使用相同支持上下文：先空请求 `burst-supported-lens-initial --state`，同样MENU路径请求 `burst-supported-lens-focus-mode`，再 `burst-supported-lens-mf-roundtrip DOWN ENTER ENTER --state --quit`。未支持能力负例不用fixture：先 `mode-v3-initial --state`，再同一路径 `mode-v3-lens-negative ... --state --quit`；不可手动清whole。

已有三套run可用主报告的收集器再核验，仅输出有限元数据和原PNG：

```sh
python3 report/2026-11-05-fx30-movie-focus-menu/collect-validation.py --self-test
python3 report/2026-11-05-fx30-movie-focus-menu/collect-validation.py \
  /host/baseline-run /host/candidate-run /host/unsupported-lens-run /host/image-pair.json
```

收集器要求完整hex字节、两个能力输入、五档双读回、相同counterpart、输入无失败及三次正常QMP退出。原LCD列表由主线人工看图复核，不以文件存在冒充画面正确。构建/路径适配后的driver保留实际实验的事件提交和退出流程；旧Fn未通过记录保持原样，新原首设/Fn五档验收见[恢复报告](../fn-followup.md)。`fn-trace.so` 曾干扰原MENU，最终不加载；局部prologue自测不代表整个观察器透明。
