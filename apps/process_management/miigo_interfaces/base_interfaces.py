import requests
import logging
from functools import wraps
import redis

from django.conf import settings

logger = logging.getLogger("django")


class MiigoInterFaceManager:
    def __init__(self):
        self.host = settings.MIIGO_HOST
        self.miigo_id = settings.MIIGO_ID
        self.miigo_secret = settings.MIIGO_SECRET
        self.session = requests.session()
        self.redis = redis.from_url(settings.CELERY_BROKER_URL)

    def check_session(self):
        return True if self.session else {"没有实例化session"}

    @property
    def check_plugin_token(self):
        plugin_token = self.redis.get("plugin_token")
        logger.info(f"plugin_token:{plugin_token}")
        return plugin_token if plugin_token else self.get_plugin_token()
        # return 'p-682a5178-96e9-4130-b3f1-4ef699634500'

    @property
    def check_user_key(self):
        user_key = self.redis.get("manager_user_key")
        return user_key if user_key else self.get_user_key("fulage@ewan.cn")
        # return '7246228106820730884'

    def get_plugin_token(self):
        url = f"{self.host}/open_api/authen/plugin_token"
        data = {"plugin_id": self.miigo_id, "plugin_secret": self.miigo_secret}
        response = self.session.post(url=url, json=data)
        if response.json().get("error").get("msg") == "success":
            plugin_token = response.json().get("data").get("token")
            self.redis.set("plugin_token", plugin_token)
            self.redis.expire(
                "plugin_token", response.json().get("data").get("expire_time") - 200
            )
            return plugin_token
        else:
            logger.error(f"获取插件token失败，失败原因为：{response.json()}")
            return False

    def get_user_key(self, email):
        if self.check_plugin_token:
            url = f"{self.host}/open_api/user/query"
            headers = {"X-PLUGIN-TOKEN": self.check_plugin_token}
            logger.info(f"headers：{headers}")
            data = {"emails": [email]}
            logger.info(f"获取用户user_key的请求参数为：{data}")
            response = self.session.post(url=url, headers=headers, json=data)
            logger.info(f"获取用户user_key的响应结果为：{response.json()}")
            if response.json().get("err_code") == 0:
                personal_info_list = response.json().get("data")
                personal_user_keys = [
                    person["user_key"] for person in personal_info_list
                ]
                if email == "fulage@ewan.cn":
                    self.redis.set("manager_user_key", personal_user_keys[0])
                    self.redis.expire("manager_user_key", 3600 * 48)

                return personal_user_keys[0]
            else:
                logger.error(f"获取用户user_key失败，失败原因为：{response.json()}")
                return {
                    "msg": f"MIIGO接口调用失败,{response.json()}",
                    "status": response.status_code,
                }

    def get_space_list(self):
        if self.check_plugin_token:
            url = f"{self.host}/open_api/projects"
            headers = {
                "X-PLUGIN-TOKEN": self.check_plugin_token,
                "X-USER-KEY": self.check_user_key,
            }
            data = {"user_key": self.check_user_key}
            response = self.session.post(url=url, headers=headers, json=data)
            if self.check_api_res(response):
                return response.json().get("data")
            else:
                logger.error(f"获取空间列表失败，失败原因为：{response.json()}")
                return {"msg": f"MIIGO接口调用失败,{response.json()}"}

    def get_space_detail(self, space_key):
        if self.check_plugin_token:
            url = f"{self.host}/open_api/projects/detail"
            headers = {
                "X-PLUGIN-TOKEN": self.check_plugin_token,
                "X-USER-KEY": self.check_user_key,
            }
            data = {"user_key": self.check_user_key, "project_keys": [space_key]}
            response = self.session.post(url, headers=headers, json=data)
            if self.check_api_res(response):
                return response.json().get("data")
            else:
                logger.error(f"获取空间详情失败，失败原因为：{response.json()}")
                return {"msg": f"MIIGO接口调用失败,{response.json()}"}

    def get_work_items(self, project_key):
        if self.check_plugin_token:
            url = f"{self.host}/open_api/{project_key}/work_item/all-types"
            headers = {
                "X-PLUGIN-TOKEN": self.check_plugin_token,
                "X-USER-KEY": self.check_user_key,
            }
            response = self.session.get(url=url, headers=headers)
            if self.check_api_res(response):
                return response.json().get("data")
            else:
                logger.error(f"获取工作项类型失败，失败原因为：{response.json()}")
                return {"msg": f"MIIGO接口调用失败,{response.json()}"}

    def get_work_item_fields(self, project_key, work_item_type_key):
        if self.check_plugin_token:
            url = f"{self.host}/open_api/{project_key}/work_item/{work_item_type_key}/meta"
            headers = {
                "X-PLUGIN-TOKEN": self.check_plugin_token,
                "X-USER-KEY": self.check_user_key,
            }
            logger.info(f"url:{url}")
            logger.info(f"headers:{headers}")
            response = self.session.get(url=url, headers=headers)
            if not self.check_api_res(response):
                return response.json()
            data = response.json().get("data")
            return data

    def search_params_for_filters(self, project_key, work_item_type_key, rules):
        if self.check_plugin_token:
            url = f"{self.host}/open_api/{project_key}/work_item/{work_item_type_key}/search/params"
            headers = {
                "X-PLUGIN-TOKEN": self.check_plugin_token,
                "X-USER-KEY": self.check_user_key,
            }
            logger.info("headers", headers)
            response_datas = []
            page_num = 1
            while True:
                data = {
                    "page_size": 50,
                    "page_num": page_num,
                    "search_group": {"conjunction": "AND", "search_params": rules},
                }
                response = requests.post(url, headers=headers, json=data)
                if self.check_api_res(response):
                    response_datas.extend(response.json().get("data"))
                    if response.json()['pagination']['total'] > len(response_datas):
                        page_num = page_num + 1
                    else:
                        break
                else:
                    break
            return response_datas

    def search_iteration_for_id(
            self, project_key, work_item_type_key, work_item_ids: list
    ):
        if self.check_plugin_token:
            url = f"{self.host}/open_api/{project_key}/work_item/{work_item_type_key}/query/"
            headers = {
                "X-PLUGIN-TOKEN": self.check_plugin_token,
                "X-USER-KEY": self.check_user_key,
            }
            data = {"work_item_ids": work_item_ids}
            response = requests.post(url, headers=headers, json=data)
            if not self.check_api_res(response):
                return response.json()
            return response.json()

    def get_user_info(self, user_key=None, email=None):
        url = f"{self.host}/open_api/user/query"
        headers = {"X-PLUGIN-TOKEN": self.check_plugin_token}
        logger.info(f"headers：{headers}")
        form_data = {
            "user_keys": user_key,
            "emails": email if email else None,
        }
        data = {}
        for k, v in form_data.items():
            if v:
                data[k] = v
        response = self.session.post(url=url, headers=headers, json=data)
        col1, col2 = {}, {}
        datas = response.json().get("data")
        for item in datas:
            name_cn = item['name_cn']
            user_key = item['user_key']
            col1.update({name_cn: user_key})
            col2.update({user_key: name_cn})
        return col1, col2

    def get_work_flow_detail(self, project_key, work_item_type_key, work_item_id):
        if self.check_plugin_token:
            url = f"{self.host}/open_api/{project_key}/work_item/{work_item_type_key}/{work_item_id}/workflow/query"
            headers = {
                "X-PLUGIN-TOKEN": self.check_plugin_token,
                "X-USER-KEY": self.check_user_key,
            }
            data = {"flow_type": 0}
            response = requests.post(url, headers=headers, json=data)
            if not self.check_api_res(response):
                return response.json()
            return response.json()

    def get_work_item_for_id(
            self,
            user_key,
            project_key,
            work_item_type_ids: list,
            work_item_type_key="662a43ad355ea644d58a68ff",
    ):
        if self.check_plugin_token:
            url = f"{self.host}/open_api/{project_key}/work_item/{work_item_type_key}/query"
            headers = {
                "X-PLUGIN-TOKEN": self.check_plugin_token,
                "X-USER-KEY": user_key,
            }
            data = {
                "work_item_ids": work_item_type_ids,
                "expand": {
                    "need_multi_text": True,
                },
            }
            response = self.session.post(url=url, headers=headers, json=data)
            logger.info(f"获取工作项状态的响应结果为：{response.json()}")
            if self.check_api_res(response):
                data = response.json().get("data")
                return data
            else:
                return {"msg": f"MIIGO接口调用失败,{response.json()}"}

    @staticmethod
    def check_api_res(res):
        if res.json().get("err_code") == 0:
            return True
        else:
            return False


class MiigoKeyWordsManager:
    @classmethod
    def register(cls, name):
        """关键字注册方法装饰器"""

        def wrapper(func):
            @wraps(func)
            def method(self, *args, **kwargs):
                result = func(*args, **kwargs)

                return result

            setattr(cls, name, method)

        return wrapper


miigo = MiigoInterFaceManager()


@MiigoKeyWordsManager.register("获取管理员user_key")
def get_key():
    return miigo.get_user_key(settings.MANAGER_EMAIL)


@MiigoKeyWordsManager.register("获取用户user_key")
def get_key(email):
    return miigo.get_user_key(email)


@MiigoKeyWordsManager.register("获取空间列表")
def get_space():
    return miigo.get_space_list()


@MiigoKeyWordsManager.register("获取空间详情")
def get_space_detail(space_key):
    return miigo.get_space_detail(space_key)


@MiigoKeyWordsManager.register('获取用户信息')
def get_user_info(*args, **kwargs):
    return miigo.get_user_info(*args, **kwargs)


@MiigoKeyWordsManager.register("获取工作项类型")
def get_work_items(project_key):
    return miigo.get_work_items(project_key=project_key)


@MiigoKeyWordsManager.register("获取工作项字段")
def get_work_item_fields(project_key, work_item_type_key):
    return miigo.get_work_item_fields(project_key, work_item_type_key)


@MiigoKeyWordsManager.register("根据条件搜索需求列表")
def search_params_for_filters(*args, **kwargs):
    return miigo.search_params_for_filters(*args, **kwargs)


@MiigoKeyWordsManager.register("根据ID搜索迭代信息")
def search_iteration_for_id(*args, **kwargs):
    return miigo.search_iteration_for_id(*args, **kwargs)


@MiigoKeyWordsManager.register("根据work_item_id查询对应的节点流")
def get_work_flow_detail(*args, **kwargs):
    return miigo.get_work_flow_detail(*args, **kwargs)


@MiigoKeyWordsManager.register("通过id搜索工作项")
def get_work_item(*args, **kwargs):
    return miigo.get_work_item_for_id(*args, **kwargs)
