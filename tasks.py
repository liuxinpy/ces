import time

from celery import Celery
from celery.schedules import crontab

# 实例化应用
# redis url 格式 redis://:password@hostname:port/db_number
app = Celery(
    "tasks",
    broker="redis://:123456@150.158.58.187:6379/7",
    # backend='redis://:123456@150.158.58.187:6379/8'
)
app.conf.timezone = "Asia/Shanghai"


# 添加定时任务
@app.on_after_configure.connect
def setup_periodic_tasks(sender, **kwargs):
    # 每10秒调用一次
    sender.add_periodic_task(10, add.s(1, 2), name="add every 10")

    # 具体某个时间
    sender.add_periodic_task(
        crontab(hour=16, minute=5, day_of_week=6), hello.s(), name="周四21:45分执行"
    )


@app.task
def add(x, y):
    # time.sleep(10)
    print(f"x+y={x + y}")
    # return x + y


@app.task
def hello():
    print("Hello world!")
