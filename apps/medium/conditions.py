import json
import re
from collections import OrderedDict
from numbers import Number

from CallbackInterfaces.models import CallbackInterfaces, ConditionLogic
from jsonpath import jsonpath

from medium.run_logs import CaseRunLog

global_vars = {}


class RunCase(CaseRunLog):
    def __init__(self):
        super().__init__()
        self.logs = []

    def __parser_variable(self, data):
        """替换变量"""
        global global_vars
        self.info_log(f"开始替换变量")
        pattern = r"\${{(.+?)}}"
        old_data = data
        if isinstance(data, OrderedDict):
            data = dict(data)
        data = str(data)
        matched = False  # 用于标记是否匹配到变量

        while re.search(pattern, data):
            res2 = re.search(pattern, data)
            item = res2.group()
            attr = res2.group(1)
            value = global_vars.get(attr)
            if value is None:
                error_msg = (
                    "变量引用错误：\n{}\n中的变量{},在当前运行环境中未找到".format(
                        json.dumps(old_data, ensure_ascii=False, indent=2), attr
                    )
                )
                self.error_log(error_msg)
                raise ValueError(error_msg)
            if isinstance(value, Number):
                s = data.find(item)
                dd = data[s - 1 : s + len(item) + 1]
                data = data.replace(dd, str(value))
            elif isinstance(value, str) and "'" in value:
                data = data.replace(item, value.replace("'", '"'))
            else:
                data = data.replace(item, str(value))

            matched = True  # 匹配到变量

        if not matched:
            self.info_log("未匹配到任何变量")

        result = eval(data)
        self.info_log(f"变量替换完成，结果为: {result}")
        return result

    def save_log(self, message, level):
        # 将日志添加到实例的日志列表中
        info = "【{}】  |   {}".format(level, message)

        self.logs.append((level, message))
        print(info)

    def main(
        self,
        queryset: ConditionLogic,
        call_instance: CallbackInterfaces,
        headers,
        body,
        query,
    ):
        logic = queryset
        self.info_log(f"拿到回调接口的实例,实例名为:【{[lg.name for lg in logic]}】")
        condition_data = {"headers": headers, "body": body, "query": query}
        self.info_log(f"接口请求数据为:【{json.dumps(condition_data)}】")

        conditions_list = [
            {
                "response_data": lg.response_data,
                "response_headers": lg.response_headers,
                "headers_conditions": (
                    list(lg.Header_logics.all()) if lg.Header_logics.exists() else []
                ),
                "body_conditions": (
                    list(lg.Body_logics.all()) if lg.Body_logics.exists() else []
                ),
                "query_conditions": (
                    list(lg.Query_logics.all()) if lg.Query_logics.exists() else []
                ),
            }
            for lg in logic
        ]
        if conditions_list[0].get('headers_conditions') and conditions_list[0].get('body_conditions') and conditions_list[0].get('query_conditions'):

            self.info_log(f"该接口有配置预期规则,规则为:【{conditions_list}】")
            global_func_file = call_instance.medium.global_func
            self.info_log(f"该接口的全局函数为:【{global_func_file}】")

            if global_func_file:
                self.info_log(f"执行全局函数热加载")
                exec(global_func_file, global_vars)

            for i in conditions_list:
                result = self.condition_true_or_false(i, condition_data)
                if result is not None:
                    if result:
                        response_data = self.__parser_variable(i.get("response_data"))
                        self.info_log(f"解析后的响应数据为:【{response_data}】")
                        return response_data
                    else:
                        continue
            return {"msg": "所有条件断言失败or无断言选项"}

        return logic.first().response_data

    def condition_true_or_false(self, conditions_dict, condition_data):
        condition_mapping = {
            "等于": lambda a, b: a == b,
            "不等于": lambda a, b: a != b,
        }

        logic_function_mapping = {
            "all": all,
            "any": any,
        }

        true_or_false = []
        for i in conditions_dict.get("headers_conditions"):

            header_value = jsonpath(condition_data, f"$.headers.{i.field_name.lower()}")
            if header_value:
                header_value = header_value[0]
                condition_function = condition_mapping.get(i.logic_type)
                true_or_false.append(condition_function(header_value, i.field_value))
            else:
                true_or_false.append(False)
        for i in conditions_dict.get("body_conditions"):
            body_value = jsonpath(condition_data, f"$.body.{i.field_name}")
            if isinstance(body_value, list):
                body_value = body_value[0]
                condition_function = condition_mapping.get(i.logic_type)
                true_or_false.append(condition_function(str(body_value), i.field_value))
            else:
                true_or_false.append(False)
        for i in conditions_dict.get("query_conditions"):

            query_value = jsonpath(condition_data, f"$.query.{i.field_name}")
            if query_value:

                query_value = query_value[0]
                condition_function = condition_mapping.get(i.logic_type)
                true_or_false.append(condition_function(query_value, i.field_value))
            else:
                true_or_false.append(False)

        return all(true_or_false) if true_or_false else False
