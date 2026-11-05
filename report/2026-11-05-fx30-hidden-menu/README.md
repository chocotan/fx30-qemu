# FX30 6.01：原菜单已存在、但被产品规则隐藏的选项

日期：2026-11-05。本报告回答“还有哪些与连拍一样，菜单和接线本来就在固件里，只是FX30不显示”。**已找到多个同类候选，包括连续自拍、连续曝光包围、对焦包围、RAW文件类型、Full Time DMF和长曝光降噪。** 这里的确认限于原菜单登记、资源、回调和产品拒绝消费者；本轮没有使新增菜单实际显示，也没有验证下游功能。

全表扫描覆盖 **4,166条主候选、1,124个有效父记录、420条子项**。其中 **500条主候选、183个父记录、137条子项**满足“FX30列7为0，至少一个其它产品列为1”。这820条是不同层级的记录，不是820个独立可解锁功能；其中包含重复入口、空名称、占位值和硬件残留。

- [全部820条产品过滤记录CSV](all-product-hidden.csv)：原ID、地址、资源名、参数、产品向量、回调、开放替代与备注。
- [精选证据JSON](evidence.json)：24个家族、56条代表记录、原父接线、源身份、消费者指令和否定对照。
- 专题：[Drive／曝光](still-exposure-audit.md)、[画质／AF](imaging-af-audit.md)、[视频／系统](movie-system-audit.md)、[父过滤器与共享入口](parent-filter-audit.md)。
- [只读扫描器](../../tools/inspect-hidden-menu.py)、[14项测试](../../runtime/analysis/test_fx30_hidden_menu.py)、[调查范围](scope.md)。

## 值得继续验证的原生菜单

下表每项均找到真实原菜单和产品过滤；“没有开放替代”仅指本轮查到的同参数同值记录，不能证明其它不同参数／定制UI不存在同类功能。原显示、modal、validity和支持门分别记录，没有用恒允许回调替换。

| 功能 | 原来已经存在的内容 | 代表原ID／参数 | 仍需核实的部分 |
|---|---|---|---|
| **连续自拍 Self-timer(Cont)** | 10／5／2秒后拍3或5张，共6个具名正常设置 | `0x27b`；Drive `0x421,value7`，子参数`0x66b` | 主行、子行、Drive逐值支持及子参数支持都有门；连拍序列未验 |
| **连续曝光包围 Cont. Bracket** | 0.3／0.5／0.7／1.0EV各3／5／9张，2.0／3.0EV各3／5张，共16个具名设置 | `0x27c/0x27d`；Drive value8，子参数`0x66c` | 两行是同值的两种UI表示，不是两种功能；曝光递变及保存未验 |
| **对焦包围 Focus Bracket** | Drive入口、对焦顺序、曝光平滑、拍摄间隔、保存目录等原设置 | `0x280`；Drive value10；配套`0x42a..0x42d` | 镜头移动、焦点步进、拍摄序列未验；不等于机内景深合成 |
| **速度优先连拍 Speed Prior. Cont.** | 原说明明确“首张固定焦点与曝光的更快连拍” | `0x277`；Drive value3 | 实际速度和CP能力未知，不能据文字承诺更高fps |
| **RAW文件类型** | Uncompressed、Lossless Comp、Lossless Comp L／M／S、Compressed | `0x0a..0x10`；参数`0x387`，另有`0x38d/0x393`两槽位版本 | 三组各7行、6个唯一值；不是RAW位深开关，实际RAW编码与文件未验 |
| **Full Time DMF** | AF期间通过对焦环调焦的On／Off原菜单 | `0x66f/0x670`；`0x4b5` | 与普通DMF不同；镜头和原焦点服务的行为未验 |
| **长曝光降噪 Long Exposure NR** | On／Off；原说明涉及与曝光时间相当的处理时长 | `0x1c2/0x1c3`；`0x3f7` | 暗场／长曝光序列及成片未验 |
| **BULB Timer及曝光时间设置** | On／Off原表与独立Exposure Time定制编辑器 | `0x43b/0x43c`；`0x478`；编辑器父`0x13b` | 编辑器不能套普通参数布局，BULB曝光执行未验 |
| **拍照防闪烁 Anti-flicker Shoot.** | On／Off及原回调 | `0x2d5/0x2d6`；`0x441` | 不与已有可变快门/扫描动作混同；快门时序能力未验 |
| **美肤 Soft Skin Effect** | Off／On原菜单 | `0x643/0x644`；`0x4aa` | 整参数支持也为0；实际图像处理未验 |
| **视频自拍定时 Self-timer** | 按电影键后延迟开始录像的On／Off | `0x3cb/0x3cc`；`0x471` | 与照片自拍不同；延时时长UI和REC准入未闭合 |
| **Smart zoom only** | Zoom Range的一条原值 | `0x34e`；`0x453,value1` | 还有逐值支持0；倍率、裁切和图像消费未验 |
| **S-Log2显示辅助** | Gamma Disp. Assist中的S-Log2→ITU709(800%)类型 | `0x94e`；`0x5de,value1` | 是显示变换，不是开放S-Log2录像；实际显示路径未验 |
| **触控灵敏度** | Sensitive／Standard原菜单 | `0x8ef/0x8f0`；`0x5c4` | 父显示回调另有状态条件，触控驱动行为未验 |
| **拍照自动关屏** | 不关／2秒／5秒／10秒／1分钟 | `0x96d..0x971`；`0x5e7` | 原普通command槽为0，不能捏造命令；显示与节电路径未验 |
| **开始／结束提示音** | Audio Signal(Start/End)的On／Off | `0x9a6/0x9a7`；`0x5ef` | 与现有其它Audio signals不同，音频执行未验 |
| **Shot Mark视频传手机时裁切** | 以Shot Mark为中心裁出60／30／15秒，或不裁 | `0x7ce..0x7d1`；`0x4fc` | 是传输裁切，非录像长度／Open Gate；传输服务未验 |

连续自拍和连续曝光包围最接近已恢复连拍的扩展：原Drive、原速度／设置表及提交链能直接复用。它们仍需各自的支持门和序列验收，不能把现有七字节连拍补丁的成功直接移植成结论。

## 原菜单存在，但应单列硬件／算法边界

这些也满足原菜单产品隐藏的判据，但不放进“软件解锁即可工作”的清单。

| 原菜单 | 已有原记录 | 不可由菜单推导的能力 |
|---|---|---|
| **像素位移多重拍摄** | Pixel Shift Multi Shoot.：4张／16张，`0x2bb/0x2bc`，参数`0x435` | 像素级传感器移动、CP时序、RAW组标记和合成链 |
| **高级识别目标** | Insect／Car/Train／Airplane，`0x6b2..0x6b4`，参数`0x4c6,value4/5/6`；另有合并Animal/Bird行 | 相应识别模型及硬件执行能力；Human／Animal／Bird单独原行当前已经开放 |
| **机械快门／电子前帘及关机闭帘** | 原Shutter Type、e-Front Curtain、Shutter When Pwr OFF等表 | FX30不能因共享菜单获得不存在或未证明存在的机械部件 |
| **闪光相关整组** | 闪光模式、补偿、无线闪光、红眼等原表及回调 | 闪光同步、快门时序及附件端实际工作 |
| **XAVC HS 8K** | `0x6d`，参数`0x399,value5`，并有8K帧率／质量原表 | 传感器读出与编码器的8K能力；共享菜单不是原生8K拍摄证据 |
| **Fan Control：Always Off** | `0xa00`，参数`0x603,value3`；显示和逐值支持均拒绝 | 真实散热行为；作为原表事实保留，不列为默认解锁试验 |
| **EVF相关** | 取景器选择、放大率、刷新率等原菜单 | 不存在的取景器／眼感应硬件不能靠菜单补出 |

## 已排除的误报与否定结论

本轮专门查了同参数同值、同名但不同参数和共享父入口。不能把一个旧分支隐藏，表述成FX30整项功能被隐藏。

| 看起来被隐藏的记录 | 实际交叉结果 |
|---|---|
| Single Bracket另一行`0x27f` | 同参数同值的`0x27e`当前开放；16个具名EV／张数设置也已开放 |
| WB bracket／DRO Bracket／普通间隔拍摄 | 主记录当前产品位及相应原支持已开放；不能按共用固件的其它分支列新增功能 |
| **按组回放**旧`0x736/0x737` | 同参数`0x4ed,value0/1`的`0x734/0x735`与父`0x1bf`开放，撤出新增候选 |
| **自动校时**旧`0x214/0x215` | 同参数`0x413,value0/1`的`0xa10/0xa11`与父`0x364`开放，撤出新增候选 |
| 蓝牙遥控、FTP旧入口 | 分别有当前开放的同参数父`0x257`、`0x21f`，不能声称FX30缺少这些功能 |
| JPEG／HEIF画质、普通AF-C／DMF | 有当前开放的原表；例如旧AF-C行`0x654`对应已开放`0x653` |
| Focus Map、Screen Reader | 正确父产品偏移下当前位为1，未证明为产品隐藏；早期偏移猜测会误报 |
| Recognition Part、Regist. Face Priority旧分支 | 存在跨参数允许表或同名动作入口，未证明整体功能缺失 |
| Single Burst Shoot.、Self-portrait、LPF Bracket、Remote Commander等 | 相应原行九个产品列全0；仅记共享禁用／遗留数据，不满足其它产品列1的强对照 |
| 空名称、`-`、None、重复Compressed行 | 不当新功能计数；65条包围记录也不能宣传为65个有效设置 |
| HEVC 29.97／25p、Open Gate | 前者需要追加原来缺少的菜单行；后者是另一条功能改造路线，不属于本题“原行现成隐藏” |

## 方法与可复核证据

输入为原始FX30 6.01 `appFw.so`，**79,032,104 B**，SHA-256：

```text
72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883
```

ELF的279个去重未定义函数和唯一具名全局导出`Application_System_Init`沿用原件分诊并由专题独立复核；这次以私有菜单索引、活动RELATIVE、原回调及资源键为入口，不靠导出符号或全库字符串猜功能。地址均为ELF VA，扫描器按PT_LOAD换算FILE。

| 记录种类 | 原产品消费者 | 产品列起点／当前列7 | 独立其它条件 |
|---|---|---|---|
| 父通用视图 | `0x1dd2534`，load@`0x1dd2554=0x3940ac00` | `+0x2b / +0x32` | modal`+0x28/+0x29`，显示callback`+0x50` |
| 主候选`0x98` | `0x1dd2838`，load@`0x1dd2858=0x39406c00` | `+0x1b / +0x22` | modal`+0x18/+0x19`，显示callback`+0x38`，validity`+0x78` |
| 子项`0x50` | `0x1dd28d4`，load@`0x1dd28f8=0x39403800` | `+0x0e / +0x15` | modal`+0x0c/+0x0d`，显示callback`+0x28`，validity`+0x30` |

当前FX30列7来自[既有原VM实读](../../docs/analysis/native-burst-menu-binary.md)，不采用文件初始化值8。原显示恒真callback`0x1e34708`不能抵消先发生的产品拒绝，validity也不是显示位。

父索引`0x480fe10`有1,208槽，84槽为NULL；叶索引`0x4806ec0`有4,166槽，**逐槽目标首ID均与索引一致**。owner表`0x308def0`仅提供直接归属，还需要查共享父：Drive直接owner `0xd3`当前产品位0，但`0xd2`当前位1，共用同一个20项原表；原程序也有父适配回退。扫描器因此枚举全部共享父引用，而不是把owner当成唯一可达入口。

父偏移在调查中经历一次明确纠正：初版只保留未定语义的`+0x2a`原窗口，两路原消费者独立证明它实际是枚举位，产品起点应为`+0x2b`。最终扫描器、CSV、精选JSON和测试均已统一为正确偏移。保留这一失败原因，避免以后再次误报Focus Map／Screen Reader。

三份英文UXC均固定SHA并从已核对的资源记录流起点顺序解析至EOF：主包2,692条、`_f`7,475条、`_g`1,390条。逐条校验原键、UTF-8、NUL、零padding及唯一性；这是固定版本记录流读取器，不假称通用UXC目录解码器。按原菜单请求键的低24位对应资源键，不以词语命中代替菜单记录。

整参数支持另外读235项`(param,bool)`源表`0x37e0888`；Drive的17值及专题闭合的其它逐值表独立记录。该表找不到键仅说明此查询缺省允许，不能提升为所有值／状态／硬件允许。运行时inhibition、modal和所有原回调保持原样，本轮没有补丁。

### 复现

在仓库根运行，原件及资源由读者自行提供；不要将输出重定向到输入文件。

```sh
python3 tools/inspect-hidden-menu.py \
  --appfw /path/to/original/appFw.so \
  --resources /path/to/extracted/usr/share/app \
  > /tmp/fx30-hidden-menu-inventory.json

FX30_APPFW=/path/to/original/appFw.so \
FX30_RESOURCES=/path/to/extracted/usr/share/app \
python3 -m pytest runtime/analysis/test_fx30_hidden_menu.py -q
```

本机测试结果：**14 passed，无skip**。覆盖UXC完整读取、重复键／坏padding／无终止符／错误编码拒绝、原件身份、全表计数、父偏移、Drive共享父、当前开放替代和已知原资源。既有ELF补丁器、固件及运行profile未变，所以没有重复旧237项／菜单VM验收。

CSV只列直接产品位拒绝的记录；空值、非恒真显示回调及可检测的同参数开放替代都有标记。子项的同功能跨表去重及所有顶层定制菜单类型未穷尽，**全表覆盖指上述三种已确认结构，并非对所有UI类型作无遗漏保证**。完整约7.7MB派生inventory和各专题中间证据保留本机`scratch/fx30-qemu-work/hidden-menu*/`，不复制原固件、完整UXC或私有设置进报告。

## 本轮状态

原表、资源、回调和产品门控调查完成；新菜单实际显示／提交、镜头／CMOS／编码／存储执行均未验收。`capture_verified=false`、`recording_verified=false`。未连接真机、未启动VM、未修改固件、未提交或推送本轮成果。
