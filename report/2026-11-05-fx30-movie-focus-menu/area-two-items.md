# 视频 Focus Area 何时只见 Center／Expand

用户随后已确认区域齐全；最终六字节补丁不改 Area／Tracking。下面是原显示链的**充分条件调查**，不能据截图断言机身当时就是该设置。

## 已证可产生两项的条件

原 Focus Area 父 owner `0x184`、PID `0x4ba`，普通区域的产品列7与视频 modal 原本开放。显示回调读取十四个独立 Focus Area Limit 枚举，0=NON_LIMITED（允许）、1=LIMITED（限制），并保留当前项。

当前为 Expand（`0x4ba=4`）时，下列输入足以让普通区域列表只剩 Center／Expand：

| Limit 输入 | model PID | 枚举值 |
| --- | --- | --- |
| Wide | `0xcf` | 1，限制 |
| Zone | `0xd0` | 1，限制 |
| Center | `0xd1` | 0，允许 |
| Spot S／M／L | `0xd2`／`0xd3`／`0xd4` | 均1，限制 |
| Expand | `0xd5` | 0或1均可能；当前项被保留 |

这些是共享设置，普通区域的显示回调并非只在 Movie 使用。照片模式也可能受同一 Limit 影响，具体还需叠加其产品／modal／Tracking 条件。十四项全0的本机原种子不符合上述两项配置；没有读到用户实机当时的 Limit。

## 为什么不能用其它常见情形直接解释

定点复核原 `0x615-in` 的48个 island、616条出现记录（166条 op6、450条 op3），没有发现另一个**单一上下文**恰好抑制 Wide／Zone／Spot、同时保留 Center／Expand。这是有界否定结论，不排除多个未知状态组合。

- De-Squeeze 非 Off：原 `0x299` 的 Movie 状态抑制 Zone／Center／Spot／Expand／Tracking／whole；官方说明锁 MF／Wide，不匹配目标两项。
- Digital zoom：`0xa4 / 0xe97` 的原行也抑制 Expand／whole；官方说明非光学变焦时不能自由设置区域，不匹配正常可选两项。
- 只中心镜头：`0x86 / 0xe40` 同样抑制 Expand／whole。
- Movie Auto：`0x100 / 0x10fd` 抑制 Center／Expand，官方 Intelligent Auto 对应锁 Wide，也不符。

**隐藏与禁止分开：**原 `0x1dc6090` 的列表枚举以产品／display／modal 判定是否加入，false跳过行并不增数量；Limit走此隐藏链。逐值 inhibit 由 `0x1dc0fc0` 等独立查询，原 presenter 在 `0x247c6d8` 调 `0x1dcb45c`、随后把结果写入行状态，不按结果跳过或递减列表；选择门也拒绝禁止值。因此不能把 op6 禁止一律说成“从列表隐藏”。最终灰色像素未作这些上下文的运行验收。

截图上下箭头不能证明完整列表只有两项，也不能排除滚动。原父静态计数6含 Tracking，不等于当时过滤后数量；运行 viewport、滚动偏移及完整列表计数未读回。Center名称沿用户对截图的确认，不另凭图标重判。

## 最短原菜单核查

1. 保留同一 Movie STBY、镜头和模式，上下浏览 Focus Area 全部不同项并拍下，再 MENU取消，先区分完整列表与 viewport。
2. 打开 `MENU → 对焦 → 对焦区域 → 对焦区域限制`，拍下现有勾选。Wide／Zone／Spot S/M/L 未勾，足以匹配上述过滤。需要最小前后对照时，只新增 Wide 勾选并确认，回同页观察，再按原照片恢复；先保留注册区域设置，不作重置。
3. 若 Limit 全勾仍异常，记录 De-Squeeze Display、非光学变焦／Zoom Range、曝光模式与镜头型号。无需固件写入。

原件为 FX30 6.01 appFw，79,032,104 B，SHA `72d9136ff0ace1a10220f3da354fb61b1b8aa61236b62f5a42d5cbe4afb24883`。本轮没有真机或 Area 修改；原48 island／616行字节、显示回调与 presenter 证据保留在本机 `analysis/scratch/fx30-focus-movie/area-two-items-evidence.json`，不打包原始日志／镜像。补丁的完整差分仍只有六处模式修改。

官方依据：[Focus Area](https://helpguide.sony.net/ilc/2220/v1/en/contents/TP1000867623.html)、[Focus Area Limit](https://helpguide.sony.net/ilc/2220/v1/en/contents/TP1000883895.html)、[De-Squeeze Display](https://helpguide.sony.net/ilc/2220/v1/en/contents/TP1001106329.html)。官方页面持续更新；不将所有新倍率反推为旧固件开放。实际截图根因保留 unknown。
