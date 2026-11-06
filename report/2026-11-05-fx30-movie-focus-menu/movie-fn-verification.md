# 明确选择 Movie 后再 Fn 看对焦（2026-11-06）

按用户补充要求，本轮先通过**原 Shoot Mode 选择页选中 Movie 并按原 OK 确认**，再按 Fn，进入 Focus Mode。22次请求、66条原输入边均返回0，最终显式QMP退出0、无error。固件和原数据库卡与既有Fn验收相同，没有新增appFw改动。

![原Shoot Mode选择Movie](movie-mode-selected.png)

## 模式证据

不能只凭HUD或图标认定视频模式。本次原UI标题为 **Movie**，下方独立列出S&Q；随后确认原Movie项。原读回如下：

| 原状态 | 原getter／地址 | 当前值 |
| --- | --- | --- |
| Shoot Mode菜单当前值 | `0x1df869c → 0x293aaa4 → 0x83214ac` | `5`，邻接读回也为5；对应原Movie项 |
| general_shooting_mode | `0x293c9e4 → 0x83224fc` | `1`，视频大类；0为still |
| exposure_mode | `0x293d598 → 0x83229cc` | `15`；原 `is_sq_exposure_mode@0x2a4e424` 对15返回false |

因此本轮不是以S&Q页面代替Movie。general和exposure的邻接读回分别为0，已在[原始数值摘要](movie-fn-validation.json)保留，**未将它们写成同步的1/1或15/15**。`0x822edd8` 是模型 `direct_rec`，不是普通视频/S&Q标志。原PRM/exclusion编号与Model编号也不混用：general的Model PID为 `0x730`，exposure为 `0x77b`。

本机验证工具的 `MODE` 是已验证原输入 **raw `0x71c7`／canonical `0x1c0`／UIBIZ_KEY_TACT_EXPOSURE_MODE** 的测试别名，沿原Infra20接收路径发送按下/释放，再由原UI选择。没有调用mode setter或screen函数；不把测试别名当作已经验证的实体MODE按钮布线。此前通用 `0x7027` 在此FX30上下文未打开选择器，保留为否定结果。

## Movie 确认后的 Fn

![Movie模式的Fn面板](movie-fn-panel.png)
![Movie模式Fn对焦列表上端](movie-fn-focus-upper.png)
![Movie模式Fn对焦列表下端](movie-fn-focus-mf.png)

原列表采用滚动视口，两张原图共同显示 **AF-S、AF-A、AF-C、DMF、MF**，没有拼接成一张冒充原LCD。随后原Fn提交并重开MF，live/snapshot读回 **6/6**；过程中Shoot Mode仍为 **5/5**、general当前值仍为1、exposure当前值仍为15。最终恢复初始AF-A **1/1**，再次打开Fn并正常退出。

既有[五档Fn提交/重开验收](fn-followup.md)保持；本轮补齐“先明确选Movie，再Fn”的模式内容证据。机器记录见 [movie-fn-validation.json](movie-fn-validation.json)。

## 最小复现

先按[原首设复现](first-setup-reproduction.md)完成同意与原数据库卡准备，退出原提示回到拍摄页，再发送：

```sh
R=report/2026-11-05-fx30-movie-focus-menu/test-fixtures/menu_request.py
python3 "$R" movie-selector MODE --state
# 必须先查看原截图，确认标题/选中项是Movie；其它焦点按实际原UI调整。
python3 "$R" movie-confirm ENTER --state
python3 "$R" movie-fn FN --state
python3 "$R" movie-focus RIGHT ENTER --state
python3 "$R" movie-focus-mf DOWN DOWN DOWN --state
python3 "$R" movie-mf-commit ENTER --state
python3 "$R" movie-mf-reopen FN ENTER --state
python3 "$R" movie-restore-afa UP UP UP ENTER --state
python3 "$R" movie-fn-final FN --state
python3 "$R" movie-fn-done MENU --state --quit
```

原模式/曝光值由新增 `shooting-general`、`shoot-mode-selection`、`shooting-exposure` 只读日志记录。此序列对应官方种子的初始AF-A和Fn焦点，页面不符必须先核对，不盲发后续键。

## 失败与边界

前一轮 `092848` 额外尝试了照片M往返：照片general0/0已实录，但重开/切回Movie未完成，后来输入邮箱未消费，整轮记失败且QMP0，不计入本次成功。当前干净 `094634` 只采用原Movie选择/确认及之后的Fn结果，**不声称照片↔视频完整切换事务已通过**。

未录制、未试拍、未验证实机AF或镜头运动；`capture_verified=false`、`autofocus_verified=false`。未接真机、真实SD或写入设备。
