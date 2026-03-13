# import logging
#
# import requests
# from requests.auth import HTTPBasicAuth
# from urllib.parse import quote
#
# from django.conf import settings
#
# logger = logging.getLogger("django")
#
#
# class JenkinsApi:
#     def __init__(self):
#         self.session = requests.Session()
#         self.session.auth = HTTPBasicAuth(
#             settings.JENKINS_USERNAME, settings.JENKINS_PASSWORD
#         )
#         self.url = settings.JENKINS_URL
#
#     def jenkins_pro_query(self, query):
#         search_url = f"{self.url}/search/suggest?query={query}"
#         response = self.session.get(search_url)
#         if not response.status_code == 200:
#             return {"msg": "jenkins API调取失败"}
#         return [
#             {"label": item["name"], "value": item["name"]}
#             for item in response.json().get("suggestions")
#         ]
#
#     def get_project_parameters(self, project_name):
#         project_url = f"{self.url}/job/{quote(project_name)}/api/json"
#         logger.debug(f"Fetching project parameters from URL: {project_url}")
#
#         try:
#             response = self.session.get(project_url)
#             response.raise_for_status()
#         except requests.RequestException as e:
#             logger.error(f"Failed to fetch project info, status code: {response.status_code}, error: {e}")
#             return {"msg": f"无法获取项目信息，状态码: {response.status_code}"}
#
#         try:
#             project_info = response.json()
#         except ValueError as e:
#             logger.error(f"Failed to parse project info: {e}")
#             return {"msg": "无法解析项目信息"}
#
#         if 'property' not in project_info:
#             logger.error("Project does not have parameterized builds")
#             return {"msg": "项目没有参数化构建"}
#
#         def parameter_generator():
#             try:
#                 for prop in project_info['property']:
#                     if '_class' in prop and prop['_class'] == 'hudson.model.ParametersDefinitionProperty':
#                         parameters = prop['parameterDefinitions']
#                         for param in parameters:
#                             yield param
#             except KeyError as e:
#                 logger.error(f"Key error while accessing project properties: {e}")
#
#         parameters = parameter_generator()
#         gitlab_url_param = next((param for param in parameters if param['name'] == 'GitLabURL'), None)
#
#         if gitlab_url_param:
#             return {"GitLabURL": gitlab_url_param['defaultParameterValue']['value']}
#         else:
#             logger.info("GitLabURL parameter not found")
#             return {"msg": "未找到GitLabURL参数"}
