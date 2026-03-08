#FROM harbor.yiwangame.cn/public/python:qa-v3
#
#MAINTAINER Evan
#
#ENV APP_PATH=/data/apps/qa-platform
#
## 使用 root 用户
#USER root
#
#WORKDIR ${APP_PATH}
#
## 替换yum源为阿里云并安装EPEL仓库和ADB
#RUN sed -i 's|^mirrorlist=|#mirrorlist=|g' /etc/yum.repos.d/CentOS-*.repo && \
#    sed -i 's|^#baseurl=http://mirror.centos.org/centos|baseurl=http://mirrors.aliyun.com/centos|g' /etc/yum.repos.d/CentOS-*.repo && \
#    cat /etc/yum.repos.d/CentOS-Base.repo && \
#    yum makecache && \
#    yum install -y epel-release && \
#    yum install -y android-tools && \
#    yum install -y mesa-libGL && \
#    yum clean all
#
#RUN ls && \
#    pwd
#
#COPY ./ /data/apps/qa-platform
#
#COPY ./start.sh /data/scripts/
#
##COPY ./sonar-scanner/ /data/qa-sonar-qube
##
##COPY ./sonarqube/ /data/qa-sonar-scanner
#
## 将文件复制到 root 用户的 .ssh 目录
#COPY ./src/id_rsa /root/.ssh/
#COPY ./src/known_hosts /root/.ssh/
#
## 确保权限正确
#RUN chmod 600 /root/.ssh/id_rsa && \
#    chmod 700 /root/.ssh
#
#RUN source /etc/profile
#
#VOLUME /data/qa-sonar-qube
#
#VOLUME /data/qa-sonar-scanner
#
#VOLUME /data/apps/script_logs
#
#
#ENV JAVA_HOME=/usr/local/jdk
#ENV JRE_HOME=/usr/local/jdk/jre
#ENV JAVA_FONTS=/usr/local/java/jre/lib/fonts
#ENV CLASSPATH=$JAVA_HOME/lib:$JAVA_HOME/lib/tools.jar
#ENV PATH=$PATH:/usr/local/allure-2.16.1/bin:$JAVA_HOME/bin:$JRE_HOME/bin:/usr/local/python/bin:/data/qa-sonar-qube/bin
#
#RUN pip install --upgrade pip setuptools -i http://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com
#RUN pip install wheel -i http://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com
#RUN pip install -i http://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com --use-pep517 -r requirements.txt
#RUN python3 manage.py migrate
FROM harbor.yiwangame.cn/public/python:qa-v3

MAINTAINER Evan

ENV APP_PATH=/data/apps/qa-platform

# 使用 root 用户
USER root

WORKDIR ${APP_PATH}

# 替换yum源为阿里云并安装EPEL仓库和ADB
#RUN sed -i 's|^mirrorlist=|#mirrorlist=|g' /etc/yum.repos.d/CentOS-*.repo && \
#    sed -i 's|^#baseurl=http://mirror.centos.org/centos|baseurl=http://mirrors.aliyun.com/centos|g' /etc/yum.repos.d/CentOS-*.repo && \
#    cat /etc/yum.repos.d/CentOS-Base.repo && \
#    yum makecache && \
#    yum install -y epel-release && \
#    yum install -y android-tools && \
#    yum install -y mesa-libGL && \
#    yum install -y libpq-devel && \
#    yum clean all

RUN ls && \
    pwd

COPY ./ /data/apps/qa-platform

COPY ./start.sh /data/scripts/

# 将文件复制到 root 用户的 .ssh 目录
COPY ./src/id_rsa /root/.ssh/
COPY ./src/known_hosts /root/.ssh/

# 确保权限正确
RUN chmod 600 /root/.ssh/id_rsa && \
    chmod 700 /root/.ssh

RUN source /etc/profile

VOLUME /data/qa-sonar-qube
VOLUME /data/qa-sonar-scanner
VOLUME /data/apps/script_logs

ENV JAVA_HOME=/usr/local/jdk
ENV JRE_HOME=/usr/local/jdk/jre
ENV JAVA_FONTS=/usr/local/java/jre/lib/fonts
ENV CLASSPATH=$JAVA_HOME/lib:$JAVA_HOME/lib/tools.jar
ENV PATH=$PATH:/usr/local/allure-2.16.1/bin:$JAVA_HOME/bin:$JRE_HOME/bin:/usr/local/python/bin:/data/qa-sonar-qube/bin

RUN pip install --upgrade pip setuptools -i https://pypi-ops.yiwangame.cn/proxpi/index/ --trusted-host pypi-ops.yiwangame.cn
RUN pip install wheel -i https://pypi-ops.yiwangame.cn/proxpi/index/ --trusted-host pypi-ops.yiwangame.cn
RUN pip install -i https://pypi-ops.yiwangame.cn/proxpi/index/ --trusted-host pypi-ops.yiwangame.cn --use-pep517 -r requirements.txt
