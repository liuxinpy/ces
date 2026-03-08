"""
============================
Project: HttpTest
Author:益世界- 弗拉格
Time:2023/6/19 14:02
E-mail:fulage@ewan.cn
Company:益世界
Site: https://www.yiworld.com/
============================
"""

import binascii
import time
import rsa
from faker import Faker
import requests
from jsonpath import jsonpath

import base64
from Cryptodome.Cipher import AES

fk = Faker(locale="zh_CN")


# 将原始的明文用空格填充到16字节
def pad(data):
    pad_data = data
    for i in range(0, 16 - len(data)):
        pad_data = pad_data + " "
    return pad_data


# 将明文用AES加密
def AES_en(key, data):
    # 将长度不足16字节的字符串补齐
    if len(data) < 16:
        data = pad(data)
    # 创建加密对象
    AES_obj = AES.new(
        key.encode("utf-8"), AES.MODE_CBC, "0102030405060708".encode("utf-8")
    )
    # 完成加密
    AES_en_str = AES_obj.encrypt(data.encode("utf-8"))
    # 用base64编码一下
    AES_en_str = base64.b64encode(AES_en_str)
    # 最后将密文转化成字符串
    AES_en_str = AES_en_str.decode("utf-8")
    return AES_en_str


def AES_de(key, data):
    # 解密过程逆着加密过程写
    # 将密文字符串重新编码成二进制形式
    data = data.encode("utf-8")
    # 将base64的编码解开
    data = base64.b64decode(data)
    # 创建解密对象
    AES_de_obj = AES.new(
        key.encode("utf-8"), AES.MODE_CBC, "1234567887654321".encode("utf-8")
    )
    # 完成解密
    AES_de_str = AES_de_obj.decrypt(data)
    # 去掉补上的空格
    AES_de_str = AES_de_str.strip()
    # 对明文解码
    AES_de_str = AES_de_str.decode("utf-8")
    return AES_de_str


def random_mobile():
    """随机生成手机号"""
    return fk.phone_number()


def random_name():
    """随机生成中文名字"""
    return fk.name()


def random_ssn():
    """随机生成一个省份证号"""
    return fk.ssn()


def random_addr():
    """随机生成一个地址"""
    return fk.address()


def random_city():
    """随机生成一个城市名"""
    return fk.city()


def random_company():
    """随机生成一个公司名"""
    return fk.company()


def random_postcode():
    """随机生成一个邮编"""
    return fk.postcode()


def random_email():
    """随机生成一个邮箱号"""
    return fk.email()


def random_date():
    """随机生成一个日期"""
    return fk.date()


def radom_date_time():
    """随机生成一个时间"""
    return fk.date_time()


def random_ipv4():
    """随机生成一个ipv4的地址"""
    return fk.ipv4()


def get_timestamp():
    """生成当前时间戳"""
    return time.time()


def base64_encode(data: str):
    """base64编码"""
    return base64.b64encode(data.encode("utf-8")).decode("utf-8")


def md5_encrypt(data: str):
    """md5加密"""
    from hashlib import md5

    new_md5 = md5()
    new_md5.update(data.encode("utf-8"))
    return new_md5.hexdigest()


def rsa_encrypt(msg, server_pub):
    """
    rsa加密
    :param msg: 待加密文本
    :param server_pub: 密钥
    :return:
    """
    msg = msg.encode("utf-8")
    pub_key = server_pub.encode("utf-8")
    public_key_obj = rsa.PublicKey.load_pkcs1_openssl_pem(pub_key)  #
    cryto_msg = rsa.encrypt(msg, public_key_obj)  # 生成加密文本
    cipher_base64 = base64.b64encode(cryto_msg)  # 将加密文本转化为 base64 编码
    return cipher_base64.decode()


def get_resp(res, name):
    return jsonpath(res.json(), f"$..{name}")[0]


class AesUtils:
    @staticmethod
    def encrypt(data: str, key: str) -> str:
        key = key.encode("utf8")
        bs = AES.block_size
        pad = lambda s: s + (bs - len(s) % bs) * chr(bs - len(s) % bs)
        cipher = AES.new(key, AES.MODE_ECB)
        data = cipher.encrypt(pad(data).encode("utf8"))
        encrypt_data = binascii.b2a_hex(data)  # 输出hex
        return encrypt_data.decode("utf8")

    @staticmethod
    def decrypt(data: str, key: str) -> str:
        if isinstance(key, str):
            key = key.encode("utf-8")
        aes = AES.new(key, AES.MODE_ECB)
        unpad = lambda date: date[0 : -ord(date[-1])]
        res = bytes.fromhex(data)
        msg = aes.decrypt(res)
        msg = msg.decode("utf-8")
        s = unpad(msg)
        return s
