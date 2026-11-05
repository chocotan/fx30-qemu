# FX30 HEVC紧凑ELF：去掉重复重定位表

原HEVC v3增大22,931,240B，其中**98.319%来自把原22,545,768B的`.rela.dyn`再存了一份**。已实现不复制该大表的v4候选：**79,349,864B，仅比原库增加317,760B（310.3125KiB，约0.402%）**，相较v3减少22,613,480B。

本轮只操作本机只读原件、派生文件和隔离QEMU，**没有连接或修改真机**。此前真机上已部署的7字节连拍v7保持原状。v3保留为可复现对照；本成果未提交或推送。

## 大小与原因

| 文件 | 总字节 | 比原库增加 |
|---|---:|---:|
| FX30 6.01原库 | 79,032,104 | 0 |
| HEVC v3（已发布对照） | 101,963,344 | 22,931,240 |
| HEVC v4 compact | **79,349,864** | **317,760** |

原v3增长的精确账见[size-ledger.json](size-ledger.json)及[存储审计](storage-audit.md)：原RELA副本22,545,768B、新4232条RELATIVE为101,568B；registry/owner/cache为150,156B，行与normalization为2756B，RX为1792B，PHDR为560B，对齐128,640B。菜单新增文字并没有占22MB；大头是生成器为扩大动态重定位表而保守复制整表。

原表没有R_NONE、空记录或重复目标槽，尾部紧邻`.rela.plt`，不能把新记录直接塞进去。registry/owner的相邻数据也有用途，不能把零值或邻接空间当作可覆盖区域。

## 如何避免复制

v4继续保留原LOAD映射、BSS和section headers，以及`DT_RELA/DT_RELASZ/DT_RELAENT/DT_RELACOUNT`四项。原重定位表仍只有原位置的一份，记录数和顺序不变；只为既有指针retarget原位更新**11个addend**。业务改动仍是原v3的93项。

新增4232个RW指针槽不再注册进一张克隆的大表，改由标准`DT_INIT`入口执行80B AArch64初始化器：读取只读小表，把`load_bias + target_linkVA`写到`load_bias + slot_linkVA`，再间接尾调原`DT_INIT@0x1591cc0`。原293个init_array入口随后照常执行。

所有link-time槽/目标VA均检查小于4GiB，因此小表每项只存两个u32，共**33,856B**；运行时仍生成完整64位ASLR指针，不截断load bias。未来超出该范围会拒绝生成。初始化器不碰x0–x2、SP、LR、callee-saved寄存器或旧RELRO，只写新增RW段；旧init跳转超过直接B范围，因此通过base加原VA后`br`。重复执行仍写正确目标，不会反复叠加base。

具体ABI、RELRO、初始化顺序和原`ld-2.25.so`指令依据见[loader-audit.md](loader-audit.md)。审计中的16B槽对表是方案估算；最终实现用了经范围检查的8B RVA32槽对。

还保留了约150KB的密集registry、owner及初始cache布局，以维持原索引/缓存ABI；本轮没有为了再省这部分而改通用菜单查找算法。也没有用压缩、稀疏文件占用量或删旧功能来冒充ELF文件体积减少。

## 构建和复核

在`final/fx30-qemu/`中，使用自己合法取得的固定6.01原库：

```bash
python3 tools/patch-appfw-hevc30.py \
  --input runtime/analysis/ui-originals/appFw.so \
  --output runtime/analysis/appfw-hevc30-compact/appFw.so \
  --manifest runtime/analysis/appfw-hevc30-compact/manifest.json --compact

python3 tools/patch-appfw-hevc30.py \
  --input runtime/analysis/ui-originals/appFw.so \
  --verify runtime/analysis/appfw-hevc30-compact/appFw.so --compact
```

旧默认不带`--compact`仍逐字节复现v3，避免更换旧成果身份。生成器严格固定原件摘要，拒绝输出/manifest通过路径、symlink或hardlink覆盖原件或彼此；派生大文件被gitignore排除。已生成候选可先用`--verify`复核；需要覆盖自己的派生副本时才增加`--force`。

| 身份 | SHA-256 |
|---|---|
| 原库 | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| v3 | `8f3960ef9d1171ca5f2bb5354db59dea6f8f76d807ea5b26598757f67509e50b` |
| v4 compact | `7456e394faf0b4fabeac84b2a0320ff8154711e3cc2e673f377f3f41bf67520d` |

实现入口：[ELF存储与校验](../../tools/fx30_elf.py)、[HEVC构建器](../../tools/patch-appfw-hevc30.py)、[原表addend编辑](../../tools/fx30_elf_edits.py)。菜单与画质校验同时验证真实动态RELA及初始化计划，未因不再克隆表而省略指针检查。

## 验证

集中回归**237 passed、5 subtests passed，无skip**。覆盖原表/原映射保留、三项compact元数据白名单、初始化代码/计划篡改拒绝、重复槽/缺原init拒绝；AArch64 CPU执行覆盖0和2槽、三个ASLR base、参数/栈/LR/保存寄存器、原init尾调及幂等重复执行。

真实原库集成检查还确认：v3输出SHA不变；v4与v3的**所有有效RELATIVE指针目标图一致**；除活跃RELA addend在文件中的位置外，93项业务改动一致；既有新chunk的VA、file offset和最终字节均一致。原库和v3文件未改。

[CPU/ELF测试](../../runtime/analysis/test_fx30_elf_compact.py)需要AArch64交叉编译器及Unicorn，[真实原库等价测试](../../runtime/analysis/test_fx30_hevc_compact.py)需要自行提供的固定原件。无相应工具/原件时会明确skip，不能将公开checkout的skip称作本机237项通过。本机使用已有的Unicorn2.1.4和固定原件完成了全部检查，没有新增运行依赖。

发布前另从本次精确暂存树导出干净源码副本，使用自行提供的同一固定原件，再运行上述两个compact专项模块，**13 passed**。该副本不含未提交的CP和组合实验工具，确认当前实现与测试不依赖它们；237项是本机完整工作集的集中回归记录，不代表每个公开环境都具有相同原件、可选工具或测试集合。

原固件综合验收使用同一v4二进制，两个会话都通过，106个输入回调均返回0；无assert、kernel BUG、Kernel panic或原序列fatal。两个专属VM均经正常QMP关闭，主机已无对应QEMU进程。

| 用例 | 原getter最终值：format/rate/quality60/quality24/standard/general | 输入事件 |
|---|---|---:|
| NTSC 29.97p、140M422、退出并重入 | `6 / 2 / 26 / 14 / 0 / 1` | 58 |
| PAL 25p、140M422 | `6 / 3 / 26 / 14 / 1 / 1` | 48 |

| 原NTSC界面 | 原PAL界面 |
|---|---|
| ![紧凑库NTSC29.97p140M](ntsc-29-97-140m.png) | ![紧凑库PAL25p140M](pal-25-140m.png) |

另保留[NTSC重入帧率菜单原图](ntsc-rate-reentry.png)。图像直接来自对应原VM的QMP像素输出，未添加主机文字或覆盖层。完整摘要、状态轨迹、CPIO/库绑定与图像来源见[evidence.json](evidence.json)；不把返回0单独当作业务通过。旧v3的8组完整画质矩阵未在此重复运行，本轮是同一小版本的两个综合用例。

复现原UI时显式选择compact：

```bash
FX30_HEVC30=1 FX30_HEVC_COMPACT=1 FX30_NTSC=1 python3 tools/stage-ui.py
python3 report/2026-11-04-fx30-hevc30/reproduce.py ntsc-140m
```

PAL使用`FX30_NTSC=0`重新stage后运行`pal-140m`。staging、CPIO及每次run保留实际库hash，不能拿旧v3运行结果冒充v4。原VM日志和镜像只保存在本机`runtime/analysis/menu-runs/`；公开证据仅摘取摘要及原始PNG。

## 剩余边界

小体积和菜单成功不等于真实CMOS、持续HEVC编码或MP4成片通过；`capture_verified`、`recording_verified`保持false。依赖通过任意早期回调访问新表未作穷尽证明，本轮实际原loader/原AP路径用于收敛这一风险。

本版本改变ELF头、初始化入口并增加RX/RW映射，**不能把它当作7字节连拍方案对正在运行的库热改**。即使净增长可以装进某分区，真机部署窗口、备份/回退、完整冷加载与拍摄仍须另验。本轮没有对真机写入此候选。
