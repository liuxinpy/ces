import pymongo
import pymysql

try:
    import cx_Oracle
except ImportError:
    cx_Oracle = None

try:
    import psycopg2
    import psycopg2.extras
except ImportError:
    psycopg2 = None

"""
============================
Project: HttpTest
Author: 益世界- 弗拉格
Time: 2023/6/19 14:02
E-mail: fulage@ewan.cn
Company: 益世界
Site: https://www.yiworld.com/
============================
"""


class DBMysql:
    """MySQL databases"""

    def __init__(self, config):
        config["autocommit"] = True
        self.con = pymysql.connect(**config)
        self.cur = self.con.cursor(pymysql.cursors.DictCursor)

    def execute(self, sql):
        self.cur.execute(sql)
        return self.cur.fetchone()

    def execute_all(self, sql):
        self.cur.execute(sql)
        return self.cur.fetchall()

    def __del__(self):
        self.cur.close()
        self.con.close()


class DBOracle:
    """Oracle databases"""

    def __init__(self, user, name, ip):
        if cx_Oracle is None:
            raise ImportError("cx_Oracle module is not installed. Please install it to use Oracle database.")
        self.con = cx_Oracle.connect(user, name, ip).cursor()

    def execute_all(self, sql):
        result = self.con.execute(sql)
        results = result.fetchall()
        list_result = []
        for i in results:
            list_list = list(i)
            des = self.con.description
            t = ",".join([item[0] for item in des])
            table_head = t.split(",")
            dict_result = dict(zip(table_head, list_list))
            list_result.append(dict_result)
        return list_result


class MongoDb:
    """MongoDB databases"""

    def __init__(self, dbname, host, port, username, password):
        self.myclient = pymongo.MongoClient(host, port)
        self.db = self.myclient.admin
        self.db.authenticate(username, password)
        self.db = self.myclient[dbname]

    def execute_all(self, table, keywords):
        collection = self.db[table]
        results = eval(f"collection.{keywords}")
        return list(results)

    def __del__(self):
        self.myclient.close()


class DBPostgreSQL:
    """PostgreSQL databases"""

    def __init__(self, config):
        if psycopg2 is None:
            raise ImportError("psycopg2 module is not installed. Please install it to use PostgreSQL database.")
        self.con = psycopg2.connect(**config)
        self.cur = self.con.cursor(cursor_factory=psycopg2.extras.DictCursor)

    def execute(self, sql):
        self.cur.execute(sql)
        return self.cur.fetchone()

    def execute_all(self, sql):
        self.cur.execute(sql)
        return self.cur.fetchall()

    def __del__(self):
        self.cur.close()
        self.con.close()


class DBClient:

    def init_connect(self, DB):
        if isinstance(DB, dict):
            self.create_db_connect(DB)
        else:
            for config in DB:
                self.create_db_connect(config)

    def create_db_connect(self, config):
        if not config:
            return
        if not config.get("name"):
            raise ValueError("数据库配置的name字段不能为空！")

        db_type = config.get("type").lower()
        db_config = config.get("config")

        if db_type == "mysql" and db_config:
            dbc = DBMysql(db_config)
        elif db_type == "oracle" and db_config:
            dbc = DBOracle(**db_config)
        elif db_type == "mongodb" and db_config:
            dbc = MongoDb(**db_config)
        elif db_type == "postgresql" and db_config:
            dbc = DBPostgreSQL(db_config)
        else:
            raise ValueError(
                "您传入的数据库配置有误，或者apin目前不支持：{}".format(config)
            )

        setattr(self, config.get("name"), dbc)

    def close_connect(self):
        """断开连接"""
        for db in list(self.__dict__.keys()):
            delattr(self, db)
