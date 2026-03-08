from celery import Celery

app = Celery(
    "proj",
    broker="redis://:jLmQvaW5pdC5kL3JlZG@43.139.39.152:6379/14",
    backend="redis://:123456@150.158.58.187:6379/8",
    include=["proj.tasks"],
)

# 加配置
app.conf.update(result_expires=3600)  # 结果过期时间
