# FX30 CP：录像mapper的八字节3:2选模实验

2026-11-04。**可以在独立派生CP中修改实际模式选择，不仅是修改AP菜单。** 本轮已实现并由原Thumb指令局部执行验证：一个现有mapper分支同时把能力查询和成功返回的mode由`0x0880`改成原有`0x5002`。`5002`的原主帧记录为3096×2064；完整视场、连续读出及保存仍未验证。

本页接管到45轮上限停止的原只读调查，补齐实际修改和主线验证。原件没有修改，当前菜单QEMU没有装载这个CP，未连接真机、未制作更新包、未提交。CPU局部执行不是CP RTOS启动，也不是录像成功。

## 原件、地址域与补丁

- 原CP：17,220,776B，SHA-256 `2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247`。
- CP为raw ARM/Thumb，VA=raw+`0x108000`。本补丁方法使用Thumb，保持原启动／段头及文件长度。
- 原mapper：`0x46bc00..0x46bdd4`，468B，原范围SHA-256 `45aafd22ed34dd9a5098d8ecace59f421267cf69106778cb1b749004888e2396`；原错误源文件名为`GetInfo.cpp`，不是可据此命名的公开导出函数。

| CP VA／raw offset | 原8B | 派生8B | 实际效果 |
|---|---|---|---|
| `0x46bd64`／`0x363d64` | `4ff40861 4ff40866` | `45f20201 45f20206` | `MOV.W r1,#0x880; MOV.W r6,#0x880` → `MOVW r1,#0x5002; MOVW r6,#0x5002` |

`r1`是原能力查询的mode，`r6`是通过后返回的mode。**两者必须一起改**，否则会查旧模式却返回新模式。`0x46bd6c`后的原能力函数调用、条件分支及`0x0820` fallback保持逐字节不变。构建器只接受完整原SHA，只允许这8B变化，拒绝原地、符号／硬链接和manifest别名，并完整读回canonical结果。

派生profile为`fx30-cp-movie-5002-experiment-v1`，大小不变，SHA-256：

```text
b773ff43e75d34efcad1cb1a2ac031ef3d51a6c4420d398aa8bd08b5b11c2ab3
```

## 影响范围与未闭合来源

该mapper的直接调用点为`0x46b446/0x46b466/0x46b49c`，属于`0x46afb8`内选择路径。静态读到的kind来源为`(p_params->u32_at_c68 >> 16)&0x1f`；上述调用分别涉及kind21、23、7/8并检查`p_params+0x3e8==2`。这些是原内部字段，**本轮未把每项绑定到某个原UI设置、帧率或REC运行状态**。

被修改的末端分支条件包含`a1∈{2,3}`、`a3!=2`，以及先前候选未提前成功。`a0==1`、`a2==1/2`的一些请求也会在早期候选不可用后进入它，因此这些请求同样受实验影响；不能宣称raw／翻转请求全部不变。其他`a1`、crop等分支在已测输入下保持一致。

这是**整个派生实验profile的一条选模替换**，没有新增wire2门控，也没有实现原菜单内16:9与3:2的切换。全局mode ID／模式列／主帧表／原descriptor、still 500x选择器、其他0880常量、原SetMode与SetRead均未修改。默认QEMU及已发布HEVC／连拍profile仍使用原CP文件。

## 原movie参数接收：不是单一aspect gate

已固定`SET_MOVIE_FORMAT` receiver为`0x30ce74..0x30d0a6`，dispatch指针`0x1035d28=0x30ce75`。它接受原20B包；size在+8、系统帧率／隔行在+9/+10、S&Q在+12、aspect在+16、raw／depth在+17/+18。原movie状态基址`0x11f6f38`中，size／转换后帧率／S&Q／aspect分别存+`0x28/0x2c/0x30/0x34`。

receiver根据size固定内部aspect：size0/2/4写6，size1/3/5/6/7/12写0，size10写1，size11写5；只有size8/9直接复制wire aspect。这里没有已闭合的“新增wire2代表3:2”物理协议。只在AP送新值并不能保证各size保留它。原size/rate拒绝仍在，未被本8B补丁修改。

另有`0xa813d0`把原全局状态的0xdc0B复制到`0x12cc500`，但**receiver→snapshot→本mapper的全部字段、实际调用时机和最终ISP source尚未闭合**。最初追到`GetImageSizeFromBackup_Still@0x456978`的路径已排除为movie sensor选择证据。MOVW常量5002也有大量日志channel用法，只有结合真实参数调用才能作为mode证据。

## 实际局部CPU验证

[fx30_cp_cpu.py](../../tools/fx30_cp_cpu.py)在Unicorn RAM中执行原代码，不用软件mock替代能力返回：

```text
mapper 46bc00
 → 原getter 8e5838（返回全局controller槽地址13bd0d8）
 → 原wrapper 8e5978
 → 原vtable+bc = 8e8cc2
 → 原mode lookup 8e99e6
 → 原debug blocked-mode判断113c750
 → 原mapper返回或原fallback
```

controller、参数对象、原vtable／mode表及全局槽由明确的初始化fixture提供，原constructor／RTOS未执行。CPU数据默认RO，只开放精确方法PC范围及64B栈；异常取指、未允许读取／写入、硬件地址、指令超限均失败。原断言入口`0x46bdaa`停止为rejected，不调用logger或伪造返回mode。

主线实际结果见[cp-evidence.json](../../report/2026-11-04-fx30-opengate/cp-evidence.json)：

| 输入与镜像 | 原能力函数实际查询 | 返回mode | 已执行指令 |
|---|---|---|---:|
| 原件`(0,2,0,0)` | 0880 | 0880 | 91 |
| 派生件相同输入 | 5002 | 5002 | 196 |
| 派生件、原debug blocked-mode fixture=5002 | 5002→0820 | 0820 | 251 |

再把已验证的返回值由host显式交给原`0x352c24`前缀，执行原查index及vtable patcher`0x8e8218`：index4→19、controller mode0880→5002，两边均154次实际descriptor data写，保留265个有序descriptor及重复command0002，最终25项原staged记录不同。**这是两个局部方法之间的明确host交接，不是原所有中间caller或整个CP任务已经执行。**

## 复现、证据与后续

构建、canonical验证、局部指令执行及完整范围见[CP实验报告](../../report/2026-11-04-fx30-opengate/cp-experiment.md)。CP启动、段头、EOF/BSS与外层认证约束见[镜像契约](opengate-cp-image-contract.md)；本补丁等长且不使用EOF或未证明的code cave。SetRead与真正连续帧的区别见[读出边界](opengate-cp-readout.md)。

本轮失败保留：Kuna曾误用`0x30cd00`为receiver入口，修正为真实prologue`0x30ce74`，跨函数输出不用作结论；未完成的读出／定时器实验也保留，不记成成功。完整私有原字节、反汇编和handoff留在`scratch/fx30-qemu-work/opengate-cp-selector/`。原imports等价锚点为消息dispatch指针、原日志引用、BL/vtable链和真实load/store；没有虚构raw CP的ELF导出名。

仍需真实full-FOV连续帧、ISP/canvas/stride、AP可选入口、普通编码tuple、实际DMM及原MPR/Fsys写卡解码。`cp_patch_cpu_verified=true`只覆盖上述局部修改；`cp_system_boot_verified`、`continuous_readout_verified`、`opengate_verified`、`capture_verified`、`recording_verified`均为false。
