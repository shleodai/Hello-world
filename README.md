# Hello-world
Some of my personal files

## Novel543 授权文本导出

`novel543_export.py` 将指定小说目录中显示的第 200–500 章导出成 UTF-8 简体中文 TXT。程序以目录标题的可见章号为准。它自动合并同章分页，并在缺章、正文缺失或站点返回验证页时停止。TXT 排版参照给定样本：书名、作者行、章标题前空行、正文段首两个全角空格、约 35 字折行。

1. 建立环境：`python3 -m venv .venv && .venv/bin/pip install -r requirements-novel543.txt`
2. 正常访问可用时：`.venv/bin/python novel543_export.py --title '我的右眼是神级计算机' --author '王自律' --output '我的右眼是神级计算机_200-500.txt'`
3. 如果站点要求浏览器验证，可将获授权的 HTML 保存到同一目录：目录页命名 `dir.html`，章节页按原网址命名，如 `8096_200.html`、`8096_200_2.html`。然后运行：`.venv/bin/python novel543_export.py --title '书名' --author '作者' --html-dir ./html --output '书名_200-500.txt'`
4. 如果你有可用的会话 Cookie，可在仓库外创建一个仅自己可读的文本文件，内容为 `cf_clearance=...; PHPSESSID=...`，运行时增加 `--cookie-file /path/to/cookies.txt`。请勿提交该文件；Cookie 可能绑定原浏览器或网络环境，无法保证成功。
5. 测试解析和排版：`.venv/bin/python -m unittest test_novel543_export.py`

输出文件已存在时程序会停止，不会覆盖。每章完成后会写入 `.novel543-cache/`，中断后可用同一命令续跑。默认请求间隔 3 秒；收到 HTTP 429 后会等待并有限重试。`--start`、`--end` 可缩小测试范围；默认范围包含第 200 章和第 500 章，共 301 章。请仅处理获得相应使用许可的文本。
