import ast
import hashlib
import json
import logging
import time
from datetime import datetime

import redis
import requests
from django.conf import settings
from django.db import transaction
from django.db.models import Q

from testplans.models import LokiMeegoStory

logger = logging.getLogger("celery")


def send_feishu_card(url, payload, secret_key):
    try:
        payload_json = json.dumps(payload, sort_keys=True)

        timestamp = str(int(time.time()))

        raw_string = payload_json + timestamp + secret_key
        signature = hashlib.md5(raw_string.encode('utf-8')).hexdigest()

        headers = {
            'Content-Type': 'application/json',
            'X-SIGNATURE': signature,
            'X-TIMESTAMP': timestamp,
            'Cookie': 'csrftoken=GO4Plb5CECvbtXJrPmSCNqsXiyswMnH2nYtuM2t2vED5Oa7Ivpn0PuzhFkVb2FKY'
        }

        response = requests.post(url, headers=headers, data=payload_json)

        return response.json()
    except Exception as e:
        return str(e)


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
        return plugin_token if plugin_token else self.get_plugin_token()
        # return "p-d97374bc-7dd7-4a5b-af01-4712acd44b0a"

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
            return False

    def update_story_error_count_field(self, obj, info, type):
        try:
            with transaction.atomic():
                last_error_count = int(obj.error_count)
                error_count = last_error_count + int(info['error_count'])
                obj.error_count = str(error_count)
                obj.save()

                def patch_story(_):
                    url = f"https://project.feishu.cn/open_api/646db58ed9f5ced7a00069f6/work_item/{type}/{_.meego_id}"
                    headers = {
                        "X-PLUGIN-TOKEN": self.check_plugin_token,
                        "X-USER-KEY": ast.literal_eval(_.tester_meego_id)[0],
                    }
                    body = {
                        "update_fields": [
                            {"field_key": "description", "field_value": [
                                {"type": "paragraph", "content": [
                                    {"type": "text",
                                     "text": f"日志地址：    {json.dumps(info['link'], ensure_ascii=False, indent=4)}    \n"
                                             f"error_message：    {json.dumps(info['error_message'], ensure_ascii=False, indent=4)}    \n"
                                             f"error_count：    {_.error_count}    \n"
                                             f"error_type：    {json.dumps(info['error_type'], ensure_ascii=False, indent=4)}    \n"}
                                ]}
                            ]}
                        ]
                    }
                    resp = requests.put(url, headers=headers, json=body)
                    err_code = resp.json().get('err_code')
                    print(f"修改参数:{body}")
                    print(f"修改请求头:{headers}")
                    print(f"修改MEEGO_ID:{_.meego_id}")
                    print(f"修改meego参数结果{resp.json()}")
                    if err_code != 0:
                        raise Exception("更新失败")

                patch_story(obj)

        except Exception as e:
            logger.exception(f"Error: {e}")
            raise

    def issue_construct_body(self, info, seven_days_ago):
        return {
            "tester_feishu_email": info['tester_feishu_email'],
            "work_item_type_key": "issue",
            "template_id": "1116088",
            "name": f"【日志告警治理】{info['Business']}|{info['namespace']}|{info['appname']}|{info['error_type']} from {self.formate_time(seven_days_ago)} --- to now",
            "project_key": "646db58ed9f5ced7a00069f6",
            "field_value_pairs": [
                {"field_key": "role_owners", "field_value": self.construct_role_owners_issue(info)},
                {"field_key": "priority", "field_value": {"label": "P2", "value": "2"}},
                {"field_key": "description", "field_value": [
                    {"type": "paragraph", "content": [
                        {"type": "text",
                         "text": f"日志地址：    {json.dumps(info['link'], ensure_ascii=False, indent=4)}    \n"
                                 f"error_message：    {json.dumps(info['error_message'], ensure_ascii=False, indent=4)}    \n"
                                 f"error_count：    {json.dumps(info['error_count'], ensure_ascii=False, indent=4)}    \n"
                                 f"error_type：    {json.dumps(info['error_type'], ensure_ascii=False, indent=4)}    \n"}
                    ]}
                ]},
                {
                    "field_key": "field_a07010",
                    "field_value": [
                        {
                            "label": "选项1",
                            "value": info['area_id']
                        }
                    ]
                }
            ]
        }

    def post_loki_item(self, info, seven_days_ago, type='story'):
        url = "https://project.feishu.cn/open_api/646db58ed9f5ced7a00069f6/work_item/create"
        headers = {
            "X-PLUGIN-TOKEN": self.check_plugin_token,
            "X-USER-KEY": info['tester_meego_id'][0],
        }
        body = self.construct_body(info, seven_days_ago)
        try:
            resp = requests.post(url, headers=headers, json=body)
            if resp.json().get('err_code') != 0:
                self.handle_failure(info, seven_days_ago)
            story_id = resp.json().get('data')

            def save_loki_story(id, body):
                try:
                    seven_days_ago_seconds = seven_days_ago / 1000.0
                    seven_days_ago_datetime = datetime.fromtimestamp(seven_days_ago_seconds)
                    data = {
                        "meego_id": id,
                        "loki_app_name": info.get('appname'),
                        "meego_story_name": body.get('name', ''),
                        "loki_error_type": info.get('error_type', ''),
                        "loki_error_start_time": seven_days_ago_datetime,
                        "error_count": str(info.get('error_count', '')),
                        "is_create_success": True,
                        "tester_meego_id": info.get("tester_meego_id", ""),
                        # 动态添加字段
                        **({"work_item_type": "issue"} if type != 'story' else {})
                    }
                    story = LokiMeegoStory(
                        **data
                    )
                    story.save()
                    logger.info(f"成功保存 LokiMeegoStory: {story}")

                except Exception as e:
                    logger.exception(f"保存 LokiMeegoStory 失败: {e}")
                    raise

            save_loki_story(story_id, body)
            return {"code": 1, "message": "success"}
        except Exception as e:
            logger.exception(f"请求异常: {e}")
            self.handle_failure(info, seven_days_ago)

    def meego_issue_state(self, meego_id, env='story'):
        url = f"https://project.feishu.cn/open_api/646db58ed9f5ced7a00069f6/work_item/{env}/query"
        body = {
            "work_item_ids": [meego_id]
        }
        headers = {
            "X-PLUGIN-TOKEN": self.check_plugin_token,
            "X-USER-KEY": "7246228106820730884",
        }
        resp = requests.post(url, headers=headers, json=body)
        results = resp.json()
        if not results.get('err_code') == 0:
            raise
        try:
            state = results['data'][0]['current_nodes'][0]['name']
        except KeyError as e:
            state = results['data'][0]['sub_stage']
        print(f"需求当前节点为：{state}")
        return state

    def create_loki_issue(self, info, seven_days_ago, env):
        queryset = self.is_need_create_story(info, env)
        if queryset:
            queryset = queryset.order_by('-id')
            if self.meego_issue_state(queryset.first().meego_id, 'issue') not in ('RESOLVED', 'CLOSED'):
                logger.info(f"该缺陷已经存在,收集的内容：{info}")
                obj = queryset.first()
                self.update_story_error_count_field(obj, info, 'issue')
                return {"code": 1, "message": "数据库已存在,同步修改meego和db数据成功"}
        return self.post_loki_item_for_issue(info, seven_days_ago, env)

    def post_loki_item_for_issue(self, info, seven_days_ago, env='issue'):
        url = "https://project.feishu.cn/open_api/646db58ed9f5ced7a00069f6/work_item/create"
        headers = {
            "X-PLUGIN-TOKEN": self.check_plugin_token,
            "X-USER-KEY": info['tester_meego_id'][0],
        }
        body = self.issue_construct_body(info, seven_days_ago)
        try:
            resp = requests.post(url, headers=headers, json=body)
            if resp.json().get('err_code') != 0:
                self.handle_failure(info, seven_days_ago)
            story_id = resp.json().get('data')

            def save_loki_story(id, body):
                try:
                    seven_days_ago_seconds = seven_days_ago / 1000.0
                    seven_days_ago_datetime = datetime.fromtimestamp(seven_days_ago_seconds)
                    data = {
                        "meego_id": id,
                        "meego_story_name": body.get('name', ''),
                        "loki_error_type": info.get('error_type', ''),
                        "loki_error_start_time": seven_days_ago_datetime,
                        "error_count": str(info.get('error_count', '')),
                        "is_create_success": True,
                        "tester_meego_id": info.get("tester_meego_id", ""),
                        "loki_app_name": info.get('appname'),
                        **({"work_item_type": "issue"} if env != 'story' else {})
                    }
                    story = LokiMeegoStory(
                        **data
                    )
                    story.save()
                    logger.info(f"成功保存 LokiMeegoStory: {story}")

                except Exception as e:
                    logger.exception(f"保存 LokiMeegoStory 失败: {e}")
                    raise

            save_loki_story(story_id, body)
            return {"code": 1, "message": "success"}
        except Exception as e:
            logger.exception(f"请求异常: {e}")
            self.handle_failure(info, seven_days_ago)

    def create_loki_story(self, info, seven_days_ago, env):
        queryset = self.is_need_create_story(info, env)
        if queryset:
            queryset = queryset.order_by('-id')
            if self.meego_story_state(queryset.first().meego_id) != "结束":
                logger.info(f"该需求已经存在,收集的内容：{info}")
                obj = queryset.first()
                self.update_story_error_count_field(obj, info, 'story')
                return {"code": 1, "message": "数据库已存在,同步修改meego和db数据成功"}
        return self.post_loki_item(info, seven_days_ago)

    @staticmethod
    def formate_time(time):
        time_in_seconds = time / 1000
        dt_object = datetime.fromtimestamp(time_in_seconds)
        formatted_time = dt_object.strftime('%Y-%m-%d %H:%M:%S')
        return formatted_time

    def construct_body(self, info, seven_days_ago):
        return {
            "tester_feishu_email": info['tester_feishu_email'],
            "work_item_type_key": "story",
            "template_id": "1336407",
            "name": f"【日志告警治理】{info['Business']}|{info['namespace']}|{info['appname']}|{info['error_type']} from {self.formate_time(seven_days_ago)} --- to now",
            "project_key": "646db58ed9f5ced7a00069f6",
            "field_value_pairs": [
                {"field_key": "business", "field_value": "647d4e4ffad937d8b7e199df"},
                {"field_key": "field_68fa25", "field_value": [
                    {
                        "label": "选项1",
                        "value": f"{info['area_id']}"
                    }
                ]},
                {
                    "field_key": "field_6e1d8c",
                    "field_value": int(info['error_count'])
                },
                {"field_key": "description", "field_value": [
                    {"type": "paragraph", "content": [
                        {"type": "text",
                         "text": f"日志地址：    {json.dumps(info['link'], ensure_ascii=False, indent=4)}    \n"
                                 f"error_message：    {json.dumps(info['error_message'], ensure_ascii=False, indent=4)}    \n"
                                 f"error_count：    {json.dumps(info['error_count'], ensure_ascii=False, indent=4)}    \n"
                                 f"error_type：    {json.dumps(info['error_type'], ensure_ascii=False, indent=4)}    \n"}
                    ]}
                ]},
                {"field_key": "priority", "field_value": {"label": "P2", "value": "2"}},
                {"field_key": "role_owners", "field_value": self.construct_role_owners(info)},
                {"field_key": "field_447643", "field_value": self.now_year_last_day_timestamp}
            ]
        }

    def construct_role_owners(self, info):
        return [
            {"role": "role_a0420f", "owners": info["tester_meego_id"],
             "role_key": "role_646db58ed9f5ced7a00069f6_story_role_a0420f"},
            {"role": "role_1c7eec", "owners": info['developer_meego_id'],
             "role_key": "role_646db58ed9f5ced7a00069f6_story_role_1c7eec"},
            {"role": "role_496cf0", "owners": ["7195114323897745436", "7049746764387139585", "7269587984209444868"],
             "role_key": "role_646db58ed9f5ced7a00069f6_story_role_496cf0"},
            {"role": "role_174433", "owners": info["tester_meego_id"],
             "role_key": "role_646db58ed9f5ced7a00069f6_story_role_174433"},
            {"role": "role_159da7", "owners": info["tester_meego_id"],
             "role_key": "role_646db58ed9f5ced7a00069f6_story_role_159da7"}
        ]

    def construct_role_owners_issue(self, info):
        return [
            {"role": "reporter", "owners": info["tester_meego_id"],
             "role_key": "role_646db58ed9f5ced7a00069f6_issue_reporter"},
            {"role": "operator", "owners": info['tester_meego_id'],
             "role_key": "role_646db58ed9f5ced7a00069f6_issue_operator"},
            {"role": "role_df2b93", "owners": info["tester_meego_id"],
             "role_key": "role_646db58ed9f5ced7a00069f6_issue_role_df2b93"},
            {"role": "role_b4c256", "owners": ["7049746775208476700"],
             "role_key": "role_646db58ed9f5ced7a00069f6_issue_role_b4c256"},
        ]

    def handle_failure(self, info, seven_days_ago):
        info['from'] = seven_days_ago
        failed_request = {"body": info}
        self.redis.set("failed_request", json.dumps(failed_request))
        send_feishu_card("https://test-qa-feishurobot.ewan.cn/", failed_request,
                         "django-insecure-(s#w#+4!09^nc#oix0=k3)7uq^=i5@_y!rgnhsbdr$io&cih1_")
        logger.info("请求失败，已将请求信息存入 Redis")

    @staticmethod
    def is_need_create_story(item, env):
        app_name = item['appname'].lower()
        error_type = item['error_type'].lower()
        work_item_type = 'story' if env == 'production' else 'issue'
        stories = LokiMeegoStory.objects.filter(
            Q(loki_app_name__iexact=app_name) &  # 不区分大小写的精确匹配
            Q(loki_error_type__iexact=error_type) &
            Q(work_item_type=work_item_type)
        )

        return stories if stories.exists() else 0

    def meego_story_state(self, story_id):
        url = "https://project.feishu.cn/open_api/646db58ed9f5ced7a00069f6/work_item/story/query"
        body = {
            "work_item_ids": [story_id]
        }
        headers = {
            "X-PLUGIN-TOKEN": self.check_plugin_token,
            "X-USER-KEY": "7246228106820730884",
        }
        resp = requests.post(url, headers=headers, json=body)
        results = resp.json()
        if not results.get('err_code') == 0:
            raise
        try:
            state = results['data'][0]['current_nodes'][0]['name']
        except KeyError as e:
            state = results['data'][0]['sub_stage']
            state = '结束' if state.__contains__("end") else state
        print(f"需求当前节点为：{state}")
        return state
