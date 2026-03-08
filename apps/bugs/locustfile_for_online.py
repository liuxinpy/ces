import binascii
import json
import math
import os
import random
import string
import time
import urllib
from hashlib import md5
from faker import Faker
import redis
from Crypto.Cipher import AES
from locust import events
from locust import HttpUser, task, between, TaskSet, tag, LoadTestShape, FastHttpUser, constant_throughput
from urllib.parse import quote
from queue import Queue

import logging
import os
import time
from logging import handlers
import threading
import colorlog

lock = threading.RLock()

path = os.path.dirname(os.path.abspath(__file__))

log_dir = os.path.join(path, 'log_file')
data_clearn_log = os.path.join(log_dir, 'log.txt')
if not os.path.exists(log_dir):
    os.makedirs(log_dir)


class Logingmodle:
    instance = None

    def __init__(self):
        ...

    def __new__(cls, *args, **kwargs):
        if cls.instance:
            return cls.instance
        with lock:
            if cls.instance:
                return cls.instance
            cls.instance = object.__new__(cls)
            return cls.instance

    def locust_log(self):
        # 创建日志收集器
        locust_log = logging.getLogger(name='locust_log')

        # 创建一个StreamHandler对象，并设置输出格式
        pycharm = logging.StreamHandler()
        pycharm.setFormatter(colorlog.ColoredFormatter(
            '%(log_color)s%(levelname)s:%(message)s'))

        # 收集文件的渠道
        log_file = handlers.TimedRotatingFileHandler(filename=data_clearn_log, interval=1, when='D', backupCount=10,
                                                     encoding='utf8')

        # 日志格式
        ft = " >>>>>>%(asctime)s-%(name)s-%(levelname)s-%(filename)s:%(message)s"

        log_style = logging.Formatter(fmt=ft)

        log_file.setFormatter(log_style)

        # 设置日志的级别
        locust_log.setLevel(logging.INFO)

        # 将日志输出渠道绑定到日志收集器上
        locust_log.addHandler(pycharm)
        locust_log.addHandler(log_file)

        return locust_log


my_logs = Logingmodle().locust_log()

uri = "redis://:jLmQvaW5pdC5kL3JlZG@43.139.39.152:6379/5"
r = redis.from_url(uri)

# login_ponds = [json.loads(item) for item in r.lrange('login_account', 0, -1)]
login_ponds = [{
                'username': 'username',
                'password': '1122122',
                'userid': '332211',
                'device_code': '956e73b515e8f16b'
            }]

headers = {
    'Content-Type': 'application/x-www-form-urlencode'
}
fake = Faker()


def aes_encrypt(data, key):
    key = key.encode('utf8')
    bs = AES.block_size
    pad = lambda s: s + (bs - len(s) % bs) * chr(bs - len(s) % bs)
    cipher = AES.new(key, AES.MODE_ECB)
    data = cipher.encrypt(pad(data).encode('utf8'))
    encrypt_data = binascii.b2a_hex(data)  # 输出hex
    return encrypt_data.decode('utf8')


def aes_decrypt(data, key):
    if isinstance(key, str):
        key = key.encode("utf-8")
    aes = AES.new(key, AES.MODE_ECB)
    unpad = lambda date: date[0:-ord(date[-1])]
    res = bytes.fromhex(data)
    msg = aes.decrypt(res).decode("utf-8")
    s = unpad(msg)
    return s


def md5_16bit(data):
    sign = md5(data.encode("utf-8")).hexdigest()
    print(f"md516bitencode {data} ——> {sign[8:24]}")
    return sign[8:24]


key = 'd38e150ede3cb17f'
key1 = 'cwQ52wanEJkW56Xc'
my_log = my_logs


def generate_random_device_data():
    # 生成随机设备配置参数
    devicecode = ''.join(random.choices('0123456789abcdef', k=16))
    imei = ''.join(random.choices('0123456789', k=15))
    imsi = ''.join(random.choices('0123456789', k=15))
    mac = ':'.join([''.join(random.choices('0123456789abcdef', k=2)) for _ in range(6)])
    model = random.choice(['vivo V2227A', 'Samsung Galaxy S21', 'iPhone 13'])
    oaid = ''.join(random.choices('0123456789abcdef', k=64))
    sysversion = str(random.randint(10, 15))

    device_data = {
        'devicecode': devicecode,
        'imei': imei,
        'imsi': imsi,
        'mac': urllib.parse.quote(mac),
        'model': urllib.parse.quote(model),
        'oaid': oaid,
        'sysversion': sysversion
    }

    return device_data


class InitTaskCase(TaskSet):
    def on_start(self):
        self.client.base_url = "https://duoinitsdk.ewan.cn"

    @task
    def test_init(self):
        url = '/weplay?requestid=2017833'
        device_code = ''.join(random.choices('0123456789abcdef', k=16))
        device_data = generate_random_device_data()
        data = f"appid=2017833&appname=%E8%BF%99%E5%9F%8E%E6%9C%89%E8%89%AF%E7%94%B0&appversion=183.000&appversioncode=183000&channel=1605&companyType=0&cursubvc=334&curvc=634&devicecode={device_code}&ewappdevicekey=&fcm=1&hostsubvc=334&hostvc=634&imei={device_data.get('imei')}&imsi={device_data.get('imsi')}&iosflag=0&language=2&linkid=&mac={device_data.get('mac')}&model={device_data.get('model')}&oaid={device_data.get('oaid')}&packagename=com.chengzhu.zcylt013.esj.tt0&packetid=245714&plat=1&pluginvc=334&protocol=400008&sdkflag=0&sdkmode=0&sdkversionid=634&sign=e7bb68ab02120448a3aaa2c35acdc1c9&superappid=2017833&sysversion={device_data.get('sysversion')}&targetsdkversion=26&tt_channel_id=248399&tt_channel_sdk_v=1.0.0"
        encrypt_data = aes_encrypt(data, key)
        with self.client.post(url=url, data=encrypt_data, headers=headers,
                              catch_response=True, name='初始化') as res:
            try:
                if res.request_meta.get('response_time') > 3000 or not res.request_meta.get('response_time'):
                    res.failure("请求超时")
                # if json.loads(aes_decrypt(res.text, key)).get('status') in [200]:
                #     res.success()
                if json.loads(res.text).get('status') == 200:
                    res.success()
                    # 将 device_code 放入共享队列
                    self.user.device_code_queue.put(device_code)
                else:
                    print(res.text)
                    res.failure("接口失败")
                    # my_log.error(f'接口：初始化{aes_decrypt(res.text, key1)}----status:{res.status}')
            except Exception as e:
                my_log.error(f'接口：初始化，响应：【{res.text}】\n 错误：【{e}】')


class RegisterTaskCase(TaskSet):
    def on_start(self):
        self.client.base_url = "https://duoaccountsdk.ewan.cn"

    def generate_username(self):
        timestamp = int(time.time() * 1000)
        random_chars = ''.join(random.choices(string.ascii_letters + string.digits, k=3))
        random_letter = random.choice(string.ascii_letters)
        user_str = f'{timestamp}{random_chars}{random_letter}'
        return user_str[:20]

    @task
    def test_register(self):

        username = self.generate_username()
        instance = random.choice(login_ponds)
        password = ''.join([str(fake.random_digit()) for _ in range(10)])
        # device_code = random.choice(login_ponds).get('device_code')
        device_data = generate_random_device_data()
        try:

            device_code = self.user.device_code_queue.get_nowait()
        except Exception  as e:
            device_code = instance.get('device_code')
        # url = '/SdkAccount-Interface/account'
        url = '/account'
        data = (
            f'gamenum=-1&sdkflag=0&PRO_REQ_KEY=&language=2&imsi={device_data["imsi"]}&resolution=1080*2318&'
            f'mac={device_data["mac"]}&sdkversionid=644&userpoint=0&PRO_REQ_IP=14.29.123.20&fcm=0&protocol=100002&'
            f'password={password}&appserverid=0&linkid=&sf=-1&devicecode={device_code}&'
            f'resolu=1080*2318&lan=2&sdkver=-1&sysversion={device_data["sysversion"]}&model={device_data["model"]}&'
            f'idfv=&plat=1&oaid={device_data["oaid"]}&packetid=1003839&traceId=&pnum=-1&uname=ewkixto97531&'
            f'iosflag=0&companyType=0&sver=&lnum=&ifg=-1&prt=100002&equip=&appid=2017833&imei={device_data["imei"]}&'
            f'username={username}'
        )
        data = aes_encrypt(data, key1)
        with self.client.post(url=url, data=data, headers=headers,
                              catch_response=True, name='注册') as res:
            try:
                if res.request_meta.get('response_time') > 3000 or not res.request_meta.get('response_time'):
                    res.failure("请求超时")
                # if json.loads(aes_decrypt(res.text, key1)).get('status') in [200]:
                #     res.success()
                if json.loads(res.text).get('status') == 200:
                    res.success()
                else:
                    print(res.text)
                    res.failure("接口失败")
                    # my_log.error(f'接口：注册{aes_decrypt(res.text, key1)}----status:{res.status}')
            except Exception as e:
                print(f'接口：注册，响应：【{res.text}】\n 错误：【{e}】')


class LoginTaskCase(TaskSet):
    def on_start(self):
        self.client.base_url = "https://loginsdk.ewan.cn"

    @task
    def test_login(self):
        # url = '/SdkLogin-Interface/login'
        url = '/login'
        instance = random.choice(login_ponds)
        device_data = generate_random_device_data()
        device_code = random.choice(login_ponds).get('device_code')

        data = (
            f"appid=2017833&appname=%E8%BF%99%E5%9F%8E%E6%9C%89%E8%89%AF%E7%94%B0&appserverid=0&appversion=1.0.0&"
            f"appversioncode=1&channel=1605&companyType=0&cursubvc=342&curvc=642&devicecode={device_code}&"
            f"ewappdevicekey=&fcm=0&hostsubvc=342&hostvc=642&imei={device_data['imei']}&imsi={device_data['imsi']}&"
            f"iosflag=0&language=2&linkid=&mac={device_data['mac']}&model={device_data['model']}&oaid={device_data['oaid']}&"
            f"packagename=com.supersdk.eworld.demo.port&packetid=1003122&password={instance['password']}&plat=1&"
            f"pluginvc=342&protocol=100003&sdkflag=0&sdkmode=0&sdkversionid=642&superappid=2017833&"
            f"sysversion={device_data['sysversion']}&targetsdkversion=30&username={instance.get('username')}&userpoint=0"
        )
        encrypt_data = aes_encrypt(data, key1)
        with self.client.post(url=url, data=encrypt_data, headers=headers,
                              catch_response=True, name='登录') as res:
            try:
                if res.request_meta.get('response_time') > 3000 or not res.request_meta.get('response_time'):
                    res.failure("请求超时")
                # if json.loads(aes_decrypt(res.text, key1)).get('status') in [200]:
                #     res.success()
                if json.loads(res.text).get('status') == 200:
                    res.success()
                else:
                    print(res.text)
                    res.failure("接口失败")
                    # my_log.error(f'接口：登录{aes_decrypt(res.text, key1)}----status:{res.status}----data:{data}')
            except Exception as e:
                print(f'接口：登录，响应：【{res.text}】\n 错误：【{e}】')


class AccountTaskCase(TaskSet):
    def on_start(self):
        self.client.base_url = "https://duoaccountsdk.ewan.cn"

    @task
    def test_account(self):
        # url = '/SdkAccount-Interface/account'
        url = '/account'
        real_name = quote('李胜利')
        id_card = '370883198812256218'
        instance = random.choice(login_ponds)
        device_data = generate_random_device_data()
        data = (
            f'sdkflag=0&curvc=644&channel=1605&pluginvc=344&language=2&imsi={device_data["imsi"]}&'
            f'sessionid=20240423151251dywcbb&cursubvc=344&userid={instance.get("userid")}&'
            f'mac={device_data["mac"]}&sdkversionid=644&superappid=2017833&fcm=1&'
            f'project_protocol=common_400010&ewappdevicekey=&protocol=400010&linkid=&'
            f'appname=%E8%BF%99%E5%9F%8E%E6%9C%89%E8%89%AF%E7%94%B0&devicecode={instance["device_code"]}&'
            f'targetsdkversion=30&sk=cwQ52wanEJkW56Xc&sysversion={device_data["sysversion"]}&'
            f'model={device_data["model"]}&plat=1&hostsubvc=344&oaid={device_data["oaid"]}&'
            f'hostvc=644&packetid=1003839&companyType=0&iosflag=0&packagename=com.tencent.mm.zcylt&'
            f'appversion=1.0.0&appversioncode=1&realname={real_name}&sdkmode=0&appid=2017833&'
            f'idcard={id_card}&imei={device_data["imei"]}'
        )
        data = aes_encrypt(data, key1)
        # print(f'data:{data}')
        with self.client.post(url=url, data=data, headers=headers,
                              catch_response=True, name='实名') as res:
            try:
                if res.request_meta.get('response_time') > 3000 or not res.request_meta.get('response_time'):
                    res.failure("请求超时")
                # if json.loads(aes_decrypt(res.text, key1)).get('status') in [200]:
                #     res.success()
                if json.loads(res.text).get('status') == 200:
                    res.success()
                else:
                    print(res.text)
                    res.failure("接口失败")
                    # my_log.error(f'实名：初始化{aes_decrypt(res.text, key1)}----status:{res.status}')
            except Exception as e:
                res.failure("接口失败")
                print(f"接口url:{url}")
                print(f"接口参数:{data}")
                print(f'接口：实名，响应：【{res.text}】\n 错误：【{e}】')


class UserRun(FastHttpUser):
    # tasks = {InitTaskCase: 10, RegisterTaskCase: 8, LoginTaskCase: 8, AccountTaskCase: 6}
    tasks = [AccountTaskCase]
    wait_time = between(0.3, 1.3)
    host = "https://default.host"
    device_code_queue = Queue()


class MyCustomShape(LoadTestShape):
    step_time = 60 * 3  # 5 分钟一个阶段
    step_load = 500  # 每阶段增加 150 个用户
    spawn_rate = 10  # 每秒新增10个用户
    time_limit = 60 * 18  # 总时间限制 30 分钟

    def tick(self):
        run_time = round(self.get_run_time())
        print(run_time)
        if run_time < self.time_limit:
            current_step = math.ceil(run_time / self.step_time)  # 算出当前处于第几个阶段
            user_count = current_step * self.step_load  # 当前阶段应该有多少用户
            return user_count, self.spawn_rate  # 返回用户数和每秒增加用户数
        else:
            return None


if __name__ == '__main__':
    cmd = "locust -f locustfile_for_online.py --worker --master-host=172.20.16.55  --loglevel INFO"
    # cmd = "locust -f locustfile_for_online.py --web-port 8099 --loglevel INFO"
    # cmd = "locust -f locustfile_for_online.py --master  --expect-workers=1 -L MyCustomShape  --web-port 8088 --loglevel INFO"
    os.system(cmd)
