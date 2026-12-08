# 振动站班次库

校准区 `cal` 保管试验校准记录，采样区 `sample` 保管运行摘要。值班程序可独立更新、删除和落盘任一区。复核程序按键范围读取一个班次的视图。每个目录同一时刻由一个 `Store` 所有，可在同一进程的多个线程使用。重开使用原目录，快照在原进程内有效。

```python
from ridge import Store

store = Store('shift-a')
store.put('cal', 'offset/01', b'-2')
store.put('sample', 'a/001', b'peak=8')
with store.snapshot('sample') as before:
    store.delete('sample', 'a/001')
    store.flush('sample')
    store.compact('sample')
    print(before.scan('a/', 'b/'))  # [('a/001', b'peak=8')]
print(store.scan('sample', 'a/', 'b/'))  # []
```

`put(space, key, value)` 和 `delete(space, key)` 成功返回写入序号，即确认。键为非空 UTF-8 字符串，编码上限 65535 字节。值为至多 16 MiB 的 `bytes`，允许空值。删除缺失键也可确认。`scan(space, start=None, stop=None)` 和快照的 `scan(start=None, stop=None)` 返回升序 `(key, bytes)` 列表，左闭右开，省略端点表示开放边界。`flush(space)` 和 `compact(space)` 有可发布工作时返回 `True`，空操作返回 `False`。快照可显式 `close()`，也可用上下文管理器关闭。

旧班次用目录根部的 `catalog.json`、`tables/` 和 `recovery/` 保存。`fixtures/legacy-v1.json` 是一份固定的旧班次文件镜像，`tests/test_recovery.py` 把十六进制文件内容还原到临时目录后按原入口打开。恢复预留卷为 `recovery/`。用于待落盘写入恢复的临时文件也占这个预算。峰值用文件逻辑长度计，同一文件身份计一次，已摘除但仍打开的文件仍占用。表文件和正式目录属于班次数据卷。

本库以 Python 3.9 或更新版本在支持目录同步和进程强停的 Unix 环境运行。`python3 -B -m unittest discover -s tests -v` 运行原有正常业务套件。`python3 -B incident.py --case paused-reopen` 检查慢校准与快采样同班次重开，`--case stale-delete` 单独检查删除。`--case handoff-before`、`--case handoff-after` 和 `--case torn-tail` 各从新目录开始，各强停一次。源码仓库的运行清单 `.pointwise-runtime.json` 中，`setup` 是初始化命令数组列表，`demo` 和 `verify` 各是一组命令参数。演练实际启动并强停子进程，业务偏差与 I/O、进程控制错误使用不同的退出码。
