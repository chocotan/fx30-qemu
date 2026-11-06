# FX30 6.01：WBI清头与loader的A7C2兼容性核对

**可复用的是已独立核对的清头机制，不能复用“清头后一定冷启动并加载修改字节”的保证。** FX30官方包确实包含`ud_wbi_drop.elf`；它按分区配置选择p5，从头写512个零，保留A7C2原工具的短写及无读回边界。FX30包随后又写入自己的p5/WBI2，因此整次官方更新不能被简化为“清掉WBI再只改AP/CP”。FX30包内NOR loader与A7C2同名组件完全相同，但它的已查谓词比较WBI0；A7C2 active B0中的WBI2谓词不能直接归给FX30。

本报告为普通逆向核对（`flavor=null`），只记录本地原件、配置和指令证据。没有执行相机代码、清WBI、更新、重启或连接硬件；没有生成真机写入步骤。

## 范围与来源

- `auth`：用户要求“以A7C2已调查结论验证FX30是否通用”；授权只读调查。
- `in_scope`：FX30 6.01 ALLLANG官方包、其独立updater文件系统与固件tar、原p5、原rootfs、原AP文件、包内NOR loader；对照指定的A7C2报告和原件。
- `out_of_scope`：真实相机、物理SD、设备清头/写入/更新/重启、修改原件、保证启动回退或恢复、libJit自身的加载与补丁ABI（另项调查）。
- `network_profile`：离线；无下载和外联。
- 原件目录：`scratch/fx30-qemu-work/{fw,rootfs,usr}`。本轮未把`menu-root`的适配内容当成原固件启动行为。
- 本机复核与中间输出仅在`scratch/fx30-qemu-work/wbi-compat-loader/`；不随本文分发固件或完整反汇编。
- A7C2基线：`final/a7c2-re/report/2026-10-31-bootin-restore-investigation/OFFICIAL-WBI-DROP.md`、`2026-10-31-appfw-update-package/AFTER-UPDATE-BOOT.md`、`2026-11-01-wbi-lifecycle/metadata/source-verification.json`。

## 已确认与未知

| 项目 | FX30自己的证据 | 结论边界 |
|---|---|---|
| 官方清头工具是否存在 | 从FDAT独立FS解得`bin/ud_wbi_drop.elf`和`bin/us_mkfs.sh` | 存在；不等于当前真机p1里有相同文件 |
| 分区镜像tar是否有p1 | 全部142成员，镜像仅p15、p3、p5、p7、p8 | 没有整p1镜像；不能把它误报为没有updater工具 |
| 清头目标 | FX30原`partinf.conf`中仅p5满足type bit1且size非零 | 包配置选p5；没有核对某台设备的实际分区视图 |
| 清头内容/长度 | FX30工具原指令写512个零到新打开目标fd | 可以复用该操作语义；本轮未运行工具 |
| 清头成功判据 | 只检查`write`负返回；close返回未检查；无读回 | rc=0不足以证明完整512B持久化 |
| 更新后WBI是否保持无效 | 清头调用早于tar中的p5/WBI2写入；endupdate未再次调用drop | 不能把中间清头当成更新结束状态 |
| 包内WBI是否真的保存AP内容 | 1409节元数据、边界通过；匹配原bootin三页及appFw首页 | 是RAM内容证据；未识别VMA/inode/pagecache对象 |
| NOR loader是否同版 | 94176B，SHA与A7C2 NOR相同，含WBI0谓词 | 这份组件可逐字节比较；不等于FX30 active B0 |
| FX30 active B0的WBI2选择/失败回退 | 本次声明的本地FX30原件集合未取得 | **unknown**，不可套用A7C2 active B0地址 |
| 清WBI后是否加载所改appFw/CP | 缺FX30实际boot落点、加载来源与内存消费证据 | **未证明** |

## 包身份与updater的实际位置

| 对象 | 字节数 | SHA-256 |
|---|---:|---|
| FX30 `BODYDATA.DAT` | 906619304 | `33f287f322990b20796cafcd968d130fac04228f5b620b823f407b09a02428f9` |
| 解密FDAT副本 | 记录于本机`package-evidence.json` | `cf203c1384d90e3621cb30830123105b347d84690f00fe4d86973942debcecdc` |
| FDAT独立FS（SquashFS） | 1253376 | `c4b18a82eea52a507fb82b86ad50bab6047070b8908d03c28edcce4a9577d348` |
| FX30 `ud_wbi_drop.elf` | 10304 | `4cfc8f979a4289915e2a3db6cd7e96bb97b35645149977619c04b0d9c5fbc7b3` |
| FX30 `us_mkfs.sh` | 3486 | `f1027ba9271d7899278c417e93ea3e67e45333419b764fa897cbe5036a13d80d` |
| FX30 `config.xml` | 2519 | `09cd171039d921224fe9e66b9e44350f7f5e8bc8e75cea7aefe2235719f544da` |
| FX30 `endupdate.sh` | 3690 | `389dd24730af69170c051e50b8598f2bd00884e43d27c28abfbf53c77f4d016e` |

FDAT解析结果是`model=0x11030082`、`version=6.01`、`region=0`、`crypter=CXD90057_k8`。原头部`numFileSystems=2`、`firmwareOffset=1253888`：第一项为mode=`U`、offset=512、size=1253376，第二项为mode=`P`、offset=512、size=0。第一项确实是约1.25MiB的updater bodyimg/SquashFS，本轮从该项独立提取工具，不依赖fw/目录或p1镜像。只枚举`0700_part_image/dev/`会漏掉它；本轮先得到“tar没有p1”，再从FDAT FS独立解包确认上述工具存在。头部和比较结果保存在本机`fdat-header-tool-comparison.json`。

A7C2的drop SHA是`11c6f1b41caddc447f430d0aaf5534faa26a54f4f4b161ea050263e095ee5b17`，shell SHA是`c162953565a3e3f62f3322037d84b1012bf7f45521227352a1c5a9c2023bea49`。独立逐字节比较两台10304B的drop，共2208个位置不同，首差位于文件偏移`0xd0`；FX30的`.text`为2156B，A7C2为1900B，`.rodata`分别873B/734B，`.dynsym`和`.dynstr`则完全相同。两台工具不能写成“同一ELF”；本报告的清头语义结论来自FX30自己的反汇编。

### E-imports：工具概况与依赖

FX30 drop为小端AArch64、ELF64 EXEC，入口`0x400bc0`，业务main位于`0x400a00`。导入包括`fopen/fgets/fseek/ferror/feof/fclose`（配置读取）、`snprintf/strlen`等解析与路径构造，以及`open/memset/write/close`（目标写入）、错误输出和退出函数。NEEDED为`libpthread/libstdc++/libm/libdl/libgcc_s/libc/librt`；函数符号依赖GLIBC_2.17。它没有目标`read/pread/lseek/fsync/fdatasync`导入；导入的`fseek`用于配置流，不是目标fd定位。完整imports及头部已保存在本机`fx30-ud-wbi-drop-elf.txt`，不存在需要另外推定的网络或驱动导入链。

## 官方drop：目标、长度、同步与返回语义

FX30 updater原脚本`us_mkfs.sh:22`从`$EXTRACT_ROOT/partconf/partinf.conf`取配置，`:91`调用drop，`:94`才按USER/MINOR等动作退出。此前`:78`执行`uc_mkfs`，其他动作还可走edisx；整份脚本不是一个可当作“仅清WBI”的独立入口。

FX30 `ud_wbi_drop.elf`关键指令：

| 原VA | 行为 |
|---|---|
| `0x400a60` → parser `0x400fe4` | 读argv[1]所指配置，容纳最多30个分区条目 |
| `0x400a8c`–`0x400a98` | 检查type bit1；size=0跳过 |
| `0x400abc`–`0x400ac4` | 非零但小于512个配置扇区报错，size≥512才继续 |
| `0x400af8`–`0x400b08` | 根据分区序号构造`/dev/nflasha%d` |
| `0x400b18`–`0x400b24` | `open(path,0x101002)`，即`O_RDWR|O_SYNC` |
| `0x400b60`–`0x400b6c` | `memset(buffer,0,512)` |
| `0x400b70`–`0x400b7c` | `write(fd,buffer,512)` |
| `0x400b80`–`0x400bbc` | 只以返回值符号位判断失败；非负值统一视成功，调用close但不检查其返回 |

原FX30配置共30条。p5为`start=0x41800, size=0x96000, type=0x6, flag=0xffffffff`；唯一命中上述选择规则，且大小守卫通过。这里的start/size单位是512B扇区，配置p5容量为314572800B（300MiB）。工具目标是新打开的分区节点，配置start用于描述布局，工具本身不把start当作seek地址，也没有seek，因此写从分区偏移0开始。

独立的`0100_config/mount.conf`也标记`/dev/nflasha5 /wbi wbi 314572800 0`。包内p5 payload仅210587712B，不等于完整p5备份长度。

此工具不读取`image_mode/image_dev`，所以不受sysfs drop同一组mode/backend前置条件约束；但仍依赖正确配置、真实节点身份和实际写结果。它不先备份、不检查原magic、不验证major/minor和容量、不检查完整512B返回、不读回；O_SYNC是已有同步语义，不能误报为完全无同步，也不能用它替代内容读回。

FX30公开`kernel/power/warm.c`与A7C2指定源的整文件SHA相同：`bd9a28ca3f779b7d4ff753ee48ebb70338fe63238f943a85810353a66b3ee2a0`。其中`:393–410`的`_wbi_drop()`在image_mode=0、无default device或无sector buffer时可直接返回0，`:420–433`再把0转为写入长度。这说明sysfs成功返回可能不清头的**源代码边界**也一致；本轮没有验证FX30当前真机的编译宏、sysfs节点或backend选择。

## 官方更新顺序：先清头，后恢复包内WBI2

FX30原`config.xml:23–25`将partconf_sum接到`us_mkfs.sh`。全tar按1起算、包含目录条目的顺序是：

| 序号 | 成员 | 与WBI关系 |
|---:|---|---|
| 26 | `0301_partconf_sum/partconf.sum` | 对应清头脚本触发点 |
| 88 | `0700_part_image/dev/nflasha15` | 写/usr镜像 |
| 89 | `0700_part_image/dev/nflasha3` | 写/system镜像 |
| 90 | `0700_part_image/dev/nflasha5` | 自带有效WBI2头，覆盖中间零头 |
| 91–92 | p7、p8 | 继续写rootfs、CP数据镜像 |
| 94 | `0701_part_image_sum/part_image.sum` | 后续镜像校验步骤 |

这不是只根据文件顺序作出的猜测。FX30 body原指令为：

```text
PartitionImageKeyTag::Extract @0x1444c
  → @0x1449c 截去"part_image"前缀，形成/dev/nflashaN
  → NewFirmwareImageFile::extractImageFile @0x16d5c
    → @0x16d9c Open(...,1)，O_WRONLY
    → @0x16e4c ReadDataWithoutCopy
    → @0x16e6c FileHandler::WriteAll
      → libupdatercommon::WriteAll @0x8824
        → @0x8870 实际write，正短写会继续循环
```

FX30 `libupdaterbody.so` SHA为`6582eba530025d17fab81420050433cd998714c922aa4c16fd4d5cdc5a378ee9`；其FS内配套`libupdatercommon.so` SHA为`537d4dc66029fed9bc413e8adc6ade638f1068716cf801536fd5476108a3b797`。两者坐标来自本机新解FX30 FS，不套用A7C2偏移。

`endupdate.sh:90–92`仍有Backup替换/重写，`:105`擦除MPR p4；全文没有再次调用WBI drop。尚未闭合FX30 Backup或电源状态是否会提供另一种首启强制冷启动条件。不能把没有第二次drop扩写为不存在任何其他首启机制；也不能把整次更新称为只改p15/CP的最小事务。

## FX30包内WBI的独立内容证据

p5 SHA为`c2977c9b8186b66d9c095baf289522ab6a60415a7975b68fa82f5f4927f5c5d2`。按FX30公开`struct wb_header/wb_section`及原raw sequencer解析：

| 字段 | 实值 |
|---|---|
| magic | `WBI2` |
| sections | 1409（`0x581`） |
| flag | 0，raw；没有启用数据checksum验证 |
| resume_vector | `0x4004a67f0`，AP侧保存的恢复入口；未执行 |
| dVersion | `0x20060224` |
| sector_size | 512 |
| r_data_size | `0xc87f000` |
| o_data_size | `0xe28b000` |
| 元数据起点 | `0xc87f200` = sector_size + r_data_size |

全部1409条元数据的64位XOR校验、页对齐、zero/raw长度关系和payload边界通过；节real总长等于r_data_size、节original总长等于o_data_size。此处没有把结构检查称为全部RAM数据checksum通过，也没有验证loader接受或实际恢复。

用原p15提取树中的文件页与非零WBI节进行逐字节比较：

| 文件/文件偏移 | 长度 | WBI文件偏移 | 节号 | 对应RAM物理地址 |
|---|---:|---|---:|---|
| bootin `0` | 4096 | `0x4a1e200` | 692 | `0x40b170000` |
| bootin `0x1000` | 4096 | `0x3f8c200` | 495 | `0x4098eb000` |
| bootin `0x3000` | 4096 | `0x4e6b200` | 788 | `0x40bd90000` |
| appFw `0` | 4096 | `0x4e03200` | 773 | `0x40bc63000` |

bootin SHA为`dab3ce4b6c28a6c9ffd9f0b893dce1d08f3ee7302a09df87e518409e728be2f2`；appFw SHA为`72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`。另测bootin `0x2000/0x4000`及appFw `0x1000/0x2000/0x100000/0x200000/0x400000`没有整页匹配，否定结果也留在JSON中。

这些匹配证明快照带有原AP文件页内容；未证明其具体VMA/inode/缓存归属，未证明全部appFw或被改的特定代码页都被快照保存，更没有证明该快照把旧文件写回p15。`warm.c`和`wbi_raw.c`记录的制作方向是RAM节→WBI，恢复旧执行状态与修改磁盘文件是两条不同的数据流。

## NOR loader身份不能冒充FX30 active B0

`0750_nor_loader/loader_nor.tar` SHA为`1edaab7c63196e84a941f5f2ad9595705e20d3e934735d9bcb20279b57f86d8a`。其四个成员与A7C2同名tar成员逐字节同SHA：

| 成员 | 字节数 | SHA-256 |
|---|---:|---|
| `loader_nor.bin` | 94176 | `5887ce4e6ca5fe1acdf6b675457f70e9798c61686f1d62c95190158855c96b22` |
| `LdrBkupList.txt` | 660 | `eb2ad4f1846df54c963ee989e7adef81c497e806d1450b2f9043dcd3eb69ff80` |
| `pformat_config.txt` | 1274 | `21cd5b29dd165c322f5b00bb057802c377ff94af15f95881e150a32130302ece` |
| `loader_nor.md5` | 152 | `03035c63f5d609bfce6d960e03b6ddfb4c6c180ba389a56e1e25f501d30ff2b9` |

`pformat_config.txt`给`loader_nor.bin`的load=`0xFE049000`；以此映射原指令，谓词位于`0xfe055f6c`：

```text
0xfe055f78  bl    0xfe0583f4          ; 读取头部到栈
0xfe055f7c  adrp  x0, 0xfe05d000
0xfe055f80  add   x0, x0, 0x727       ; "WBI0"，raw偏移0x14727
0xfe055f84  add   x1, sp, 8
0xfe055f88  mov   w2, 4
0xfe055f8c  bl    0xfe04b28c          ; 比较4字节
0xfe055f94  cmp   w0, 0
0xfe055f98  cset  w0, eq
```

同一NOR blob没有`WBI2`字面量。另一个A7C2 **active B0** `boot0-esram-public-rom-key.bin`是190464B、SHA `9ad6bc5822a1a22e600e20a3b7b1dc42ffbfc9f7f9d90f7f3717b994c24d5ccf`、映射基址`0xfe040000`；其`0xfe059c20→0xfe05dd8c`等WBI2谓词与本节NOR不属同一原件。这些active B0坐标仅作为A7C2对照，**不是FX30坐标**。

本次在声明的FX30资产路径中只取得包内NOR、CP的`loader_spi.bin`和updater CP文件，没有FX30自身active B0读出。`loader_spi.bin`不能因文件名包含loader就充作AP active B0。于是FX30的事件优先级、WBI2判断、无效头后是否走完整init2、失败恢复路径和首启Backup消费者都保持unknown。

`pformat_config.txt`还单独列出TOPPERS `cpapp-b.bin`的load=`0x00108000`、start=4096、`ldrinfo=3`。这是包内CP安装/布局元数据，不是“清AP WBI就重载所改CP文件”的证据；某台FX30实际CP启动源、签名接受与内存消费仍未证明。

## 对“先清WBI再改字节”的直接影响

FX30原`rootfs/sbin/init2`在MODE非零时执行`/usr/bin/bootin.elf`；原fstab将p15以ext2只读挂到/usr。这个正向启动脚本只说明**若真实走到完整该路径**会启动现有AP文件。它没有连接“失效WBI”到“必走这里”，也没有核对libJit何时注入、旧进程是否重启或CP来源。

应把以下内容分别作为验收对象：

1. 准备改的确切对象及版本：AP进程内存、AP磁盘文件，还是CP镜像/CP RAM。
2. FX30自己的WBI有效性与实际boot事件、失败回退、启动后是否重新exec AP。
3. 文件摘要/原字节读回，与本次执行内存中实际消费的补丁字节；两者不能互代。
4. CP实际加载源和当前mode的最终下游转换；AP WBI失效不会自动证明CP修改可用。
5. 原件保全、对象身份和可验证恢复。官方清头工具本身没有提供这些保护。

当前QEMU的import明确只把p3/p7/p8/p15等组成guest，未将p5/B0整条原loader启动作为验收；此前菜单成功不补齐本报告的WBI启动缺证。报告因此没有输出真机清头命令，也没有建议把整份`us_mkfs.sh`作为单功能工具运行。

## Evidence → Finding → Path

| Evidence | source_ref与可复核内容 | content_hash |
|---|---|---|
| E-package | 原BODYDATA、FDAT首个FS/原filesystem头及142项tar清单；本机`package-evidence.json`、`fdat-header-tool-comparison.json`、`inspect-package.py` | 原件SHA见身份表；派生JSON可在本机重新计算 |
| E-imports | FX30 drop ELF header/NEEDED/imports、`fx30-ud-wbi-drop-elf.txt` | drop SHA见身份表 |
| E-drop | 原工具main/parser、原partinf、mount.conf和us_mkfs；`fx30-ud-wbi-drop.asm.txt`、`static-evidence.json` | 对象SHA见本文及本机JSON |
| E-update | FX30 config.xml、endupdate、原body与common的路径/Open/WriteAll指令 | 原件SHA见本文 |
| E-wbi | 原p5结构、1409条元数据与节边界、11个文件页样本的阳性/阴性匹配 | p5 SHA见本文；每个样本页SHA在本机JSON |
| E-nor | 从FX30 tar独立取得的四成员、WBI0谓词原字节与元数据 | 四成员SHA见本文 |
| E-active-missing | 指定FX30本地原件目录枚举；A7C2 active B0对照SHA及独立来源 | FX30 active B0 content_hash=n/a，未取得 |
| E-source | FX30 warm.c/wbi_raw.c/warmboot.h与A7C2指定源的逐字节比较 | 全部相同；各SHA在本机JSON |

| Finding | severity | evidence_ids | confidence | location | status |
|---|---|---|---|---|---|
| F-tools：FX30官方包携带独立FS清头工具，tar缺p1不是工具缺失 | n/a_re | E-package, E-imports | high | FDAT FS+`bin/ud_wbi_drop.elf` | validated，离线身份 |
| F-drop：按FX30配置清p5首512B，O_SYNC但缺短写/读回保护 | n/a_re | E-drop, E-imports | high | main `0x400a00` | validated，静态语义；未运行 |
| F-update：清头后续会由包p5/WBI2写入覆盖 | n/a_re | E-update, E-package, E-wbi | high | 清单26→90；writer `0x16d5c` | validated，官方包路径；非设备实测 |
| F-old-ram：包WBI带原AP页内容，磁盘改字节不能证明新执行 | n/a_re | E-wbi, E-source | high | p5及原AP文件页 | validated，内容/机制；对象归属未闭合 |
| F-loader：NOR同版WBI0不能补齐FX30 active B0/WBI2缺证 | n/a_re | E-nor, E-active-missing | high | NOR `0xfe055f6c` | validated，身份边界；FX30实际回退unknown |

- **P-update**（`path_type=callflow`）：FDAT独立FS配置 → partconf_sum → us_mkfs → drop(p5首512B) → 后续part_image → O_WRONLY/WriteAll → 包内WBI2覆盖；关联E-package/E-drop/E-update，支持F-update。
- **P-boot**（`path_type=callflow`）：FX30 active B0选择（unknown）→ 若恢复WBI则RAM/旧AP内容可延续；若实际走完整init2则执行/usr/bin/bootin。关联E-active-missing/E-wbi/E-source；缺口不得用A7C2 active B0代填。

## 本机离线复核与剩余边界

工具为Python3、已安装pyelftools、Capstone 5.0.7、GNU aarch64 binutils 2.47、unsquashfs及项目已有fwtool SDK。IDA的参考依赖路径在本机不全，本轮使用上述已实测路径的静态工具，没有启动IDA服务或把既有数据库当成FX30证据。

以下命令只读取本地包/原件、在scratch创建副本和文字证据；`inspect-package.py`会生成一份约900MB解密FDAT副本，不能误传到相机内部存储。脚本保留在本地scratch，本文公开版本不把其缺席当成可从GitHub直接执行的复现入口。

```bash
python3 scratch/fx30-qemu-work/wbi-compat-loader/inspect-package.py
# updater-root已存在时不覆盖它；需重新解时换一个新的scratch输出目录。
unsquashfs -ll scratch/fx30-qemu-work/wbi-compat-loader/updater-fs.bin
python3 scratch/fx30-qemu-work/wbi-compat-loader/inspect-static.py
```

时间线（本轮有界调查顺序）：①复读三份A7C2基线；②核对FX30分区tar并独立解FDAT FS；③检查FX30 drop imports/main/parser；④闭合FX30更新writer并比较NOR身份；⑤解析原WBI及页内容；⑥原件前后SHA复核、仅写本文。

`inspect-package.py`通过FDAT头校验/固定型号版本检查，原BODYDATA前后SHA一致；`inspect-static.py`的目标选择、1409条元数据、长度/边界、NOR逐字节身份和原件前后SHA断言均通过。未重复运行QEMU或与这项只读核对无关的198项功能测试；本轮不包含真机清头、真实启动、完整CP启动或恢复验收。两份JSON和原始反汇编保留在本机scratch；其他已有未提交修改保持原样。
