# 分析文档索引

当前功能成果：[HEVC29.97p／25p](../../report/2026-11-04-fx30-hevc30/README.md) · [四档连拍速度](../../report/2026-11-04-fx30-burst-speed/README.md)。下列静态调查不单独替代原VM验收，实际结果与失败见各成果目录。

[Open Gate深入代码review](../../report/2026-11-04-fx30-opengate/review.md)：五项确证缺陷、原writer额外转换与端到端实施顺序；CP实验及录像功能尚未完成系统验收。

| 文档 | 内容 |
| --- | --- |
| [像素位移原菜单开发](../../report/2026-11-05-fx30-pixel-shift-menu/README.md) | 28B等长派生；原M入口、4/16及18间隔getter/168输入、RAW联动/Off恢复通过；自然快门未成片 |
| [像素位移可行性源调查](../../report/2026-11-05-fx30-pixel-shift/README.md) | 原AP序列/CP Trinity/未压缩RAW规则与组信息消费者；真实位移与稳定反馈、RAW producer仍未闭合 |
| [FX30原生隐藏菜单](../../report/2026-11-05-fx30-hidden-menu/README.md) | 4166主候选/1124有效父/420子项的原资源和产品过滤，连续自拍/包围/RAW/DMF等；共享入口去重、820记录CSV、14项host测试，功能执行未验 |
| [HEVC紧凑ELF](../../report/2026-11-04-fx30-hevc-compact/README.md) | 消除重复原RELA表，新增仅310KiB；237回归与原NTSC/PAL两个VM通过，真机/成片未验 |
| [loader审核](../../report/2026-11-04-fx30-hevc-compact/loader-audit.md) | 原glibc2.25 DT_INIT/RELRO/PHDR指令与新增RW初始化时序 |
| [存储审核](../../report/2026-11-04-fx30-hevc-compact/storage-audit.md) | 22,931,240B增长精确分账、原表无空项/扩展空隙及4232条来源 |
| [真机连拍文件部署](../../report/2026-11-04-fx30-device-burst/README.md) | WBI真实清头、2KB原生pwrite、七字节差异、完整USB读回等于QEMU v7、只读恢复与清理；重启/拍摄待验 |
| [hevc30-menu-binary.md](hevc30-menu-binary.md) | HS菜单、model/exclusion身份、原锁inhibition、统一登记和缓存 |
| [hevc30-quality-binary.md](hevc30-quality-binary.md) | 30/25合法画质、原setter/提示/ENTER路由与原24p保护 |
| [hevc30-consumers-binary.md](hevc30-consumers-binary.md) | 11处普通MPR生产者、原状态通知和远端列表 |
| [hevc30-mpr-matching.md](hevc30-mpr-matching.md) | 共享MPR查询拒绝及修复、原码率/有理帧率表，编码未验收 |
| [hevc30-ntsc-seed.md](hevc30-ntsc-seed.md) | FX30原NTSC/PAL属性、独立种子与实际消费 |
| [native-burst-menu-binary.md](native-burst-menu-binary.md) | 原连拍行、产品规则与菜单有效性 |
| [native-burst-speed-binary.md](native-burst-speed-binary.md) | 原Hi+/Hi/Mid/Lo子项与速度产品支持 |
| [menu-vpool-wait.md](menu-vpool-wait.md) | 已知长时消息池等待，原因与剩余证据 |
| [fx30-bringup-findings.md](fx30-bringup-findings.md) | 更新包/分区、内核启动参数、相机 init 顺序、`libIMDB` 表布局的否定结论、`ld.so.preload` 依赖、应用前沿与单/双 vCPU 现象 |

成果总报告在 [report/2026-11-02-fx30-qemu-bringup](../../report/2026-11-02-fx30-qemu-bringup/README.md)，
机器可读进度在 [validation/2026-11-02-progress.json](../../validation/2026-11-02-progress.json)。
