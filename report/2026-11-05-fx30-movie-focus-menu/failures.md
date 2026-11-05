# 原始失败与解决边界

失败原件、原字节与返回码保留在本机实验目录；本文件只交付有限摘要，不公开大日志、CPIO或 Sony 库。前一轮MENU的三次有界验收和本轮Fn最终干净验收分别另有明确QMP quit／退出0记录，没有覆盖或重标历史失败。

| 现象 | 证据与原因 | 处理／剩余项 |
| --- | --- | --- |
| 早期 Fn／导航未进入预期页 | `analysis/scratch/fx30-stock-fn/` 的 stock Fn 运行。`0x1ad` 实为 JACK_MULTILANC_DPLUG，不能当 Fn；原 Fn 已确认为 raw `0x7095`／canonical `0x8d` | 早期以MENU为主的结果保留；2026-11-06完成原首设后Fn已另行通过，见[恢复报告](fn-followup.md) |
| C3／Pixel Mapping 重复干扰 | `run-20261105-*`、`menu-20261105-205312-stock`；原 libObj RepeatThread 保留按下，App32／callback release不能清其slot | 旧MENU验收曾经原Infra20发release。后续原GPIO生产者已闭合并改为bank17 bit18初始高电平，最终不发人工C3边沿；详见恢复报告 |
| stock Focus弹窗黑帧／实例超时 | `menu-20261105-210641-stock`，1200秒超时记录与原黑帧保留 | 未算菜单通过。后来使用有界同源对照完成最终验收，不用后续成功覆盖该次失败；单次黑帧唯一根因未闭合 |
| Lens警告拦住原版及候选 | `menu-20261105-213729-burst-base`，后续 `menu-20261105-221020-burst-movie-focus-mode` 原状态实读：E-mount2、AF possible1，但AF-A／DMF不支持1，whole1 | 原警告是保护生效，不等于“无镜头”。同一显式能力输入上下文下原引擎自行重算whole0；未支持能力的候选负例仍保存并正常退出 |
| 旧收尾一次性cat大量im.log拖慢串口 | 早期大输出诊断／超时均保留，不能用send0宣称干净 | 最终仅读取小型UI owner/status，三次正常QMP退出0；未改原固件业务 |
| 首次证据解析拒绝一行lens-cap读回 | AFA轮次某16B行末紧接内核UDIF告警，原字节完整但严格行尾正则不接收 | 收集器改为接受精确连续16B hex前缀，仍拒绝缺字节／重复／越界；自检涵盖这三类。未补字节或推断缺失数据 |
| 23B区域／Tracking候选撤回 | 用户确认区域不缺，旧组合SHA `8fcddf1a…` 不属于交付 | 最终仅6B mode-only；构建器及设备脚本拒绝旧组合，恢复目标固定为现用七字节连拍v7 |
| 新首设被媒体流程抢占 | 早期Language构造成功后被30060相关流程切到248/rep_boot；每轮都换回空白虚拟卡 | 保留原AP实际写入的数据库卡后，官方未同意配置自然显示Language；并非清caution或直接开screen |
| 关闭像素映射通知偏好无效 | 官方通知偏好原本current/reset均01，App同样为1；原产品不支持该菜单时默认允许通知 | 无效helper已撤，未伪写执行状态或日期；原Cancel真正写入的通知日期及下一启动due0反例保留 |
| fn-trace导致MENU黑帧 | 同一配置无库对照MENU/语言列表正常；所查完整ABI未发现漏参，具体干扰原因仍unknown | 最终完全撤除；局部prologue测试不等于整个C观察器透明 |
| 首轮原首设/Fn成功后的采样超时 | `menu-20261106-051622…` 已有原隐私0→1→2、Fn、AF-S0/0/HUD，但后续Backup采样无完成marker，最终QMP0 | 整轮仍记失败。纯内存helper撤无关Sony依赖、Backup改按需，另跑干净最终29请求/94输入、五档Fn往返和正常退出，未覆盖原失败 |
| 原卡导出首次解析失败 | guest为SHA2-256名称，6行base64末尾紧接确切UDIF-1022告警，原日志/两条原SHA完整 | 仅重解析保留原字节，严格gzipCRC/128MiB/双SHA/host读回及FAT11项通过；未补造缺失字节 |
| 可选无卡RM接口未恢复首设 | 原RM收到present0/type0/完整初始通知，但原UI报Slot1不可读；保留原后端的对照同样失败 | 38host场景与原接收仅证明RM接口，不声称全设备无卡；Fn最终仍用原AP生成的有卡数据库 |
| 原Initialize最终确认未推进 | 无插桩且介质稳定后，最终Execute仅保持选中，再次ENTER仍未重启 | 不算初始化完成；原MENU实际返回Setting Reset页后才正常QMP退出，未绕开原保护 |

原件 `runtime/analysis/ui-originals/appFw.so` 保持只读。最终候选菜单／getter已验证；物理AF、真实镜头兼容、S&Q／录像中运行、实机冷启动仍未验证。
