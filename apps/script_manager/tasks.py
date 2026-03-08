import contextlib
import logging
import os
import uuid
import time
import traceback

import redis
from celery import shared_task
from celery_once import QueueOnce
from django.conf import settings
from django.shortcuts import get_object_or_404
from django_celery_beat.models import PeriodicTask

from script_manager.models import ScriptArgs
from script_manager.scripts_run import GitLabHandler
from EwanSonicConnector.connect_to_sonic import SonicApi

logger = logging.getLogger("celery")
redis_client = redis.from_url("redis://:Im7ndj1z0ecyqaMgmUIW@43.138.230.129:6379/11")

sonic = SonicApi(
    'http://172.20.18.107:3000',
    'fulage',
    '123456',
    "redis://:jLmQvaW5pdC5kL3JlZG@43.139.39.152:6379/3"
)


@shared_task
def run_script(ssh_url, branch, args_pk, log_file_path, script_id, base_extract_to, tester):
    obj = ScriptArgs.objects.get(pk=args_pk)

    def execute_run_script():
        try:
            os.makedirs(os.path.dirname(log_file_path), exist_ok=True)

            handler = GitLabHandler(
                ssh_url=ssh_url,
                branch=branch,
                pk=args_pk,
                script_pk=script_id,
                extract_to=base_extract_to,
                log_file_path=log_file_path,
                tester=tester
            )

            print('开始执行脚本')
            with handler.environment_manager(), open(log_file_path, 'a') as log_file:
                with contextlib.redirect_stdout(log_file), contextlib.redirect_stderr(log_file):
                    handler.run()
                    log_file.flush()
                    os.fsync(log_file.fileno())

            print(f"输出已重定向到 {log_file_path}")
        except Exception as e:
            log_error(log_file_path, e)
        else:
            handler.script_log_obj.result = True
            handler.script_log_obj.save()
        finally:
            update_script_args_log_path(args_pk, log_file_path)

    if not obj.env_var.get('type'):
        execute_run_script()
    # 检查设备状态
    device = sonic.get_all_devices({'platform': 1}, obj.env_var.get('type'))
    if device.get('code') == -1:
        task_data = {
            "ssh_url": ssh_url,
            "branch": branch,
            "args_pk": args_pk,
            "log_file_path": log_file_path,
            "script_id": script_id,
            "base_extract_to": base_extract_to,
            "tester": tester
        }
        add_task_to_queue(task_data)
        logger.info('无可用机器，任务添加进队列')
        return


def log_error(log_file_path, error):
    os.makedirs(os.path.dirname(log_file_path), exist_ok=True)
    with open(log_file_path, 'a') as log_file:
        log_file.write(f"发生错误: {error}\n")
        traceback.print_exc(file=log_file)
        log_file.flush()
        os.fsync(log_file.fileno())
    logger.exception(f"发生错误: {error}")
    traceback.print_exc()


def update_script_args_log_path(args_pk, log_file_path):
    instance = ScriptArgs.objects.get(pk=args_pk)
    instance.log_path = log_file_path
    instance.save()


@shared_task(base=QueueOnce, once={'graceful': True, 'timeout': 3600})
def run_crontab_scripts(args_pk, tester, feishu_config=None):
    args_obj = get_object_or_404(ScriptArgs, pk=args_pk)
    if not args_obj.env_var.get('type'):
        execute_task(args_obj, tester)

    device = sonic.get_all_devices({'platform': 1}, args_obj.env_var.get('type'))

    if device.get('code') == -1:
        task_data = {
            "args_pk": args_pk,
            "tester": tester,
            "feishu_config": feishu_config
        }
        add_task_to_queue(task_data)
        logger.info('无可用机器，任务添加进队列')
    else:
        execute_task(args_obj, tester)


def execute_task(args_obj, tester):
    base_dir = str(settings.BASE_DIR)
    log_dir = os.path.join(os.path.dirname(base_dir), 'script_logs')
    os.makedirs(log_dir, exist_ok=True)

    base_extract_to = os.path.join(os.path.dirname(log_dir), f"a_{uuid.uuid4().hex}")
    timestamp = time.time()
    log_file_name = f'out_put_{args_obj.script}_{args_obj.pk}_{timestamp}.log'
    log_file_path = os.path.join(log_dir, log_file_name)

    data = {
        "ssh_url": args_obj.script.ssh_url,
        "branch": args_obj.script.branch,
        "args_pk": args_obj.pk,
        "log_file_path": log_file_path,
        "script_id": args_obj.script.id,
        "base_extract_to": base_extract_to,
        "tester": tester
    }
    run_script.delay(**data)


@shared_task(base=QueueOnce, once={'graceful': True, 'timeout': 3600})
def check_pending_tasks():
    if not redis_client.llen('pending_tasks'):
        disable_periodic_task('check-pending-tasks')
        logger.info('队列无任务，关闭巡检任务')
        return

    device = sonic.get_all_devices({'platform': 1}, "android")

    if device.get('code') == 0:
        process_pending_tasks()

    # 如果队列为空，关闭定时任务
    if not redis_client.llen('pending_tasks'):
        disable_periodic_task('check-pending-tasks')
        logger.info('队列所有任务执行完毕，关闭巡检定时任务')
    logger.info('无可用机器，暂时不执行')


def process_pending_tasks():
    while redis_client.llen('pending_tasks') > 0:
        task_data = redis_client.lpop('pending_tasks')
        if task_data:
            try:
                task_data = eval(task_data)
                args_obj = get_object_or_404(ScriptArgs, pk=task_data["args_pk"])
                execute_task(args_obj, task_data["tester"])
            except Exception as e:
                logger.exception(f"执行任务时出错: {e}")


def disable_periodic_task(task_name):
    try:
        task = PeriodicTask.objects.get(name=task_name)
        task.enabled = False
        task.save()
    except PeriodicTask.DoesNotExist:
        logger.exception(f"任务 {task_name} 不存在。")


def add_task_to_queue(task_data):
    redis_client.rpush('pending_tasks', str(task_data))
    enable_periodic_task('check-pending-tasks')
    logger.info('添加队列成功，并开启巡检任务')


def enable_periodic_task(task_name):
    try:
        task = PeriodicTask.objects.get(name=task_name)
        if not task.enabled:
            task.enabled = True
            task.save()
    except PeriodicTask.DoesNotExist:
        logger.exception(f"任务 {task_name} 不存在。")
