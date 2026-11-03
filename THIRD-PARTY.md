# 第三方组件

| 组件 | 许可 | 用途 |
| --- | --- | --- |
| QEMU 11.1.2 | GPL-2.0 | 模拟器本体；`runtime/sources/` 内是构建产物，源码在 `source/vendor/qemu-11.1.2.tar.xz`（需自行下载，不入库） |
| dtc / libfdt | GPL-2.0 / BSD-2-Clause | DTB 编译与运行时改写 |
| fwtool（Sony-PMCA-RE） | MIT | DAT/FDAT 解析与 FAT 读取 |
| PyCryptodomex | Apache-2.0 / BSD-2-Clause | FDAT AES 解密 |
| Sony ILME-FX30 开源内核源码 | GPL-2.0（Sony 发布） | **仅作事实核对与文档引用，不随包分发** |
| lincan19540/fx30-firmware-research | CC BY-NC-SA 4.0 | 隐藏连拍 BK4 属性、成对位置与校验和方法；相关离线虚拟配置实现保留署名，不复制其真机/USB写入代码 |

本包不包含任何 Sony 固件、字体、私有设置或虚拟磁盘镜像。
