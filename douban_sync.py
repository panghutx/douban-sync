#!/usr/bin/env python3
"""
豆瓣 RSS 同步脚本
自动抓取豆瓣标记的电影和书籍，更新到博客 YAML 数据文件
"""

import feedparser
import yaml
import re
from bs4 import BeautifulSoup
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict
import hashlib
import urllib.request
import logging

# 配置
DOUBAN_ID = "YOUR_DOUBAN_ID"  # 替换为你的豆瓣 ID
RSS_URLS = {
    "movie": f"https://www.douban.com/feed/people/{DOUBAN_ID}/interests?cat=movie",
    "book": f"https://www.douban.com/feed/people/{DOUBAN_ID}/interests?cat=book",
}
DATA_FILES = {
    "movie": "source/_data/movies.yml",
    "book": "source/_data/books.yml",
}
DEFAULT_COVER = "https://offer.youngsay.cn/blog/p480747492.webp"
IMAGE_DIR = "source/images/douban"
LOG_LEVEL = logging.INFO

# 评分映射
RATING_MAP = {
    "力荐": 5,
    "推荐": 4,
    "还行": 3,
    "较差": 2,
    "很差": 1,
}

logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def download_image(url: str, title: str) -> str:
    """
    下载图片到本地

    Args:
        url: 图片 URL
        title: 条目标题（用于生成文件名）

    Returns:
        本地图片路径或默认封面
    """
    if not url or url == DEFAULT_COVER:
        return DEFAULT_COVER

    try:
        # 使用 URL hash 作为文件名，避免重复下载
        url_hash = hashlib.md5(url.encode()).hexdigest()[:10]
        ext = url.split('.')[-1].split('?')[0] or 'jpg'
        filename = f"{url_hash}.{ext}"
        local_path = Path(IMAGE_DIR) / filename

        # 如果文件已存在，直接返回
        if local_path.exists():
            logger.debug(f"图片已存在: {local_path}")
            return f"/images/douban/{filename}"

        # 创建目录
        local_path.parent.mkdir(parents=True, exist_ok=True)

        # 下载图片（设置 Referer 绕过防盗链）
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            'Referer': 'https://www.douban.com/'
        })
        with urllib.request.urlopen(req, timeout=10) as response:
            with open(local_path, 'wb') as f:
                f.write(response.read())

        logger.info(f"下载图片: {url} -> {local_path}")
        return f"/images/douban/{filename}"

    except Exception as e:
        logger.warning(f"下载图片失败: {url}, 错误: {e}")
        return DEFAULT_COVER


def parse_entry(entry: dict, category: str) -> Optional[Dict]:
    """
    解析豆瓣 RSS 条目，提取电影/书籍信息

    Args:
        entry: feedparser 解析的条目
        category: "movie" 或 "book"

    Returns:
        解析后的数据字典，或 None（如果解析失败）
    """
    try:
        # 通过 link 判断类型（豆瓣 RSS 的 cat 参数不可靠）
        link = entry.get("link", "")
        if category == "movie" and "movie.douban.com" not in link:
            return None
        if category == "book" and "book.douban.com" not in link:
            return None

        # 解析标题：格式为 "看过肖申克的救赎" 或 "想看..."
        title_raw = entry.get("title", "")
        status_match = re.match(r"^(看过|读过|在看|在读|想看|想读)(.+)$", title_raw)
        if not status_match:
            logger.warning(f"无法解析标题: {title_raw}")
            return None

        status = status_match.group(1)
        title = status_match.group(2).strip()

        # 只同步"看过"和"读过"的条目
        if status not in ("看过", "读过"):
            logger.debug(f"跳过非完成状态: {status} {title}")
            return None

        # 解析 description HTML
        description = entry.get("description", "")
        soup = BeautifulSoup(description, "html.parser")

        # 提取封面图
        img_tag = soup.find("img")
        cover_url = img_tag.get("src", DEFAULT_COVER) if img_tag else DEFAULT_COVER

        # 下载图片到本地（解决豆瓣防盗链）
        cover = download_image(cover_url, title)

        # 提取评分
        rating = None
        rating_p = soup.find("p", string=re.compile(r"推荐:"))
        if rating_p:
            rating_text = rating_p.get_text()
            rating_match = re.search(r"推荐:\s*(力荐|推荐|还行|较差|很差)", rating_text)
            if rating_match:
                rating = RATING_MAP.get(rating_match.group(1))

        # 提取评语
        comment = ""
        comment_p = soup.find("p", string=re.compile(r"备注:"))
        if comment_p:
            comment_text = comment_p.get_text()
            comment_match = re.search(r"备注:\s*(.+)", comment_text)
            if comment_match:
                comment = comment_match.group(1).strip()

        # 提取日期
        pub_date = entry.get("published_parsed")
        if pub_date:
            date = datetime(*pub_date[:6]).strftime("%Y-%m-%d")
        else:
            date = datetime.now().strftime("%Y-%m-%d")

        # 构建结果，rating 为 None 时不包含该字段
        result = {
            "title": title,
            "cover": cover,
            "date": date,
        }
        if rating is not None:
            result["rating"] = rating
        if comment:
            result["comment"] = comment

        return result

    except Exception as e:
        logger.error(f"解析条目失败: {e}")
        return None


def load_existing_data(file_path: str) -> List[Dict]:
    """
    读取现有 YAML 数据文件

    Args:
        file_path: YAML 文件路径

    Returns:
        现有数据列表，文件不存在时返回空列表
    """
    path = Path(file_path)
    if not path.exists():
        logger.info(f"数据文件不存在，将创建: {file_path}")
        return []

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
            return data if data else []
    except Exception as e:
        logger.error(f"读取 YAML 文件失败: {e}")
        return []


def merge_data(existing: List[Dict], new_items: List[Dict]) -> List[Dict]:
    """
    合并新数据到现有数据（增量追加，去重）

    Args:
        existing: 现有数据列表
        new_items: 新解析的数据列表

    Returns:
        合并后的数据列表（新条目在最前面）
    """
    existing_titles = {item.get("title") for item in existing}
    truly_new = []

    for item in new_items:
        if item.get("title") not in existing_titles:
            truly_new.append(item)
            logger.info(f"新增条目: {item.get('title')}")

    # 新条目放在最前面（按日期倒序）
    return truly_new + existing


def save_data(file_path: str, data: List[Dict]) -> bool:
    """
    保存数据到 YAML 文件

    Args:
        file_path: YAML 文件路径
        data: 数据列表

    Returns:
        是否成功保存
    """
    path = Path(file_path)
    try:
        # 确保目录存在
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)

        logger.info(f"保存数据到: {file_path}")
        return True
    except Exception as e:
        logger.error(f"保存 YAML 文件失败: {e}")
        return False


def sync_category(category: str) -> int:
    """
    同步指定类别的数据

    Args:
        category: "movie" 或 "book"

    Returns:
        新增条目数量
    """
    rss_url = RSS_URLS.get(category)
    data_file = DATA_FILES.get(category)

    if not rss_url or not data_file:
        logger.error(f"未知类别: {category}")
        return 0

    logger.info(f"开始同步 {category}...")

    # 抓取 RSS
    try:
        feed = feedparser.parse(rss_url)
        if feed.bozo:
            logger.warning(f"RSS 解析警告: {feed.bozo_exception}")
    except Exception as e:
        logger.error(f"抓取 RSS 失败: {e}")
        return 0

    # 解析条目
    new_items = []
    for entry in feed.entries:
        item = parse_entry(entry, category)
        if item:
            new_items.append(item)

    logger.info(f"解析到 {len(new_items)} 个有效条目")

    # 加载现有数据
    existing = load_existing_data(data_file)

    # 合并数据
    merged = merge_data(existing, new_items)
    new_count = len(merged) - len(existing)

    # 保存数据
    if new_count > 0:
        save_data(data_file, merged)
    else:
        logger.info(f"无新内容，跳过保存")

    return new_count


def main():
    """主入口"""
    total_new = 0

    for category in ("movie", "book"):
        new_count = sync_category(category)
        total_new += new_count

    logger.info(f"同步完成，新增 {total_new} 条记录")

    # 返回是否有新内容（用于 GitHub Actions 判断是否提交）
    return total_new > 0


if __name__ == "__main__":
    has_new_content = main()
    # 输出标记供 GitHub Actions 使用
    print(f"HAS_NEW_CONTENT={has_new_content}")
