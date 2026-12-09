# Hello-world
Some of my personal files

## Novel543 授权文本导出

`novel543_export.py` 抓取目录中显示的第 200–500 章，自动合并同章分页，并逐章写入缓存；缺章、正文缺失或验证页会使程序停止。`stitch_cached_chapters.py` 按现有 `format_txt.py` 的排版规则将缓存拼为 UTF-8 简体中文 TXT：章标题居中、正文段首两个全角空格、按显示宽度 76 列折行、段落之间空行。书名和作者行可省略。

1. 建立环境：`python3 -m venv .venv && .venv/bin/pip install -r requirements-novel543.txt`
2. 正常访问可用时：`.venv/bin/python novel543_export.py --output '第200-500章.txt'`
3. 如果站点要求浏览器验证，可将获授权的 HTML 保存到同一目录：目录页命名 `dir.html`，章节页按原网址命名，如 `8096_200.html`、`8096_200_2.html`。然后运行：`.venv/bin/python novel543_export.py --title '书名' --author '作者' --html-dir ./html --output '书名_200-500.txt'`
4. 如果你有可用的会话 Cookie，可在仓库外创建一个仅自己可读的文本文件，内容为 `cf_clearance=...; PHPSESSID=...` 或每行以 Tab 分隔的 Cookie 名称和值，运行时增加 `--cookie-file /path/to/cookies.txt`。请勿提交该文件；Cookie 可能绑定原浏览器或网络环境，无法保证成功。
5. 测试解析和排版：`.venv/bin/python -m unittest test_novel543_export.py`
6. 缓存齐全后按既有排版逻辑拼接：`.venv/bin/python stitch_cached_chapters.py --output '第200-500章.txt'`。若抓取脚本已生成同名文件，请先将其改名或移走。

输出文件已存在时程序会停止，不会覆盖。每章完成后会写入 `.novel543-cache/`，中断后可用同一命令续跑。默认请求间隔 3 秒；收到 HTTP 429 后会等待并有限重试。`--start`、`--end` 可缩小测试范围；默认范围包含第 200 章和第 500 章，共 301 章。请仅处理获得相应使用许可的文本。
