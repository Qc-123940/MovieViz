import requests
from bs4 import BeautifulSoup
import re
import time
import random
from config import Config
from models import save_to_mysql

# 编译常用正则表达式
RE_YEAR = re.compile(r'\d{4}')  # 匹配年份
RE_DURATION = re.compile(r'(\d+)分钟')  # 匹配时长
RE_COUNTRY = re.compile(r'[^\s,;/]+(?:\s*[^\s,;/]+)*')  # 分割国家/地区


def parse_movie_page(url):
    """
    爬取豆瓣Top250电影列表，并解析每部电影详情页
    :param url:豆瓣Top250电影列表页面URL
    :return:电影信息列表，每部电影为一个字典，包含标题、评分、类型等详细信息；如果请求失败或解析错误，返回空列表
    """
    try:
        # 发送HTTP请求获取页面内容 - 使用Config.SPIDER_HEADERS和Config.SPIDER_TIMEOUT
        resp = requests.get(url, headers=Config.SPIDER_HEADERS, timeout=Config.SPIDER_TIMEOUT)
        # 检查HTTP响应状态
        resp.raise_for_status()
        # 设置响应内容的编码方式
        resp.encoding = 'utf-8'
        # 使用BeautifulSoup解析HTML
        soup = BeautifulSoup(resp.text, 'html.parser')

        # 存储页面的解析结果
        movies = []
        # 查找所有电影条目
        items = soup.find_all('div', class_='item')

        # 遍历电影条目
        for item in items:
            # 获取电影标题
            title_tag = item.find('span', class_='title')
            # 提取纯文本
            title = title_tag.get_text().strip() if title_tag else "未知"

            # 获取进入详情页的跳转链接
            # 从电影条目的<a>标签中提取href属性
            link_tag = item.find('a')
            detail_url = link_tag['href'] if link_tag else None
            if not detail_url:
                continue

            print(f"正在解析: {title} -> {detail_url}")

            # 进入详情页获取详细信息
            movie_info = parse_detail_page(detail_url, title)
            if movie_info:
                # 补充主页面已有信息
                movie_info['title'] = title
                movies.append(movie_info)

            # 使用Config.SPIDER_DELAY配置的延迟区间
            time.sleep(random.uniform(Config.SPIDER_DELAY[0], Config.SPIDER_DELAY[1]))

        return movies

    except Exception as e:
        print(f"请求失败 {url}: {e}")
        return []


def parse_detail_page(detail_url, title=""):
    """
    解析电影详情页，获取导演、演员、类型、国家、年份、时长等详细信息
    :param detail_url:电影详情页URL
    :param title:电影标题
    :return:包含电影详细信息的字典
    """
    try:
        # 发送HTTP请求获取详情页 - 使用Config.SPIDER_HEADERS和Config.SPIDER_TIMEOUT
        resp = requests.get(detail_url, headers=Config.SPIDER_HEADERS, timeout=Config.SPIDER_TIMEOUT)
        # 检查HTTP响应状态
        resp.raise_for_status()
        # 设置响应内容编码方式
        resp.encoding = 'utf-8'
        # 使用BeautifulSoup解析HTML
        soup = BeautifulSoup(resp.text, 'html.parser')

        # 找到包含关键信息的div#info
        info_div = soup.find('div', id='info')
        if not info_div:
            print(f"未找到info区域: {title}")
            return None

        # 获取信息区域的纯文本
        info_text = info_div.get_text()

        # 提取导演信息
        director_match = re.search(r'导演[:：]\s*([^\/\n]+)', info_text)
        director = director_match.group(1).strip() if director_match else ""

        # 提取主演信息
        actors_match = re.search(r'主演[:：]\s*(.+?)(?=\n|$)', info_text)
        actors = actors_match.group(1).strip() if actors_match else ""
        # 清理多余的空格和换行
        actors = re.sub(r'\s+', ' ', actors)

        # 提取类型信息
        genre_match = re.search(r'类型[:：]\s*(.+?)(?=\n|$)', info_text)
        genre = genre_match.group(1).strip() if genre_match else "剧情"  # 默认剧情
        genre = re.sub(r'\s+', ' ', genre)

        # 提取制片国家/地区信息
        country_match = re.search(r'制片国家/地区[:：]\s*(.+?)(?=\n|$)', info_text)
        country = country_match.group(1).strip() if country_match else "未知"
        # 清洗：去除多余空格，保留第一个制片国家
        country_clean = re.split(r'[ /]', country)[0].strip()

        # 提取年份信息
        year_match = soup.find('span', class_='year')
        year_str = year_match.get_text().strip('()') if year_match else None
        try:
            year = int(year_str) if year_str and year_str.isdigit() else None
        except:
            year = None

        # 提取片长信息
        duration_match = re.search(r'片长[:：]\s*(\d+)分钟', info_text)
        duration = int(duration_match.group(1)) if duration_match else 120  # 默认120分钟

        # 提取评分信息
        rating_tag = soup.find('strong', class_='ll rating_num')
        rating_text = rating_tag.get_text().strip() if rating_tag else ""
        try:
            rating = float(rating_text) if rating_text.replace('.', '').isdigit() else None
        except:
            rating = None

        # 提取简介信息
        summary_div = soup.find('span', property='v:summary')
        summary = summary_div.get_text().strip() if summary_div else ""

        # 调用extract_comments提取评论信息
        comments = extract_comments(detail_url + "comments?status=P")

        # 构建并返回电影信息字典
        return {
            'title': title,
            'year': year,
            'genre': genre,
            'director': director,
            'duration': duration,
            'rating': rating,
            'country': country_clean,
            'actors': actors,
            'summary': summary,
            'comments': comments or summary  # 若无评论则用简介生成词云
        }

    except Exception as e:
        print(f"解析详情页失败 {detail_url}: {e}")
        return None


def extract_comments(comment_url):
    """
    抓取热门短评，用于词云分析
    :param comment_url:电影短评页面URL
    :return:合并后的有效评论文本，评论间用"|"分隔
    """
    try:
        # 发送HTTP请求获取短评页面 - 使用Config.SPIDER_HEADERS和Config.SPIDER_TIMEOUT
        resp = requests.get(comment_url, headers=Config.SPIDER_HEADERS, timeout=Config.SPIDER_TIMEOUT)
        # 检查HTTP响应状态
        resp.raise_for_status()
        # 设置响应内容编码方式
        resp.encoding = 'utf-8'
        # 使用BeautifulSoup解析HTML
        soup = BeautifulSoup(resp.text, 'html.parser')

        # 存储有效评论
        comments = []
        # 获取前5条热评
        comment_items = soup.find_all('span', class_='short')[:5]
        # 遍历每条评论提取纯文本
        for c in comment_items:
            text = c.get_text().strip()
            if len(text) > 10: # 只保留长度大于10的评论
                comments.append(text)

        # 合并评论，使用" | "作为分隔符
        return " | ".join(comments)

    except Exception as e:
        print(f"抓取评论失败: {e}")
        return ""


def crawl_douban():
    """
    主函数：爬取豆瓣电影Top250所有页面
    豆瓣Top250采用分页设计，每页25部电影
    """
    # 基础URL
    base_url = "https://movie.douban.com/top250?start={}&filter="
    # 存储所有电影数据的列表(10个页面的movies信息整合在一起)
    all_movies = []

    for start in range(0, 250, 25):
        # 构建当前页URL
        url = base_url.format(start)
        print(f"\n正在爬取第 {start//25 + 1} 页: {url}")
        movies = parse_movie_page(url) # 调用parse_movie_page处理单页电影信息
        all_movies.extend(movies) # 收集当前页电影数据
        # 使用Config.SPIDER_DELAY配置的延迟区间
        wait = random.uniform(Config.SPIDER_DELAY[0], Config.SPIDER_DELAY[1])
        print(f"等待 {wait:.1f} 秒...")
        time.sleep(wait) # 随机等待，避免触发反爬机制

    # 保存到数据库
    if all_movies:
        save_to_mysql(all_movies)
        print(f"\n全部完成！共爬取并存储 {len(all_movies)} 部电影")
    else:
        print("未能获取任何电影数据，请检查网络或反爬机制")