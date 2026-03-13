from jsonpath import jsonpath

# from process_management.miigo_interfaces.base_interfaces import MiigoKeyWordsManager
# from projects.nacos_link import EwanNacos
from projects.tasks import GitLabSshUrl
from projects.views import _get_ssh_urls_from_cache

KW = None
# KW = MiigoKeyWordsManager()

web_developer = [
    "阿兴", "段公子", "冠龙", "急先锋", "浪小白", "太阳", "炜彬", "吴名", "小白"
]


def get_story_info(work_item_id):
    if KW is None:
        return None
    data = {
        "user_key": "7246228106820730884",
        "project_key": "646db58ed9f5ced7a00069f6",
        "work_item_type_ids": [work_item_id],
        "work_item_type_key": "story"
    }
    work_item_info = getattr(KW, '通过id搜索工作项')(**data)
    return work_item_info


def get_gitlab_url(feature: list):
    feature = feature[0].split("\n")
    ssh_urls = _get_ssh_urls_from_cache()
    if not ssh_urls:
        ssh_urls = GitLabSshUrl().ssh_urls_dict
    git_urls_name = [_.split("@")[1] for _ in feature if _.split("@")[0] not in web_developer]
    ssh_urls_dict = {item['name']: item['url'] for item in ssh_urls}
    result_urls = [(ssh_urls_dict[name], name) for name in git_urls_name if name in ssh_urls_dict]
    return result_urls


def get_service_info(service_name):
    return None
    # nacos = EwanNacos()
    # service_ip_dict = nacos.get_all_services_with_ips()
    # service_info = next((service for service in service_ip_dict if service['service_name'] == service_name), None)
    # return service_info


def get_iteration_id(story_info):
    iteration_id = jsonpath(story_info, '$..[?(@.field_key=="field_fae800")].field_value')
    return str(iteration_id[0][0])
