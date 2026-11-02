# 范围与授权

- `auth`：用户要求把现有 A7C2 QEMU 运行时移植到 FX30，持续推进到原厂拍摄页面与 MENU 可见并截图；完成前禁止 git commit/push。验收完成后，用户另行要求更新 README 截图并明确授权 push。
- `in_scope`：用户提供的 ILME-FX30 6.01 ALLLANG 官方包，本机隔离 QEMU、派生根文件系统、明确的功能设备模型、虚拟 FAT 文件、原输入回调、原 UI 绘制、内容自检与报告。
- `network_profile`：本次运行不配置 guest 网络；不访问真实相机。
- `out_of_scope`：真实 SD、物理磁盘直通、刷机、真实设备写入、CMOS/镜头/AF 与实际成片。
- `evidence_policy`：原件只读；回复排队、原 AP 消费、实际像素与截图分别验证；失败及被否定结论保留。
- `completion`：同次运行实际出现原厂拍摄页与原厂 MENU，两图内容不同且有原回调、软件像素、ramfb 和 QMP 截图证据。验收时改动尚未提交；后续提交推送按用户的新授权执行，结果可由 Git 历史复核。
