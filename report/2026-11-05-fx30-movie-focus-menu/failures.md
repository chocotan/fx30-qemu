# 原始失败与解决边界

失败原件、原字节与返回码保留在本机实验目录；本文件只交付有限摘要，不公开大日志、CPIO或 Sony 库。最终三次有界验收都另有明确 QMP quit／退出0记录，没有覆盖或重标历史失败。

| 现象 | 证据与原因 | 处理／剩余项 |
| --- | --- | --- |
| 早期 Fn／导航未进入预期页 | `analysis/scratch/fx30-stock-fn/` 的 stock Fn 运行。`0x1ad` 实为 JACK_MULTILANC_DPLUG，不能当 Fn；原 Fn 已确认为 raw `0x7095`／canonical `0x8d` | 最终以原 MENU 为主。未将早期 Fn 截图或 send0计为有效Fn弹窗验收 |
| C3／Pixel Mapping 重复干扰 | `run-20261105-*`、`menu-20261105-205312-stock`；原 libObj RepeatThread 保留按下，App32／callback release不能清其slot | 最终驱动待原输入注册后，经原 Infra20发C3 release。未修改原输入业务或清BSS；原按下生产者来源尚未闭合 |
| stock Focus弹窗黑帧／实例超时 | `menu-20261105-210641-stock`，1200秒超时记录与原黑帧保留 | 未算菜单通过。后来使用有界同源对照完成最终验收，不用后续成功覆盖该次失败；单次黑帧唯一根因未闭合 |
| Lens警告拦住原版及候选 | `menu-20261105-213729-burst-base`，后续 `menu-20261105-221020-burst-movie-focus-mode` 原状态实读：E-mount2、AF possible1，但AF-A／DMF不支持1，whole1 | 原警告是保护生效，不等于“无镜头”。同一显式能力输入上下文下原引擎自行重算whole0；未支持能力的候选负例仍保存并正常退出 |
| 旧收尾一次性cat大量im.log拖慢串口 | 早期大输出诊断／超时均保留，不能用send0宣称干净 | 最终仅读取小型UI owner/status，三次正常QMP退出0；未改原固件业务 |
| 首次证据解析拒绝一行lens-cap读回 | AFA轮次某16B行末紧接内核UDIF告警，原字节完整但严格行尾正则不接收 | 收集器改为接受精确连续16B hex前缀，仍拒绝缺字节／重复／越界；自检涵盖这三类。未补字节或推断缺失数据 |
| 23B区域／Tracking候选撤回 | 用户确认区域不缺，旧组合SHA `8fcddf1a…` 不属于交付 | 最终仅6B mode-only；构建器及设备脚本拒绝旧组合，恢复目标固定为现用七字节连拍v7 |

原件 `runtime/analysis/ui-originals/appFw.so` 保持只读。最终候选菜单／getter已验证；物理AF、真实镜头兼容、S&Q／录像中运行、实机冷启动仍未验证。
