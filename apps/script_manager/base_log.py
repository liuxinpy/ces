import json
import logging
import os

logger = logging.getLogger("celery")


class CaseRunLog:
    def __init__(self, information_instance):
        self._instance = information_instance

    def save_log(self, message, level):
        if not hasattr(self, "log_data"):
            setattr(self, "log_data", [])
        if level in ["DEBUG", "EXCEPTION"]:
            info = message
        else:
            info = "【{}】  |   {}".format(level, message)
        getattr(self, 'log_data').append(info)
        self._instance.log_text = json.dumps(
            getattr(self, "log_data"), ensure_ascii=False
        )
        self._instance.save()
        # func = level.lower()
        # getattr(logger, func)(info)
        # if os.environ.get("ENV") not in ("production", "Test"):
        #     print(info)

    def print(self, *args):
        args = [str(i) for i in args]
        message = " ".join(args)
        getattr(self, "log_data").append(("DEBUG", message))

    def debug_log(self, *args):
        message = "".join(args)
        self.save_log(message, "DEBUG")

    def info_log(self, *args):
        message = "".join(args)
        self.save_log(message, "INFO")

    def warning_log(self, *args):
        message = "".join(args)
        self.save_log(message, "WARNING")

    def error_log(self, *args):
        message = "".join(args)
        self.save_log(message, "ERROR")

    def exception_log(self, *args):
        message = "".join(args)
        self.save_log(message, "EXCEPTION")

    def critical_log(self, *args):
        message = "".join(args)
        self.save_log(message, "CRITICAL")
