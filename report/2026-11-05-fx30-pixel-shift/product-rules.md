# FX30 像素位移：产品能力门与原排除规则

日期：2026-11-05；`flavor=null`。本分工只读 FX30 6.01 原 `appFw.so`，不分析 CP 物理位移、AP sequence 内部或 RAW 保存实现；这些由同目录其它调查覆盖。**本报告不是可部署补丁，也没有 USB、VM、SD、固件修改或提交操作。**

## 结论

原件确实带有像素位移模式的完整产品过滤和原排除规则配置。菜单层以外，模式 `0x435`、4 张间隔 `0x676`、16 张间隔 `0x677` 的**整参数产品支持均为 0**。主线 inventory 与本轮原字节复核一致：父项 1、模式叶 3、间隔子项 18、整参数 3，合计 **25 处已知拒绝字节**。这不是最小补丁数：逐值产品映射尚未闭合，也未验证原 UI、内部归一化或执行端。

选择 4 张或 16 张后，原规则把可用值限制为 **RAW、未压缩 RAW、电子静态快门、普通照片防抖 Off、长曝光降噪 Off、自动回放 Off**，并处理 Drive、AF、曝光锁及防闪烁联动。两种模式的这组要求一致。尤其是 RAW 类型 `0x387/0x38d/0x393` 在 FX30 上也有独立的整参数拒绝，不能把像素位移显示出来后，就假设所有联动自动可用。

原像素位移启动动作另外有 **16 条直接排除来源**，包括内置防抖错误、镜头初始化、媒体可写、日期状态及重复启动。**这些运行时保护必须保留。** 本轮未发现独立命名的“像素位移硬件支持”因素进入这 5 条模式输入或 16 条启动输入，但这个有界否定结论不能证明底层硬件适配已经具备。

因此，**AP 产品规则具备继续本机适配研究的条件，但不能据此认定只改 25 字节就能成片**。当前最关键的联动核验点是未压缩 RAW 和实际静态快门域，而不是绕过运行时 inhibition。

## 原件、地址与证据工具

原件：`final/fx30-qemu/runtime/analysis/ui-originals/appFw.so`，79,032,104 B，SHA-256：

```text
72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883
```

本文 `VA` 为 ELF 链接地址，不是加载后的绝对地址。菜单／规则指针所在 RW LOAD 的 `FILE=VA−0x10000`；支持 bool 和规则行数据所在只读 LOAD 通常 `FILE=VA`，具体均由原 `PT_LOAD` 换算，不统一减偏移。

- **E-imports**：独立复核 `.dynsym` 的 279 个去重未定义函数导入，含 `dlopen/dlsym/dlclose`、`osal_dynamic_id`、`osal_valloc_msg_wait`、消息发送／释放；唯一具名全局函数导出为 `Application_System_Init`。原私有菜单及规则消费者按地址和活动 `R_AARCH64_RELATIVE` 核对。
- 直接使用现有 `tools/fx30_hevc_exclusion.py::Reader` 的身份、映射与指针验证和 `ROW=<BBHii>` schema；没有另造全盘扫描器。图抽取限定为 5 个节点的入／出邻接，共 10 个图视图。
- 本机可复现脚本与完整派生数据在 `scratch/fx30-qemu-work/pixel-shift-rules/audit_rules.py`、`evidence.json`，另有原指令及定点 Kuna 伪代码。它们是只读研究工件，未载入 Sony ELF 执行。
- 原始 `graph-*.txt` 复用既有 `scratch/fx30-qemu-work/inspect-hevc-exclusion.py` 生成；独立 `audit_rules.py` 对全部非零指针重新验证活动 RELATIVE，并断言关键原值。

## E-product：当前产品明确拒绝的门

| 层 | 原源配置 | 当前值／消费者 |
|---|---|---|
| 模式父项显示 | parent `VA=0x4377348`；当前产品列 `VA=0x437737a / FILE=0x436737a` | 0；父消费者 `0x1dd2554` 读 `parent[0x2b+column]`，当前列 7 |
| Off／4／16 三叶显示 | bases `0x437a5c0 / 0x437a658 / 0x437a6f0`；各 `+0x22` | 均 0；`0x1dd2838` 读 `row[0x1b+column]` |
| 4 张间隔 9 子项 | base `0x43ce468`、stride `0x50`、各 `+0x15` | 均 0；`0x1dd28d4` 读 `subrow[0x0e+column]` |
| 16 张间隔 9 子项 | base `0x43d1130`、stride `0x50`、各 `+0x15` | 均 0；同上 |
| 模式整参数 | `(PID=0x435,bool=0)`，bool **VA=FILE=`0x37e09ac`** | 原支持表 `0x37e0888` 的显式条目 |
| 4 张间隔整参数 | `(PID=0x676,bool=0)`，bool **`0x37e0d34`** | 不是缺省允许 |
| 16 张间隔整参数 | `(PID=0x677,bool=0)`，bool **`0x37e0d3c`** | 不是缺省允许 |

父项、叶／子项与三个整参数的总数已经分别核对为 `1+3+18+3=25`，没有把 Off 行遗漏。间隔值 `0..8` 对应 Shortest、1、2、3、4、5、10、15、30 秒。

支持表构造尾部 `0x168db00..0x168db24 → 0x29602b0`，复制 `[0x37e0888,0x37e0fe0)` 的 235 条 `(u32 pid,u32 bool-storage)` 到 `0x8e2bec8`。查询 `0x295f20c` 对存在条目读 bool，只有缺少键才缺省允许。原 `0x27022a0` 适配循环先查整参数，再查逐值；整参数拒绝时，整参数与枚举值都会经 `0x2701220` 累加禁止状态。因此，**原配置下这三参数已经明确被禁止，无须猜其菜单灰显原因**。

### 逐值查询的已证边界

`0x295fa9c(pid,value,...)` 的查找顺序：

1. 显式枚举映射 `0x8e2bf70`；找到参数后，按 value 读节点 `+0xc` 支持值。
2. 范围映射 `0x8e2bf00`。
3. 布尔映射 `0x8e2bf38`。
4. 后备显式枚举映射 `0x8e2bfa8`。
5. 四者都没有参数键才返回 1。

本轮精确枚举范围表源 `[0x37bd770,0x37c1b44)` 的 **1,447 条 12 B `(pid,min,max)`**，确认没有 `0x435/0x676/0x677`。这只排除“范围映射”覆盖，**没有闭合两张枚举映射和布尔映射的对应构造记录**。主线此前在构造器中搜索 `MOV w/x,#0x435` 未命中，也不能据此推导这些映射一定没有该键。本报告不宣称打开三个整参数 bool 后逐值支持必然通过。

### 原 inhibition 消费不能替换为恒真／恒零

| PID | 原参数描述与整参数禁止字节 | 逐值禁止字节 |
|---|---|---|
| `0x435` | registry `0x40a7140 → descriptor 0x40d4b28`；`0x831ed50` | Off／4／16：`0x831ed51..0x831ed53` |
| `0x676` | registry `0x40a9550 → 0x40f1718`；`0x83218cc` | 9 值：`0x83218cd..0x83218d5` |
| `0x677` | registry `0x40a9560 → 0x40f2448`；`0x83218e4` | 9 值：`0x83218e5..0x83218ed` |

模式父 validity `0x1e20a2c` 在原锁内经 `0x293619c` 读取 `0x831ed48+8`；Off／4／16 validity `0x1e20ad4 / 0x1e20a9c / 0x1e20a64` 分别读 `+9/+10/+11`。这组 BSS 地址保存所有来源的综合结果，不是文件内的产品开关。`0x2701220` 对禁止源使用计数，并在负计数时断言；清 BSS 或改 validity 返回值会丢失其它来源的保护。

## E-rules：原图结构、编号域与消费者

原排除系统中，model PID `0x435` 对应 **exclusion ID `0x1f1`**，不是数值相同的 `0x435` 排除项；后者是无线闪光参数。META=`0x31bbd50`、NAMES=`0x411b7b0`、RANGES=`0x31e92b8`。原 META `0x31bccd8` 读回 `(kind=0,model=0x435)`。模式值域为 `0x202a..0x202d`：Off／4／16／PRM_ALL；PRM_ALL 是规则哨兵，不是第四种拍摄模式。

| 图 | 邻接头 VA | 数组 VA／数量 |
|---|---|---|
| 模式输入 | `0x3d66220` | `0x4911de0`，5 islands |
| 模式输出 | `0x3d59c10` | `0x490f300`，43 islands |
| 像素位移拍摄状态输出 `excl=0xfa` | `0x3d58ca0` | `0x4917d10`，17 islands |
| 电子快门 HAITA `0x29f` 输入／输出 | `0x3d66d00 / 0x3d5a6f0` | 2／3 islands |
| 启动动作 `FUNC_start_px_shift_multi_shoot_seq=0xc4a` 输入 | `0x3d707b0` | 16 islands，精确数组见本机 `evidence.json` |

输入／输出总表基址分别为 `0x3d64310 / 0x3d57d00`，GOT `0x4729d68 / 0x47314f0` 分别经活动 RELATIVE 接到它们。原消费者 `0x2701368` 从输出表按源索引取 island，经 `0x2700688` 按当前状态取规则头，逐条消费 12 B 规则；`0x27014c8` 从输入表枚举目标的禁止来源。原字节核对：

- `opcode=6` 将整参数／动作 ID 交 `0x2701220` 更新禁止计数。
- `opcode=1` 在 `0x270144c..0x27014a0` 对目标值域逐一更新禁止，**排除 rhs 本身**；即“仅允许该值”。表中“固定”指这种原约束，不宣称本轮执行了 setter。
- `opcode=0` 行定义 lhs→rhs 的值归一化关系；保留原 priority 与运行时规则，不另造强制 setter。
- `opcode=4` 行接原命名动作。下面 HAITA 动作只确认原注册名称及接线，不用它推导传感器物理行为。

### E-mode-input：会关闭／禁止像素位移的 5 个直接来源

| 原 source exclusion／island VA | 状态与效果 | 原 rows VA |
|---|---|---|
| `0x55 system_mode_option`／`0x4012090` | Face registration／editing／all deletion：模式限制为 Off＋整参数禁止 | `0x322df40 / 0x3219860 / 0x322df28`，每处 2 行 |
| `0x75 live_streaming_state`／`0x4013fb0` | delivery connecting、output streaming、output stopping：整参数禁止 | `0x323e880 / 0x32391d0 / 0x32377a0` |
| `0x100 exposure_mode`／`0x400dc70` | Still Auto：Off＋禁止 | `0x31f8e18`，2 行 |
| `0x102 HAITA_exposure_mode_still_movie_sq`／`0x4025770` | Movie、S&Q：Off＋禁止 | `0x324f660 / 0x32476f8`，每处 2 行 |
| `0x241 HAITA_setting_still_recording_media_writing_state_media`／`0x3d7e330` | Sort recording＋媒体正在写：禁止改模式 | `0x32bacd0` |

本表是原直接邻接的完整 5 项，未增加推测的条件。应在原允许的照片曝光模式、非流媒体且存储空闲时研究，不能删除这些输入。

### E-mode-output：4／16 张共同的主要原参数要求

下表每个设置都同时带 `opcode1(priority0,only rhs)` 与 `opcode6(priority2,param lock)`，原 self-check 对 **16 个目标×2 种活动模式**逐项核对完整二行。表中 rows 为“4 张／16 张”的首行 VA，下一行位于 `+12`。

| 目标 model PID（exclusion ID） | 原固定／允许值 | rows VA：4／16 |
|---|---|---|
| File format `0x386 (0x252)` | RAW，value ID `0x219f` | `0x3254750 / 0x3256358` |
| RAW type `0x387 (0x253)` | **Uncompressed**，`0x21a5` | `0x3257678 / 0x3258578` |
| Slot1 format `0x38c (0x271)` | RAW，`0x2297` | `0x325e918 / 0x325ffd8` |
| Slot1 RAW type `0x38d (0x272)` | Uncompressed，`0x229b` | `0x3262350 / 0x3264d58` |
| Slot2 format `0x392 (0x273)` | RAW，`0x22a2` | `0x325e930 / 0x325fff0` |
| Slot2 RAW type `0x393 (0x274)` | Uncompressed，`0x22a6` | `0x3262368 / 0x3264d70` |
| Interval shooting `0x42f (0x285)` | Off，`0x2344` | `0x3254438 / 0x3255730` |
| 旧 shutter_type `0x432 (0x29c)` | 该域的 Mechanical，`0x23d8` | `0x324d1f0 / 0x324f6d0` |
| **Still shutter type `0x43c (0x29e)`** | **Electronic**，`0x23e1` | `0x3256410 / 0x3257690` |
| Long Exposure NR `0x3f7 (0x4c7)` | Off，`0x333d` | `0x325d1a0 / 0x325e988` |
| Auto review `0x5e4 (0x4c8)` | Off，`0x3342` | `0x3248950 / 0x324b930` |
| Still SteadyShot `0x44e (0x574)` | Off，`0x35a5` | `0x3253670 / 0x3254898` |
| AF-S priority `0x4ae (0x63e)` | AF，`0x3ac7` | `0x3257010 / 0x3258050` |
| AEL with shutter `0x495 (0x65b)` | On，`0x3b3f` | `0x3262338 / 0x3264d20` |
| Front curtain `0x43e (0x66b)` | Invalid，`0x3bae` | `0x325b820 / 0x325dec8` |
| Anti flicker `0x441 (0x66c)` | Off，`0x3baf` | `0x3255578 / 0x3257038` |

**两个 shutter_type 域不能混用。** 原图同时含旧 `setting_shutter_type=MECHANICAL` 与新 `setting_still_shutter_type=ELECTRONIC`，这不是本轮推断 FX30 具有机械快门；对物理快门／CP 的取值必须沿实际消费者核验。也不能为消除名字冲突而全局修改 Mechanical 行或删除 HAITA。

RAW 类型三个整参数原支持 bool 依次为 **`0x37e0894 / 0x37e089c / 0x37e08a4`，均为 0**。未压缩 RAW 是共享像素位移规则原本要求；本报告没有证明 FX30 的实际 RAW 编码端可接受它，也没有建议清除 RAW inhibition 作为替代。

其余直接输出仍保留完整原图：

- Drive `excl=0x407/model=0x421`：15 种非单张 Drive 值归一化到 single-image，rows `0x3251e80 / 0x32532d8`，各 15 行。Self timer 不是这 15 条归一化的对象；不要额外猜测必须禁用自拍。
- AF-A／AF-C 等回到 AF-S（`focus_mode_ret` 和 `setting_focus_mode_menu_dial`），跟踪状态归 Off、触摸跟踪／触摸快门归触摸对焦；追踪及眼选择相关动作有独立禁止。
- 高分辨率快门、持续放大、AF-S release priority、AEL 及 spinal 状态分别被固定或禁止，完整行号见本机 `graph-1f1-out.txt`／`evidence.json`。
- 43 个模式输出目标中没有直接 ISO 参数目标；**这不能推出无 ISO 限制**，因为快门／RAW／序列的下游限制未在本分工闭合。

### E-haita：电子快门与闪光联动不是多余分支

`PRM_HAITA_setting_still_shutter_type_setting_px_shift_multi_shoot` 为 exclusion `0x29f`、`kind=2` 的内部组合量，不是可提交的 model PID。其状态来自两条原规则：

1. `setting_still_shutter_type=ELECTRONIC`：island `0x3d825f0`，row `0x327f4f8`，把 `NOT_SET(0x23e4)` 归为 `ELECTRONIC(0x23e5)`。
2. `px_shift=4/16`：island `0x3d84b70`，rows `0x32921f0 / 0x3295128`，把 `0x23e5` 归为 `ELECTRONIC_PX_SHIFT_MULTI_SHOOT_ON(0x23e6)`。

该组合量原输出有三条岛：普通 Electronic 时，无线闪光 Off＋lock（island `0x3d7e460`、rows `0x32ac398`）；并接 `FUNC_set_setting_still_shutter_type_electronic_for_haita=0xc36`（row `0x32badd0`）；Electronic＋PixelShift 状态则接 `FUNC_set_setting_still_shutter_type_invalid_for_haita=0xc37`（row `0x3394358`）。这里的 Invalid 是原 HAITA 动作名称，**未证明其等价于禁用传感器电子快门**，不能凭名字改它。

第二个组合量 `excl=0x437` 将无线闪光 On、支持光信号通信、光通信类型以及 PixelShift On 合并；最后状态 `0x2f3b` 对 `flash_mode` 原限制为 Flash Off＋lock，rows `0x37963c0`。中间状态的 rear-sync→fill-flash 规则仍保留。它是带完整前提的联动，不能简化成“像素位移总是不能用任何闪光灯”。

### E-start：启动动作的 16 个直接拒绝来源

`FUNC_start_px_shift_multi_shoot_seq=0xc4a` 原输入全部是 `opcode6/priority2`。这是“允许进入原动作”的条件，不是本轮确认已执行动作或位移反馈。

| source exclusion | 触发拒绝的原状态／原 island VA |
|---|---|
| `0x62 usb_streaming_mode` | USB streaming On；`0x4014560` |
| `0xa0 lens_retracted_status` | 镜头收回；`0x4017960` |
| `0xa2 release_wo_lens × lens_information` | 无镜头且禁止无镜头释放；`0x3d77db0` |
| `0xa9 focus_init_error` | Focus init error；`0x40125d0` |
| `0xaa zoom_init_error` | Zoom init error；`0x40118b0` |
| `0xfa pixel_shift_multi_shooting_state` | Standby／Running／Canceling，避免再次启动；`0x4025bc0` |
| `0x1f1 setting_px_shift_multi_shoot` | Off；`0x4021160` |
| `0x2ac iris_preview_mode` | Iris preview On；`0x401a0d0` |
| `0x2ae result_preview_mode` | Result preview On；`0x401d010` |
| `0x49e built_in_steady_shot_error` | 内置防抖错误；`0x401e920`，row **`0x3250e00`** |
| `0x680 built_in_steady_shot_error × Drive × self_timer` | 防抖错误＋10秒自拍组合；`0x3db2b90` |
| `0x686 date_time_set_status` | 未设置日期／日期未知；`0x4016960` |
| `0x72f no-card／remote-storage HAITA` | 未满足存储例外时无卡或无挂载；`0x3dc4150` |
| `0x81e still-recordable／relay／media HAITA` | 所需槽不可写；`0x3dd8cf0` |
| `0x81f inhibit_cause_for_two_slot_still_recording` | 两槽没有共同目录；`0x3d743b0` |
| `0x8a3 spinal_capture_status` | Spinal capture On；`0x4017970` |

Standby／Running 还从拍摄状态 `0xfa` 的 17 个输出固定 AF、AE／AWB／FE lock 等交互，并禁止固件更新／遥控切回放等动作。不得用“让菜单可点”的全局清禁止方案破坏它们。

## E → F → P 与边界

| Finding／状态 | Evidence | Path（callflow／下一步） |
|---|---|---|
| F-product：25 处已知拒绝；high，静态已证，`severity=n/a_re` | E-product，源 bool、原菜单及产品查询 | 产品列／whole map → `0x27022a0` → `0x2701220` → 原菜单 validity；逐值映射继续作为未知，不预先部署 |
| F-forced：两模式要求未压缩 RAW、电子静态快门和多项固定值；high，原配置已证 | E-mode-output 的 16×2 二行原值及消费者 | 产品适配若开展，先验收原规则联动与 getter，再单独确认 RAW／快门消费者可用 |
| F-runtime：原动作依赖镜头、防抖、媒体和日期保护；high，直接图已闭合 | E-mode-input、E-start、E-haita | 原状态更新 → 原规则计数 → 原动作允许；这些限制保持，不清 BSS、不替换 callback |
| F-capability：没有在所读直接邻接中发现独立 PixelShift 硬能力 factor；medium，有界否定 | 完整 5 条模式输入＋16 条启动输入 | 仅说明本层还未找到更多硬能力门，物理执行结论交 CP 专项与实际内容验收 |

本分工与 [AP 拍摄序列调查](ap-sequence.md) 互补；不重复 AP body count、CP 位移控制、帧保存及合成调查。

2026-11-05 的本轮时间线：先复核原件 SHA／导入／inventory；再抽取模式与两类 HAITA 的有界图、核对 16 组固定目标；随后核对 16 个启动来源、原禁止计数及逐值查找消费者；最后运行原值断言并重算原件 SHA，一致。Kuna 首次选到 `0x27012b0` 函数内部，输出跨函数伪代码，**已保留失败产物但不作为语义证据**；正确入口为原指令所证 `0x2701368`。

## 复核与验证结果

从项目根目录运行本机私有工作区复核：

```sh
python3 scratch/fx30-qemu-work/pixel-shift-rules/audit_rules.py > scratch/fx30-qemu-work/pixel-shift-rules/evidence.json
sha256sum final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
```

该脚本只接受固定原件 SHA，使用原 ELF reader，并验证：支持 map 身份及 6 条 whole=0；3 组原 inhibition descriptor 和全部 21 个逐值指针；1,447 条范围条目对三个 PID 无覆盖；10 个直接图视图的有效指针与 schema；模式输入 5、输出 43、启动输入 16；16 个固定目标在 4／16 模式下的完整原二行。**运行结果 PASS**，原件 SHA 保持一致。主线 inventory 的 25 处计数另经独立断言通过。

以下只读命令可独立核对本文关键消费者，无需运行 Sony ELF：

```sh
APP=final/fx30-qemu/runtime/analysis/ui-originals/appFw.so
aarch64-linux-gnu-objdump -d --start-address=0x168db00 --stop-address=0x168db28 "$APP"
aarch64-linux-gnu-objdump -d --start-address=0x295f20c --stop-address=0x295f28c "$APP"
aarch64-linux-gnu-objdump -d --start-address=0x295fa9c --stop-address=0x295fb94 "$APP"
aarch64-linux-gnu-objdump -d --start-address=0x2701368 --stop-address=0x27014c8 "$APP"
kuna decompile "$APP" 0x27022a0 --addr --mode fast
kuna decompile "$APP" 0x2701220 --addr --mode fast
```

**未做／风险：** 逐值枚举和布尔源配置、下游 ISO 条件未闭合；没有原 UI／VM／真机消费、RAW 编码或受控位移内容验证。`capture_verified=false`，不能用原菜单、状态机或 AP 张数存在代替像素位移成片。
