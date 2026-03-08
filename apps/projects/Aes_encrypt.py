from base64 import b64encode, b64decode
import hashlib
from Crypto.Cipher import AES
import json
import random
import string
from Crypto.Util.Padding import pad, unpad


def keygen(length=16):
    """生成随机密钥"""
    return "".join(random.sample(string.ascii_letters + string.digits, length))


def encrypt(raw, key):
    raw = json.dumps(raw)
    cipher = AES.new(key.encode(), AES.MODE_ECB)
    encrypted_text = cipher.encrypt(pad(raw.encode(), AES.block_size))
    return b64encode(encrypted_text).decode()


def decrypt(enc, key):
    enc = b64decode(enc)
    cipher = AES.new(key.encode(), AES.MODE_ECB)
    decrypted_text = unpad(cipher.decrypt(enc), AES.block_size)
    decrypted_text = decrypted_text.decode()
    return json.loads(decrypted_text)
