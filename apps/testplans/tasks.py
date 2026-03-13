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
import hashlib
import inspect
import json
import logging
import time
from itertools import islice
from pprint import pprint

import redis
from datetime import datetime, timedelta

import requests
from django.db import models, transaction, IntegrityError, connection
from django.conf import settings
from celery_once import QueueOnce
from django.db.models import Count
from django.db.models.functions import TruncWeek
from django.utils import timezone
from jsonpath import jsonpath
from requests.auth import HTTPBasicAuth

from apitestengine.core.cases import run_test
from process_management.models import ProcessManagementRecord
from process_management.serializers import ProcessReportSerializer
from process_management.tasks import run_check
from projects.models import TestEnvi, Project
from testplans.models import TestScene, TestPlan, ClassDetail, SonarReportRecord, SonarProjectArea, AreaBugSummary, \
    SuperJacocoReportUser
from testplans.serializers import TestStepRetrieveSerializer
from reports.models import Record, Report
from reports.serializers import RecordSerializer
from celery import shared_task

from .aotu_jacoco_kwargs import get_story_info, get_gitlab_url, get_iteration_id, get_service_info
from .feishu_secret import (
    format_as_table,
    sonar_report_list,
    r,
    sonar_report_list_redis,
    check_uuid_in_redis_for_sonar,
)
# from .get_nacos_config import EwanNacos
from .jacoco_report_to_feishu_bot import (
    SendJacocoReport,
    jacoco_report_list,
    check_uuid_in_redis, clear_old_record_rob,
)
from .loki_dashboard_alarm import GrafanaClient
from .miigo_interface import MiigoInterFaceManager
from .sonar_area_project import area_to_project
from .sonar_report_to_feishu_bot import SonarReport, process_history_data


@shared_task
def add(x, y):
    return x + y


logger = logging.getLogger("celery")


class ServiceNotReadyException(Exception):
    """服务未准备好时引发的异常。"""

    def __init__(
            self, host, retries, feishu_host=None, feishu_secret=None, *args, **kwargs
    ):
        # 保存传入的host和重试次数信息
        self.host = host
        self.retries = retries
        message = f"服务 {host} 在尝试 {retries} 次后仍未准备好。"
        super().__init__(message, *args, **kwargs)


def __get_env_config(env, debug=True):
    # 如果是调试环境，需要把调试的全局变量也要加载到环境配置中
    if env.global_variable and env.debug_global_variable:
        var = (
            {**env.debug_global_variable, **env.global_variable}
            if debug
            else env.global_variable
        )
    else:
        var = None
    if var:
        ENV = {"host": env.host, "headers": env.headers, **var}
    else:
        ENV = {
            "host": env.host,
            "headers": env.headers,
        }

    config = {"ENV": ENV, "DB": env.db, "global_func": env.global_func}
    return config


def probe(host, feishu_host=None, feishu_secret=None):
    max_retries = 10
    delay_between_retries = 30
    for i in range(max_retries):
        logger.info(f"第{i}此检测")
        try:
            response = requests.get(host)
            logger.info(f"响应码为:{response.status_code}")
            logger.info(f"响应为:{response.text}")
            if not response.status_code in (502, 503, 504):
                # 服务已经准备好，跳出循环继续执行
                break
        except requests.ConnectionError:
            # 连接错误意味着服务可能还没有准备好，等待后重试
            pass
        time.sleep(delay_between_retries)
    else:
        # 如果达到最大重试次数依然没有成功，则引发异常
        raise ServiceNotReadyException(host, max_retries, feishu_host, feishu_secret)


def run_test_step(case, env_id):
    env = TestEnvi.objects.get(pk=env_id)
    config = __get_env_config(env)

    res, debug_var = run_test(case_data=[{"Cases": [case]}], env_config=config)
    # 获取结果
    result = res["results"][0]["cases"][0]
    # 保存调试模式下的环境变量
    env.debug_global_variable = debug_var
    env.save()
    return result


def run_test_scene(env_id, pk):
    # 获取运行环境
    env = TestEnvi.objects.get(pk=env_id)

    # 获取全局配置
    config = __get_env_config(env, debug=True)

    # 获取测试场景
    scene = TestScene.objects.get(pk=pk)

    # 获取测试场景下的所有steps并排序
    scent_steps = scene.testscenedata_set.all().order_by("sort")

    # 构建测试数据，并序列化
    test_cases = {
        "name": scene.name,
        "Cases": [TestStepRetrieveSerializer(item.step).data for item in scent_steps],
    }

    # 得到结果
    res, debug_var = run_test(case_data=[test_cases], env_config=config)

    # 保存全局变量
    env.debug_global_variable = debug_var

    # save
    env.save()

    # 返回数据
    return res["results"][0]


def run_plan_task(pk, env_id, record_id, tester, feishu_host=None, feishu_secret=None):
    # 获取运行环境
    env = TestEnvi.objects.get(pk=env_id)
    config = __get_env_config(env, debug=False)
    host = config.get("ENV")["host"]
    logger.info(f"被测应用的host为：{host}，将进行健康检测")
    probe(host, feishu_host, feishu_secret)
    # 构造测试数据
    scents = TestPlan.objects.get(pk=pk).scenes.all()

    # 执行测试任务
    test_cases = [
        {
            "name": scene.name,
            "Cases": [
                TestStepRetrieveSerializer(item.step).data
                for item in scene.testscenedata_set.all().order_by("sort")
            ],
        }
        for scene in scents
    ]
    # 执行测试任务
    res = run_test(case_data=test_cases, env_config=config, debug=False)

    # 保存运行结果
    record = Record.objects.get(pk=record_id)
    # 给record设置剩余字段的属性
    record.all = res.get("all", 0)
    record.success = res.get("success", 0)
    record.fail = res.get("fail", 0)
    record.error = res.get("error", 0)
    record.status = "执行完毕"
    record.pass_rate = "{:.2f}".format(
        record.success / record.all * 100 if res.get("all", 0) else "0"
    )
    # 保存record
    record.save()
    # 在res中给report添加信息plan,tester,test_env并保存
    res["plan"] = pk
    res["tester"] = tester
    res["test_env"] = env_id
    Report.objects.create(info=res, record=record)


@shared_task
def run_test_plan(pk, env_id, record_id, tester):
    run_plan_task(pk, env_id, record_id, tester)


@shared_task
def run_cicd_test_plan(
        pk, env_id, record_id, tester, feishu_host=None, feishu_secret=None
):
    time.sleep(400)
    run_plan_task(pk, env_id, record_id, tester, feishu_host, feishu_secret)
    time.sleep(20)
    record = Record.objects.get(pk=record_id)
    record.report_url = settings.MY_HOST + "#/CicdReport/" + str(record.id)
    record.save()
    serializer = RecordSerializer(record)
    pass_rate = record.pass_rate
    # 发送飞书消息
    conditions = [
        feishu_host,
        feishu_secret,
        pass_rate != "100.00",  # 假设 pass_rate 可以安全转换为浮点数
    ]
    if all(conditions):
        logger.info("飞书host和secret存在，且测试用例有失败的情况，故发送飞书报告")
        format_as_table(serializer.data, feishu_host, feishu_secret)
    return {"msg": "执行完毕"}


@shared_task(base=QueueOnce, once={'graceful': True, 'timeout': 3600})
def run_crontab_test_plan(pk, env_id, tester, feishu_config=None):
    # 获取运行环境
    start_time = datetime.now()
    logger.info(f"Task {run_crontab_test_plan.name} started at {start_time}")
    tester = TestPlan.objects.get(pk=pk).project.leader
    env = TestEnvi.objects.get(pk=env_id)
    config = __get_env_config(env, debug=False)
    # 构造测试数据
    scents = TestPlan.objects.get(pk=pk).scenes.all()

    # 执行测试任务
    test_cases = [
        {
            "name": scene.name,
            "Cases": [
                TestStepRetrieveSerializer(item.step).data
                for item in scene.testscenedata_set.all().order_by("sort")
            ],
        }
        for scene in scents
    ]
    # 执行测试任务
    res = run_test(case_data=test_cases, env_config=config, debug=False)
    record = Record.objects.create(
        plan=TestPlan.objects.get(pk=pk),
        tester=tester,
        test_env=env,
        all=res.get("all", 0),
        success=res.get("success", 0),
        fail=res.get("fail", 0),
        error=res.get("error", 0),
        status="执行完毕",
        pass_rate=(
            "{:.2f}".format(res.get("success", 0) * 100 / res.get("all", 0))
            if res.get("all", 0)
            else "0"
        ),
    )
    record.report_url = settings.MY_HOST + "#/CicdReport/" + str(record.id)
    record.save()
    # 在res中给report添加信息plan,tester,test_env并保存
    res["plan"] = pk
    res["tester"] = tester
    res["test_env"] = env_id
    Report.objects.create(info=res, record=record)
    logger.info("feishu_config:{}".format(feishu_config))
    if feishu_config and (not record.all == record.success):
        if feishu_config.get("feishu_host") and feishu_config.get("feishu_key"):
            format_as_table(
                RecordSerializer(record).data,
                feishu_config.get("feishu_host"),
                feishu_config.get("feishu_key"),
            )

        else:
            print("参数为空，不发生飞书消息")
    end_time = datetime.now()
    logger.info(f"Task {run_crontab_test_plan.name} ended at {end_time}")
    logger.info(f"Task {run_crontab_test_plan.name} execution time: {end_time - start_time}")


@shared_task
def run_sonar_report(pk, env_id, tester, feishu_config=None):
    if not feishu_config:
        return "请传入飞书机器人配置"
    # sonar_report = SonarReport("universal-sdk:sdk,universal-sdk:superh5,supersdk:Android,XCSuperSDK")
    args = feishu_config.pop("plan_args")
    sonar_report = SonarReport(args)
    history_results = sonar_report.main()

    for project_key, histories in history_results.items():

        historys_table = SonarReport.get_project_history_func(project_key)
        try:
            history_results_table = process_history_data(historys_table)
        except Exception as e:
            logger.exception(e, {"key": project_key, "histories": histories})
            continue

        first_history = histories[0]
        history_timestamp = int(
            datetime.datetime.strptime(
                first_history["date"], "%Y-%m-%d %H:%M:%S"
            ).timestamp()
        )
        sign = check_uuid_in_redis_for_sonar(history_timestamp)
        if not sign:
            continue
        payload = {
            "project_key": project_key,
            "data": histories,
            "table_data": history_results_table,
            **feishu_config,
        }
        res = sonar_report_list(**payload)
        if res.get("StatusCode") == 0:
            r.lpush(sonar_report_list_redis, history_timestamp)

        logger.info("history_results", history_results)


@shared_task
def run_jacoco_report(pk, env_id, tester, feishu_config=None):
    if not feishu_config:
        return "请传入飞书机器人配置"
    jacoco_reports = SendJacocoReport().handle_report(feishu_config.get("plan_args"))
    for jacoco_report in jacoco_reports:
        uuid = int(jacoco_report.get("createTime").timestamp())
        result = check_uuid_in_redis(uuid)
        if result:
            jacoco_report_list(
                jacoco_report,
                feishu_config.get("feishu_host"),
                feishu_config.get("feishu_key"),
            )
            logger.info("history_results", jacoco_report)
        else:
            logger.info("已经推送过该报告，不需要再次推送")


is_called_from_manually_scheduled_tasks = lambda: any(
    frame_info.function == 'manually_scheduled_tasks' for frame_info in inspect.stack()
)


@shared_task
def process_management_task(pk, env_id, tester, feishu_config=None, open_feishu_msg_sign=False):
    try:
        caller_function = is_called_from_manually_scheduled_tasks()
        if not caller_function:
            open_feishu_msg_sign = True
        if not caller_function:
            open_feishu_msg_sign = True
        if not feishu_config:
            return "请传入飞书机器人配置"
        data = eval(feishu_config.get("plan_args"))
        instance = ProcessManagementRecord.objects.get(pk=data.get("pk"))
        run_user = "coron_tasker"
        project_key = instance.project_key
        sign = instance.sign
        rules = instance.rules
        work_item_type_key = instance.work_item_type_key
        serializer = ProcessReportSerializer(
            data={"run_user": run_user, "record": instance.pk}
        )
        serializer.is_valid(raise_exception=True)
        report = serializer.save()
        run_check(project_key=project_key, work_item_type_key=work_item_type_key, rules=rules, pk=report.pk,
                  sign=sign, feishu_host=feishu_config.get('feishu_host'),
                  feishu_secret=feishu_config.get('feishu_key'), open_feishu_msg_sign=open_feishu_msg_sign)
    except Exception as e:
        raise e
    else:
        return {"report": report.id}


@shared_task
def clear_old_records(pk, env_id, tester, feishu_config=None):
    now = datetime.now()
    three_month_ago = now - timedelta(days=92)
    deleted_count, _ = Record.objects.filter(create_time__lt=three_month_ago, pass_rate='100.00').delete()
    logger.info(f"清理了 {deleted_count} 条创建时间早于 {three_month_ago} 的测试计划记录")
    text = f"清理了 {deleted_count} 条创建时间早于 {three_month_ago} 的测试计划记录"
    clear_old_record_rob(text, feishu_config)


@shared_task
def clean_expired_locks():
    r = redis.from_url(settings.CELERY_BROKER_URL)
    keys = r.keys('celery_once:*')
    logger.info(f'所有未设置过期时间的keys:{keys},总共有【{len(keys)}】个')
    for key in keys:
        if r.ttl(key) == -1:  # 如果键没有设置过期时间
            r.delete(key)


@shared_task
def get_sonar_report_task(*args, **kwargs):
    SONAR_SERVER = settings.SONAR_SERVER
    SONAR_USER = settings.SONAR_USER
    SONAR_PASSWORD = settings.SONAR_PASSWORD

    res = requests.get(
        f"{SONAR_SERVER}/api/projects/search?p=1&ps=500",
        auth=HTTPBasicAuth(f"{SONAR_USER}", f"{SONAR_PASSWORD}"),
    ).json()

    res = res.get('components')
    keys = [
        item.get("key") for item in res
        if any(item.get("key") in projects for projects in area_to_project.values())
    ]

    def chunks(iterable, size):
        iterator = iter(iterable)
        for first in iterator:
            yield [first] + list(islice(iterator, size - 1))

    for key_chunk in chunks(keys, 10):
        keys_str = ",".join(key_chunk)
        sonar_report = SonarReport(keys_str)
        history_results = [v[0] for k, v in sonar_report.main().items() if v]

        for result in history_results:
            for key, value in area_to_project.items():
                if result['project'] in value:
                    project_data = {
                        'bugs': int(result.get('bugs', 0) or 0),
                        'code_smells': int(result.get('code_smells', 0) or 0),
                        'coverage': float(result.get('coverage', 0.0) or 0.0),
                        'duplicated_lines_density': float(result.get('duplicated_lines_density', 0.0) or 0.0),
                        'ncloc': int(result.get('ncloc', 0) or 0),
                        'reliability_rating': float(result.get('reliability_rating', 0.0) or 0.0),
                        'security_rating': float(result.get('security_rating', 0.0) or 0.0),
                        'sqale_index': int(result.get('sqale_index', 0) or 0),
                        'sqale_rating': float(result.get('sqale_rating', 0.0) or 0.0),
                        'vulnerabilities': int(result.get('vulnerabilities', 0) or 0),
                        'date': timezone.make_aware(
                            datetime.strptime(result.get('date', '1970-01-01 00:00:00'), '%Y-%m-%d %H:%M:%S'))
                    }

                    project_area, _ = SonarProjectArea.objects.get_or_create(name=key)

                    with transaction.atomic():
                        try:
                            sonar_report_instance, created = SonarReportRecord.objects.update_or_create(
                                project=result['project'],
                                defaults=project_data,
                                area=project_area
                            )
                        except IntegrityError:
                            # Handle the case where the project already exists
                            sonar_report_instance = SonarReportRecord.objects.get(project=result['project'])
                            for attr, value in project_data.items():
                                setattr(sonar_report_instance, attr, value)
                            sonar_report_instance.save()
                            created = False

                    if not created:
                        sonar_report_instance.classes.all().delete()

                    for class_detail in result.get('classes', []):
                        ClassDetail.objects.create(
                            project=sonar_report_instance,
                            file_path=class_detail.get('file_path', ''),
                            ncloc=int(class_detail.get('ncloc', 0) or 0),
                            lines=int(class_detail.get('lines', 0) or 0),
                            class_count=int(class_detail.get('class_count', 0) or 0)
                        )

    # 创建新的 AreaBugSummary 记录
    for area in SonarProjectArea.objects.all():
        total_bugs = SonarReportRecord.objects.filter(area=area).aggregate(total_bugs=models.Sum('bugs'))[
                         'total_bugs'] or 0
        AreaBugSummary.objects.create(
            area=area,
            total_bugs=total_bugs,
            timestamp=timezone.now()
        )


def execute_raw_sql():
    with connection.cursor() as cursor:
        cursor.execute("""
SELECT 
    COALESCE(DATE_FORMAT(t1.create_time, '%Y-%u'), DATE_FORMAT(CURDATE(), '%Y-%u')) AS week, 
    t2.username AS reporter, 
    t2.email,
    COUNT(t1.reporter) AS report_count,
    ROUND(AVG(CASE WHEN t1.lineCoverage >= 0 THEN t1.lineCoverage ELSE '0' END), 2) AS avg_line_coverage
FROM 
    qa_platform.tb_user t2
LEFT JOIN 
    qa_platform.tb_super_jacoco_reporter t1 ON t1.reporter = t2.username 
    AND YEARWEEK(t1.create_time, 1) = YEARWEEK(CURDATE(), 1)
WHERE 
    t2.email LIKE '%@ewan.cn'
    and email not in ('xinq@ewan.cn','axuan@ewan.cn')
GROUP BY 
    t2.username 
ORDER BY 
    week DESC, report_count DESC;
           """)
        results = cursor.fetchall()

        # 将结果转换为字典列表
    columns = ['week', 'reporter', 'email', 'report_count', 'avg_line_coverage']
    return [dict(zip(columns, row)) for row in results]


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


@shared_task
def send_jacoco_reporter_for_weak(feishu_config=None, *args, **kwargs, ):
    results = execute_raw_sql()
    data = eval(feishu_config.get("plan_args"))
    # data = {
    #     "chart_names": ('自己的机器人',)
    # }
    url = 'https://test-qa-feishurobot.ewan.cn/send_jacoco_reporter/'
    payload = {"results": results, **data}
    resp = send_feishu_card(url, payload, 'django-insecure-(s#w#+4!09^nc#oix0=k3)7uq^=i5@_y!rgnhsbdr$io&cih1_')
    logger.info(resp)


@shared_task
def create_loki_meego_story(pk=None, env_id=None, tester=None, feishu_config=None):
    global story_info
    logger.info('feishu_config', feishu_config)
    plan_args = json.loads(feishu_config['plan_args'])
    logger.info('plan_args', plan_args)
    env = plan_args.get("env")
    if not env: return

    nacos = None
    # nacos = EwanNacos()
    base_url = "https://loki-grafana.ewan.cn"
    username = settings.LOKI_USERNAME
    password = settings.LOKI_PASSWORD
    dashboard_titles = []
    away_day = 7
    if nacos:
        dashboard_titles = nacos.get_nacos_config("loki_dashboard_config", "DEFAULT_GROUP").get("dash_board")
        away_day = nacos.get_nacos_config("loki_dashboard_config", "DEFAULT_GROUP").get("away_day")
    client = GrafanaClient(base_url, username, password, away_day)
    results = client.fetch_error_counts(
        dashboard_titles=dashboard_titles,
        from_timestamp=client.seven_days_ago_timestamp,
        to_timestamp=client.now_timestamp,
        env=env
    )
    # logger.info('results', results)
    meego = MiigoInterFaceManager()
    for k, v in client.__dict__.items():
        setattr(meego, k, v)

    for error_info in results:
        try:
            story_info = {
                "Business": error_info['Business'],
                "tester_meego_id": error_info["tester_meego_id"],
                "developer_meego_id": error_info["developer_meego_id"],
                "namespace": error_info['namespace'],
                "appname": error_info['appname'],
                "error_type": error_info['error_type'],
                "error_count": error_info['error_count'],
                "link": error_info['link'],
                "error_message": error_info['error_message'],
                "tester_feishu_email": error_info['tester_feishu_email'],
                "area_id": error_info["area_id"]
            }
            if env == "production":
                meego.create_loki_story(story_info, client.seven_days_ago_timestamp, env)
            else:
                meego.create_loki_issue(story_info, client.seven_days_ago_timestamp, env)
            time.sleep(2)
        except Exception as e:
            logger.info(f"创建meego需求失败：{story_info}")
            continue


def create_jacoco_report(work_item_id):
    work_item_info = get_story_info(work_item_id)
    feature = jsonpath(work_item_info, '$..[?(@.field_key=="field_1f7be6")].field_value')
    if not feature:
        logger.info("分支为空")
        return
    git_urls = get_gitlab_url(feature)
    iteration_id = get_iteration_id(work_item_info)

    data_detail = []
    for item, name in git_urls:
        service_info = get_service_info(name)
        data_detail.append({
            "uuid": int(time.time() * 1000),
            "type": "2",
            "gitUrl": item,
            "baseVersion": "release",
            "nowVersion": "test",
            "address": "",
            "port": "18513",
            "refresh": False,
            "nacos_space_name": service_info["namespace"],
            "nacos_service_name": service_info["service_name"],
            "blockClass": [""],
            "miigoId": iteration_id,
            "projectId": 1
        })
    print()
    for item in data_detail:
        url = "https://test-qa-platform.ewan.cn/jacoco_reporter/make_jacoco_report/"
        json = item
        headers = {
            'authorization': 'Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoyMDAzMjEwNjEwLCJpYXQiOjE3NDQwMTA2MTAsImp0aSI6IjhlNzZkZmNlYTA5YTQyMjlhOGRlYWY3YWRlYTdjODhiIiwidXNlcl9pZCI6MX0.-9BGBLxlvA7-qlaS253UbPaKJcFP7g_Yu5ZdVahTooU',
            'Content-Type': 'application/json',
        }
        res = requests.post(url, json=json, headers=headers)
        logger.info(f"自动创建jacoco报告结果：{res.text}")
        time.sleep(60)
