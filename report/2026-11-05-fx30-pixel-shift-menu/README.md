# FX30原生像素位移菜单：开发与QEMU验收

2026-11-05。**原厂像素位移菜单已恢复，4张／16张和两组共18个间隔设置已在原固件QEMU中通过原getter验证。** 选择、会话内重进、RAW／未压缩RAW／电子快门联动、两组间隔独立性和Off恢复均通过。

本成果是菜单及设置链验收。**自然S1／S2尝试尚未启动可确认的PSMS拍摄序列，也未得到位移RAW成片**，所以`menu_selectable_verified=true`，但`pixel_shift_verified=false`、`capture_verified=false`。没有操作真实相机或真实SD。

接续[像素位移源调查](../2026-11-05-fx30-pixel-shift/README.md)。机器证据见[evidence.json](evidence.json)，完整源／日志摘要见[manifest.json](manifest.json)。

## 原QEMU画面

[原菜单入口](menu-entry-enabled.png) · [4张Shortest](four-shortest.png) · [4张30秒重进](four-30-seconds.png) · [16张30秒](sixteen-30-seconds.png) · [16张10秒重进](sixteen-10-seconds.png) · [Off恢复](restored-off.png)

![4张原菜单，间隔30秒](four-30-seconds.png)

![16张原菜单，间隔10秒](sixteen-10-seconds.png)

以上是原QEMU framebuffer的原PNG，未改绘文字、图标或高亮，也不是主机生成拍摄文件。

## 实现范围

[修改器](../../tools/patch-appfw-pixel-shift.py)只从固定FX30 6.01原件生成等长派生库：

| 项目 | 值 |
|---|---|
| profile | `appfw-native-pixel-shift-menu-v1` |
| 原件／派生大小 | 均79,032,104 B，增长0 |
| 原件SHA-256 | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| 派生SHA-256 | `87f90761cbd8db00c19881ea48eb9afa6d85302bb81168e4ced5784911366a67` |
| 差异 | 28处，全部`00→01` |
| Pixel Shift产品门 | 1父项＋3模式叶＋18间隔子项＋3整参数，共25处 |
| RAW联动产品门 | `0x387/0x38d/0x393`三个RAW类型的整参数支持，共3处 |
| 保留 | 原代码、ELF布局、RELA、资源、56个已核对活动菜单指针槽、原setter／Backup／通知／validity、所有排除规则 |

原参数为`0x435`：Off／4／16=`0/1/2`；独立间隔参数`0x676/0x677`均为enum`0..8`：Shortest、1、2、3、4、5、10、15、30秒。Shortest的原AP调度值为500ms，不把它当作零延迟或实拍速度保证。

此28字节profile不是“全部硬件拍摄适配已经完成”。三个RAW门只开放整参数产品支持；原规则仍负责将活动模式联动到未压缩RAW。没有永久改回调、清BSS、提供空ACK或伪造传感器位移／ready。

新增接线：

- `FX30_PIXEL_SHIFT=1`选择独立派生目录；与burst／HEVC等profile互斥。stage验证输入身份、输出／manifest软硬别名及完整写回。
- [runner](../../tools/run-ui.py)的`--pixel-shift`要求stage profile一致，继续验证完整CPIO大小／SHA。
- `FX30_PIXEL_SHIFT_OBSERVE=1`仅增加原mode／interval／曝光／格式／RAW／快门getter及原禁止状态的只读日志。多字段非原子观察有明确标记。
- 原曝光模式输入`raw0x71c7`仅在本profile放行，宿主名为`EXPOSURE_MODE`，原名`UIBIZ_KEY_TACT_EXPOSURE_MODE`。仍走原App callback和原32B ABI；**没有证明实体MODE按钮的硬件映射**。

生成器manifest中的`selectable_verified=false`表示修改器自身不运行VM；对上述固定派生hash的实际菜单通过结论由本目录独立验收证据给出，物理成片标志没有随菜单成功升级。

## 内容型验收

两台独立冷启动VM使用同一CPIO：743,645,184 B，SHA-256=`5d85436c1bb9f7da08f2728a374f3afe685993224955ef427910df8a66a7c376`。

| 用例 | 原getter／原界面结果 | 输入 |
|---|---|---:|
| 4张 | mode=1，interval4实际遍历0..8，interval16始终0；重进原选中30秒；最终mode=0 | 40键，80个按下／释放 |
| 16张 | mode=2，interval16实际遍历0..8再回6，interval4始终0；重进原选中10秒；最终mode=0 | 44键，88个按下／释放 |

**两组共168个原回调输入确认，18个间隔设置都有原当前值读回。** 左右选择会走原预览setter，而非只移动高亮；因此每个中间enum也确实进入原模型。退出／重进截图和原getter共同证明会话内保留；未将官方种子每次重置的测试说成跨重启持久性。

活动时原getter同时为：Shoot Mode=M（值4）、File format=RAW（值0）、RAW type=Uncompressed（值0）、Still shutter=Electronic（值1）。切回Off后，原格式／RAW类型恢复到进入前的3／5，间隔设置保留；没有host写回去伪造恢复。新规则未覆盖／改变相机原联动。

运行目录（大日志只保留本机）：

- `runtime/analysis/menu-runs/20261105-132329-pixel-shift-v1-4-shots`
- `runtime/analysis/menu-runs/20261105-132338-pixel-shift-v1-16-shots`

两轮均无原固件assert／panic／SIGSEGV，最终诊断rc0，runner按正常QMP退出。菜单退出不是拍摄序列CANCEL；本报告不把它们混为一项。

### 宿主与构建

- 集中基线回归：**305 passed、5 subtests passed，59.75s，无skip**。包含[28字节修改器的44用例](../../runtime/analysis/test_fx30_pixel_shift.py)、stage／runner守卫、既有ELF／HEVC／CP和隐藏菜单检查。
- 6组native C自测及guest构建通过；观察库最高依赖`GLIBC_2.17`。
- 首轮发现真实曝光准入前置后，针对性补跑原输入ABI的ASan／UBSan自测、runner专项和trace判据自检，通过后统一重新构建／stage；最后增加的host曝光输入profile守卫又补验**18项通过**（0.09s），没有改变已验收CPIO。未重复无变化的其余回归。
- 旧格式警告保留在原build日志，没有将它们说成新增功能编译错误；首次直接执行仓库非可执行脚本rc126也保留，正式复现使用`bash tools/…sh`。

## 原限制与失败同样保留

首版产品门已经使原Drive Mode页出现像素位移，但原照片状态仍为Intelligent Auto。原界面明确拒绝设置，见[原拒绝画面](original-auto-refusal.png)。

- 4张首次尝试70个输入、16张首次尝试78个输入均被邮箱消费；runner rc0，但原mode始终0、RAW类型5，禁止状态`1,0,1,1`。两次**内容验收失败**，没有改记成功。
- 原Shooting→Shoot Mode菜单页实际只有MR设置。为合法满足PASM条件，接入原`TACT_EXPOSURE_MODE`输入；它打开的原Shoot Mode画面初始焦点为Movie5。
- 早先预测的`DOWN×4`实际到了MR3（值9），已保留单独原VM，不算M通过。按原画面改为`UP→ENTER`后，原getter确认为M4，像素位移禁止状态变为0。
- 产品库仍是同一28字节版本，未删除Auto限制，也没有直接调用曝光setter或写模型来替代原UI选择。

原离线依据与对应后续补充：[导航](navigation.md)、[准入／逐值映射](validity.md)、[原曝光输入](mode-input.md)。这几页保留静态阶段边界，实际通过以本页及evidence为准。

## 自然快门尝试：没有升级成片成功

另外一台同CPIO的VM经同一原M和4张菜单，再发送S1按下、S2按下、S2释放、S1释放：

- 23个自然菜单键＋4个快门状态，共50个事件的原callback确认均为0。
- guest内`openssl`完整读回实际`/usr/lib/appFw.so`的SHA，等于派生`87f90761…`；快门前原mode=1、general still=0。
- 原像素位移拍摄状态仍观察为Idle，未捕获`0x40ee/0x40ef`序列请求或Trinity拍摄推进；不声称原CP／CMOS已消费帧。
- 虚拟卡目录快照前后均因串口输出交错／短读而拒绝解析。失败已保留，**不能据此下“没有文件”的结论**，更没有独立解码或合成证据。
- 最终诊断rc0，正常QMP关闭、QEMU返回0；没有活动序列取消成功证据。`capture_verified=false`、`pixel_shift_verified=false`。

运行：`runtime/analysis/menu-runs/20261105-132640-pixel-shift-4shot-real-trigger`。[自然快门诊断源](capture-attempt.py)可复现同类尝试，支持`--self-check`；移入报告仅适配仓库相对路径，核心探针与原运行快照一致。其rc0只表示输入／诊断流程完成，语义结果字段仍是false，不能视作成片通过。快门事件送达、菜单设置可用与实际像素位移拍摄是分别验收的边界。后续仍需恢复原动作准入／ready及capture绑定、CP实际位移与反馈、RAW producer和成组写出，不通过菜单成功类推这些后端。

## 复现

先按仓库已有步骤准备官方原件及隔离运行时；不得传入物理磁盘／真实SD。以下从仓库根执行，生成物均在本机runtime：

```sh
bash tools/build-ui.sh

env -u FX30_BURST_CONFIG -u FX30_APPFW_BURST \
    -u FX30_HEVC30 -u FX30_HEVC_COMPACT -u FX30_NTSC \
    FX30_PIXEL_SHIFT=1 FX30_CAPTURE_INPUT_PROBE=1 \
    python3 tools/stage-ui.py

python3 report/2026-11-05-fx30-pixel-shift-menu/reproduce.py --self-check
python3 report/2026-11-05-fx30-pixel-shift-menu/reproduce.py --mode 4
python3 report/2026-11-05-fx30-pixel-shift-menu/reproduce.py --mode 16
```

[验收脚本](reproduce.py)复用严格runner，并要求原M／RAW／Uncompressed／Electronic及目标间隔getter成立，再要求最终Off；只收到命令／邮箱成功不算通过。固定官方种子的原曝光选择器初始值为Movie5，故用`EXPOSURE_MODE → UP → ENTER`；不能无条件用于任意私人设置种子。

[修改器](../../tools/patch-appfw-pixel-shift.py)也可单独生成派生库，参数与既有修改器一致：`--input 原件 --output 派生件 --manifest 审计.json`。它拒绝错源、截断、重复补丁、预像变化、活动RELA错误及输入／输出／manifest别名。派生大库、完整CPIO、虚拟卡、原固件和原始大日志不混入公开代码；`.gitignore`已排除派生目录。

本次代码、测试及报告留在`final/fx30-qemu/`，没有真机写入，没有自动commit／push。
