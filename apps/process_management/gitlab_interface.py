from datetime import datetime, timedelta

import jsonpath
import requests
import re

from django.conf import settings


class HandleLog:
    ...


gitlab_url = settings.GITLAB_BASE_URL

headers = {
    "PRIVATE-TOKEN": settings.GITLAB_TOKEN
}

# 查询日志一页的条数
per_page = 100
# 查询日志记录的时长,从最新一条日志时间往前取per_days天
per_days = 90
page_count = 5
project_and_project_id = {}


# 更加项目名搜索项目
def get_project_id_by_name(project_name):
    global project_and_project_id
    # 有缓存取缓存
    project_ids = project_and_project_id.get(project_name)
    if project_ids:
        return project_ids
    try:
        ids = []
        response = requests.get(f"{gitlab_url}", headers=headers, params={"search": project_name})
        response.raise_for_status()
        projects = response.json()
        for project in projects:
            if project['name'].lower() == project_name:
                pid = project['id']
                ids.append(pid)
        if len(ids) != 0:
            project_and_project_id.update({project_name: ids})
            return ids
    except Exception as err:
        print(f'gitlab接口报错,错误信息为【{err}】')
    return None


def get_branch_latest_log(projectId, branch, filter_flag=True):
    latest_log = None
    try:
        i = 1
        flag = False
        while True:
            #
            url = f"{gitlab_url}{projectId}/repository/commits?ref_name={branch}&page={i}&per_page={per_page}"
            response_datas = requests.get(url=url, headers=headers).json()
            if len(response_datas) == 0:
                # 当页没数据,退出
                break
            for data in response_datas:
                title = data["title"]
                # filter_flag为True，过滤Merge开头的
                if (filter_flag and not title.startswith("Merge ")) or not filter_flag:
                    latest_log = data
                    flag = True
                    break
            if flag or len(response_datas) < per_page:
                break
            i = i + 1
    except Exception as err:
        print(f'gitlab接口报错,错误信息为【{err}】')
    return latest_log


# 用于判断开发分支日志是否在contrast_branch
def is_log_in_contrast_branch(projectId, contrast_branch, log, merge_logs):
    flag = False
    created_at = utc2local(log["created_at"])[0:10]
    try:
        i = 1
        while True:
            # 进行缓存
            tempKey = f"{projectId}{contrast_branch}{i}"
            if tempKey in merge_logs:
                response_datas = merge_logs[tempKey]
            else:
                url = f"{gitlab_url}{projectId}/repository/commits?ref_name={contrast_branch}&page={i}&per_page={per_page}"
                response_datas = requests.get(url=url, headers=headers).json()
                merge_logs.update({tempKey: response_datas})
            if len(response_datas) == 0:
                # 当页没数据,退出
                break
            if log in response_datas:
                flag = True
                break
            if created_at > utc2local(response_datas[-1]["created_at"])[0:10] or len(response_datas) < per_page:
                break
            i = i + 1
    except Exception as err:
        print(f'gitlab接口报错,错误信息为【{err}】')
    return flag


def get_branch_latest_log_new(projectId, branch, contrast_branch, merge_logs, filter_flag=True):
    latest_log = None
    first_log = None
    try:
        i = 1
        flag = False
        while True:
            #
            url = f"{gitlab_url}{projectId}/repository/commits?ref_name={branch}&page={i}&per_page={per_page}"
            response_datas = requests.get(url=url, headers=headers).json()
            if len(response_datas) == 0:
                # 当页没数据,退出
                break
            for data in response_datas:
                title = data["title"]
                # filter_flag为True，过滤Merge开头的
                if (filter_flag and not title.startswith("Merge ")) or not filter_flag:
                    if not first_log:  # 记录第一个日志
                        first_log = data
                    is_log_in_contrast_branch_flag = is_log_in_contrast_branch(projectId, contrast_branch, data,
                                                                               merge_logs)
                    if is_log_in_contrast_branch_flag:  # 日志在contrast_branch，跳过下一个
                        continue
                    latest_log = data
                    flag = True
                    break
            i = i + 1
            if flag or len(response_datas) < per_page or i > page_count:
                break
    except Exception as err:
        print(f'gitlab接口报错,错误信息为【{err}】')
    return latest_log if latest_log else first_log


def utc2local(utc_st):
    if utc_st.find("Z") != -1:
        eta = datetime.strptime(utc_st, "%Y-%m-%dT%H:%M:%SZ").strftime("%Y-%m-%d %H:%M:%S")
    else:
        eta = datetime.strptime(utc_st, f"%Y-%m-%dT%H:%M:%S.000+{utc_st[-5::]}").strftime("%Y-%m-%d %H:%M:%S")
    return eta


# 通过日志判断分支b1是否合到t2
def is_merged_by_log(projectId, latest_log, target_branch, merge_logs):
    flag = False
    end_time = None
    if latest_log is None:
        return flag
    try:
        i = 1
        while True:
            # 进行缓存
            tempKey = f"{projectId}{target_branch}{i}"
            if tempKey in merge_logs:
                response_datas = merge_logs[tempKey]
            else:
                url = f"{gitlab_url}{projectId}/repository/commits?ref_name={target_branch}&page={i}&per_page={per_page}"
                response_datas = requests.get(url, headers=headers).json()
                merge_logs.update({tempKey: response_datas})
            if len(response_datas) == 0:
                break
            # 遍历测试分支日志,时间截止到开发分支最新的commit日志时间,查找有无相同的日志,判断有无合到提测分支
            if end_time is None:
                # 记录第一条日志时间
                end_time = (datetime.strptime(response_datas[0]["created_at"][0:10], "%Y-%m-%d") - timedelta(
                    days=per_days)).strftime("%Y-%m-%d")
            if latest_log in response_datas:
                flag = True
                break
            if utc2local(latest_log["created_at"])[0:10] > utc2local(response_datas[-1]["created_at"])[0:10] \
                    or utc2local(response_datas[-1]["created_at"])[0:10] < end_time or len(response_datas) < per_page:
                break
            i = i + 1
    except Exception as err:
        print(f'gitlab接口报错,错误信息为【{err}】')
    return flag


# 根据有无commit记录判断分支是否存在
def is_branch_exists(projectId, branch, branch_logs: dict):
    flag = branch_logs.get(f"{projectId}{branch}")
    if flag:
        return flag
    try:
        url = f"{gitlab_url}{projectId}/repository/commits?ref_name={branch}"
        response_datas = requests.get(url=url, headers=headers).json()
        if "message" in response_datas and '403 Forbidden' == response_datas.get("message"):
            return None
        if len(response_datas) == 0:
            branch_logs.update({f"{projectId}{branch}": False})
            return False
        else:
            branch_logs.update({f"{projectId}{branch}": True})
            return True
    except Exception as err:
        print(f'gitlab接口报错,错误信息为【{err}】')
    return False


# 通过合并请求判断b1是否合并到b2
def is_merged_by_merge_requests(projectId: object, source_branch: object, target_branch: object,
                                merge_logs: dict) -> object:
    mr_obj = None
    end_time = None
    try:
        i = 1
        while True:
            # 进行缓存
            tempKey = f"{projectId}{target_branch}{i}"
            if tempKey in merge_logs:
                response_datas = merge_logs[tempKey]
            else:
                url = f"{gitlab_url}{projectId}/repository/commits?ref_name={target_branch}&page={i}&per_page={per_page}"
                response_datas = requests.get(url, headers=headers).json()
                merge_logs.update({tempKey: response_datas})
            if len(response_datas) == 0:
                break
            # 遍历测试分支日志,时间截止到开发分支最新的commit日志时间,查找有无相同的日志,判断有无合到提测分支
            f = False
            for data in response_datas:
                created_at = utc2local(data['created_at'])[0:10]
                if end_time is None:
                    # 记录第一条日志时间
                    end_time = (datetime.strptime(created_at, "%Y-%m-%d") - timedelta(
                        days=per_days)).strftime("%Y-%m-%d")
                if created_at < end_time:
                    f = True
                    break
                title = data['title']
                if title.startswith("Merge "):
                    matches = re.findall(r"'(.*?)'", title)
                    m = []
                    if "remote-tracking" in title:
                        for item in matches:
                            if item.startswith("remotes/"):
                                m.append(item[15:])
                            else:
                                m.append(item[7:])
                    else:
                        m.extend(matches)
                    if source_branch in matches:
                        mr_obj = data
                        f = True
                        break
            if f:
                break
            i = i + 1
    except Exception as err:
        print(f'gitlab接口报错,错误信息为【{err}】')
    return mr_obj


def get_merge_requests_by_logs(projectId, target_branch, end_time, merge_logs):
    mr_list = []
    try:
        i = 1
        while i <= per_page:
            flag = False
            # 进行缓存
            tempKey = f"{projectId}{target_branch}{i}"
            if tempKey in merge_logs:
                response_datas = merge_logs[tempKey]
            else:
                url = f"{gitlab_url}{projectId}/repository/commits?ref_name={target_branch}&page={i}&per_page={per_page}"
                response_datas = requests.get(url, headers=headers).json()
                merge_logs.update({tempKey: response_datas})
            if len(response_datas) == 0:
                break
            for data in response_datas:
                created_at = utc2local(data['created_at'])[0:10]
                if end_time is None:
                    # 记录第一条日志时间
                    end_time = (datetime.strptime(created_at, "%Y-%m-%d") - timedelta(
                        days=per_days)).strftime("%Y-%m-%d")
                if created_at < end_time:
                    flag = True
                    break
                title = data['title']
                if title.startswith("Merge "):
                    matches = re.findall(r"'(.*?)'", title)
                    if "remote-tracking" in title:
                        for item in matches:
                            if item.startswith("remotes/"):
                                mr_list.append(item[15:])
                            else:
                                mr_list.append(item[7:])
                    else:
                        for item in matches:
                            mr_list.append(item)
            if len(response_datas) < per_page or flag:
                break
            i = i + 1
    except Exception as err:
        print(f'gitlab接口报错,错误信息为【{err}】')
    mr_list = list(set(mr_list))
    if target_branch in mr_list:
        mr_list.remove(target_branch)
    return mr_list, end_time


def check_branch(project, projectId, source_branch, latest_log_obj, target_branch, developer_name, merge_temp_logs,
                 release_branch_name, story_role_testers, is_all_tested_flag):
    # 判断source_branch分支是否合并target_branch是否走mr方式
    latest_mr_obj = is_merged_by_merge_requests(projectId, source_branch, target_branch, merge_temp_logs)
    latest_log_message = f"title = {latest_log_obj['title']},time = {utc2local(latest_log_obj['created_at'])},user = {latest_log_obj['committer_name']}"
    # source_branch分支最新日志是否在target_branch中
    is_merged_by_log_flag = is_merged_by_log(projectId, latest_log_obj, target_branch, merge_temp_logs)
    if latest_mr_obj is not None:  # 有mr记录
        if not is_merged_by_log_flag:  # source_branch分支最新日志不在提测分支
            # 如果target_branch是release
            if target_branch == release_branch_name:
                return f"工程【{project}】分支【{source_branch}】最新内容【{latest_log_message}】没有合并到分支【{target_branch}】@{developer_name}@{'@'.join(story_role_testers)}"
            else:
                if is_all_tested_flag:
                    return f"工程【{project}】分支【{source_branch}】关联的需求已经测试完成,但还有最新内容【{latest_log_message}】没有合并到分支【{target_branch}】@{developer_name}@{'@'.join(story_role_testers)}"
                # else:
                #     return f"工程【{project}】分支【{source_branch}】,有最新内容【{latest_log_message}】没有合并到分支【{target_branch}】,请确认@{'@'.join(story_role_testers)}"
    else:  # 没有mr记录
        # if is_merged_by_log_flag:  # 最新日志在test中
        #     return f"工程【{project}】分支【{source_branch}】合并到分支【{target_branch}】没有mr记录@{developer_name}"
        # else:  # 最新日志不在target_branch中。因判断不了是否已合过,但最新的没合这种场景,所有统一认为没合并
        #     return f"工程【{project}】分支【{source_branch}】没有合并到分支【{target_branch}】@{developer_name}"
        if not is_merged_by_log_flag:  # 最新日志不在target_branch中。因判断不了是否已合过,但最新的没合这种场景,所有统一认为没合并
            return f"**@{developer_name}  @{'@'.join(sorted(story_role_testers))}**  工程【{project}】分支【{source_branch}】没有合并到分支【{target_branch}】"
    #
    return None


def check_test_branch(project, projectId, test_branch, master_branch, developer_name, merge_temp_logs):
    # 拿到master分支最新日志
    latest_log_obj = get_branch_latest_log(projectId, master_branch)
    # master分支最新日志是否在test中
    is_merged_by_log_flag = is_merged_by_log(projectId, latest_log_obj, test_branch, merge_temp_logs)
    if not is_merged_by_log_flag:  # 测试分支没有同步master最新内容
        return f"工程【{project}】没有将分支【{master_branch}】最新内容合并到分支【{test_branch}】@{'@'.join(developer_name)}"
    #
    return None


def check_master_branch(projectId, release_branch, master_branch, days, merge_temp_logs):
    # 拿到release分支最新日志
    latest_log_obj = get_branch_latest_log(projectId, release_branch, filter_flag=False)
    # release最新日志是否在master中
    is_merged_by_log_flag = is_merged_by_log(projectId, latest_log_obj, master_branch, merge_temp_logs)
    if not is_merged_by_log_flag:
        # days 可配置
        expire_date = (datetime.now() + timedelta(days=-days)).strftime('%Y-%m-%d')
        if utc2local(latest_log_obj['committed_date'])[0:10] < expire_date:
            # release上线后,超过days天还没归档到master
            return f"分支{release_branch}最新内容【title = {latest_log_obj['title']},time = {utc2local(latest_log_obj['created_at'])},user = {latest_log_obj['committer_name']}】"
    #
    return None


# 拉出test与release差异的合并记录,再过滤所有未关闭需求/缺陷得出的分支,肯定是未在miigo填写的分支,通知测试人员
def check_merge_branch(project_name, project_id, source_branch, target_branch, collect_all_project_branch, merge_logs):
    mr_list1, end_time = get_merge_requests_by_logs(project_id, target_branch, None, merge_logs)
    mr_list2, end_time = get_merge_requests_by_logs(project_id, source_branch, end_time, merge_logs)
    # test的分支合并记录,不在release且不在所有版本的需求中时,标记为需要确认的分支
    mr_new = [item for item in mr_list2 if
              item not in mr_list1 and item != target_branch and f"{project_name}@{item}" not in collect_all_project_branch]
    message = {}
    for item in mr_new:
        # 找不到对应记录的分支
        latest_log = get_branch_latest_log(project_id, item)
        if latest_log is not None:  # and item != target_branch:
            message.update({
                item: [
                    f"最新日志（title = {latest_log['title']},time = {utc2local(latest_log['created_at'])},user = {latest_log['committer_name']}）"]})
    return message
