import copy
import json
import logging
import sys

from celery import shared_task
import jsonpath
from cn2an import an2cn
from process_management.feishu_report import SendFeiShuReport
from process_management.gitlab_interface import check_branch, check_test_branch, check_master_branch, HandleLog, \
    get_project_id_by_name, check_merge_branch, is_branch_exists, get_branch_latest_log, is_merged_by_log, \
    is_merged_by_merge_requests, utc2local
# from process_management.miigo_interfaces.base_interfaces import MiigoKeyWordsManager
# from process_management.miigo_interfaces.base_log import CaseRunLog
from process_management.models import ProcessReport
from datetime import datetime, timedelta
# from projects.jenkins_interface import JenkinsApi
# from process_management.miigo_datas import domain_dict
domain_dict = {}

from apps.process_management.gitlab_interface import get_branch_latest_log_new
from apps.process_management.miigo_datas import feishu_user_id_dict, user_white_list, project_white_list

KW = None
# KW = MiigoKeyWordsManager()
logger = logging.getLogger('celery')


@shared_task
def run_check(project_key, work_item_type_key, rules, pk, sign=False, feishu_host=None, feishu_secret=None,
              open_feishu_msg_sign=False):
    global log
    instance = ProcessReport.objects.get(pk=pk)
    log = None
    # log = CaseRunLog(instance)
    setattr(HandleLog, 'log', log)
    logger.info(f'开始执行流程检测rules = {rules}')

    def set_obj_list(obj, first_key, second_key, second_value, is_remove=True):
        message1 = obj.get(first_key)
        if message1:
            message2 = message1.get(second_key)
            if message2:
                message2.append(second_value)
                if is_remove:
                    message1.update({second_key: list(set(message2))})
                else:
                    message1.update({second_key: message2})
            else:
                if type(second_value) == list:
                    message1.update({second_key: second_value})
                else:
                    message1.update({second_key: [second_value]})
        else:
            if type(second_value) == list:
                obj.update({first_key: {second_key: second_value}})
            else:
                obj.update({first_key: {second_key: [second_value]}})

    def set_obj_dict(obj, first_key, second_key, second_value):
        message = obj.get(first_key)
        if message:
            message.update({second_key: second_value})
        else:
            obj.update({first_key: {second_key: second_value}})

    def batch_get(lst, batch_size=50):
        for i in range(0, len(lst), batch_size):
            yield lst[i:i + batch_size]

    def get_time_str(time):
        if not time:
            return None
        return datetime.fromtimestamp(time / 1000).strftime("%Y-%m-%d")

    # 判断是否都测试完成
    def return_all_tested_flag(item_deployment_infos, project, dev_branch):
        for item_deployment_info in item_deployment_infos:
            for item_deployment in item_deployment_info:
                project_item = item_deployment.get("project")
                dev_branch_item = item_deployment.get("dev_branch")
                is_tested_flag = item_deployment.get("is_tested_flag")
                if project == project_item and dev_branch == dev_branch_item:
                    if not is_tested_flag:
                        return False
        return True

    # 分批发送
    def sendfeishu_spilt(feishu_content):
        feishu_card = []
        feishu_cards = []
        for i in range(len(feishu_content)):
            item = feishu_content[i]
            feishu_card.append(item)
            size_in_kb = sys.getsizeof(json.dumps(feishu_card)) / 1024
            if size_in_kb > 40 or i == len(feishu_content) - 1:
                if size_in_kb > 45:
                    feishu_card.remove(item)
                    feishu_cards.append(copy.deepcopy(feishu_card))
                    feishu_card.clear()
                    feishu_card.append(item)
                else:
                    feishu_cards.append(copy.deepcopy(feishu_card))
                    feishu_card.clear()
        for i in range(len(feishu_cards)):  # 分批发送
            if i == 0:
                header_temp = header
            else:
                header_temp = {}
            bot_obj = SendFeiShuReport(feishu_secret, feishu_host, header_temp, feishu_cards[i])
            logger.info(f'{domain_dict.get(domain_id)}_分批飞书发送消息返回：{bot_obj.response}')

    def return_collapsible_panel(title, elements, expanded):
        return {
            "tag": "collapsible_panel",
            "expanded": expanded,
            "header": {
                "title": {
                    "tag": "markdown",
                    "content": f"**{title}**"
                },
                "vertical_align": "center",
                "padding": "4px 0px 4px 8px",
                "icon": {
                    "tag": "standard_icon",
                    "token": "down-small-ccm_outlined",
                    "color": "",
                    "size": "16px 16px"
                },
                "icon_position": "follow_text",
                "icon_expanded_angle": -180
            },
            "vertical_spacing": "8px",
            "padding": "8px 8px 8px 8px",
            "elements": elements
        }

    # 返回超时子任务告警，测试排期比开发提测时间早告警
    def return_error_task_owners(nodes, today):
        dev_end_data_str = None
        tes_start_data_str = None
        timeout_owners = []
        error_test_schedule_flag = False
        for node in nodes:
            name = node.get('name')
            sub_tasks = node.get("sub_tasks")
            node_estimate_end_date_str = get_time_str(node['node_schedule'].get('estimate_end_date'))
            node_estimate_start_date_str = get_time_str(node['node_schedule'].get('estimate_start_date'))
            for task in sub_tasks:
                passed = task.get('passed')
                estimate_end_date_str = get_time_str(task['schedules'][0].get("estimate_end_date"))
                owners = task.get("owners")
                if not passed:
                    if estimate_end_date_str and estimate_end_date_str < today:
                        timeout_owners.extend(owners)
            if name == "开发中":
                dev_end_data_str = node_estimate_end_date_str
            elif name == "测试中":
                tes_start_data_str = node_estimate_start_date_str
        if dev_end_data_str and tes_start_data_str and tes_start_data_str < dev_end_data_str:
            error_test_schedule_flag = True
        if None in timeout_owners:
            timeout_owners.remove(None)
        return list(set(timeout_owners)), error_test_schedule_flag

    def parse_story_deployment_info(story_deployment_info, item_name, story_id, iteration_name, iteration_id,
                                    work_item_type_key, is_tested_flag):
        """
        解析 story_deployment_info 字符串，将其分割并返回处理后的列表。
        """
        processed_info = []
        if story_deployment_info:
            info_lines = story_deployment_info.rstrip('\n').split('\n')
            info_lines = [line for line in info_lines if line]
            for line in info_lines:
                parts = line.replace(' ', '').split('@')
                if len(parts) == 3:
                    developer, project, dev_branch = parts[0].strip(), parts[1].strip(), parts[2].strip()
                    if developer == "" or project == "" or dev_branch == "":
                        continue
                    processed_info.append({
                        'developer': developer,
                        'project': project.lower(),
                        'dev_branch': dev_branch,
                        'item_name': item_name,
                        "story_id": story_id,
                        "iteration_id": iteration_id,
                        "iteration_name": iteration_name,
                        "work_item_type_key": work_item_type_key,
                        "is_tested_flag": is_tested_flag
                    })
        return processed_info

    def add_index(dict_obj, key):
        val = dict_obj.get(key)
        if not val:
            dict_obj.update({key: 1})
        else:
            dict_obj.update({key: val + 1})

    def collect_data_by_domain(domain_id):
        # 收集user
        collect_users = []
        # 查询对应领域未关闭的迭代的需求
        collect_data_by_domain = []
        collect_all_project_branch = []
        all_owners = []
        try:
            payload = {
                "project_key": project_key,
                "work_item_type_key": "646eb7bd2de5922858fc6178",  # 迭代
                "rules": [
                    {'operator': 'HAS ANY OF', 'param_key': 'field_26e4bb', 'value': [domain_id]},  # 领域
                    {'operator': 'HAS NONE OF', 'param_key': 'work_item_status', 'value': ['0azoo30sx', 'closed']}
                    # 未完成的迭代
                ]
            }
            iteration_datas = getattr(KW, '根据条件搜索需求列表')(**payload)
            for iteration in iteration_datas:
                iteration_id = iteration.get("id")  # 迭代id
                iteration_name = iteration.get("name")  # 迭代名称
                iteration_created_by = iteration.get("created_by")  # 创建人
                temp_datas = []
                # 查询对应迭代的需求
                payload = {
                    "project_key": project_key,
                    "work_item_type_key": "story",  # 需求
                    "rules": [
                        {'operator': 'HAS ANY OF', 'param_key': 'field_fae800', 'value': [iteration_id]},
                        {'operator': 'HAS NONE OF', 'param_key': 'work_item_status', 'value': ['closed']},
                        {'operator': 'CONTAINS', 'param_key': 'field_f44e46', 'value': ['b4sk2ftyd', "as8lwffz2"]}
                        # 协作方有技术、测试
                    ]
                }
                story_datas = getattr(KW, '根据条件搜索需求列表')(**payload)
                temp_datas.extend(story_datas)
                # 查询对应迭代的缺陷
                payload = {
                    "project_key": project_key,
                    "work_item_type_key": "issue",  # 缺陷
                    "rules": [
                        {'operator': 'HAS ANY OF', 'param_key': 'field_04b5a1', 'value': [iteration_id]},
                        {'operator': 'IS NOT NULL', 'param_key': 'field_b7c18d', 'value': ""}  # 修复分支不为空
                    ]
                }
                issue_datas = getattr(KW, '根据条件搜索需求列表')(**payload)
                temp_datas.extend(issue_datas)
                o = jsonpath.jsonpath(temp_datas, f"$..owners")
                if o:
                    all_owners.extend(o)
                item_list = []
                for item in temp_datas:
                    # 类型
                    work_item_type_key = item.get("work_item_type_key")
                    item_id = item.get("id")  # id
                    item_name = item.get("name")  # 名称
                    item_fields = item.get("fields")  # 字典项
                    item_state_key = item.get("work_item_status").get("state_key")  # 当前状态
                    item_state_times = item.get("state_times")
                    #
                    item_deployment_info = None  # 部署工程/分支
                    is_exists_deployment_info_field = False
                    item_role_testers = []  # 测试人员
                    item_role_developers = []  # 开发人员
                    commit_to_test_flag = None  # 是否已提测
                    is_release_flag = None  # 是否已发布上线
                    is_tested_flag = None  # 是否已测试完成
                    item_current_state = None
                    item_flow = None  # 流程节点详情
                    if item_state_times:
                        for story_state_time in item_state_times:
                            name = story_state_time.get("name")
                            end_time = story_state_time.get("end_time")
                            if name == "开发中" and end_time != 0:  # 已提测
                                commit_to_test_flag = True
                            elif name == "测试中" and end_time != 0:  # 测试完成
                                is_tested_flag = True
                            elif name == "发布上线" and end_time != 0:  # 测试完成
                                is_release_flag = True
                            if end_time == 0:
                                item_current_state = name
                    for issue_field in item_fields:
                        field_key = issue_field['field_key']
                        field_value = issue_field['field_value']
                        if field_key == "field_1f7be6":  # 需求的部署工程/分支
                            is_exists_deployment_info_field = True
                            item_deployment_info = field_value
                        elif field_key == "issue_operator":  # 缺陷的经办人
                            item_role_developers = field_value
                        elif field_key == "issue_reporter":  # 缺陷的报告人
                            item_role_testers = field_value
                        elif field_key == "field_b7c18d":  # 缺陷的修复分支
                            item_deployment_info = field_value
                            is_exists_deployment_info_field = True
                        elif field_key == "role_owners":
                            for value_item in field_value:
                                role = value_item['role']
                                owners = value_item['owners']
                                if role == "role_a0420f":  # 测试人员
                                    item_role_testers = owners
                                elif role == "role_1c7eec":
                                    item_role_developers = owners
                    if work_item_type_key == "issue":
                        if item_state_key == "CLOSED":
                            is_tested_flag = True
                    # elif work_item_type_key == "story":
                    #     # 流程节点
                    #     item_flow = getattr(KW, '根据work_item_id查询对应的节点流')(**{
                    #         "project_key": project_key,
                    #         "work_item_type_key": work_item_type_key,
                    #         "work_item_id": item_id
                    #     })
                    #     item_flow = item_flow.get("data")
                    #     o = jsonpath.jsonpath(item_flow, f"$..owners")
                    #     if o:
                    #         all_owners.extend(o)
                    # 组装需要的数据
                    deployment_info = parse_story_deployment_info(item_deployment_info, item_name, item_id,
                                                                  iteration_name, iteration_id, work_item_type_key,
                                                                  is_tested_flag)
                    if len(deployment_info) == 0 and work_item_type_key == "issue":
                        # 没有分支的缺陷不添加
                        continue
                    for info in deployment_info:
                        collect_all_project_branch.append(f'{info.get("project")}@{info.get("dev_branch")}')
                    items_new = {
                        "work_item_type_key": work_item_type_key,
                        "item_id": item_id,
                        "item_name": item_name,
                        "item_deployment_info": deployment_info,
                        "is_exists_deployment_info_field": is_exists_deployment_info_field,
                        "commit_to_test_flag": commit_to_test_flag,
                        "is_tested_flag": is_tested_flag,
                        "is_release_flag": is_release_flag,
                        'item_role_testers': item_role_testers,
                        'item_role_developers': item_role_developers,
                        "item_current_state": item_current_state,
                        "item_state_key": item_state_key,
                        "item_flow": item_flow
                    }
                    item_list.append(items_new)
                iteration = {
                    "iteration_id": iteration_id,
                    "iteration_name": iteration_name,
                    "iteration_created_by": iteration_created_by,
                    "item_list": item_list
                }
                collect_data_by_domain.append(iteration)
            # 查询对应领域迭代外的部署工程/分支不为空，更新时间在最近一个月内的需求
            payload = {
                "project_key": project_key,
                "work_item_type_key": "646eb7bd2de5922858fc6178",  # 迭代
                "rules": [
                    {'operator': 'HAS ANY OF', 'param_key': 'field_26e4bb', 'value': [domain_id]},  # 领域
                    {'operator': '>=', 'param_key': 'updated_at',
                     'value': int((datetime.now() - timedelta(days=30)).timestamp()) * 1000}  # 更新时间>=30天前
                    # 未完成的迭代
                ]
            }
            iteration_other_datas = getattr(KW, '根据条件搜索需求列表')(**payload)
            iteration_ids = [item.get("id") for item in iteration_datas]
            for iteration_other in iteration_other_datas:
                iteration_id = iteration_other["id"]
                if iteration_id not in iteration_ids:  # 已关闭的迭代
                    # 查询对应迭代的需求
                    payload = {
                        "project_key": project_key,
                        "work_item_type_key": "story",  # 需求
                        "rules": [
                            {'operator': 'HAS ANY OF', 'param_key': 'field_fae800', 'value': [iteration_id]},
                            {'operator': '!=', 'param_key': 'work_item_status', 'value': ['closed']},
                            {'operator': 'CONTAINS', 'param_key': 'field_f44e46', 'value': ['b4sk2ftyd', "as8lwffz2"]}
                            # 协作方有技术、测试
                        ]
                    }
                    story_other_datas = getattr(KW, '根据条件搜索需求列表')(**payload)
                    o = jsonpath.jsonpath(story_other_datas, f"$..owners")
                    if o:
                        all_owners.extend(o)
                    # 记录历史需求部署分支
                    for story in story_other_datas:
                        story_id = story.get("id")  # 需求id
                        story_name = story.get("name")  # 需求名称
                        story_fields = story.get("fields")  # 需求字典项
                        #
                        story_deployment_info = None  # 部署工程/分支
                        for issue_field in story_fields:
                            field_key = issue_field['field_key']
                            field_value = issue_field['field_value']
                            if field_key == "field_1f7be6":  # 部署工程/分支
                                story_deployment_info = field_value
                                break
                        story_deployment_info = parse_story_deployment_info(story_deployment_info, story_name, story_id,
                                                                            None,
                                                                            None, "story", True)
                        for info in story_deployment_info:
                            collect_all_project_branch.append(f'{info.get("project")}@{info.get("dev_branch")}')
                    # 查询对应迭代的缺陷
                    payload = {
                        "project_key": project_key,
                        "work_item_type_key": "issue",  # 缺陷
                        "rules": [
                            {'operator': 'HAS ANY OF', 'param_key': 'field_04b5a1', 'value': [iteration_id]},
                            {'operator': 'IS NOT NULL', 'param_key': 'field_b7c18d', 'value': ""}  # 修复分支不为空
                        ]
                    }
                    issue_other_datas = getattr(KW, '根据条件搜索需求列表')(**payload)
                    o = jsonpath.jsonpath(issue_other_datas, f"$..owners")
                    if o:
                        all_owners.extend(o)
                    # 记录历史需求部署分支
                    for issue in issue_other_datas:
                        issue_id = issue.get("id")  # 缺陷id
                        issue_name = issue.get("name")  # 缺陷名称
                        issue_fields = issue.get("fields")  # 缺陷字典项
                        #
                        issue_deployment_info = None  # 部署工程/分支
                        for issue_field in issue_fields:
                            field_key = issue_field['field_key']
                            field_value = issue_field['field_value']
                            if field_key == "field_b7c18d":  # 部署工程/分支
                                issue_deployment_info = field_value
                                break
                        issue_deployment_info = parse_story_deployment_info(issue_deployment_info, issue_name, issue_id,
                                                                            None,
                                                                            None, "issue", True)
                        for info in issue_deployment_info:
                            collect_all_project_branch.append(f'{info.get("project")}@{info.get("dev_branch")}')
        except Exception as e:
            print(f"error:{e}")
        # 取所有用户转中文
        if all_owners:
            for owner_item in all_owners:
                if owner_item:
                    collect_users.extend(owner_item)
        collect_users_new = list(set(collect_users))  # 去重

        if len(collect_users_new) != 0:
            user_cols1, user_cols2 = {}, {}
            for batch in batch_get(collect_users_new):  # 限数量，分批
                user_col1, user_col2 = getattr(KW, '获取用户信息')(**{"user_key": batch, "email": None})
                user_cols1.update(user_col1)
                user_cols2.update(user_col2)
            # 将user_id转换成中文
            for u_id in user_cols2:
                collect_data_by_domain = json.loads(
                    json.dumps(collect_data_by_domain, ensure_ascii=False).replace(u_id, user_cols2.get(u_id)))
        collect_all_project_branch = list(set(collect_all_project_branch))  # 去重
        return collect_data_by_domain, collect_all_project_branch

    def processing_miigo_data(miigo_data, collect_all_project_branch):
        # ======处理数据======
        branch_check_test_temp, branch_check_release_temp, branch_check_master_temp = [], [], []
        branch_mr = {}
        place_on_file = []
        dev_need_mr_to_test_dict = {}
        project_permissions = []
        today = datetime.now().strftime("%Y-%m-%d")
        item_deployment_infos = jsonpath.jsonpath(miigo_data, "$..item_deployment_info")
        try:
            if not item_deployment_infos:
                item_deployment_infos = []
            # 初始化数据
            for iteration in miigo_data:
                error_type = {
                    "分支填写": 0,
                    "分支不存在": 0,
                    "分支命名": 0,
                    "分支合并": 0,
                    "分支错误": 0,
                    "开权限": 0
                }
                iteration_id = iteration.get("iteration_id")
                item_list = iteration.get("item_list")  # 迭代的需求
                for item in item_list:
                    error_info = []
                    work_item_type_key = item.get("work_item_type_key")
                    item_name = item.get("item_name")
                    item_id = item.get("item_id")
                    item_deployment_info = item.get("item_deployment_info")  # 部署工程/分支
                    is_exists_deployment_info_field = item.get("is_exists_deployment_info_field")  # 是否存在部署工程/分支字段
                    commit_to_test_flag = item.get("commit_to_test_flag")  # 是否已提测
                    is_release_flag = item.get("is_release_flag")  # 是否已发布上线
                    item_role_testers = item.get("item_role_testers")  # 测试人员
                    item_role_developers = item.get("item_role_developers")  # 开发人员
                    item_flow = item.get("item_flow")  # 流程节点
                    item_state_key = item.get("item_state_key")  # 当前节点
                    developers_temp = copy.deepcopy(item_role_developers)
                    # 所有任务--告警超时的子任务
                    if item_flow:
                        timeout_task_owner, error_test_schedule_flag = return_error_task_owners(
                            item_flow.get('workflow_nodes'), today)
                        if len(timeout_task_owner) != 0:
                            error_key = "任务超时"
                            error_info.append(
                                f'{error_key}||存在超时未点完成的子任务@{"@".join(timeout_task_owner)}')
                            add_index(error_type, error_key)
                        if error_test_schedule_flag and not commit_to_test_flag:  # 未提测才关注开发变更排期的情况
                            error_key = "测试排期"
                            error_info.append(
                                f"{error_key}||测试排期开始时间早于开发提测时间@{'@'.join(item_role_testers)}")
                            add_index(error_type, error_key)
                    if not is_exists_deployment_info_field:
                        # miigo流程没有部署工程/分支字段，跳过
                        continue
                    # 已提测的需求但未上线\缺陷才进行验证
                    if (
                            (work_item_type_key == "story"
                             and commit_to_test_flag
                             and not is_release_flag
                             and item_state_key != "end")
                            or work_item_type_key == "issue"
                    ):
                        if len(item_deployment_info) == 0:
                            item_role_developers_new = list(set(item_role_developers) - set(user_white_list))
                            if len(item_role_developers_new) != 0:
                                # 没有找到提测分支信息
                                error_key = "分支填写"
                                error_info.append(
                                    f"{error_key}||没有填部署工程/分支信息，或没有按格式填写，[填写格式模板](https://eworldgroup.feishu.cn/wiki/ROCgwb5Aiil2B1kRStuczBaInNf)@{'@'.join(item_role_developers_new)}")
                                add_index(error_type, error_key)
                        else:
                            # 遍历所有部署信息
                            for deployment_info_item in item_deployment_info:
                                developer = deployment_info_item.get("developer")  # 开发人员
                                if developers_temp and developer in developers_temp:
                                    developers_temp.remove(developer)
                                project = deployment_info_item.get("project")  # 部署工程
                                dev_branch = deployment_info_item.get("dev_branch")  # 开发分支
                                if project == "无" and dev_branch == "无":
                                    # 开发人员无须代码开发，跳到下一个
                                    continue
                                if developer in user_white_list:  # 过滤白名单人员
                                    continue
                                # 查询项目id，有可能有同名的项目
                                project_ids = get_project_id_by_name(project)
                                if not project_ids:
                                    # 判断一下是否填了jenkins的工程名，进行转换
                                    # jenkins_obj = JenkinsApi().get_project_parameters(project_name=project)
                                    jenkins_obj = {}
                                    if 'GitLabURL' in jenkins_obj:
                                        gitlab_url = jenkins_obj.get("GitLabURL")
                                        project_new = gitlab_url[gitlab_url.rfind('/') + 1:gitlab_url.rfind('.')]
                                        deployment_info_item.update({"project": project_new})
                                        project_ids = get_project_id_by_name(project_new)
                                    if not project_ids:
                                        # 项目没有权限，跳到下一个
                                        error_key = "开权限"
                                        text = f"{error_key}||工程【{project}】gitlab账号qacommon没有权限,开发人员 -- {developer}"
                                        if text not in project_permissions:
                                            project_permissions.append(text)
                                            error_info.append(f"{text}@大壮")
                                            add_index(error_type, error_key)
                                        continue
                                for i in range(len(project_ids)):
                                    project_id = project_ids[i]
                                    deployment_info_item.update({"project_id": project_id})
                                    developers = [developer]
                                    # 验证开发分支是否存在
                                    is_dev_branch_exists = is_branch_exists(project_id, dev_branch, branch_logs)
                                    if is_dev_branch_exists is None:
                                        # 项目没有权限，跳到下一个
                                        error_key = "开权限"
                                        text = f"{error_key}||工程【{project}】gitlab账号qacommon查询403,开发人员 -- {developer}"
                                        if text not in project_permissions:
                                            project_permissions.append(text)
                                            error_info.append(f"{text}@大壮")
                                            add_index(error_type, error_key)
                                        continue
                                    if not is_dev_branch_exists:
                                        if i == len(project_ids) - 1:
                                            # 最后一个id都没有扎到分支
                                            error_key = "分支不存在"
                                            error_info.append(
                                                f"{error_key}||工程【{project}】分支【{dev_branch}】不存在@{developer}")
                                            add_index(error_type, error_key)
                                        # 后面的检查都依赖开发分支，不存在跳到下一个
                                        continue
                                    if project in project_white_list:  # 白名单项目不校验
                                        continue
                                    if (dev_branch in [test_base, test_ci_base]
                                            or dev_branch in [release_base, release_ci_base, pre_release_base]
                                            or dev_branch == master_base):
                                        error_key = "分支错误"
                                        error_info.append(
                                            f"{error_key}||工程【{project}】开发分支【{dev_branch}】填写错误,请填写正确的开发分支@{developer}")
                                        add_index(error_type, error_key)
                                        continue
                                    # 验证开发分支格式
                                    error_key = "分支命名"
                                    dev_branch_error = f"{error_key}||工程【{project}】分支【{dev_branch}】没有以feature/或hotfix/命名开头@{developer}"
                                    if not dev_branch.startswith("feature/") and not dev_branch.startswith("hotfix/"):
                                        error_info.append(dev_branch_error)
                                        add_index(error_type, error_key)
                                    # 验证测试分支是否存在
                                    is_test_base_branch_exists = is_branch_exists(project_id, test_base, branch_logs)
                                    is_test_ci_base_branch_exists = is_branch_exists(project_id, test_ci_base,
                                                                                     branch_logs)
                                    is_test_branch_exists = is_test_base_branch_exists or is_test_ci_base_branch_exists
                                    if not is_test_base_branch_exists and not is_test_ci_base_branch_exists:
                                        error_key = "分支不存在"
                                        error_info.append(
                                            f"{error_key}||工程【{project}】分支【{test_base}】不存在@{'@'.join(developers)}")
                                        add_index(error_type, error_key)
                                    elif is_test_base_branch_exists:
                                        deployment_info_item.update({"test": test_base})
                                    elif is_test_ci_base_branch_exists:
                                        deployment_info_item.update({"test": test_ci_base})
                                    # 验证发布分支是否存在
                                    is_release_base_branch_exists = is_branch_exists(project_id, release_base,
                                                                                     branch_logs)
                                    is_release_ci_base_branch_exists = is_branch_exists(project_id, release_ci_base,
                                                                                        branch_logs)
                                    is_pre_release_base_branch_exists = is_branch_exists(project_id, pre_release_base,
                                                                                         branch_logs)
                                    is_release_branch_exists = is_release_base_branch_exists or is_release_ci_base_branch_exists or is_pre_release_base_branch_exists
                                    if not is_release_base_branch_exists and not is_release_ci_base_branch_exists and not is_pre_release_base_branch_exists:
                                        error_key = "分支不存在"
                                        error_info.append(
                                            f"{error_key}||工程【{project}】分支【{release_base}】不存在@{'@'.join(developers)}")
                                        add_index(error_type, error_key)
                                    elif is_release_base_branch_exists:
                                        deployment_info_item.update({"release": release_base})
                                    elif is_release_ci_base_branch_exists:
                                        deployment_info_item.update({"release": release_ci_base})
                                    elif is_pre_release_base_branch_exists:
                                        deployment_info_item.update({"release": pre_release_base})
                                    test = deployment_info_item.get("test")
                                    release = deployment_info_item.get("release")
                                    # 验证归档分支是否存在
                                    is_master_branch_exists = is_branch_exists(project_id, master_base, branch_logs)
                                    if not is_master_branch_exists:
                                        error_key = "分支不存在"
                                        error_info.append(
                                            f"{error_key}||工程【{project}】分支【{master_base}】不存在@{'@'.join(developers)}")
                                        add_index(error_type, error_key)
                                    # 进行分支比对检查
                                    if is_dev_branch_exists and is_test_branch_exists:
                                        # 开发分支和测试分支都存在
                                        # 拿到最新的开发分支日志
                                        latest_log_dev_new = get_branch_latest_log_new(project_id, dev_branch, test,
                                                                                       merge_temp_logs)
                                        # 取工程分支相关联的需求是否都测试完成
                                        is_all_tested = return_all_tested_flag(item_deployment_infos, project,
                                                                               dev_branch)
                                        # 检查dev合test情况
                                        check_msg = check_branch(project, project_id, dev_branch, latest_log_dev_new,
                                                                 test, developer, merge_temp_logs, release,
                                                                 item_role_testers, is_all_tested)
                                        if check_msg:
                                            if check_msg.startswith("**"):
                                                if work_item_type_key == "story":
                                                    name = "需求"
                                                else:
                                                    name = "缺陷"
                                                name_link = f"[{name}](https://project.feishu.cn/project_games/{work_item_type_key}/detail/{item_id})"
                                                # dev没有合到test合并情况
                                                set_obj_list(dev_need_mr_to_test_dict, iteration_id,
                                                             f"【{name_link}】:{item_name}||@{'@'.join(item_role_testers)}",
                                                             check_msg)
                                            else:
                                                error_key = "分支合并"
                                                error_info.append(f"{error_key}||{check_msg}")
                                                add_index(error_type, error_key)
                                    if is_dev_branch_exists and is_release_branch_exists:
                                        # 开发分支和发布分支都存在
                                        # 拿到最新的开发分支日志
                                        latest_log_dev_new = get_branch_latest_log_new(project_id, dev_branch, release,
                                                                                       merge_temp_logs)
                                        # 检查dev合release情况
                                        is_dev_mr_to_release_by_log_flag = is_merged_by_log(project_id,
                                                                                            latest_log_dev_new,
                                                                                            release,
                                                                                            merge_temp_logs)
                                        is_dev_mr_to_release_mr_obj = is_merged_by_merge_requests(project_id,
                                                                                                  dev_branch,
                                                                                                  release,
                                                                                                  merge_temp_logs)
                                        if ((is_dev_mr_to_release_by_log_flag or is_dev_mr_to_release_mr_obj)
                                                and dev_branch_error in error_info):
                                            # 已经合release了，就不提示分支命名
                                            error_info.remove(dev_branch_error)
                                        deployment_info_item.update(
                                            {"is_dev_mr_to_release_by_log_flag": is_dev_mr_to_release_by_log_flag})
                                        deployment_info_item.update(
                                            {"is_dev_mr_to_release_mr_obj": is_dev_mr_to_release_mr_obj})
                                        deployment_info_item.update({"latest_log_dev": latest_log_dev_new})
                                    # 工程@分支级别一次性检查
                                    # if is_dev_branch_exists and is_master_branch_exists and f"{project_id}@{dev_branch}" not in branch_check_master_temp:
                                    #     # 记录已检查过的工程
                                    #     branch_check_master_temp.append(f"{project_id}@{dev_branch}")
                                    #     # 拿到最新的开发分支日志
                                    #     latest_log_master = get_branch_latest_log(project_id, master)
                                    #     # 检查master合dev情况
                                    #     is_master_mr_to_dev_flag = is_merged_by_log(project_id, latest_log_master,
                                    #                                                 dev_branch,
                                    #                                                 merge_temp_logs)
                                    #     if not is_master_mr_to_dev_flag:
                                    #         error_key = "分支合并"
                                    #         error_info.append(
                                    #             f"{error_key}||工程【{project}】没有将分支【{master}】最新内容合并到分支【{dev_branch}】@{developer}")
                                    #         add_index(error_type, error_key)
                                    # 工程级别一次性检查
                                    if is_test_branch_exists and project_id not in branch_check_test_temp:
                                        test = deployment_info_item.get("test")
                                        # 记录已检查过的工程
                                        branch_check_test_temp.append(project_id)
                                        if is_release_branch_exists:
                                            # 测试分支和发布分支都存在
                                            check_msg = check_test_branch(project, project_id, test, release,
                                                                          developers,
                                                                          merge_temp_logs)
                                            error_key = "分支合并"
                                            error_info.append(f"{error_key}||{check_msg}")
                                            add_index(error_type, error_key)
                                            #
                                            message = check_merge_branch(project, project_id, test, release,
                                                                         collect_all_project_branch, merge_temp_logs)
                                            if len(message) != 0:
                                                set_obj_dict(branch_mr, f"{project}（{project_id}）",
                                                             f"分支{test}合并记录(与{release}比较)",
                                                             message)
                                        # 工程级别一次性检查
                                        if is_release_branch_exists and is_master_branch_exists and project_id not in branch_check_release_temp:
                                            # 记录已检查过的工程
                                            branch_check_release_temp.append(project_id)
                                            # 发布分支和归档分支都存在
                                            check_msg = check_master_branch(project_id, release, master_base, days,
                                                                            merge_temp_logs)
                                            if check_msg:
                                                place_on_file.append(f"**{project}（{project_id}）**,{check_msg}")
                                            message = check_merge_branch(project, project_id, release, master_base,
                                                                         collect_all_project_branch, merge_temp_logs)
                                            if len(message) != 0:
                                                set_obj_dict(branch_mr, f"{project}（{project_id}）",
                                                             f"分支{release}合并记录(与{master_base}比较)",
                                                             message)
                                    break
                            if work_item_type_key == "story":
                                for developer in developers_temp:
                                    if developer not in user_white_list:
                                        error_key = "分支填写"
                                        error_info.append(
                                            f"{error_key}||没有填部署工程/分支信息，或没有按格式填写，[填写格式模板](https://eworldgroup.feishu.cn/wiki/ROCgwb5Aiil2B1kRStuczBaInNf)@{developer}")
                                        add_index(error_type, error_key)
                    error_info = list(set(error_info))
                    error_info_new = []
                    for err in error_info:
                        if "None" not in err:
                            error_info_new.append(err)
                    item.update({"error_info": error_info_new})
                getattr(HandleLog, 'log').info_log(json.dumps(error_type, ensure_ascii=False))
        except Exception as e:
            print(f"error:{e}")
        # 返回
        return miigo_data, branch_mr, place_on_file, dev_need_mr_to_test_dict

    def assembling_visible_data(miigo_data, branch_mr, place_on_file, dev_need_mr_to_test_dict):
        # ======组装数据======
        show_json = {}
        elements = []
        elements.append({
            "tag": "markdown",
            "content": "注：<font color='red'>红色</font>为必处理，其他按需，有疑问，请联系【大壮】，[提测分支模板](https://eworldgroup.feishu.cn/wiki/ROCgwb5Aiil2B1kRStuczBaInNf)\n"
        })
        elements.append({
            "tag": "hr"
        })
        iteration_index = 1
        iteration_mr = {}
        iteration_tester = []
        for iteration in miigo_data:
            user_error = {}
            error_index = 1
            error_number = 0
            error_item_number = 0
            error_type = {}
            user_error_dict = {}
            collect_iteration_and_story = {}
            collect_iteration_and_branch = {}
            collect_iteration_and_branch_item = {}
            iteration_id = iteration.get("iteration_id")  # 迭代id
            iteration_name = iteration.get("iteration_name")  # 迭代名称
            item_list = iteration.get("item_list")  # 迭代的内容
            iteration_created_by = iteration.get("iteration_created_by")
            iteration_name = f"【[迭代](https://project.feishu.cn/project_games/ewan_iteration/detail/{iteration_id})】:{iteration_name}"
            elements.append({
                "tag": "markdown",
                "content": f"**{an2cn(iteration_index)}、{iteration_name}**\n"
            })
            for item in item_list:
                work_item_type_key = item.get("work_item_type_key")
                item_name = item.get('item_name')
                item_id = item.get('item_id')
                error_info = item.get('error_info')
                item_role_developers = item.get('item_role_developers')
                commit_to_test_flag = item.get("commit_to_test_flag")
                item_current_state = item.get("item_current_state")
                item_state_key = item.get("item_state_key")
                is_release_flag = item.get("is_release_flag")
                item_role_testers = item.get("item_role_testers")  # 测试人员
                if work_item_type_key == "story":
                    name = "需求"
                else:
                    name = "缺陷"
                name_link = f"[{name}](https://project.feishu.cn/project_games/{work_item_type_key}/detail/{item_id})"
                if error_info:
                    error_number = error_number + 1
                    collect_iteration_and_story.update({f"【{work_item_type_key}】:{item_name}": error_info})
                    for error in error_info:
                        err_attr = error.split("||")
                        temp_attr = err_attr[1].split("@")
                        for i in range(1, len(temp_attr)):
                            user_name = temp_attr[i]
                            exists = False
                            if user_error.get(user_name) is not None:
                                if user_error.get(user_name).get(temp_attr[0]) is not None:
                                    exists = True
                            if not exists:
                                error_item_number = error_item_number + 1
                                add_index(error_type, err_attr[0])
                                set_obj_list(user_error_dict, iteration_id, user_name,
                                             f"<font color='red'>{err_attr[0]}</font>", False)
                                set_obj_list(user_error, user_name, temp_attr[0], f"{name_link}:{item_name}")

                    error_index = error_index + 1
                if ((work_item_type_key == "story" and commit_to_test_flag and not is_release_flag)
                        or work_item_type_key == "issue"):
                    if item_current_state:
                        state_name = f"{name_link}_{item_current_state}"
                    else:
                        state_name = f"{name_link}_{item_state_key}"
                    item_deployment_info = item.get("item_deployment_info")
                    for deployment_info in item_deployment_info:
                        release = deployment_info.get("release")
                        if not release:
                            release = release_base
                        key1 = f"<font color='green'>已合{release}</font>"
                        key2 = f"<font color='yellow'>已合过{release}</font>"
                        key3 = f"<font color='purple'>未合{release}</font>"
                        key4 = f"<font color='blue'>白名单项目自行判断</font>"
                        project = deployment_info.get("project")
                        if project == "无":
                            continue
                        project_id = deployment_info.get("project_id")
                        if not project_id:
                            project_id = "无权限"
                        dev_branch = deployment_info.get("dev_branch")
                        item_name = f"{deployment_info.get('item_name')} -- **@{'@'.join(sorted(item_role_developers if item_role_developers is not None else []))}  @{'@'.join(sorted(item_role_testers if item_role_testers is not None else []))}**"
                        is_dev_mr_to_release_by_log_flag = deployment_info.get('is_dev_mr_to_release_by_log_flag')
                        is_dev_mr_to_release_mr_obj = deployment_info.get('is_dev_mr_to_release_mr_obj')
                        latest_log_dev = deployment_info.get('latest_log_dev')
                        if project in project_white_list:
                            dev_branch_str1 = f'【{dev_branch}】{key4}({state_name}节点:{item_name})'
                            dev_branch_str2 = f'工程【{project}（{project_id}）】分支【{dev_branch}】{key4}'
                        else:
                            if is_dev_mr_to_release_mr_obj:
                                if is_dev_mr_to_release_by_log_flag:
                                    dev_branch_str1 = f'【{dev_branch}】{key1}({state_name}节点:{item_name})'
                                    dev_branch_str2 = f'工程【{project}（{project_id}）】分支【{dev_branch}】{key1}'
                                else:
                                    dev_branch_str1 = f'【{dev_branch}】{key2}({state_name}节点:{item_name}),<font color="yellow">但有最新内容没合{release}</font><【title = {latest_log_dev["title"]},time = {utc2local(latest_log_dev["created_at"])},user = {latest_log_dev["committer_name"]}】>'
                                    dev_branch_str2 = f'工程【{project}（{project_id}）】分支【{dev_branch}】{key2},<font color="yellow">但有最新内容没合{release}</font><【title = {latest_log_dev["title"]},time = {utc2local(latest_log_dev["created_at"])},user = {latest_log_dev["committer_name"]}】>'
                            else:
                                if is_dev_mr_to_release_by_log_flag:
                                    dev_branch_str1 = f'【{dev_branch}】{key1}({state_name}节点:{item_name}),<font color="green">最新日志在{release},但未检索到mr记录</font>'
                                    dev_branch_str2 = f'工程【{project}（{project_id}）】分支【{dev_branch}】{key1},<font color="green">最新日志在{release},但未检索到mr记录</font>'
                                else:
                                    dev_branch_str1 = f'【{dev_branch}】{key3}({state_name}节点:{item_name})'
                                    dev_branch_str2 = f'工程【{project}（{project_id}）】分支【{dev_branch}】{key3}'
                        # 记录已经合release的内容，排除已关闭的缺陷
                        if (key1 in dev_branch_str1 or key2 in dev_branch_str1) and (work_item_type_key == "story" or (
                                work_item_type_key == "issue" and item_state_key != "CLOSED")):
                            set_obj_list(iteration_mr, iteration_name, project, dev_branch_str1)
                            iteration_tester.extend(item_role_testers)
                        # 记录不同维度
                        set_obj_list(collect_iteration_and_branch, iteration_id, f"{project}（{project_id}）",
                                     dev_branch_str1)
                        set_obj_list(collect_iteration_and_branch_item, iteration_id, f"{state_name}节点:{item_name}",
                                     dev_branch_str2)
            # 计算
            all_number = len(item_list)
            if all_number == 0:
                error_proportion = 0.0
            else:
                error_proportion = round((error_number / all_number) * 100, 2)
            if error_proportion == 0.0:
                icon = "🟢"
            elif error_proportion == 100.0:
                icon = "🔴"
            else:
                icon = "🟡"
            elements.append({
                "tag": "div",
                "fields": [
                    {
                        "is_short": True,
                        "text": {
                            "content": f"🟢 **检查记录总数**: {len(item_list)}个",
                            "tag": "lark_md",
                        },
                    },
                    {
                        "is_short": True,
                        "text": {
                            "content": f"{icon} **记录异常占比**: {error_proportion}%",
                            "tag": "lark_md",
                        },
                    }
                ]
            })
            if len(item_list) == 0:  # 迭代没有内容
                # user_id = feishu_user_id_dict.get(iteration_created_by)
                # if user_id:
                #     content = f"<at id={user_id}>{iteration_created_by}</at>迭代没有关联需求"
                # else:
                #     content = f"@{iteration_created_by}迭代没有关联需求"
                # elements.append({
                #     "tag": "markdown",
                #     "content": content
                # })
                # 没有待发布工程信息，也没有异常内容，不展示
                elements = elements[:-2]
                iteration_index = iteration_index - 1
                print("没有关联需求")
            else:
                if error_proportion > 0:  # 有异常信息
                    fields = []
                    for key in error_type:
                        value = error_type[key]
                        if value == 0:
                            continue
                        fields.append(
                            {
                                "is_short": True,
                                "text": {
                                    "content": f"🟠 **{key}**: {round((value / error_item_number) * 100, 2)}%",
                                    "tag": "lark_md",
                                },
                            }
                        )
                    elements.append(
                        return_collapsible_panel(f"**详细异常占比分布（总{error_item_number}条）**", [
                            {
                                "tag": "div",
                                "fields": fields
                            }
                        ],
                                                 False)
                    )
                    # 按人拼接异常数据
                    for user_name in user_error:
                        msg = user_error.get(user_name)
                        msg_str = ""
                        err_num = 0
                        i = 1
                        for m in msg:
                            msg_str = f"{msg_str}\n{i}. {m}"
                            j = 1
                            el = msg.get(m)
                            for e in sorted(el):
                                msg_str = f"{msg_str}\n    {j}. {e}\n"
                                j = j + 1
                                err_num = err_num + 1
                            i = i + 1
                        user_id = feishu_user_id_dict.get(user_name)
                        user_err = user_error_dict.get(iteration_id).get(user_name)
                        error_list = []
                        for er in list(set(user_err)):
                            count = user_err.count(er)
                            error_list.append(f"{er}({count})")
                        # 没配id的不加at
                        if user_id:
                            title_name = f"<at id={user_id}>{user_name}</at>待处理[{err_num}]条[{'、'.join(error_list)}]"
                        else:
                            title_name = f"@{user_name}待处理[{err_num}]条[{'、'.join(error_list)}]"
                        elements.append(
                            return_collapsible_panel(
                                title_name, [
                                    {
                                        "tag": "markdown",
                                        "content": msg_str
                                    }
                                ], False)
                        )
                # 没有待发布工程
                iteration_and_branch = collect_iteration_and_branch.get(iteration_id)
                iteration_and_branch_item = collect_iteration_and_branch_item.get(iteration_id)
                if not iteration_and_branch:
                    if error_proportion == 0:
                        # 没有待发布工程信息，也没有异常内容，不展示
                        elements = elements[:-2]
                        iteration_index = iteration_index - 1
                else:
                    # 工程维度
                    datas_str = ""
                    i = 1
                    for project in iteration_and_branch:
                        branchs = sorted(iteration_and_branch.get(project))
                        datas_str = f"{datas_str}\n{i}. **{project}**"
                        j = 1
                        for br_msg in branchs:
                            datas_str = f"{datas_str}\n    {j}. {br_msg}"
                            j = j + 1
                        i = i + 1
                    # 需求/缺陷维度
                    datas_str2 = ""
                    i = 1
                    for project in iteration_and_branch_item:
                        branchs = sorted(iteration_and_branch_item.get(project))
                        project = project.replace("**", "")
                        datas_str2 = f"{datas_str2}\n{i}. **{project}**"
                        j = 1
                        for br_msg in branchs:
                            datas_str2 = f"{datas_str2}\n    {j}. {br_msg}"
                            j = j + 1
                        i = i + 1
                    dev_need_mr_to_test = dev_need_mr_to_test_dict.get(iteration_id)
                    dev_need_mr_to_test_testers_str = ""
                    if dev_need_mr_to_test:
                        dev_need_mr_to_test_str = ""
                        i = 1
                        for msg in sorted(dev_need_mr_to_test):
                            msg_attr = msg.split("||")
                            users = msg_attr[1].split("@")
                            for n in range(len(users)):
                                name = users[n]
                                user_id = feishu_user_id_dict.get(name)
                                if name not in dev_need_mr_to_test_testers_str:
                                    if user_id:
                                        dev_need_mr_to_test_testers_str = f"{dev_need_mr_to_test_testers_str}<at id={user_id}>{name}</at>"
                                    else:
                                        dev_need_mr_to_test_testers_str = f"{dev_need_mr_to_test_testers_str}@{name}"
                            items = dev_need_mr_to_test.get(msg)
                            dev_need_mr_to_test_str = f"{dev_need_mr_to_test_str}\n{i}. {msg_attr[0]}"
                            j = 1
                            for name in sorted(items):
                                dev_need_mr_to_test_str = f"{dev_need_mr_to_test_str}\n    {j}. {name}"
                                j = j + 1
                            i = i + 1
                        elements.append(
                            return_collapsible_panel(
                                f"**<font color='yellow'>{dev_need_mr_to_test_testers_str}开发分支未合到测试分支</font>**",
                                [
                                    {
                                        "tag": "markdown",
                                        "content": dev_need_mr_to_test_str
                                    }
                                ], False)
                        )
                    elements.append(
                        return_collapsible_panel("**迭代待发布工程分支-工程维度**",
                                                 [
                                                     {
                                                         "tag": "markdown",
                                                         "content": datas_str
                                                     }
                                                 ]
                                                 , False)
                    )
                    elements.append(
                        return_collapsible_panel("**迭代待发布工程分支-需求维度**",
                                                 [
                                                     {
                                                         "tag": "markdown",
                                                         "content": datas_str2
                                                     }
                                                 ]
                                                 , False)
                    )
                if iteration_and_branch or error_proportion != 0:
                    elements.append({
                        "tag": "hr"
                    })
            iteration_index = iteration_index + 1
            #
            msg_list = [
                "需求与异常信息:",
                collect_iteration_and_story,
                "迭代待发布工程分支:",
                collect_iteration_and_branch.get(iteration_id)
            ]
            show_json.update({f"【迭代】:{iteration_name}": msg_list})
        show_json.update({"分支合并情况参考": branch_mr})
        if len(branch_mr) > 0:
            br_mr_str = ""
            i = 1
            for project in branch_mr:
                branch_item = branch_mr.get(project)
                br_mr_str = f"{br_mr_str}\n{i}. **{project}**"
                j = 1
                for br_msg in branch_item:
                    if master_base not in br_msg:
                        br_mr_str = f"{br_mr_str}\n    {j}. {br_msg}，请确认来源(非miigo中记录的分支)"
                    else:
                        br_mr_str = f"{br_mr_str}\n    {j}. <font color='purple'>{br_msg}，请确认来源(非miigo中记录的分支)</font>"
                    m = branch_item[br_msg]
                    for branch in m:
                        err_msg = m[branch]
                        h = 1
                        for msg_item in err_msg:
                            br_mr_str = f"{br_mr_str}\n        {h}. 【{branch}】{msg_item}"
                            h = h + 1
                    j = j + 1
                i = i + 1
            elements.append(
                return_collapsible_panel("**<font color='green'>分支合并情况参考</font>**", [
                    {
                        "tag": "markdown",
                        "content": br_mr_str
                    }
                ], False)
            )
        if len(place_on_file) > 0:
            place_on_file_str = ""
            i = 1
            for project_name in set(place_on_file):
                place_on_file_str = f"{place_on_file_str}\n{i}. {project_name}"
                i = i + 1
            elements.append(
                return_collapsible_panel(
                    f"**<font color='yellow'>超过{days}天没有将{release_base}归档到{master_base}的工程</font>**", [
                        {
                            "tag": "markdown",
                            "content": place_on_file_str
                        }
                    ], False)
            )
        iteration_mr_temp = copy.deepcopy(iteration_mr)
        if len(iteration_mr) > 1:
            # 去除多迭代重复内容 -- 排除一个需求在多个迭代
            first_key = next(iter(iteration_mr_temp.keys()))
            first_value = iteration_mr_temp[first_key]
            for project in first_value:
                elist = first_value[project]
                need_remove_flag = []
                for ite1 in iteration_mr_temp:
                    if iteration_mr_temp[ite1].get(project):
                        need_remove_flag.append(True)
                    else:
                        need_remove_flag.append(False)
                if False not in need_remove_flag:
                    for ite1 in iteration_mr_temp:
                        elist1 = iteration_mr_temp[ite1][project]
                        elist_new = list(set(elist1) - set(elist))
                        if len(elist_new) == 0:
                            iteration_mr[ite1].pop(project)
                        else:
                            iteration_mr[ite1][project] = list(set(elist1) - set(elist))
                        if len(iteration_mr[ite1]) == 0:
                            iteration_mr.pop(ite1)
        if len(iteration_mr) > 1:  # 存在多个迭代的内容合并
            tester_str = ""
            for tester in set(iteration_tester):
                user_id = feishu_user_id_dict.get(tester)
                if user_id:
                    tester_str = f"{tester_str}<at id={user_id}>{tester}</at>"
                else:
                    tester_str = f"{tester_str}@{tester}"
            br_mr_str = ""
            i = 1
            for ite in iteration_mr_temp:
                br_mr_str = f'{br_mr_str}\n{an2cn(i)}. {ite}'
                j = 1
                for project in iteration_mr_temp[ite]:
                    br_mr_str = f'{br_mr_str}\n    {j}. {project}'
                    k = 1
                    for er in iteration_mr_temp[ite][project]:
                        br_mr_str = f'{br_mr_str}\n        {k}. {er}'
                        k = k + 1
                    j = j + 1
                i = i + 1
            elements.append(
                return_collapsible_panel(
                    f"**{tester_str}<font color='red'>存在多个迭代内容合并{release_base}，请确认</font>**", [
                        {
                            "tag": "markdown",
                            "content": br_mr_str
                        }
                    ], False)
            )
        return show_json, elements

    merge_temp_logs = {}
    branch_logs = {}
    days = 7
    test_base = "test"
    test_ci_base = "test_ci"
    release_base = "release"
    release_ci_base = "release_ci"
    pre_release_base = "pre-release"
    master_base = "master"
    now = datetime.now()
    # 将当前时间
    current_time_string = now.strftime("%Y-%m-%d %H:%M:%S")
    # 取领域id
    domain_id_list = jsonpath.jsonpath(rules, "$.[?(@.param_key == 'field_26e4bb')].value")
    if not domain_id_list:
        logger.info('if not domain_id_list,不需要发送飞书')
        getattr(HandleLog, 'log').exception_log("请选择对应领域")
    else:
        domain_id = domain_id_list[0][0]
        # 收集Miigo数据
        miigo_data, collect_all_project_branch = collect_data_by_domain(domain_id)
        # 进行数据处理
        miigo_data, branch_mr, place_on_file, dev_need_mr_to_test_dict = processing_miigo_data(miigo_data,
                                                                                               collect_all_project_branch)
        # 进行数据组装
        show_json, feishu_content = assembling_visible_data(miigo_data, branch_mr, place_on_file,
                                                            dev_need_mr_to_test_dict)
        # 输出结果
        getattr(HandleLog, 'log').debug_log(json.dumps(feishu_content, ensure_ascii=False))
        header = {
            "title": {
                "content": f"【{domain_dict.get(domain_id)}】未关闭迭代异常信息检查v3.1.0-{current_time_string}",
                "tag": "plain_text"
            },
            "template": "blue",
        }
        if open_feishu_msg_sign:
            if "迭代" in json.dumps(feishu_content, ensure_ascii=False):
                bot_obj = SendFeiShuReport(feishu_secret, feishu_host, header, feishu_content)
                logger.info(f'{domain_dict.get(domain_id)}_飞书发送消息返回：{bot_obj.response}')
                if bot_obj.response['code'] == 11246:  # 内容过大，分批发送
                    sendfeishu_spilt(feishu_content)
            else:
                logger.info(f'{domain_dict.get(domain_id)}_没有迭代内容，不发送飞书')
