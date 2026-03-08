##!/bin/bash
#set -e  # 如果任何命令失败，则退出脚本
### 修改 /etc/hosts 文件
##echo "134.175.213.7 duoinitsdk.ewan.cn" >> /etc/hosts
##echo "134.175.213.7 loginsdk.ewan.cn" >> /etc/hosts
##echo "134.175.213.7 duoaccountsdk.ewan.cn" >> /etc/hosts
##echo "134.175.213.7 inith5sdk.ewan.cn" >> /etc/hosts
##echo "134.175.213.7 minigame.ewan.cn" >> /etc/hosts
#
## 添加 SSH 主机密钥到 known_hosts
#ssh-keyscan -H gitlab.yiwangame.cn >> ~/.ssh/known_hosts
#
## 进入应用目录
#cd /data/apps/qa-platform
#
## 创建日志目录
#mkdir -p /data/apps/qa-platform/supervisor/gunicorn
#mkdir -p /data/apps/qa-platform/supervisor/celery_beat
#mkdir -p /data/apps/qa-platform/supervisor/celery_worker
#
## 启动 supervisord
#supervisord -c supervisord.conf
#
## 创建超级用户
#echo "from django.contrib.auth import get_user_model; User = get_user_model(); User.objects.create_superuser('fulage', '15387395588', '123456')" | python manage.py shell &> /dev/null
#
## 保持容器运行
## tail -f /etc/hosts
#!/bin/bash
set -e  # 如果任何命令失败，则退出脚本
## 修改 /etc/hosts 文件
#echo "134.175.213.7 duoinitsdk.ewan.cn" >> /etc/hosts
#echo "134.175.213.7 loginsdk.ewan.cn" >> /etc/hosts
#echo "134.175.213.7 duoaccountsdk.ewan.cn" >> /etc/hosts
#echo "134.175.213.7 inith5sdk.ewan.cn" >> /etc/hosts
#echo "134.175.213.7 minigame.ewan.cn" >> /etc/hosts

# 添加 SSH 主机密钥到 known_hosts
ssh-keyscan -H gitlab.yiwangame.cn >> ~/.ssh/known_hosts

# 进入应用目录
cd /data/apps/qa-platform

python3 manage.py migrate
# 创建日志目录
mkdir -p /data/apps/qa-platform/supervisor/gunicorn
mkdir -p /data/apps/qa-platform/supervisor/celery_beat
mkdir -p /data/apps/qa-platform/supervisor/celery_worker

# 启动 supervisord
supervisord -c supervisord.conf

# 创建超级用户
echo "from django.contrib.auth import get_user_model; User = get_user_model(); User.objects.create_superuser('fulage', '15387395588', '123456')" | python manage.py shell &> /dev/null

# 保持容器运行
# tail -f /etc/hosts
