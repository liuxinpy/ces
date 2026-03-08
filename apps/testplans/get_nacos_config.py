import json

import requests


class EwanNacos:
    def __init__(self):
        self.token = self.__get_nacos_token().get('accessToken')

    def __get_nacos_token(self):
        url = 'http://nacos-test.ewan.cn/nacos/v1/auth/users/login'
        data = {
            'username': 'nacos',
            'password': 'OE|MiMv%HXuQunzv#u'
        }
        resp = requests.post(url, data=data)
        return resp.json()

    def get_nacos_config(self, data_id, group):
        url = "https://nacos-test.ewan.cn/nacos/v1/cs/configs"
        params = {
            "show": "all",
            "dataId": data_id,
            "group": group,
            "accessToken": self.token,
            "namespaceId": "qa",
            "tenant": "qa"
        }
        resp = requests.get(url, params=params)
        return json.loads(resp.json().get('content'))