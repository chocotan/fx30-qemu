# 派生CP实验：原录像选模分支0880→5002

**已实现并验证一个等长、8字节的CP选模修改。** 修改后的原Thumb代码实际查询并返回既有3:2模式`0x5002`，原能力拒绝与fallback保留；这回答了“能否修改CP”的代码层问题。**它尚未实现可录制的Open Gate**：完整视场、连续帧、ISP、编码与原MPR保存仍未验收。

**Review更新：**已复现kind23、`a0=1`时，后继原转换把mapper返回的5002改成原模式表不存在的5004，最终lookup=`0xff`。当前候选须先修此问题，不能据局部通过直接接入CP。详见[深入review的R1](review.md#r1--p1kind23后处理把5002改成原模式表不存在的5004)及[反例证据](review-evidence.json)。原198项检查未覆盖这段后处理；旧局部结果保留，不扩大为整链通过。

模式5002的原主帧为**3096×2064**，是优先验证的3K候选；它不是6192×4128的6K模式，也没有通过本轮证明物理完整有效视场。当前菜单QEMU不执行raw CP，故本候选没有被自动stage到guest，默认HEVC／连拍成果不变。

## 修改与边界

| 项目 | 内容 |
|---|---|
| 构建器 | [tools/patch-cp-opengate.py](../../tools/patch-cp-opengate.py) |
| 原件 | CP 17,220,776B；SHA `2877ba56332e9157bfea7610b2ac8561e6edfbea9c26ff8bafa0531f8fe3a247` |
| 输出profile | `fx30-cp-movie-5002-experiment-v1`，长度不变 |
| 派生SHA | `b773ff43e75d34efcad1cb1a2ac031ef3d51a6c4420d398aa8bd08b5b11c2ab3` |
| 唯一修改 | CP VA`0x46bd64`／raw`0x363d64`，`4ff408614ff40866`→`45f2020145f20206` |
| 含义 | 同时修改r1的查询mode及r6的成功返回mode；0880→5002 |
| 保留 | 原能力函数、debug禁止、0820 fallback、其他分支、原传感器表、SetMode／SetRead、启动段头及其余每一字节 |
| 未实现 | 新wire2专用条件、原AP菜单开关、CP系统启动、连续full-FOV、原编码／保存 |

原修改区属于mapper`0x46bc00..0x46bdd4`。它不是“只对一个新aspect值生效”：所有到达该分支的输入都会受影响，部分raw／翻转候选不可用后的fallback也会进入。当前保留为独立实验profile；不能将它与原默认16:9行为混为同一个已完成模式。调用范围与原字段见[CP selector报告](../../docs/analysis/opengate-cp-selector.md)。

## 本轮实际验证

[verify-cp.py](verify-cp.py)先完整重建canonical候选，再用[fx30_cp_cpu.py](../../tools/fx30_cp_cpu.py)执行原mapper、controller getter、vtable能力查询和原mode lookup。没有把能力查询替换成固定成功，也没有MMIO、日志或业务完成stub。

| 局部执行，输入`(0,2,0,0)` | 实际能力查询 | 返回 | 指令数 |
|---|---|---|---:|
| 原CP | 0880 | 0880 | 91 |
| 派生CP | 5002 | 5002 | 196 |
| 派生CP、原blocked-mode fixture=5002 | 5002→0820 | 0820 | 251 |

原／派生件另对`a1=1/4`、`a3=2`和拒绝输入做对照，已测分支的原结果完整一致。这里的四个整数是局部方法输入；本轮没有把它们全部绑定到原UI或某个视频帧率。

然后由host**显式**把返回值交给下一个原方法：原模式selector前缀→原index查表→原descriptor patcher。index由4变19，controller模式由0880变5002；两边都执行154次真实data写，保留265项有序descriptor，最终**25项staged记录不同**。这是两个已执行局部方法间的受控交接，尚未执行原所有中间caller和RTOS任务。

CPU数据默认只读，执行地址和读写均有精确白名单，只有必需栈与目标data可写；非法取指、command/extra修改、硬件地址、超限和不明内存访问均失败。controller／参数／原vtable及全局槽是显式fixture，原constructor没有运行；完整CP启动与真实采样不能由此推导。

结构化结果见[cp-evidence.json](cp-evidence.json)，其SHA-256为`31d63dc09023a8065e4075ba3bbb55cc48d8be1e0c1f14aead1846455b65fa76`。原查询与staging的每个已执行地址范围、输入、指令数和descriptor摘要都在该文件中。

## 复现

从`final/fx30-qemu/`执行，输入用自己取得的FX30 6.01原CP。构建器只用标准库，不会写回原件或制作更新包：

```bash
python3 tools/patch-cp-opengate.py \
  --input /path/to/original/cpapp-b.bin \
  --output runtime/analysis/cp-opengate/cpapp-b.bin \
  --manifest runtime/analysis/cp-opengate/manifest.json
python3 tools/patch-cp-opengate.py \
  --input /path/to/original/cpapp-b.bin \
  --verify runtime/analysis/cp-opengate/cpapp-b.bin
```

已有派生输出需要显式`--force`。原件、输出、verify及manifest之间的原地／符号／硬链接别名拒绝；输出用临时文件、fsync与原子替换，随后全文件读回。原CP、所有未列入白名单字节和启动头保持不变。

局部CPU验证需要可选host工具Unicorn2.1.4。可装到单独实验目录后显式提供`PYTHONPATH`，无需加入guest或修改系统Python：

```bash
python3 -m pip install --target /path/to/cp-cpu-deps unicorn==2.1.4
PYTHONPATH=/path/to/cp-cpu-deps python3 report/2026-11-04-fx30-opengate/verify-cp.py \
  --original /path/to/original/cpapp-b.bin \
  --candidate runtime/analysis/cp-opengate/cpapp-b.bin
```

只观察原31模式的局部查表／descriptor方法时，还可用`tools/fx30_cp_cpu.py --image /path/to/original/cpapp-b.bin`。它的默认CLI不执行本实验mapper；mapper对照由上面的专用验证脚本负责，避免把旧CLI结果当新分支已经消费。

集中测试：**198 passed、5 subtests passed、0 skipped，34.91秒**。其中CP CPU部分34项、构建与canonical CPU验收12项；原152项回归也通过。覆盖错误原件、全部原模式、真正能力回退、非目标分支、拒绝、指令／内存隔离、源保护、篡改及文件别名。测试日志SHA-256：`a8b58c358c63e041f0b75a26ac425d779d159dd665bb0eb0321a7c844c839a71`。guest未修改，未重复其构建或菜单VM。

## 尚需接通

1. 原AP的3:2选择与CP协议两端、实际REC及receiver→mapper的完整现场参数；目前8B补丁不按新wire2开关。
2. 原CP系统或明确功能counterpart中的读出、时变full-FOV帧、正确ISP source/target/canvas/stride与lease；SetRead本来接受5002，其AGC/AGD转换不是连续采样证明。
3. 普通MPR／CreateCh／二级配置的新3:2tuple、真实buffer、编码器消费，原MPR/Fsys写虚拟卡后独立解码。

真实bootloader对派生件的长度／校验／认证仍未验证；详见[镜像加载契约](../../docs/analysis/opengate-cp-image-contract.md)。本候选保持等长且未占用EOF/BSS，不提供真机刷写文件。当前`cp_patch_cpu_verified=true`，`cp_system_boot_verified`、`opengate_verified`、`capture_verified`、`recording_verified`均保持false。
