# FX30 HEVC30/25：完整派生应用实现

输入固定为 FX30 6.01 `appFw.so`，79,032,104 B，SHA-256 `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`。NTSC 标称 30p 对应 30000/1001，原日语菜单直接显示 29.97p；PAL 配套值为 25p。不能把它解释为真 30.00p。

## 为什么不是一个开关

原普通 HS4K 的菜单只有模型值0/1/4/5/6/8，没有值2/3的普通候选行；原产品支持表也把2/3置为false。原枚举已有30/25名称及31档通用画质模型，但菜单登记、画质路由和多个消费者没有接通。直接显示一条30p会在后续实际参数查询中断言。

A7C2 的实现提供 ELF 追加、原身份登记、逐层接线与验证方法。FX30 的模型ID、菜单宽度、原指令与原表重新核对，不能套用 A7C2 的1302/1311或 `0xb8` 布局。

| 层 | FX30 实现 | 原逻辑保留 |
|---|---|---|
| 帧率菜单 | HS model39c，父 `0x43dd5a8`，原6行扩8行；新增ID1048/1049，值2/3 | 原6行字节、getter/setter/command、其它格式与帧率 |
| 身份与缓存 | 统一迁移dense指针登记、owner和24B primary cache；保留1046/1047 fallback | 原ID的owner与其它父/secondary分组；新HS owner21、质量owner2a |
| 逐值支持 | 放开已有2/3产品项；复制原锁内HS24 inhibition读取，改为原值2/3字节 | 原model descriptor/count、锁、逐值动态禁止与非法值行为 |
| 画质菜单 | 复用HS24 model3a5，新ID104a加入原140M42210资源；新率只显示14/17/24/27 | 旧24p保留16/17/23/24/27与INVALID回退；其它模式不扩 |
| 画质路由 | setter表、格式follow-up、两个422确认点、独立ENTER parent选择器补新率 | 原模式、USB/媒体条件、有效率回退与原禁止状态 |
| 原规则引擎 | 添加制式30↔25归一化；原op0把新率16→14、23→24，回24p时14→16 | 原邻接、原规则、META/domain、计数引擎，不清BSS禁止位 |
| 11个普通生产者 | HS raw2/3生成原AP frame code15/13；按原叶生成四档码率/色彩 | 原guard/store、旧率、S&Q和其它格式 |
| 共享MPR查询 | 新率使用原HS24质量实参；140M接完整原HS422查询尾 | 原W22、旧SUB/guard、非法画质断言与S&Q |
| 状态通知 | HS远端支持列表扩为七项，使用真正新HS ID，独立调用栈scratch | 原owner/UID支持、抑制和容量helper；原当前值已支持2/3无需重写 |

## 三种参数空间与原getter

HS rate model PID=`0x39c`，排除ID=`0xc2`；HS24 quality model=`0x3a5`，排除ID=`0x7e6`。排除 META=`0x31bbd50`，NAMES=`0x411b7b0`，RANGES=`0x31e92b8`，TRIGGER/TARGET=`0x3d57d00/0x3d64310`。

运行观察使用原加锁getter：文件格式 `0x1de69f4`、HS率 `0x1de727c`、HS60画质 `0x1de763c`、HS24画质 `0x1de76b4`。文件格式6=HS4K，HS率2=29.97、3=25；制式当前字段原地址getter为 `0x293dc78`。画质14/17/24/27依次为140M42210、100M42010、50M42010、30M42010。

只读观察另记录原画质父显示判定 `0x1de4fe4`。该判定通过仍不等于ENTER路由有效；实际漏项是 `0x1dc0914` 中表 `0x3086a20` 的2/3仍返回fallback parent4ba。最终只将 `0x3086a22` 的两表项 `f3 f3→05 05`，复用原raw4的parent2a。这个修复保留旧率与越界行为，既不清禁止，也不修改原菜单值。

## ELF与原件保护

`tools/fx30_elf.py`、`fx30_elf_edits.py` 从同作者MIT的A7C2通用实现适配。新增独立RX/RW/R段和完整PHDR/RELA，分配VA在原LOAD的最大memory end之后，保持原BSS和原LOAD映射/权限。新增指针明确生成RELATIVE；移动旧指针同时更新raw slot和活动RELA addend。分支按最终地址检查B/BL距离；到较远的早期getter使用ASLR安全ADRP/ADD/BLR。

完整构建入口 `tools/patch-appfw-hevc30.py` 一次prepare→extend→connect→apply，拒绝组件重叠、重复retarget、错原件与错预映像。将每项语义修改反演后再次运行独立storage保护检查，五组组件 verifier 再读取最终文件。`--verify` 从固定原件重新构建，要求完整候选逐字节相同，不信任随物manifest。

输出与输入路径不同，拒绝符号链接/原件硬链接及manifest覆盖固件，临时文件写入、fsync、原子替换后读回比对；再次核对原件SHA。输出库和大manifest仅放忽略的 `runtime/analysis/appfw-hevc30/`，不分发Sony固件。

## QEMU输入与制式

`FX30_HEVC30=1 tools/stage-ui.py` 加载派生应用，`FX30_NTSC=1` 额外生成独立官方种子副本。FX30 BKID `0x010704fd` 当前值在文件 `0x6ea10`，0→1使原 `backup_get_ntsc_pal` 转为NTSC模型0；第一bank checksum同步，reset与CP bank不变。仅改变 `0x20` 和 `0x6ea10`，原seed保持不变。PAL则使用原官方种子，不伪造制式getter。

启动脚本每次从原模块清单重新生成，避免旧生成文件残留profile命令。种子在原backup.ko装载前复制，再由原Backup/AP消费；观察中原Backup读回、标准模型与59.94/29.97或50/25原UI共同构成制式证据。

HEVC profile保留原movie启动，不启用连拍profile的still桥，不强制写帧率/画质。与连拍或旧BK4实验profile互斥；原连拍功能继续通过其独立profile使用。

## 测试与事实边界

静态/host测试验证源身份、原字节保护、重定位、缓存上界、实际原选择器分支、锁/ABI/NZCV、合法和非法值、原规则结构及主机loader追加段。有限指令测试使用原外部调用stub，不能称为运行完整Sony固件。

原VM实际消费单独绑定候选SHA与当次CPIO/preload/session。源结论包括原AP code15/13、共享查询的组合与码率表；原libmpr映射中DefStruct::FrameRate3为30000/1001、2为25/1，画质归一值37/12/14/41。但实际CreateCh、CMOS、持续HEVC编码、MP4和独立解码没有通过，不将源码中的匹配或菜单选择提升为成片证据。

具体组件证据见[菜单](../../docs/analysis/hevc30-menu-binary.md)、[画质](../../docs/analysis/hevc30-quality-binary.md)、[普通生产者/通知](../../docs/analysis/hevc30-consumers-binary.md)、[共享MPR匹配](../../docs/analysis/hevc30-mpr-matching.md)和[NTSC种子](../../docs/analysis/hevc30-ntsc-seed.md)。实际成功、原始失败和未完成项由本成果的最终验收摘要分别记录。
