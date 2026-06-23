import pymysql
from config import Config

def get_db_connection():
    """
    创建并返回一个到MySQL数据库的连接
    :return:数据库连接对象
    """
    return pymysql.connect(
        # 数据库连接参数从配置文件读取
        host=Config.MYSQL_HOST,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        database=Config.MYSQL_DB,
        charset='utf8mb4'
    )

def save_to_mysql(movies):
    """
    批量保存电影数据到Mysql数据库
    :param movies:电影数据列表
    :return:无返回值
    """
    # 获取数据库连接对象
    conn = get_db_connection()
    # 创建游标对象，用于执行sql语句和获取结果
    cursor = conn.cursor()

    # 定义sql的insert语句
    sql = """
    INSERT INTO movies 
    (title, year, genre, director, duration, rating, country, actors, summary, comments)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON DUPLICATE KEY UPDATE  -- 防止重复插入
        -- 如果已存在，只更新评分和评论内容，其他字段保持不变
        rating = VALUES(rating), 
        comments = VALUES(comments) 
    """

    # 成功插入数据库的电影数量
    success_count = 0
    # 遍历电影列表，逐条插入
    for m in movies:
        try:
            #执行sql语句
            cursor.execute(sql, (
                m['title'], m['year'], m['genre'], m['director'],
                m['duration'], m['rating'], m['country'], m['actors'],
                m['summary'], m['comments']
            ))
            success_count += 1
        except Exception as e:
            print(f"插入失败 [{m['title']}]: {e}")

    conn.commit() # 提交事务
    cursor.close() # 关闭游标
    conn.close() # 关闭连接
    print(f"成功插入 {success_count}/{len(movies)} 部电影")

def query_data(sql, params=None):
    """
    通用数据库查询函数，返回字典格式结果
    :param sql: SQL 语句
    :param params: 可选参数
    :return:
    """
    if params is None:
        params = ()

    # 获取数据库连接对象
    conn = get_db_connection()
    # 创建游标对象，用于执行sql语句和获取结果
    cursor = conn.cursor(pymysql.cursors.DictCursor)

    try:
        cursor.execute(sql, params) #执行sql语句
        result = cursor.fetchall() # 获取所有查询结果
        return result # 返回查询结果
    except Exception as e:
        print(f"查询失败: {e}")
        return []
    finally:
        cursor.close()
        conn.close()
