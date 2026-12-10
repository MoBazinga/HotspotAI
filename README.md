# 全网热点聚合与 AI 智能分析系统（HotspotAI）

把微博、百度、今日头条、澎湃新闻、网易新闻、抖音、央视、哔哩哔哩等平台的公开热榜抓下来，交给 DeepSeek 按统一的类目和口径写成一份带证据链的分析报告，一键在浏览器里打开。

作者：**墨上烟雨** · 版本 v1.0.0 · MIT License

![工作台](docs/工作台.png)

## 它能做什么

- **多平台聚合**：8 个内置热搜源，每源可抓 5–50 条；支持 `sources/*.py` 插件扩展自定义源。
- **并发抓取**：所有勾选的源用线程池同时抓（默认 8 线程，每线程独立 Session），8 个源 × 15 条约 1–2 秒跑完，不再是逐源排队；单源失败只记日志，不影响其他源。
- **AI 分析报告**：固定 9 类目（时政与治理 / 国际与外交 / 财经与市场 / 科技与产业 / 社会与法治 / 文娱与消费 / 体育 / 天气与生活 / 军事与国防），同事件自动聚合成主题，输出「聚合主题 | 相关热搜 | 核心事件 | 影响与判断」四列表格，末尾给判断句式的趋势总结。
- **热搜可点**：报告里的每条热搜都回填成原始链接，点开直接跳原平台（微博为话题聚合页）。平台前缀写成 `【今日头条】`、`今日头条：` 或标题自带冒号都能正确识别。
- **费用可见**：按 DeepSeek 高峰/空闲两档价目实时估算每次分析的 token 花费，日志里累计显示。
- **定时抓取 + 自动分析**：可添加多个时间点，到点自动抓取并生成报告；可选是否自动用浏览器打开。
- **托盘常驻**：关闭窗口不退出，托盘菜单可「显示主界面 / 立即抓取 / 打开最新报告 / 关于 / 退出」；支持开机自启。

![配置页](docs/配置页.png)

## 三步上手

1. 解压后双击 `HotspotAI.exe`，首次运行会在 exe 同级生成 `config.json`；
2. 进「配置 → AI 分析」填自己的 DeepSeek API Key，点「保存」；
3. 回「工作台」点「开始抓取」，抓完自动生成报告并打开浏览器。

## 报告长什么样

![报告示例](docs/报告示例.png)

## 下载与安装

### 方式一：免安装版（Windows，不用装 Python）

下载 [HotspotAI_v1.0.0_win64.zip](https://github.com/MoBazinga/HotspotAI/releases/download/v1.0.0/HotspotAI_v1.0.0_win64.zip)（47 MB），解压后直接双击 `HotspotAI.exe`。

> 压缩包不含 API Key，不含任何报告数据。`config.json`、`hotspots/` 都在 exe 同级目录，卸载直接删文件夹即可。

### 方式二：从源码运行

```powershell
git clone https://github.com/MoBazinga/HotspotAI.git
cd HotspotAI
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python hotspot_spider.py     # 日常可用 pythonw.exe 启动，不弹黑框
```

依赖只有 PySide6、requests、markdown 三个，`requirements.txt` 里已列明。`.venv/` 是每台机器各自生成的本地环境（体积几百 MB、还带本机绝对路径），按惯例不入库，`.gitignore` 已排除；克隆后按上面两行命令重建即可。

### 自行打包

```powershell
.\.venv\Scripts\python -m PyInstaller --noconfirm --clean --windowed --icon app.ico --name HotspotAI hotspot_spider.py
```

产物在 `dist\HotspotAI\`（单目录模式，约 110 MB）。把 `app.ico` 和 `sources\` 复制到 exe 同级即可。**不要**把 `config.json` 打进包里，避免 API Key 泄露；exe 首次运行会自己生成空白配置。

两个容易踩的坑：

- `--clean` 会先删掉 `dist\HotspotAI`，此时往 `dist\HotspotAI\sources` 复制文件，`Copy-Item` 会把它写成一个**名为 sources 的普通文件**，程序启动时 `os.makedirs` 就会报 `WinError 183`。复制前务必先建目录，目标写成「目录 + 文件名」（`-Destination "$dst\sources\bilibili.py"`）。
- 即便如此也不影响运行：`crawler.py` 里的 `ensure_dir()` 对目录异常做了容错，插件目录有问题只会少一个源，不会让程序打不开。

> 不建议用 `--onefile`：PySide6 单文件模式启动要 10 秒以上，而且和托盘常驻的退出逻辑容易冲突。

## 目录结构

```
HotspotAI/
├─ hotspot_spider.py   # 启动器：创建 QApplication、拉起主窗口
├─ ui_main.py          # 界面层：无边框窗口、工作台/配置两页、托盘、自启、关于
├─ crawler.py          # 数据层：配置、各平台抓取、DeepSeek 分析、HTML 报告渲染
├─ sources/            # 可选插件源，放 *.py 自动加载
├─ docs/               # 截图
├─ app.ico
├─ requirements.txt    # PySide6 / requests / markdown
├─ config.json         # 运行时生成，含 API Key，已在 .gitignore 中
└─ hotspots/           # 报告与 CSV 输出目录
```

`.venv/`（虚拟环境）、`build/`、`dist/`（打包产物）、`hotspots/`（报告）、`config.json`（含 Key）都不入库。

界面与爬虫完全解耦：`crawler.py` 不 import 任何 `QtWidgets`，可以单独在命令行或别的 GUI 里复用。

## 配置项（config.json）

| 键 | 说明 |
| --- | --- |
| `deepseek_api_key` | DeepSeek API Key |
| `top_n` | 每个源抓取条数（5–50） |
| `sources` | 启用的新闻源名称列表 |
| `auto_analyze` | 抓取完成后是否自动生成 AI 报告 |
| `schedule_enabled` / `schedule_times` | 定时抓取开关与时间点（`HH:MM`） |
| `schedule_open_report` | 定时任务完成后是否自动用浏览器打开报告 |
| `autostart` | 开机自启（写 `HKCU\...\Run`） |

## 常见问题

**双击 exe 弹「Unhandled exception in script」**：八成是 `sources` 被误建成了同名文件（打包时复制资源出了错）。删掉整个解压目录重新下载解压即可；当前版本已加容错，正常情况下不会再阻断启动。

**抓取很快但一条数据都没有**：检查网络与代理设置，日志里会逐条打印每个源的失败原因；抖音热榜带第三方兜底，其余源若全部失败通常是本机网络或代理问题。

**报告里的链接点开是话题页**：微博热搜只有「话题」没有单条正文页，链接指向话题聚合页属正常。

**关闭窗口程序还在**：这是托盘常驻设计，从托盘菜单「退出」才会真正结束进程。

## 说明与边界

- 全部请求都是读取各平台**公开热榜接口**的 GET，不登录、不写入、不做任何互动，不影响平台数据和账号权重；风险仅在于请求过频导致本机 IP 被限流（带超时与重试，并发数为 8）。
- 抖音热榜兜底走第三方接口，稳定性不受本项目控制。
- 报告由 AI 生成，事实、数字、人名、机构请以原始报道为准；对外转载时注意原平台版权。
- 微博热搜只有「话题」没有单条正文页，报告里的微博链接指向话题聚合页。

## 更新日志

**v1.0.0**

- 抓取改为线程池并发（8 线程，每线程独立 Session），8 源 × 15 条约 1–2 秒完成；
- 修复标题自带冒号时的超链接失配（改为先认 `【平台】` 前缀，再按真实平台名校验 `平台：` 前缀）；
- 新增「定时任务完成后自动用浏览器打开报告」开关，默认开启；
- 启动阶段目录创建加容错，插件目录异常不再导致程序无法打开；
- 标题栏版本号与版权署名改为白色，深色背景上可读；
- 报告版式重做：渐变头卡、sticky 侧栏目录、表格卡片化、打印样式；
- 补全版权与关于弹窗，MIT 许可。

## License

[MIT](LICENSE) © 2026 墨上烟雨

![关于](docs/关于.png)
