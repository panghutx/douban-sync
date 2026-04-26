# Douban Sync

自动从豆瓣 RSS 同步电影和书籍记录到 Hexo 博客的 Python 脚本。

## 功能特性

- 从豆瓣 RSS 解析电影/书籍标记记录
- 自动下载封面图片到本地（解决防盗链问题）
- 支持评分（1-5星）和评语提取
- 增量更新，基于标题去重
- 输出 YAML 格式，适配 Hexo 数据文件

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置豆瓣 ID

编辑 `douban_sync.py`，修改 `DOUBAN_ID`：

```python
DOUBAN_ID = "YOUR_DOUBAN_ID"  # 替换为你的豆瓣 ID
```

获取豆瓣 ID：访问你的豆瓣主页，URL 中的数字即为 ID，如 `https://www.douban.com/people/191612344/`

### 3. 运行脚本

```bash
python douban_sync.py
```

输出示例：

```
2026-04-26 13:45:21 - INFO - 开始同步 movie...
2026-04-26 13:45:21 - INFO - 解析到 2 个有效条目
2026-04-26 13:45:21 - INFO - 无新内容，跳过保存
2026-04-26 13:45:21 - INFO - 开始同步 book...
2026-04-26 13:45:23 - INFO - 新增条目: 被讨厌的勇气
2026-04-26 13:45:23 - INFO - 同步完成，新增 1 条记录
HAS_NEW_CONTENT=True
```

## 输出文件

脚本生成两个 YAML 文件：

```yaml
# source/_data/books.yml
- title: 被讨厌的勇气
  cover: /images/douban/xxx.jpg
  date: 2026-04-26
  rating: 4
  comment: 很有启发的一本书

# source/_data/movies.yml
- title: 肖申克的救赎
  cover: /images/douban/xxx.jpg
  date: 2025-11-25
  rating: 5
  comment: 希望是美好的事物
```

图片保存在 `source/images/douban/` 目录。

## 配置项

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `DOUBAN_ID` | 豆瓣用户 ID | 需手动设置 |
| `DATA_FILES` | YAML 输出路径 | `source/_data/movies.yml`, `source/_data/books.yml` |
| `IMAGE_DIR` | 图片保存目录 | `source/images/douban` |
| `DEFAULT_COVER` | 默认封面图 | 远程 URL |

## GitHub Actions 自动同步

在 Hexo 博客仓库中添加 `.github/workflows/douban-sync.yml`：

```yaml
name: Douban Sync

on:
  schedule:
    - cron: '0 19 * * 0'  # 每周一凌晨 3:00 (北京时间)
  workflow_dispatch:

permissions:
  contents: write

jobs:
  sync:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.x'
      - run: pip install -r tools/requirements.txt
      - run: python tools/douban_sync.py
      - run: |
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git add source/_data/movies.yml source/_data/books.yml
          git commit -m "chore: sync douban data [skip ci]" || echo "No changes"
          git push
```

## 技术实现

- **RSS 解析**：使用 `feedparser` 解析豆瓣 RSS
- **HTML 解析**：使用 `BeautifulSoup` 提取封面、评分、评语
- **图片下载**：设置 Referer 绕过豆瓣防盗链，URL hash 命名避免重复
- **数据管理**：增量合并，基于标题去重

## 相关文章

[豆瓣 RSS + Hexo：打造自动同步的书影音记录页](https://youngsay.cn/posts/douban-hexo-sync)

## License

MIT