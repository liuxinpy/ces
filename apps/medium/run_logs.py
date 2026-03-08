class CaseRunLog:
    DEBUG = True

    def __init__(self):
        self.log_data = []

    def save_log(self, message, level):
        if level in ["DEBUG", "EXCEPT"]:
            info = message
        else:
            info = "【{}】  |   {}".format(level, message)
        self.log_data.append((level, info))
        print(info)

    def print(self, *args):
        args = [str(i) for i in args]
        message = " ".join(args)
        self.log_data.append(("DEBUG", message))

    def debug_log(self, *args):
        if self.DEBUG:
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
        self.save_log(message, "EXCEPT")

    def critical_log(self, *args):
        message = "".join(args)
        self.save_log(message, "CRITICAL")
