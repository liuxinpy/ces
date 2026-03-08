import requests
from requests.exceptions import JSONDecodeError

from django.conf import settings


class EwanNacos:
    def __init__(self):
        self.token = self.__get_nacos_token()
        if not self.token:
            raise ValueError("Failed to obtain Nacos token")
        self.namespace_list = self.__get_namespaces()

    def __get_nacos_token(self):
        url = f"{settings.NACOS_URL}auth/users/login"
        data = {"username": "nacos", "password": "OE|MiMv%HXuQunzv#u"}
        resp = requests.post(url, data=data)
        try:
            token_data = resp.json()
            return token_data.get("accessToken")
        except JSONDecodeError:
            print("Failed to decode JSON response")
            print(resp.text)
            return None

    def __get_namespaces(self):
        url = f"{settings.NACOS_URL}console/namespaces"
        params = {
            "accessToken": self.token,
        }
        resp = requests.get(url, params=params)
        try:
            return [
                {"label": i.get("namespaceDesc"), "value": i.get("namespace"),
                 "namespaceShowName": i.get("namespaceShowName")}
                for i in resp.json().get("data", [])
                if i.get("namespace")
            ]
        except JSONDecodeError:
            print("Failed to decode JSON response")
            print(resp.text)
            return []

    def get_service_list(self, space_name):
        url = f"{settings.NACOS_URL}ns/catalog/services"
        params = {
            "hasIpCount": True,
            "withInstances": False,
            "pageNo": 1,
            "pageSize": 10,
            "accessToken": self.token,
            "namespaceId": space_name,
        }
        resp = requests.get(url, params=params)
        try:
            return [
                {"label": i.get("name"), "value": i.get("name"), "groupName": i.get("groupName", "DEFAULT_GROUP")}
                for i in resp.json().get("serviceList", [])
            ]
        except JSONDecodeError:
            print("Failed to decode JSON response")
            print(resp.text)
            return []

    def get_service_detail(self, service_name, space_name, group_name="DEFAULT_GROUP"):
        url = f"{settings.NACOS_URL}ns/catalog/instances"
        params = {
            "accessToken": self.token,
            "serviceName": service_name,
            "clusterName": "DEFAULT",
            "groupName": group_name,
            "pageSize": 10,
            "pageNo": 1,
            "namespaceId": space_name,
        }
        resp = requests.get(url, params=params)
        try:
            return [
                {"value": i.get("ip"), "label": i.get("ip")}
                for i in resp.json().get("list", [])
            ]
        except JSONDecodeError:
            print("Failed to decode JSON response")
            print(resp.text)
            return []
        except Exception as e:
            print(f"An error occurred: {e}")
            return []

    def get_all_services_with_ips(self):
        all_services_with_ips = []

        # 遍历所有命名空间
        for namespace in self.namespace_list:
            namespace_id = namespace.get("value")
            namespace_label = namespace.get("label")
            service_list = self.get_service_list(namespace_id)

            # 遍历每个服务
            for service in service_list:
                service_name = service.get("value")
                group_name = service.get("groupName", "DEFAULT_GROUP")
                ip_list = self.get_service_detail(service_name, namespace_id, group_name)

                # 将命名空间、服务名和 IP 列表添加到结果中
                all_services_with_ips.append({
                    "namespace": namespace.get("namespaceShowName"),
                    "service_name": service_name,
                    "ips": [ip.get("value") for ip in ip_list]
                })

        return all_services_with_ips
