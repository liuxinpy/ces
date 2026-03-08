import json
import logging
import re
from datetime import datetime, timedelta

import requests
from jsonpath import jsonpath

logger = logging.getLogger("celery")


class GrafanaClient:
    def __init__(self, base_url, username, password, away_day):
        self.base_url = base_url
        self.username = username
        self.password = password
        self.session = requests.Session()
        self.now = datetime.now()
        self.away_day = int(away_day)
        self.seven_days_ago = self.now - timedelta(days=self.away_day)
        self.now_timestamp = int(self.now.timestamp() * 1000)
        self.seven_days_ago_timestamp = int(self.seven_days_ago.timestamp() * 1000)
        self.now_str = self.now.strftime('%Y-%m-%d %H:%M:%S')
        self.seven_days_ago_str = self.seven_days_ago.strftime('%Y-%m-%d %H:%M:%S')
        self.now_year_last_day = datetime(self.now.year, 12, 31)
        self.now_year_last_day_timestamp = int(self.now_year_last_day.timestamp() * 1000)

    def login(self):
        login_url = f"{self.base_url}/login"
        credentials = {
            "user": self.username,
            "password": self.password
        }
        response = self.session.post(login_url, json=credentials)
        if response.status_code == 200:
            logger.info("loki登录成功")
        else:
            logger.error("登录失败", response.text)
            raise Exception("登录失败")

    def query(self, endpoint, data):
        url = f"{self.base_url}{endpoint}"
        response = self.session.post(url, json=data)
        if response.status_code == 200:
            return response.json()
        else:
            logger.error("请求失败", response.text)
            raise Exception("请求失败")

    def dashboard_list(self):
        url = f"{self.base_url}/api/folders?page=1&limit=50"
        resp = self.session.get(url)
        if resp.status_code == 200:
            return resp.json()
        else:
            logger.error("请求失败", resp.text)
            raise Exception("请求失败")

    def project_dashboard(self, dashboard_uid):
        url = f"{self.base_url}/api/search?limit=50&page=1&type=dash-db&folderUIDs={dashboard_uid}"
        resp = self.session.get(url)
        if resp.status_code == 200:
            monitoring_dashboard = next((item for item in resp.json() if item["title"] == "监控看板1.0"), None)
            if monitoring_dashboard:
                folder_uid = monitoring_dashboard["uid"]
                return folder_uid
            else:
                raise Exception("监控看板1.0 【不存在】")
        else:
            logger.error("请求失败", resp.text)
            raise Exception("请求失败")

    @staticmethod
    def re_search_data_source(pattern, data):
        results_str = json.dumps(data)
        re_match = re.search(pattern, results_str)
        re_match = re.search(pattern, results_str)
        if re_match:
            re_match = re_match.group(1).split("&")[0]
            return re_match
        else:
            logger.error("未匹配到 var-source 的值")

    @staticmethod
    def re_namespace(results):
        project_list = jsonpath(
            results, "$.dashboard.templating.list[?(@.name=='namespace')].regex"
        )[0]

        # 去掉转义字符 '\\b' 和其他非字母数字字符
        cleaned_list = re.sub(r'\\b|[^A-Za-z0-9|\-]', '', project_list)

        # 分割项目名
        matches = cleaned_list.split('|')
        return matches

    def monitoring_board_namespace(self, uid, env, business):
        url = f"{self.base_url}/api/dashboards/uid/{uid}"
        resp = self.session.get(url)
        if resp.status_code == 200:

            results = resp.json()
            now_iso = (self.now - timedelta(hours=8)).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
            seven_days_ago_iso = (self.seven_days_ago - timedelta(hours=8)).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
            pattern = r'var-source=([^\\]+)\\'
            re_match = self.re_search_data_source(pattern,
                                                  results) if env == "production" else "cfd11625-d159-46b9-af2c-7e1cee288514"
            matches = self.re_namespace(results) if env == "production" else business.get("test_namespace")
            if not matches:return []
            matches = {key: {"links": {}} for key in matches}
            for match in matches.keys():
                titles_to_find = {
                    "NullPointerException": "异常类型(NullPointerException)：应用服务维度，NPE异常，不允许出现",
                    "MySQL": "异常类型(MySQL)：应用服务维度，数据库异常，不允许出现"
                }

                for key, title in titles_to_find.items():
                    id_path = f"$.dashboard.panels[?(@.title=='{title}')].id"
                    link_path_rule = f"$.dashboard.panels[?(@.title=='{title}')].fieldConfig.defaults.links[0].url"
                    result = jsonpath(results, id_path)
                    link_path = jsonpath(results, link_path_rule)
                    if result and link_path:
                        path = link_path[0].split("?")[0]
                        # link = f"https://loki-grafana.ewan.cn/d/{uid}/{results['meta']['slug']}?from={seven_days_ago_iso}&to=now&var-datasource={re_match}&var-namespace={match}&var-appname=activity-api&var-pod=$__all&viewPanel=panel-{result[0]}"
                        link = (
                            f"{path}?"
                            f"orgId=1&from={seven_days_ago_iso}&"
                            f"to=now&"
                            f"var-source={re_match}&"
                            f"var-namespace={match}&"
                            f"var-appname=eworld-member-admin&"
                            f"var-pod=$__all&"
                            f"var-log_type=app.log&"
                            f"var-query=MySQL&"
                            f"var-line_query_expression=%7C%3D%22ERROR%22"
                        )
                        # https://loki-grafana.ewan.cn/d/dfa0d140-097c-4482-8b29-96b35b23eb9d/24f3bdf6-70ac-5f3f-b914-eb5bb2fec544?orgId=1&from=1739187299359&to=1739792099359&var-source=bf875c24-303c-4ee2-a8d2-8b698c191c71&var-namespace=aggregate&var-appname=aggre-api-gateway&var-pod=All&var-log_type=app.log&var-query=NullPointerException&var-line_query_expression=%7C%3D%22ERROR%22
                        matches[match]["links"][key] = link

            return matches
        else:
            logger.error("请求失败", resp.text)
            raise Exception("请求失败")

    def fetch_error_counts(self, dashboard_titles, from_timestamp, to_timestamp, env):
        self.login()
        error_info = []
        # 获取仪表板列表
        dashboard_list = self.dashboard_list()
        dashboard_uids = [item.get('uid') for item in dashboard_list if
                          item.get('title') in [d["Business"] for d in dashboard_titles]]

        for uid in dashboard_uids:
            # 找到对应的 Business
            business = next((title for title in dashboard_titles if
                             title["Business"] in [d['title'] for d in dashboard_list if d.get('uid') == uid]), None)
            if not business:
                continue

            monitoring_board_uid = self.project_dashboard(uid)
            namespace_list = self.monitoring_board_namespace(monitoring_board_uid, env, business)
            if not namespace_list:continue

            for namespace, value in namespace_list.items():
                endpoint = "/api/ds/query?ds_type=loki&requestId=SQR251_4"
                expres = {
                    "NullPointerException": f"sum by(exception_type, appname) (count_over_time({{namespace=\"{namespace}\", log_type=\"app.log\", level=\"ERROR\"}} |= `Exception` |= `NullPointerException` | pattern `<date> - [<level>] - from <class> in <thread> <trace_id> - <message>` | line_format `{{{{.message}}}}` | line_format `{{{{.exception_type}}}}` [$__interval]))",
                    "MySQL": f"sum by(exception_type, appname) (count_over_time({{namespace=\"{namespace}\", log_type=\"app.log\", level=\"ERROR\"}} |= `Exception` |= `mysql` | pattern `<date> - [<level>] - from <class> in <thread> <trace_id> - <message>` | line_format `{{{{.message}}}}` | line_format `{{{{.exception_type}}}}` [$__interval]))"
                }

                for key, expr in expres.items():
                    data = {
                        "queries": [
                            {
                                "datasource": {
                                    "type": "loki",
                                    "uid": "bf875c24-303c-4ee2-a8d2-8b698c191c71" if env =="production" else "cfd11625-d159-46b9-af2c-7e1cee288514"
                                    ##生产数据，测试数据为：""cfd11625-d159-46b9-af2c-7e1cee288514"
                                },
                                "editorMode": "code",
                                "expr": expr,
                                "legendFormat": "{{appname}} ",
                                "queryType": "range",
                                "refId": "A",
                                "step": "",
                                "datasourceId": 1,
                                "intervalMs": 1800000,
                                "maxDataPoints": 389
                            }
                        ],
                        "from": str(from_timestamp),
                        "to": str(to_timestamp)
                    }

                    response = self.query(endpoint, data)
                    results = response.get('results', None)

                    if results.get('A') != {'status': 200}:
                        for frame in response['results']['A']['frames']:
                            appname = frame['schema']['fields'][1]['labels']['appname']
                            values = frame['data']['values']
                            total_sum = sum(values[-1])
                            error_message = f"该namespace：{namespace}，appname：{appname}，报错类型：{key}，报错数量：{total_sum}条"
                            original_link = value["links"][key]
                            updated_link = re.sub(r"appname=[^&]+", f"appname={appname}", original_link)
                            updated_link = updated_link.replace("var-query=MySQL", f"var-query={key}")
                            updated_link = updated_link.replace('MySQL',
                                                                'mysql') if 'MySQL' in updated_link else updated_link
                            app_error_info = {
                                "Business": business["Business"],
                                "tester_meego_id": business["tester_meego_id"],
                                "developer_meego_id": business["developer_meego_id"],
                                "namespace": namespace,
                                "appname": appname,
                                "error_type": key,
                                "error_count": total_sum,
                                "link": updated_link,
                                "error_message": error_message,
                                "tester_feishu_email": business["tester_feishu_email"],
                                "area_id": business["area_id"]
                            }
                            error_info.append(app_error_info)

                    else:
                        logger.info(f"该namespace：{namespace}，类型:{key}无报错")

        return error_info
