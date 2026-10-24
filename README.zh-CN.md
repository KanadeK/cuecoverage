# cuecoverage 中文说明

比较同一媒体、同一时间轴上两条字幕轨的时间覆盖，定位缺失和多出的时段。
先合并重叠及相邻区间，再计算差集；拆分或合并字幕条目不会仅因条数不同而被判为覆盖损失。
不修改源文件，报告不输出台词、文件名或字幕标识符。

需要 Python 3.11+，仅用标准库。从仓库安装，未声明发布到 PyPI：

```console
python -m venv .venv
```

Windows 激活 `.venv\Scripts\activate`，macOS/Linux 使用 `source .venv/bin/activate`。

```console
python -m pip install .
cuecoverage examples/baseline.srt examples/aligned.vtt --fail-on any
python -m cuecoverage examples/baseline.srt examples/missing.vtt
```

第一条示例返回 0；第二条故意返回 1，报告缺失 1200 毫秒、多出 1000 毫秒、原始覆盖率 80%。
所有示例均为合成内容。0=策略通过，1=存在策略指定差异，2=输入/I/O 错误，130=中断。

`--tolerance-ms` 在每个方向扩大对方的区间，用于接受少量抖动；它不是自动对齐。
`--min-span-ms` 控制触发策略的最短差异，短差异仍计入统计。
`--fail-on` 可选 missing（默认）、any、none。`--max-spans` 仅截断详情，不截断统计。
阈值和容差过大可能接受真实损失，需要按工作流设定。

支持严格子集的 UTF-8 SRT/WebVTT；默认每文件最多 16 MiB、20 万字幕。
损坏结构、不支持的格式和 HLS 时间映射会直接失败。空基准文件是错误，空候选文件会
作为零覆盖报告并警告。布局设置和字幕内标记不渲染，也不构成完整格式合规检查。

时间覆盖不等于翻译准确、语音完整或无障碍合规；不同文字可能具有完全相同的时间区间。
不处理音视频、不检测自动偏移、不自动修复。运行不联网，不创建临时字幕文件；
时间和统计本身也可能敏感。完整语义、限制和替代方案见英文 README。

测试：`python -m unittest discover -s tests -v`。卸载：
`python -m pip uninstall cuecoverage`；再清理不需要的虚拟环境、构建产物和输出。
版本 0.1.0，MIT 许可。
