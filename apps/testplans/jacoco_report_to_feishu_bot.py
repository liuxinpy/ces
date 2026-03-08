import logging
from collections import defaultdict
from datetime import datetime

import requests

from testplans.feishu_secret import FeiShuBot
import redis
from django.conf import settings

uri = settings.CELERY_BROKER_URL
r = redis.from_url(uri)

logger = logging.getLogger("celery")
jacoco_report_list_redis = "jacoco_report_list_redis"


def check_uuid_in_redis(createTime):
    if not r.exists(jacoco_report_list_redis):
        r.lpush(jacoco_report_list_redis, "placeholder")
        return 1
    result = [
        item.decode("utf-8") for item in r.lrange(jacoco_report_list_redis, 0, -1)
    ]
    if str(createTime) in result:
        return 0
    return 1


class SendJacocoReport:
    def __init__(self):
        self.url = "http://test-jacoco.ewan.cn/cov/getEnvCoverResultList/?projectId=1"
        self.headers = {"Authorization": f"Bearer {self.__get_token()}"}

        self.results = self.__get_report()

    def __get_report(self):
        reports = requests.get(self.url, headers=self.headers)
        return reports.json().get("data")

    def handle_report(self, filter_list):
        def convert_date(date_str):
            date_format_original = "%Y-%m-%dT%H:%M:%S.%f%z"
            if date_str[-5] in ["+", "-"] and date_str[-3] != ":":
                date_str = date_str[:-2] + ":" + date_str[-2:]
            date_obj = datetime.strptime(date_str, date_format_original)
            date_format_new = "%Y-%m-%d %H:%M:%S"
            return date_obj.strftime(date_format_new)

        filter_list = eval(filter_list.replace("\n", "")) if filter_list else []
        latest_update_times = defaultdict(lambda: datetime.min)

        filtered_results = []

        for i in self.results:
            if i.get("coverStatus") == 1 and (
                    filter_list is None
                    or i.get("gitUrl") in [k.get("gitUrl") for k in filter_list]
            ):
                for k in filter_list:
                    if i.get("gitUrl") == k.get("gitUrl"):
                        i["project"] = k.get("project")
                i["updateTime"] = convert_date(i.get("updateTime"))
                i["updateTime"] = datetime.strptime(
                    i["updateTime"], "%Y-%m-%d %H:%M:%S"
                )
                i["createTime"] = convert_date(i.get("createTime"))
                i["createTime"] = datetime.strptime(
                    i["createTime"], "%Y-%m-%d %H:%M:%S"
                )
                if i["updateTime"] > latest_update_times[i["gitUrl"]]:
                    latest_update_times[i["gitUrl"]] = i["updateTime"]
                    filtered_results = [
                        item
                        for item in filtered_results
                        if item.get("gitUrl") != i.get("gitUrl")
                    ]
                    filtered_results.append(i)

        return filtered_results

    def __get_token(self):
        url = "http://test-qa-platform.ewan.cn/users/login/"
        data = {"username": "liuxin", "password": "123456"}
        res = requests.post(url, json=data)
        return res.json().get("token")


def jacoco_report_list(report, feishu_host, feishu_secret):
    elements = []

    elements.append(
        {
            "tag": "div",
            "text": {"content": f"**项目 ：{report['project']}**", "tag": "lark_md"},
        }
    )

    fields = [
        {"name": "UUID", "value": report["uuid"]},
        {"name": "覆盖状态", "value": "✅" if report["coverStatus"] == 1 else "❌"},
        {"name": "基线版本", "value": report["baseVersion"]},
        {"name": "当前版本", "value": report["nowVersion"]},
        {"name": "报告链接", "value": f"[查看报告]({report['reportUrl']})"},
        {"name": "行覆盖率", "value": f"{report['lineCoverage']}%"},
        {"name": "分支覆盖率", "value": f"{report['branchCoverage']}%"},
        {"name": "创建时间", "value": report["createTime"]},
        {"name": "更新时间", "value": report["updateTime"]},
        {"name": "Git URL", "value": report["gitUrl"]},
    ]

    for field in fields:
        elements.append(
            {
                "tag": "div",
                "text": {
                    "content": f"**{field['name']}**: {field['value']}",
                    "tag": "lark_md",
                },
            }
        )

    card_content = {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"content": "Jacoco 覆盖率报告", "tag": "plain_text"},
                "template": "green",
            },
            "elements": elements,
        },
    }

    feishu_bot = FeiShuBot(feishu_secret)
    response = feishu_bot.send_msg(url=feishu_host, content=card_content)
    logger.info(f"调用飞书接口:{response}")
    import time

    time.sleep(1)
    if response.get("StatusCode") == 0:
        uuid = int(report.get("createTime").timestamp())
        r.lpush(jacoco_report_list_redis, uuid)
    else:
        logger.info(f"飞书接口调用失败:【{response}】")


def clear_old_record_rob(text, feishu_config):
    card_content={
        "msg_type": "interactive",
        "card": {
            "config": {
                "wide_screen_mode": True
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "content": text,
                        "tag": "lark_md"
                    }
                },
                {
                    "tag": "hr"
                },
                {
                    "tag": "note",
                    "elements": [
                        {
                            "tag": "plain_text",
                            "content": "注意：此消息由系统自动发送，请勿回复。"
                        }
                    ]
                }
            ],
            "header": {
                "title": {
                    "content": "数据清理通知",
                    "tag": "plain_text"
                }
            }
        }
    }
    feishu_bot = FeiShuBot(feishu_config.get('feishu_key'))
    feishu_bot.send_msg(url=feishu_config.get('feishu_host'),content=card_content)

