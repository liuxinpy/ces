import datetime
import decimal
import hashlib
import base64
import hmac
import json
import time
from decimal import Decimal

import redis
from django.conf import settings
import logging
import requests

from projects.models import Project

logger = logging.getLogger("celery")

uri = settings.CELERY_BROKER_URL
r = redis.from_url(uri)
sonar_report_list_redis = "sonar_report_list_redis"


def check_uuid_in_redis_for_sonar(createTime):
    if not r.exists(sonar_report_list_redis):
        r.lpush(sonar_report_list_redis, "placeholder")
        return 1
    result = [item.decode("utf-8") for item in r.lrange(sonar_report_list_redis, 0, -1)]
    if str(createTime) in result:
        return 0
    return 1


class FeiShuBot:
    def __init__(self, secret):
        self.t = int(time.time())
        self.sign = self.gen_sign(self.t, secret)

    @classmethod
    def gen_sign(cls, timestamp, secret):
        # 拼接timestamp和secret
        string_to_sign = "{}\n{}".format(timestamp, secret)
        hmac_code = hmac.new(
            string_to_sign.encode("utf-8"), digestmod=hashlib.sha256
        ).digest()

        # 对结果进行base64处理
        sign = base64.b64encode(hmac_code).decode("utf-8")

        return sign

    def send_msg(self, url, content):
        if isinstance(content, dict):
            content["timestamp"] = self.t
            content["sign"] = self.sign
        res = requests.post(url=url, json=content)
        logger.info(f"飞书发送消息结果:{res.json()}")
        return res.json()


def _build_elements(fields, elements):
    for i in range(0, len(fields), 2):
        field_elements = []
        for field in fields[i: i + 2]:
            field_elements.append(
                {
                    "is_short": True,
                    "text": {
                        "content": f"{field['icon']} **{field['name']}**: {field['value']}",
                        "tag": "lark_md",
                    },
                }
            )
        elements.append({"tag": "div", "fields": field_elements})
    return elements


def format_as_table(record_data, feishu_host, feishu_secret):
    secret = feishu_secret
    instance = FeiShuBot(secret)
    if isinstance(record_data, dict):
        create_time = record_data.get("create_time").split(".")[0]
        time_format = "%Y-%m-%dT%H:%M:%S"
        record_data["create_time"] = datetime.datetime.strptime(
            create_time, time_format
        )
        elements = []
        elements.append(
            {
                "tag": "div",
                "text": {
                    "content": f"**工程：{record_data['plan_name']}测试报告**",
                    "tag": "lark_md",
                },
            }
        )
        fields = [
            {"name": "日期", "value": record_data["create_time"], "icon": "📅"},
            {"name": "环境名称", "value": record_data["env_name"], "icon": "🟢"},
            {"name": "计划名称", "value": record_data["plan_name"], "icon": "🟢"},
            {"name": "总数", "value": f"{record_data['all']}", "icon": "🟢"},
            {"name": "成功数", "value": f"{record_data['success']}", "icon": "🟢"},
            {"name": "失败数", "value": record_data["fail"], "icon": "🟠"},
            {"name": "错误数", "value": record_data["error"], "icon": "🔴"},
            {"name": "通过率", "value": f"{record_data['pass_rate']}%", "icon": "🟡"},
            {"name": "测试人员", "value": record_data["tester"], "icon": "🟢"},
            {"name": "CICD运行", "value": record_data["is_cicd_run"], "icon": "🟢"},
        ]

        elements = _build_elements(fields, elements)

        # 将"查看报告"按钮添加到elements之后，确保它只被添加一次
        report_url = record_data.get("report_url")
        if report_url:
            elements.append(
                {
                    "tag": "action",
                    "actions": [
                        {
                            "tag": "button",
                            "text": {"content": "查看报告", "tag": "plain_text"},
                            "url": report_url,
                        }
                    ],
                }
            )

        card_content = {
            "msg_type": "interactive",
            "card": {
                "config": {"wide_screen_mode": True},
                "header": {
                    "title": {"content": "自动化测试报告", "tag": "plain_text"},
                    "template": "blue",
                },
                "elements": elements,
            },
        }

        instance.send_msg(url=feishu_host, content=card_content)
    elif isinstance(record_data, str):
        data = {"msg_type": "text", "content": {"text": record_data}}
        instance.send_msg(url=feishu_host, content=data)


def data_to_card(record_data, feishu_host, feishu_secret, meta=None):
    secret = feishu_secret
    instance = FeiShuBot(secret)
    timestamp = (
        int(record_data.get("timestamp")) / 1000
        if record_data.get("timestamp")
        else int(time.time())
    )
    dt = datetime.datetime.fromtimestamp(timestamp)
    time_str = dt.strftime("%Y-%m-%d %H:%M:%S")
    # record_data = dict(record_data)
    record_data["timestamp"] = timestamp
    record_data["time_str"] = time_str
    record_data["title"] = "通知cp发货消息" if not meta else meta
    # create_time = record_data.get('create_time').split('.')[0]
    time_format = "%Y-%m-%dT%H:%M:%S"
    # record_data['create_time'] = datetime.datetime.strptime(create_time, time_format)
    data = {
        "msg_type": "interactive",
        "card": {
            "config": {
                "wide_screen_mode": True,
                "title": {"tag": "plain_text", "content": "通知cp发货消息"},
            }
        },
    }
    data["card"]["elements"] = [
        {
            "tag": "div",
            "text": {"content": f"{k}: {v}", "tag": "lark_md"},
            "style": "plain_text",
        }
        for k, v in record_data.items()
    ]
    data["card"]["elements"] = [data["card"]["elements"][-1]] + data["card"][
                                                                    "elements"
                                                                ][:-1]
    instance.send_msg(url=feishu_host, content=data)


def request_body_work(record_data, feishu_host, feishu_secret, meta=None):
    secret = feishu_secret
    instance = FeiShuBot(secret)
    data = {
        "msg_type": "text",
        "content": {"text": f"meta:{meta},{json.dumps(record_data)}"},
    }
    instance.send_msg(url=feishu_host, content=data)


def sonar_report_list(project_key, data, table_data, feishu_host, feishu_key):
    elements = []
    chart_spec = handle_vchart_data(table_data, project_key)
    first_history = data[0]  # 取每个项目的第一条历史记录
    second_history = (
        data[1] if len(data) > 1 else None
    )  # 获取第二条历史记录，如果存在的话

    matching_projects = Project.objects.filter(jenkins_pro_name__contains=[project_key])
    if matching_projects:
        first_matching_project = matching_projects.first()
        leader = first_matching_project.leader
    else:
        leader = "N/A"
    elements.append(
        {
            "tag": "div",
            "text": {
                "content": f"**工程：{first_history['project']}**",
                "tag": "lark_md",
            },
        }
    )
    elements.append(
        {"tag": "div", "text": {"content": f"**测试人：{leader}**", "tag": "lark_md"}}
    )

    fields = [
        {"name": "日期", "value": first_history.get("date", "N/A"), "icon": "📅"},
        {
            "name": "缺陷",
            "value": (
                f"{_calculate_difference(first_history.get('bugs', 'N/A'), second_history.get('bugs', 'N/A'))}"
                if second_history
                else first_history.get("bugs", "N/A")
            ),
            "icon": "🟢",
        },
        {
            "name": "代码异味",
            "value": (
                f"{_calculate_difference(first_history.get('code_smells', 'N/A'), second_history.get('code_smells', 'N/A'))}"
                if second_history
                else first_history.get("code_smells", "N/A")
            ),
            "icon": "🟢",
        },
        {
            "name": "覆盖率",
            "value": (
                f"{_calculate_difference(first_history.get('coverage', 'N/A'), second_history.get('coverage', 'N/A'))}%"
                if second_history
                else (
                    f"{first_history.get('coverage', 'N/A')}%"
                    if "coverage" in first_history
                    else "0%"
                )
            ),
            "icon": "🟢",
        },
        {
            "name": "重复行",
            "value": (
                f"{_calculate_difference(first_history.get('duplicated_lines_density', 'N/A'), second_history.get('duplicated_lines_density', 'N/A'))}%"
                if second_history
                else f"{first_history.get('duplicated_lines_density', 'N/A')}%"
            ),
            "icon": "🟢",
        },
        {"name": "代码行", "value": first_history.get("ncloc", "N/A"), "icon": "🟢"},
        {
            "name": "可靠性评级",
            "value": first_history.get("reliability_rating", "N/A"),
            "icon": "🟢",
        },
        {
            "name": "安全评级",
            "value": first_history.get("security_rating", "N/A"),
            "icon": "🟢",
        },
        {
            "name": "技术债务比率",
            "value": first_history.get("sqale_index", "N/A"),
            "icon": "🟢",
        },
        {
            "name": "漏洞",
            "value": (
                f"{_calculate_difference(first_history.get('vulnerabilities', 'N/A'), second_history.get('vulnerabilities', 'N/A'))}"
                if second_history
                else first_history.get("vulnerabilities", "N/A")
            ),
            "icon": "🟢",
        },
    ]

    elements = _build_elements(fields, elements)

    # 添加大于 1000 行类的数据
    large_classes = first_history.get('classes', [])
    if large_classes:
        elements.append(
            {
                "tag": "div",
                "text": {
                    "content": "**大于 1000 行的类：**",
                    "tag": "lark_md",
                },
            }
        )
        for large_class in large_classes:
            elements.append(
                {
                    "tag": "div",
                    "text": {
                        "content": (
                            f"文件路径: {large_class['file_path']}\n"
                            f"非注释代码行数: {large_class['ncloc']}\n"
                            f"总行数: {large_class['lines']}\n"
                            f"类的数量: {large_class['class_count']}"
                        ),
                        "tag": "lark_md",
                    },
                }
            )

    report_url = "https://qa-sonar.ewan.cn/dashboard?id=" + first_history["project"]
    elements.extend(
        [
            {
                "tag": "action",
                "actions": [
                    {
                        "tag": "button",
                        "text": {"content": "查看报告", "tag": "plain_text"},
                        "url": report_url,
                    }
                ],
            },
            {"tag": "hr"},
            chart_spec,
        ]
    )

    card_content = {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"content": "SonarQube 质量报告", "tag": "plain_text"},
                "template": "blue",
            },
            "elements": elements,
        },
    }
    if not card_content.get("card").get("elements"):
        return

    feishu_bot = FeiShuBot(feishu_key)
    response = feishu_bot.send_msg(url=feishu_host, content=card_content)
    return response


def send_sonar_report_vchart(project_key, data, feishu_host, feishu_secret):
    chart_spec = handle_vchart_data(data, project_key)
    card_content = {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"content": "SonarQube 质量报告", "tag": "plain_text"},
                "template": "green",
            },
            "elements": [chart_spec],
        },
    }
    ins = FeiShuBot(feishu_secret)
    response = ins.send_msg(feishu_host, content=card_content)
    print(response)


def handle_vchart_data(data, key):
    values = []
    for date, *series in zip(data["date"], *[s["data"] for s in data["seriesData"]]):
        for series_name, value in zip([s["name"] for s in data["seriesData"]], series):
            values.append({"type": date, "country": series_name, "value": value})

    chart_spec = {
        "type": "line",
        "data": {"values": values},
        "title": {"visible": True, "text": f"{key}"},
        "stack": True,
        "xField": "type",
        "yField": "value",
        "seriesField": "country",
        "legends": [{"visible": True, "position": "middle", "orient": "bottom"}],
        "region": [{"style": {"stroke": "#1971c2", "lineWidth": 2}}],
    }
    data = {
        "tag": "chart",
        "aspect_ratio": "16:9",
        "color_theme": "brand",
        "chart_spec": chart_spec,
        "preview": True,
        "height": "auto",
    }
    return data


def _calculate_difference(value1, value2):
    try:
        if value1 is not None and value2 is not None:
            decimal_value1 = Decimal(str(value1))
            decimal_value2 = Decimal(str(value2))
            diff = decimal_value2 - decimal_value1
            if diff > 0:
                return f'<font color="red">+{value1}</font>  <font color="red">+{diff}</font>'  # 设置绿色字体
            elif diff < 0:
                return f'<font color="green">+{value1}</font>  <font color="green">{diff}</font>'  # 设置红色字体
            else:
                return f'<font color="red">+{value1}</font>   <font color="red">+{diff}</font>'
        else:
            return "N/A"
    except (TypeError, ValueError, decimal.InvalidOperation):
        return "N/A"


def jacoco_report_list(reports, feishu_host, feishu_secret):
    elements = []

    for report in reports:
        elements.append(
            {
                "tag": "div",
                "text": {
                    "content": f"**项目 Git URL：{report['gitUrl']}**",
                    "tag": "lark_md",
                },
            }
        )

        fields = [
            {"name": "UUID", "value": report["uuid"]},
            {"name": "覆盖状态", "value": "✅" if report["coverStatus"] == 1 else "❌"},
            {"name": "基线版本", "value": report["baseVersion"], "icon": "🟢"},
            {"name": "当前版本", "value": report["nowVersion"], "icon": "🟢"},
            {
                "name": "报告链接",
                "value": f"[查看报告]({report['reportUrl']})",
                "icon": "🟢",
            },
            {"name": "行覆盖率", "value": f"{report['lineCoverage']}%", "icon": "🟢"},
            {
                "name": "分支覆盖率",
                "value": f"{report['branchCoverage']}%",
                "icon": "🟢",
            },
            {"name": "创建时间", "value": report["createTime"], "icon": "🟢"},
            {"name": "更新时间", "value": report["updateTime"], "icon": "🟢"},
        ]

        # for i in range(0, len(fields), 2):
        #     field_elements = []
        #     for field in fields[i:i + 2]:
        #         field_elements.append({
        #             "is_short": True,  # 设置为True使字段并排显示
        #             "text": {
        #                 "content": f"**{field['name']}**: {field['value']}",
        #                 "tag": "lark_md"
        #             }
        #         })
        #     elements.append({
        #         "tag": "div",
        #         "fields": field_elements
        #     })
        elements = _build_elements(fields, elements)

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
    return response
