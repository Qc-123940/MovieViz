from flask import Flask, render_template, jsonify
import json
from collections import Counter
import jieba
from wordcloud import WordCloud
import matplotlib
import matplotlib.pyplot as plt
import os
from models import query_data

matplotlib.use('Agg')  # 全局设置Matplotlib使用的后端为 'Agg'
plt.switch_backend('Agg') # 确保后端确实被设置为'Agg'

app = Flask(__name__)

# 词云输出目录
WORDCLOUD_FOLDER = os.path.join('static', 'wordclouds')
if not os.path.exists(WORDCLOUD_FOLDER):
    os.makedirs(WORDCLOUD_FOLDER)


@app.route('/')
def index():
    """
    主页面路由处理函数
    :return:所有的可视化数据
    """
    # 获取评分前20的高分电影用于下拉选择生成词云图
    top_movies = query_data("""
        SELECT id, title, year, rating 
        FROM movies 
        WHERE comments IS NOT NULL AND TRIM(comments) != ''
        ORDER BY rating DESC LIMIT 20
    """)

    # 1.电影类型分布图——饼状图
    # 查询电影类型
    genres_result = query_data(
        "SELECT genre FROM movies WHERE genre IS NOT NULL AND TRIM(genre) != ''"
    )
    genre_counter = Counter() # 类型计数器，用于统计各电影类型的出现频率
    # 遍历查询结果，处理每部电影的类型数据
    for row in genres_result:
        # 豆瓣电影类型通常以"类型1/类型2/..."格式存储，所以类型字符串按'/'分割成列表
        parts = [g.strip() for g in row['genre'].split('/') if g.strip()]
        genre_counter.update(parts) # 更新类型计数器
    # 将统计结果转换为ECharts所需的格式
    genre_data = [{'value': v, 'name': k} for k, v in genre_counter.items()]

    # 2.历年平均评分趋势图——折线图
    # 查询电影每年的平均评分并按年份排序
    ratings = query_data("""  
        SELECT year, AVG(rating) AS avg_rating 
        FROM movies 
        WHERE year IS NOT NULL AND rating IS NOT NULL 
        GROUP BY year ORDER BY year
    """)
    # 将查询结果转换为ECharts所需的格式
    rating_years = [str(r['year']) for r in ratings]
    rating_scores = [float(f"{r['avg_rating']:.2f}") for r in ratings]

    # 3.历年电影产量趋势图——折线图
    # 查询每年的电影数量并按年份排序
    counts = query_data("""
        SELECT year, COUNT(*) AS count 
        FROM movies 
        WHERE year IS NOT NULL 
        GROUP BY year ORDER BY year
    """)
    # 将查询结果转换为ECharts所需的格式
    prod_years = [str(c['year']) for c in counts]
    prod_counts = [int(c['count']) for c in counts]

    # 4.电影时长分布图——环形图
    # 查询有效时长范围内的电影（60-300分钟），排除异常数据
    durations = query_data("SELECT duration FROM movies WHERE duration BETWEEN 60 AND 300")
    # 定义时长区间边界（单位为分钟）及各区间对应的标签名称
    bins = [0, 90, 120, 150, 180, 300]
    labels = ['90分钟以下', '90-120分钟', '120-150分钟', '150-180分钟', '180分钟以上']
    dist = [0] * 5 # 初始化计数器，每个区间初始计数为0
    for d in durations:
        dur = d['duration'] # 获取当前电影的时长
        # 寻找当前电影时长落在哪个区间
        for i in range(len(bins) - 1):
            if bins[i] <= dur < bins[i + 1]:
                dist[i] += 1
    # 将统计结果转换为ECharts所需的格式
    duration_data = [{'value': v, 'name': labels[i]} for i, v in enumerate(dist)]

    # 5.制片国家/地区TOP 10图——柱状图
    # 查询所有有效的制片国家/地区
    countries = query_data(
        "SELECT country FROM movies WHERE country IS NOT NULL AND TRIM(country) != ''"
    )
    # 使用Counter统计各国家/地区的出现频率
    country_counter = Counter([c['country'] for c in countries])
    # 获取出现频率最高的前10个国家/地区
    top_countries = country_counter.most_common(10)
    # 提取国家/地区名称列表和对应计数值列表
    country_names = [c[0] for c in top_countries]
    country_vals = [c[1] for c in top_countries]

    # 6.导演作品数量TOP 10图——柱状图
    # 查询所有有效的电影导演
    directors = query_data(
        "SELECT director FROM movies WHERE director IS NOT NULL AND TRIM(director) != ''"
    )
    # 统计每位导演的作品数量
    dir_counter = Counter([d['director'] for d in directors])
    # 获取作品数量最多的前10位导演
    top_dirs = dir_counter.most_common(10)
    # 提取导演姓名列表和对应作品数量列表
    dir_names = [d[0] for d in top_dirs]
    dir_counts = [d[1] for d in top_dirs]

    # 7.演员参演次数TOP10图——横向条形图
    # 查询所有有效的参演演员
    actors_result = query_data(
        "SELECT actors FROM movies WHERE actors IS NOT NULL AND TRIM(actors) != ''"
    )
    actor_list = []
    for row in actors_result:
        # 按'/'分割演员姓名并清洗数据
        names = [a.strip() for a in row['actors'].split('/') if len(a.strip()) > 1]
        # 将当前电影的演员列表添加到列表中
        actor_list.extend(names)
    # 统计每位演员的参演次数，获取前10名
    actor_counter = Counter(actor_list).most_common(10)
    # 提取演员姓名列表和对应参演次数列表
    actor_names = [a[0] for a in actor_counter]
    actor_freq = [a[1] for a in actor_counter]

    # 将处理好的所有数据传递给前端模板
    return render_template('index.html',
                           # 电影类型分布数据
                           genre_data=json.dumps(genre_data),
                           # 历年平均评分趋势数据
                           rating_years=json.dumps(rating_years),
                           rating_scores=json.dumps(rating_scores),
                           # 历年电影产量趋势数据
                           prod_years=json.dumps(prod_years),
                           prod_counts=json.dumps(prod_counts),
                           # 电影时长分布数据
                           duration_data=json.dumps(duration_data),
                           # 制片国家/地区数据
                           country_names=json.dumps(country_names),
                           country_vals=json.dumps(country_vals),
                           # 导演数据
                           dir_names=json.dumps(dir_names),
                           dir_counts=json.dumps(dir_counts),
                           # 演员数据
                           actor_names=json.dumps(actor_names),
                           actor_freq=json.dumps(actor_freq),
                           # 用于词云功能的电影列表
                           top_movies=top_movies  # 传给前端下拉框使用
                          )


def generate_wordcloud(text, output_path):
    """
    生成词云图
    :param text: 电影热评
    :param output_path: 词云图输出路径
    :return:
    """
    # 使用项目根目录下的simhei.ttf
    font_path = os.path.join(os.getcwd(), 'simhei.ttf')

    try:
        # 确保文本不为空
        if not text.strip():
            print("文本内容为空，无法生成词云")
            return False

        # 创建词云对象
        wc = WordCloud(
            font_path=font_path,
            width=800,
            height=400,
            background_color='white',
            max_words=100,
            scale=2,
            collocations=False,
            prefer_horizontal=0.8,
            contour_width=0,
            repeat=False,
            min_font_size=10
        )

        # 生成并保存词云
        wordcloud = wc.generate(text)
        wordcloud.to_file(output_path)
        print(f"词云图已成功保存至: {output_path}")

        return True

    except Exception as e:
        print(f"生成词云失败: {e}")
        import traceback
        traceback.print_exc()

        return False


@app.route('/wordcloud/<int:movie_id>')
def movie_wordcloud(movie_id):
    """
    根据电影ID生成专属热评词云图
    :param movie_id: 电影ID
    :return: 词云图片URL和其他相关信息或错误信息及相应的HTTP状态码
    """
    # 查询电影信息
    movie = query_data("SELECT title, comments FROM movies WHERE id = %s", (movie_id,))
    if not movie:
        return jsonify({"error": "电影未找到"}), 404
    # 查询结果是列表，取出第一个元素
    movie = movie[0]
    title = movie['title']
    raw_text = movie['comments'] or ""

    # 文本清洗并分词
    # 保留字母、数字和空格，移除标点符号和特殊字符
    clean_text = ''.join([c for c in raw_text if c.isalnum() or c.isspace()])
    # jieba精确模式分词
    words = jieba.lcut(clean_text)
    # 过滤单字和常见无意义词
    filtered_words = [w for w in words if len(w) >= 2 and w not in {'电影', '觉得', '非常', '真的', '好看', '一部', '这个', '还是', '但是'}]
    # 用空格连接词语，满足WordCloud的输入格式
    final_text = " ".join(filtered_words)
    # 文本内容过少，无法生成词云图
    if len(final_text.strip()) < 10:
        return jsonify({"error": "该电影暂无足够评论生成词云"}), 400

    # 生成词云路径
    filename = f"wordcloud_{movie_id}.png"
    filepath = os.path.join(WORDCLOUD_FOLDER, filename)
    # 调用generate_wordcloud生成词云图
    success = generate_wordcloud(final_text, filepath)
    if not success:
        return jsonify({"error": "词云生成失败"}), 500
    # 返回图片的URL
    image_url = f"/static/wordclouds/{filename}?t={os.path.getmtime(filepath)}"
    # 返回JSON响应结果
    return jsonify({
        "title": title,
        "image_url": image_url,
        "comment_length": len(raw_text),
        "word_count": len(filtered_words)
    })


@app.route('/update')
def update_data():
    """
    触发爬虫更新数据
    """
    try:
        from spider import crawl_douban
        crawl_douban() # 爬取豆瓣电影Top250所有页面
        return "数据爬取完成！请返回主页查看更新后的图表。<br><a href='/'>返回首页</a>"
    except ModuleNotFoundError:
        return "找不到spider.py，请检查文件是否存在。<br><a href='/'>返回</a>"
    except Exception as e:
        return f"爬取过程出错: {str(e)}<br><a href='/'>返回</a>"


@app.errorhandler(404)
def page_not_found(e):
    return "<h3>页面未找到</h3><p><a href='/'>返回首页</a></p>", 404


if __name__ == '__main__':
    if not os.path.exists('static'):
        os.makedirs('static')
    if not os.path.exists(WORDCLOUD_FOLDER):
        os.makedirs(WORDCLOUD_FOLDER)

    print("正在启动电影数据统计与可视化分析平台")
    print("请先访问 http://127.0.0.1:5000/update 爬取数据")
    app.run(debug=True, host='127.0.0.1', port=5000)