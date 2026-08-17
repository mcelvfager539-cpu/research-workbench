# 快速上手：从零复现你的科研工作台

这份指南面向拿到代码的研究者，10 分钟内跑起来并换成自己的项目数据。

## 1. 启动

### 基础模式（不需要 Python）

```bash
git clone <仓库地址>
cd research-workbench
open index.html   # macOS；Windows 用 start，Linux 用 xdg-open
```

16 个模块（任务/实验/项目/Protocol/抗体/库存/小鼠/写作等）直接可用，数据存浏览器 localStorage。

### 完整模式（含文献库同步）

```bash
python3 workbuddy_server.py
# 浏览器打开 http://127.0.0.1:8766/
```

完整模式额外提供：
- **从 Zotero 同步**：Zotero 桌面版运行中 → 设置 → 高级 → 勾选「允许其他应用与本机 Zotero 通信」→ 工作台文献库点「⇅ 从 Zotero 同步」
- **扫文献文件夹**：指定一个 PDF 文献目录，自动提取元数据入库存

```bash
export RESEARCH_LIBRARY_ROOT="/path/to/your/papers"   # 文献 PDF 所在目录
python3 workbuddy_server.py
```

## 2. 换成你自己的项目数据（3 分钟）

浏览器打开后看到的是 demo 数据（Demo Project）。三步换成你的：

1. **清空 demo**：系统设置 → 导入导出 → 「重置为初始数据」（或手动删除各模块条目）
2. **建你的项目**：研究项目 → + 新建 → 填项目名、起止、优先级
3. **逐模块录入**：实验中心建 E1/E2/…，抗体库录 marker/clone/荧光，小鼠统计录笼位——每个模块右上角「+」

所有数据结构在 `index.html` 的 `SCHEMAS` 对象里定义，想加字段改那里即可。

## 3. 文献库的三种用法

| 方式 | 适合 | 做法 |
|---|---|---|
| Zotero 同步 | 已用 Zotero 管理 | 打开 Zotero → 工作台点同步，自动带 IF 标注和去重 |
| 扫文件夹 | PDF 散放本地目录 | 设 `RESEARCH_LIBRARY_ROOT` 后点扫描 |
| 手动录入 | 少量精读文献 | 文献库 → + 新建 |

IF 映射表在 `workbuddy_server.py` 的 `IMPACT_FACTORS`，往里加你的期刊即可。

## 4. 数据备份（重要）

localStorage 换浏览器/清缓存会丢，务必定期备份：

- **JSON 全量备份**：系统设置 → 导出（建议每周一次）
- **Markdown 导出**：侧边栏「⇪ 导出到共享文件夹」，按模块导出为带 frontmatter 的 md，可进 git 管理版本

## 5. 常见问题

**Q: 换了浏览器数据没了？**
localStorage 按域名+浏览器隔离。用之前浏览器导出 JSON，再到新浏览器导入。

**Q: Zotero 同步报错？**
确认 Zotero 桌面版开着、高级设置里勾了允许通信；同步走本机 8766 端口中转，Zotero 本地 API 在 23119。

**Q: 想改配色/加模块？**
配色在 `index.html` 顶部 `:root` CSS 变量；加模块改 `MODULES` 数组和 `VIEWS` 对象。

**Q: 论文平台和工作台什么关系？**
`index.html` 是日常执行（16 模块），`paper-platform.html` 是论文证据链（L/C/E/R/F 对象管理）。侧边栏互相跳转，写作任务两边同步。
