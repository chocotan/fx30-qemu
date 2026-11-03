# FX30 HEVC 30p：NTSC 种子与原 movie UI 前置调查

本次为有界、只读静态调查：不启动 VM，不连接真实相机，不修改官方 `Backup.bin`、appFw、主线运行代码或固件。唯一交付是本文。原 UI 当前日本语/PAL50p 为任务给定现状；本文将种子字节、原程序转换和未来 VM 消费验收分别记录，不把静态推导记成运行通过。

## 已确认的官方输入与属性位置

所有路径相对 `final/fx30-qemu/`；scratch 原 appFw 路径相对项目根。

| 输入 | SHA-256 / 大小 |
|---|---|
| `scratch/fx30-qemu-work/usr/lib/appFw.so` | `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883` |
| `runtime/analysis/menu-root/seed-setting/Backup.bin` | `e92ace0c72d9720691c3a997d02bc12f25982bcddfd0813dbb5ff580826656a6`，2253564 B (`0x2262fc`) |
| `scratch/fx30-qemu-work/menu-root/seed-setting/Backup.bin` | 与上述官方种子同 SHA |

使用现有 `analysis/vendor/pmca-adamwuqwq/pmca/backup/__init__.py` 的 BK4 表解析器和 FX30 `tools/fx30-burst-config.py:banks/checksum` 双重校验，第一 bank `[0,0xd2560)`，第二 bank `[0xd3000,0x2262fc)`。两 bank 原 checksum 分别为 `0x018b144b`、`0x0946fd32`。头部 region 字符串均为 `CX96701_ALLLANG`，版本为 `31182_15.2025122501`。ALLLANG 资产身份与 NTSC/PAL 用户设置是不同字段，不能将语言或包 region 直接当视频制式。

| 完整 BKID | bank / 表项文件偏移 | 数据文件偏移 | 属性 / 原值 / reset 值 |
|---|---|---|---|
| `0x010704fd` | 第一 bank / `0x206e6` | **`0x6ea10`** | attr `0x40`；size=maxSize=1；当前 `00`；紧邻 reset `00` |
| `0x02cf013b`（drive） | 第一 bank / `0x2c8f6` | `0x8ef80` | attr `0x60`；1 B；当前/reset 均 `00` |
| `0x02cf02ae`（drive） | 第一 bank / `0x2d1a8` | `0x91690` | attr `0x60`；1 B；当前/reset 均 `00` |

BKID 必须完整传入解析器：`id >> 16` 为 subsystem，`id & 0xffff` 为该 subsystem 的属性索引；不能剥掉高字节。`0x010704fd` 的 subsystem 是 `0x107`，索引是 `0x4fd`。第二 CP bank 不包含本表项。A7C2 参考种子的文件偏移 `0x72654` **不是 FX30 偏移**。

## 校验和约定

BK4 头的 `+0x18`、`+0x1c` 分别为 dataOffset/dataSize；bank 长度为二者相加。`+0x20` 是 little-endian uint32 校验和，计算为该 bank 内除 `[+0x20,+0x24)` 外的逐字节和再取 `& 0xffffffff`。这是加和，不是 CRC 或 SHA。文件有 bank 间对齐间隙，不能把整个 Backup 文件统一求和覆盖第一 bank。

`tools/fx30-burst-config.py` 能提供 bank 范围和 checksum 核对；它只改两个 drive 字节，不能用 `make_burst_backup()` 设置制式。本轮没有调用任何写种子函数。未来独立派生 NTSC 种子应只在内存副本改变经原 getter 确认的制式当前值、重算所属 bank checksum，并逐字节确认 CP bank、reset 值和其余字节不变；不可直接复用 A7C2 文件偏移或修改 burst 属性冒充 NTSC。

## 参考范围与证据边界

A7C2 对照为 `../a7c2-re/report/2026-11-01-hevc30-ntsc-retest/` 的 `scope.md`、`TECHNICAL.md` 与 `metadata/ntsc-seed.json`：该设备 BKID `0x010704fd=1` 经原 getter 转成 NTSC 模型值 0，其独立 initramfs 同时覆盖 `seed-backup.bin` 与 `seed-setting/Backup.bin`。参考实际 UI 的 60p/30p/24p 与后继消费者修复，是 A7C2 的运行证据；不能替代 FX30 原 getter及原 movie mode 的验收。

本轮待补的静态核对：FX30 原 getter、电影模式输入映射、现成设置工具范围及实际加载先后顺序。最终结果将在下文补齐；FX30 NTSC 消费、HEVC30 选择、录像、MP4 与独立解码目前均未运行验证。


## 主线追加：原转换与实际NTSC对照

原 `lib::backup_get_ntsc_pal(...)` 入口为 appFw VA `0x2ec2990`。它调用 `Backup_nread(0x010704fd,...,1)`，在 `0x2ec29c0/0x2ec29c8` 分别判断 Backup 字节0/1；原叶将0转换为模型1（PAL）、1转换为模型0（NTSC），其他值继续原断言。原制式当前地址getter `0x293dc78` 返回 `0x8322cb0`。movie默认基线为general=1，无需调用still桥。

主线已实现 `runtime/analysis/fx30_ntsc.py`，只在独立内存副本修改 `0x6ea10` 并重算第一bank checksum。原官方种子从未写入；派生第一bank checksum为 `0x018b144c`，整个文件仅 `0x20` 和 `0x6ea10` 两字节不同，reset和CP bank不变，派生 SHA=`f2f61dffb5c953ed41e1e89059b71f8e5e6ed3ce29df081da5b73cbfa34f740e`。

`FX30_NTSC=1 tools/stage-ui.py` 在原backup.ko加载前复制独立种子；`run-ui.py --ntsc` 强制与staging制式标志匹配。每次启动前缀改从原 `fx30_session.setup_commands()` 重新生成，已清除旧profile命令在生成脚本中的累积；原始文件和旧失败日志保持原样。

动态基线 `20261104-024517-fx30-ntsc-native-hs-rate-list` 实际选择原XAVC HS4K后，原UI帧率列表显示59.94p、23.98p、119.88p，没有29.97p。这同时证明NTSC输入被原链消费及原HS菜单的30p缺项；不证明HEVC30补丁或编码链完成。原图与对应大日志保存在本机被忽略的menu-runs目录，最终公开验收绑定于对应成果报告。
