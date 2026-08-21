# 科研工作台 · Research Workbench

一个为科研工作者设计的本地优先（local-first）科研管理工作台。纯前端 + 轻量 Python server，零依赖、双击即用，数据存在浏览器本地。

## 为什么做这个

科研工作者的日常被碎片化的工具割裂：实验记录在 Word、文献在 Zotero、试剂在 Excel、小鼠在手写本、想法在微信收藏、写作在 Overleaf。这个工作台把这些场景收拢到一个界面，**数据始终在你自己的电脑上**，不依赖任何云服务。

## 特性

- **16 个模块**：今日任务、科研日历、研究项目、实验中心、Protocol 库、流式抗体库、试剂订购、试剂库存、小鼠统计、文献库、写作中心、学术资料库、投稿管理、学术产出、科研复盘、系统设置
- **论文写作平台**：八图骨架管理，claim → 实验 → 结果 → 文献的完整证据链追踪
- **文献库集成**：支持 Zotero 本地 API 同步 + 文件夹扫描两种方式
- **影响因子标注**：内置 29 本主流期刊 IF 映射，文献自动标注
- **桌面驾驶舱首页**：项目主线进度墙 + 今日聚焦 + 待读文献 + 试剂提醒
- **横向时间轴日历**：21 天滚动窗口，实验/任务一目了然
- **数据自主**：所有数据存在浏览器 localStorage，可随时导出为 JSON 或 frontmatter md
- **深色模式**：支持浅色/深色切换

## 30 秒启动

### 方式一：直接打开（基础功能）

```bash
# 克隆仓库
git clone https://github.com/mcelvfager539-cpu/research-workbench.git
cd research-workbench

# 直接用浏览器打开 index.html
open index.html        # macOS
xdg-open index.html    # Linux
start index.html       # Windows
```

基础功能（任务/实验/项目/小鼠/写作等）不需要 server，打开即用。

### 方式二：启动本地 server（完整功能，含文献库同步）

```bash
# 启动 server（Python 3.8+，无需安装第三方库）
python3 workbuddy_server.py

# 浏览器打开
open http://127.0.0.1:8766/
```

完整功能包括：
- **文献库 → 从 Zotero 同步**：需要 Zotero 桌面版运行 + 设置 → 高级 → 勾选「允许其他应用与本机 Zotero 通信」
- **文献库 → 扫文献文件夹**：设置环境变量 `RESEARCH_LIBRARY_ROOT` 指向你的文献目录

```bash
export RESEARCH_LIBRARY_ROOT="/path/to/your/library"
python3 workbuddy_server.py
```

## 技术架构

```
research-workbench/
├── index.html              # 科研工作台主页（16 模块）
├── paper-platform.html     # 论文写作平台（八图骨架）
├── workbuddy_server.py     # 本地 server（Zotero 中转 + 文件夹扫描）
├── docs/
│   ├── getting-started.md  # 10 分钟上手指南
│   └── platform-overview.md # 平台各模块说明
├── LICENSE                 # MIT
└── README.md
```

**技术栈**：
- 前端：原生 HTML / CSS / JavaScript（无框架、无构建工具、无 npm 依赖）
- 后端：Python 标准库（`http.server` + `urllib`，无第三方依赖）
- 存储：浏览器 localStorage
- 同步：frontmatter md 文件（可选导出）

## 自定义

### 添加你自己的项目数据

打开 `index.html`，找到 `function seed()`（第 339 行附近），函数返回的 demo 数据就是首次打开时看到的种子内容，替换为你自己的项目信息即可。所有数据结构都在其上方的 `const SCHEMAS = {` 对象中定义，字段一目了然。

### 修改配色

编辑 `<style>` 顶部的 CSS 变量：

```css
:root{
  --accent:#10b981;       /* 主色 */
  --accent-soft:#ecfdf5;  /* 浅色背景 */
  --bg:#fafdfb;           /* 页面背景 */
  --card:#ffffff;         /* 卡片背景 */
  /* ... */
}
```

### 添加新的 IF 期刊

编辑 `workbuddy_server.py` 中的 `IMPACT_FACTORS` 字典，添加你的期刊映射。

平台各模块的详细说明见 [docs/platform-overview.md](docs/platform-overview.md)，快速上手见 [docs/getting-started.md](docs/getting-started.md)。

## 适配场景

- 生命科学/医学研究者的日常 lab 管理
- 需要追踪 claim → 实验 → 结果证据链的论文写作
- 有大量文献需要管理阅读进度的研究者
- 希望数据完全自主、不依赖云服务的用户

## 局限

- 数据存在浏览器 localStorage，**换浏览器/清缓存会丢失**——请定期用「导出」功能备份
- 不支持多设备实时同步（可通过导出 md 文件 + git 手动同步）
- 暂不支持移动端原生 app（响应式布局可手机访问，但体验以桌面为主）

## 致谢

这个工作台在 AI4S 论坛分享后，收到很多同行的反馈和建议，在此一并感谢。

## License

MIT — 随意使用、修改、分发。
