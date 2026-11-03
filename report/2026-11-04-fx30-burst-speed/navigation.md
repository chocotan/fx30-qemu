# 四档速度验收的原 UI 导航

运行从官方种子及默认日语界面开始。`tools/run-ui.py` 每个 `--key` 分别提交按下和释放，保存前后原 QMP 截图；工具退出 0 不单独等于参数已设置。

共同的 13 个按键：

```text
ENTER MENU LEFT DOWN RIGHT LEFT DOWN DOWN DOWN DOWN RIGHT ENTER DOWN
```

含义：取消首设提示，进入 MENU 的拍摄分类，定位 Drive Mode，打开原候选列表，DOWN 高亮连拍项。各步骤必须结合原截图核对，不能对不同初始焦点盲用序列。

接着以 0、1、2、3 次 RIGHT 分别选择 Hi+、Hi、Mid、Lo，然后依次提交 `ENTER MENU MENU ENTER`：确认菜单选择、返回拍摄页、重进 MENU、重开 Drive Mode。原 UI 在左右切换时已通过原 setter 更新当前模型，ENTER 完成菜单确认；这不是仅修改文字的预览。最终原 getter 和重新打开的速度标题应保持目标值；此证据只针对当前会话，不代表冷启动持久化。

额外的一组从 Hi+ 开始，在上述重进后继续 `RIGHT ENTER MENU`，在同一会话改为 Hi，并再次回到拍摄页。最终结果需要同时看到原当前速度值 0→1 与相应两张原拍摄页截图。

| 目标值 | RIGHT 次数 | 确认后菜单截图 | 拍摄页截图 | 重进 Drive Mode 截图 | 输入事件数 |
|---:|---:|---|---|---|---:|
| 0 / Hi+ | 0 | `after-13.png` | `after-14.png` | `after-16.png` | 34；额外改 Hi 后合计 40 |
| 1 / Hi | 1 | `after-14.png` | `after-15.png` | `after-17.png` | 36 |
| 2 / Mid | 2 | `after-15.png` | `after-16.png` | `after-18.png` | 38 |
| 3 / Lo | 3 | `after-16.png` | `after-17.png` | `after-19.png` | 40 |

Hi+ 组的额外变更：`after-17.png` 预览 Hi，`after-18.png` 确认，`after-19.png` 为 Hi 拍摄页。完整运行目录、返回码、原 getter 序列、图片与日志 SHA-256 由同目录 `evidence.json` 绑定。所有截图均来自原帧缓冲；不添加主机文字、不修改像素。
