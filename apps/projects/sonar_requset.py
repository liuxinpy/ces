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

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from queue import Queue, LifoQueue

import requests

from requests.auth import HTTPBasicAuth


def producer(q, res):
    for i in res:
        key = i.get("key")
        q.put((key, i))


def consumer(q, SONAR_SERVER, SONAR_USER, SONAR_PASSWORD):
    while 1:
        try:
            key, i = q.get(block=False)
        except:
            return
        else:
            gate_id = (
                requests.get(
                    f"{SONAR_SERVER}/api/qualitygates/get_by_project?project=%s" % key,
                    auth=HTTPBasicAuth(f"{SONAR_USER}", f"{SONAR_PASSWORD}"),
                )
                .json()
                .get("qualityGate")
                .get("id")
            )

            conditions = (
                requests.get(
                    f"{SONAR_SERVER}/api/qualitygates/show?id=%s" % gate_id,
                    auth=HTTPBasicAuth(f"{SONAR_USER}", f"{SONAR_PASSWORD}"),
                )
                .json()
                .get("conditions")
            )
            condition_metrics = {i.get("metric"): i.get("error") for i in conditions}
            measures = (
                requests.get(
                    f"{SONAR_SERVER}/api/measures/component?component=%s&metricKeys=ncloc_language_distribution,coverage,duplicated_lines_density,coverage,sqale_rating,reliability_rating,security_rating"
                    % key,
                    auth=HTTPBasicAuth(f"{SONAR_USER}", f"{SONAR_PASSWORD}"),
                )
                .json()
                .get("component")
                .get("measures")
            )
            measure_metrics = {i.get("metric"): i.get("value") for i in measures}
            result = {}
            result["name"] = i.get("name")
            result["lastAnalysisDate"] = datetime.strptime(
                i.get("lastAnalysisDate")[0:-5], "%Y-%m-%dT%H:%M:%S"
            ) + timedelta(hours=8)
            result["conditions"] = condition_metrics
            result["measures"] = measure_metrics
            result["key"] = key
            results_list.append(result)


def tread_run(SONAR_SERVER, SONAR_USER, SONAR_PASSWORD, res, tread=5):
    global results_list
    results_list = []

    q = Queue()

    with ThreadPoolExecutor(max_workers=tread) as ps:
        ps.submit(producer, q, res)
        for i in range(5):
            ps.submit(consumer, q, SONAR_SERVER, SONAR_USER, SONAR_PASSWORD)
        ps.shutdown()
        return results_list
