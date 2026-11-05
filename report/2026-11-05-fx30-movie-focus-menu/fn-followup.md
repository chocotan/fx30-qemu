# Fn → 对焦模式补图：当前未通过（2026-11-06）

用户要求补“由 Fn 进入对焦”的截图。本轮用同一 `8d09a190…` 连拍+六字节候选、同一声明支持AF-A/DMF的测试输入实际操作。**目前未能进入原Fn网格或从Fn进入FocusMode，不能把已有MENU五档图称为Fn路径。**

以下是实际按Fn后的原LCD：仍为拍摄HUD。

![实际Fn后仍拍摄页](fn-pressed-shooting-page.png)

## 已有内容型证据

[fn-followup-evidence.json](fn-followup-evidence.json)保留原图与私有原日志摘要、原按键及原动作输出：

- 原Fn为 raw `0x7095`、canonical `0x8d`、`UIBIZ_KEY_TACT_FN`。ON／OFF两条32B事件都已由原App队列接收；没有将“callback返回0”当作界面通过。
- 原转换器按status1／0、repeat0取 `EVENT_INPUT_TACT_FN_ON/OFF`，动作值 `0x80000/0x80001`。原libObj路径支持当前 `from_type=1`；不能据相邻raw编号误判MENU是LANC。
- 三个原模型门 `0x822f630`、`0x822ae98`、`0x8229b80` 实读均0，没有直接清零。
- 对原 `0x16eb0d0` 的透明观察表明：Fn ON时ignored=0、原Fn位0→1、MENU位保持0、原return0；OFF时Fn位1→0、MENU位0、原return0。没有被已定位的同时按住门拦住。
- 随后原 `controller_api::fn_key_action_handler`（`0x17a8134`）只记录到 `screen=0, action=0, return=0x407(SCREEN_NONE)`。并未产生可证明的打开动作1／screen `0xa4` 或 `0xa6`。

诊断插桩只在本机实验的已加载文本中校验前像后转发，原参数／返回照传，不写模型、禁止输出、动作或screen选择；磁盘appFw仍是六字节候选。16B prologue及输入门条件分支转发经过Unicorn寄存器／栈／flags／目标等价检查。私有工具为项目研究目录 `analysis/scratch/fx30-stock-fn/fn-trace.c`，不是设备部署包。不能把观察器安装成功当Fn界面通过。

## 剩余问题与失败保全

目前未闭合的是：**原Fn ON在输入门后为何没有分发到原按下成员回调。** 四组局部状态机（`scr0132_0001/0002/0003`、`scr7286_0001`）的按下包装分别为 `0x23d3484/0x23de984/0x23e5930/0x26b4b74`，传入事件0；释放包装传事件1，定时传事件2。state0的原按下会产生action1，且这些父函数的每个分支最终都会调用原handler，因此不能用“局部状态机静默吞掉ON”解释缺少入口调用。custom-key分发、业务参数名和安全原MENU前置仍unknown；不通过修改action、直接跳screen或清BSS绕过。

首轮Fn后仍HUD，随后长导航出现黑帧，原件保留；另一次完全未按MENU、以ENTER确认启动页的取消项后再Fn，也未出网格，排除了该次由MENU操作造成同时按住的解释。初版观察器因NOLOAD库路径未成功安装，其失败同样保留，修正定位后才取得上述原动作记录。所有本轮实例均明确QMP退出，退出状态另在私有result.json记录；未接真机、真实SD或执行设备写入。

已通过的MENU五档、原getter往返及部署／恢复身份不变。此次发布如实包含Fn未通过的结果，不把它升格为对焦算法或Fn功能完成。后续只沿原事件→状态机→原screen→原LCD继续验证。
