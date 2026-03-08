import logging
from datetime import datetime, timedelta, timezone

import requests
from requests.auth import HTTPBasicAuth
from concurrent.futures import ThreadPoolExecutor, as_completed
from django.conf import settings

logger = logging.getLogger("celery")


class SonarReport:
    def __init__(self, sonar_keys):
        self.comment_key_list = self.get_comment_key(sonar_keys)

    def get_comment_key(self, sonar_keys):
        url = f"{settings.SONAR_SERVER}/api/projects/search"
        params = {"p": "1", "ps": "500", "projects": sonar_keys}
        res = requests.get(url, auth=HTTPBasicAuth(settings.SONAR_USER, settings.SONAR_PASSWORD), params=params)
        components = res.json().get("components")
        if not components:
            return []

        return [i["key"] for i in components]

    @classmethod
    def get_project_history_func(cls, key):
        url = f"{settings.SONAR_SERVER}/api/measures/search_history"
        params = {
            "component": key,
            "metrics": "bugs,vulnerabilities,sqale_index,duplicated_lines_density,ncloc,coverage,code_smells,reliability_rating,security_rating,sqale_rating",
            "ps": "1000",
        }
        response = requests.get(
            url, params=params, auth=HTTPBasicAuth("admin", "ewanadmin")
        )
        res = response.json()
        res["key"] = key
        return res

    @classmethod
    def get_file_metrics(cls, key):
        def data_processor():
            results = []
            while True:
                data = (yield results)
                results = []
                for component in data['components']:
                    file_path = component.get('path', '')
                    if file_path.endswith('.java'):
                        ncloc_value = next(
                            (measure['value'] for measure in component['measures'] if measure['metric'] == 'ncloc'),
                            None)
                        lines_value = next(
                            (measure['value'] for measure in component['measures'] if measure['metric'] == 'lines'),
                            None)
                        if ncloc_value and int(ncloc_value) > 1000:
                            # 获取类的数量
                            class_count = cls.get_class_count(file_path, key)
                            if class_count is not None and int(class_count) <= 1:
                                item = {
                                    'file_path': file_path,
                                    'ncloc': int(ncloc_value),
                                    'lines': int(lines_value),
                                    'class_count': int(class_count)
                                }
                                results.append(item)

        page = 1
        page_size = 500
        more_pages = True
        auth = HTTPBasicAuth(settings.SONAR_USER, settings.SONAR_PASSWORD)
        results = []

        processor = data_processor()
        next(processor)  # 启动生成器

        while more_pages:
            url = f"{settings.SONAR_SERVER}/api/measures/component_tree"
            params = {
                'component': key,
                'metricKeys': 'ncloc,lines',
                'ps': page_size,
                'p': page
            }
            response = requests.get(url, params=params, auth=auth)
            if response.status_code == 200:
                data = response.json()
                filtered_results = processor.send(data)
                results.extend(filtered_results)
                # 检查是否有更多页面
                paging = data.get('paging', {})
                total = paging.get('total', 0)
                current_page = paging.get('pageIndex', 1)
                page_size = paging.get('pageSize', page_size)
                if (current_page * page_size) >= total:
                    more_pages = False
                else:
                    page += 1
            else:
                print(f"Error: {response.status_code}")
                more_pages = False

        processor.close()

        return results

    @staticmethod
    def get_class_count(file_path, key):
        url = f"{settings.SONAR_SERVER}/api/measures/component"
        params = {
            'component': f"{key}:{file_path}",
            'metricKeys': 'classes'
        }
        auth = HTTPBasicAuth(settings.SONAR_USER, settings.SONAR_PASSWORD)
        response = requests.get(url, params=params, auth=auth)
        if response.status_code == 200:
            data = response.json()
            measures = data.get('component', {}).get('measures', [])
            for measure in measures:
                if measure['metric'] == 'classes':
                    return measure['value']
        else:
            print(f"Error fetching class count for {file_path}: {response.status_code}")
        return None

    # @classmethod
    # def get_project_status(cls, key):
    #     url = "https://qa-sonar.ewan.cn/api/qualitygates/project_status"
    #     params = {
    #         "projectKey": key
    #     }
    #     response = requests.get(
    #         url, params=params, auth=HTTPBasicAuth("admin", "ewanadmin")
    #     )
    #     if not response.status_code == 200:
    #         return {'classes_GT_1000': None}
    #     res = response.json().get('projectStatus', {}).get('conditions', [])
    #     classes_condition = next((item for item in res if item.get('metricKey') == 'classes'), None)
    #     if not classes_condition:
    #         return {'classes_GT_1000': None}
    #     classes_GT_1000 = {'classes_GT_1000': 0} if classes_condition.get('status') == 'OK' else {
    #         'classes_GT_1000': classes_condition.get('actualValue')}
    #     return classes_GT_1000

    def formatter(self, key, response_data):
        date_metrics = {}
        measures_list = response_data["measures"]
        for measure in measures_list:
            metric_name = measure["metric"]
            for history_item in measure["history"]:
                try:
                    date = history_item["date"]
                    value = history_item["value"]
                    if date not in date_metrics:
                        date_metrics[date] = {}
                    date_metrics[date][metric_name] = value
                except KeyError as e:
                    continue
        # 将日期按从近到远排序
        sorted_dates = sorted(date_metrics.keys(), reverse=True)
        sorted_metrics = [
            {**date_metrics[date], "date": date, "project": key}
            for date in sorted_dates
        ]

        sorted_metrics[0]['classes'] = self.get_file_metrics(key)
        return sorted_metrics

    def get_history_results(self):
        project_data = {}
        with ThreadPoolExecutor(max_workers=10) as executor:
            future_to_key = {
                executor.submit(self.get_project_history_func, key): key
                for key in self.comment_key_list
            }
            for future in as_completed(future_to_key):
                key = future_to_key[future]
                response_data = future.result()
                if response_data.get('measures')[0].get('history'):
                    project_data[key] = self.formatter(key, response_data)
        return project_data

    def main(self):
        def convert_date(date_str):
            date_format_original = "%Y-%m-%dT%H:%M:%S%z"
            date_obj = datetime.strptime(date_str, date_format_original)
            date_format_new = "%Y-%m-%d %H:%M:%S"
            return date_obj.strftime(date_format_new)

        project_data = self.get_history_results()
        for project, histories in project_data.items():
            for history in histories:
                history["date"] = convert_date(history["date"])
        return project_data


def process_history_data(history_data):
    def formatter_date(date_str):
        date_format_original = "%Y-%m-%dT%H:%M:%S%z"
        date_obj = datetime.strptime(date_str, date_format_original)
        date_format_new = "%Y-%m-%d %H:%M:%S"
        formatted_date = date_obj.strftime(date_format_new)
        return formatted_date

    # 创建英文名称到中文名称的映射
    metric_name_map = {
        "bugs": "缺陷",
        "code_smells": "代码异味",
        "duplicated_lines_density": "重复行",
        "vulnerabilities": "漏洞",
    }

    processed_data = {
        "date": [],
        "seriesData": [
            {"name": "缺陷", "data": []},
            {"name": "代码异味", "data": []},
            {"name": "重复行", "data": []},
            {"name": "漏洞", "data": []},
        ],
    }

    # 获取当前时间的前半年时间点，带时区信息
    current_date = datetime.now(timezone.utc)
    half_year_ago = current_date - timedelta(days=182)

    for measure in history_data["measures"]:
        metric_name = measure["metric"]
        if metric_name in metric_name_map:
            # 过滤出最近半年的记录
            filtered_history = [
                history_item
                for history_item in measure["history"]
                if datetime.strptime(history_item["date"], "%Y-%m-%dT%H:%M:%S%z")
                   >= half_year_ago
            ]

            # 按时间排序
            filtered_history.sort(
                key=lambda x: datetime.strptime(x["date"], "%Y-%m-%dT%H:%M:%S%z"),
                reverse=True,
            )

            # 只取前10条记录
            for history_item in filtered_history[:10][::-1]:
                history_date = datetime.strptime(
                    history_item["date"], "%Y-%m-%dT%H:%M:%S%z"
                )
                if metric_name == "bugs":
                    processed_data["date"].append(formatter_date(history_item["date"]))
                # 查找对应的中文名称
                series_name = metric_name_map[metric_name]
                for series in processed_data["seriesData"]:
                    if series["name"] == series_name:
                        try:
                            series["data"].append(float(history_item["value"]))
                            break
                        except Exception as e:
                            logger.exception(
                                f"Exception occurred while appending series data for history_item: {history_item}",
                                extra={
                                    "metric_name": metric_name,
                                    "history_item": history_item,
                                },
                            )

    return processed_data
