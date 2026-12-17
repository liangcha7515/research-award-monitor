# 科研信息监测中心

[查看采集记录与下载预览](https://github.com/liangcha7515/research-award-monitor/actions/workflows/monitor.yml) · [基金委项目指南](https://www.nsfc.gov.cn/p1/3381/2824/zntg.html)

当前监测国家自然科学基金委员会「项目指南」列表首页。程序按文章编号去重，历史记录在来源翻页后继续保留。范围限于该栏目标准文章链接，不含外部跳转、历年全量补采、地方或公司内部信息。

## 查看结果

1. 打开上方采集记录。默认分支的程序、模板、测试、审核数据或工作流发生变更时会触发一次检查。也可选择 **Run workflow** 手动运行，首次检查请保留发布选项关闭。
2. 查看运行摘要中的解析数、新增数、更新数与累计数。出现红色失败提示时，打开失败步骤查看原因。失败无法说明当天没有新公告。
3. 在成功运行页面的 Artifacts 中下载 `research-watch-preview`，解压后打开 `index.html`。其中 `notices.json` 包含本次成功采集时间。每次预览保留 14 天。
4. 仅当数据发生变化时，程序将 `archive/notices.json` 提交到默认分支。如果分支保护阻止提交，可先查看预览并调整归档方案，无需取消保护。

列表标题如有省略，程序先核对已有的完整标题，再按需读取同一官网的详情页，每次最多读取 20 篇，间隔至少一秒。只有题名前缀相符才补全。详情暂不可用时保留列表题名，并在摘要中列出仍有省略的数量。

## 运行安排

- 计划每天北京时间 08:17 检查一次。GitHub 的定时执行可能推迟，公开仓库连续 60 天没有活动时应检查任务是否仍启用。见 [GitHub 定时任务说明](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)。
- 定时运行和普通推送都不发布网站。若将来要发布，先在 Settings → Pages 选择 GitHub Actions，再手动运行并勾选发布。发布内容仅为该次成功采集后的快照。
- 不发送微信消息，不处理账号、订阅者、组内进度或内部通知。公开仓库仅保存可公开的元数据。
- 时间与资格提示仅采用人工核对后的信息。具体截止时刻未确认时标记为「日期待核对」，详见备注和原文。浏览器按本机时钟换算北京时间，每 30 秒更新申报状态。其余公告不会从标题推断开放与截止日期。

## 本地运行

使用 Python 3.10 或更新版本，采集程序仅依赖标准库。已安装 google-chrome 的环境会同时检查桌面和窄屏布局、筛选与申报状态切换。在仓库根目录执行以下命令。

```sh
python3 -m unittest discover -s tests -v
python3 monitor.py --offline --output preview
python3 monitor.py
```

第二条命令只读取 `verified.json`，生成独立的离线示例。第三条命令请求官网，在 `site/` 生成可浏览的结果，并在数据变化时维护本机归档。请求超时和部分服务器错误最多再试两次。解析不到有效文章时退出并保留旧档。

[离线示例](preview/index.html)可在下载仓库后双击查看，里面的三条样例不会自动写入真实采集结果。样例所用日期及注意事项可对照[中波合作项目](https://www.nsfc.gov.cn/p1/3381/2824/147575.html)、[暑期青年科学家项目](https://www.nsfc.gov.cn/p1/3381/2824/144767.html)和[集中接收通告](https://www.nsfc.gov.cn/p1/3381/2824/99667.html)。
