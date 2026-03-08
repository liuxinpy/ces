import ast
import json
import os
import signal
import subprocess
import sys
import traceback
from contextlib import contextmanager

from django.conf import settings

from script_manager.base_log import CaseRunLog
from script_manager.models import ScriptArgs, ScriptManager
from script_manager.serializers import ScriptLogSerializer


class GitLabHandler:
    def __init__(self, ssh_url, branch, extract_to, pk, script_pk, log_file_path, tester):
        self.tester = tester
        self.ssh_url = ssh_url
        self.branch = branch
        self.extract_to = extract_to
        self.args_pk = pk
        self.script_pk = script_pk
        self.script_log_obj = self.create_log_obj()
        self.log = CaseRunLog(self.script_log_obj)
        self.venv_dir = os.path.join(self.extract_to, 'venv')
        self.log_file_path = log_file_path
        self.python_executable = os.path.join(self.venv_dir, 'bin', 'python') if os.name != 'nt' else os.path.join(
            self.venv_dir, 'Scripts', 'python.exe')
        self.should_stop = False
        signal.signal(signal.SIGTERM, self.handle_termination)

    def handle_termination(self, signum, frame):
        self.should_stop = True
        print("Received termination signal")

    @staticmethod
    @contextmanager
    def environment_manager(new_env=None):
        old_env = os.environ.copy()
        try:
            if new_env:
                os.environ.update(new_env)
            yield
        finally:
            os.environ.clear()
            os.environ.update(old_env)

    def run_command(self, type_name, cmd, log_message, error_message, env=None):
        try:
            working_dir = self.extract_to
            if not os.path.exists(working_dir):
                os.makedirs(working_dir)
                print(f"工作目录 {working_dir} 创建成功")

            if not os.access(working_dir, os.W_OK):
                raise PermissionError(f"<strong>工作目录 {working_dir} 不可写</strong>")

            start_msg = f"<strong style='color: blue;'>开始执行{type_name}, 命令为: {cmd}, 环境变量为: {env}</strong>"
            print(start_msg, flush=True)
            self.log.info_log(start_msg)

            with self.environment_manager(env):
                process = subprocess.Popen(
                    cmd, shell=True, cwd=working_dir, stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, preexec_fn=os.setsid, env=env
                )

                while True:
                    if self.should_stop:
                        print("<strong>Terminating command</strong>")
                        os.killpg(os.getpgid(process.pid), signal.SIGTERM)
                        break

                    output = process.stdout.readline()
                    if output == b'' and process.poll() is not None:
                        break
                    if output:
                        with open(self.log_file_path, 'a') as log_file:
                            log_file.write(output.decode())
                        print(output.strip().decode())

                return_code = process.wait()
                if return_code != 0:
                    error_message = process.stderr.read().decode()
                    print(f"Command failed with error:\n <strong style='color: red;'>{error_message}</strong>")
                    self.log.exception_log(error_message)
                    raise subprocess.CalledProcessError(return_code, cmd)

            success_msg = f"{log_message} 成功"
            print(success_msg, flush=True)
            self.log.info_log(success_msg)

        except subprocess.CalledProcessError as e:
            error_output = f"<strong style='color: red;'>{error_message}</strong>: <strong style='color: red;'>{e}</strong>"
            print(error_output, flush=True)
            self.log.exception_log(f'{error_output}，错误原因:{e}')
            with open(self.log_file_path, 'a') as log_file:
                log_file.write(
                    f"<strong style='color: red;'>{error_message}</strong>: <strong style='color: red;'>{e}</strong>\n")
                traceback.print_exc(file=log_file)
            raise

        except Exception as e:
            error_output = f"执行命令时发生未知错误: {e}"
            print(error_output, flush=True)
            with open(self.log_file_path, 'a') as log_file:
                log_file.write(
                    f"<strong style='color: red;'>{error_output}</strong>: <strong style='color: red;'>{e}</strong>\n")
                traceback.print_exc(file=log_file)
            self.log.exception_log(f'{error_output}，错误原因:{e}')
            raise Exception(error_output)

    def clone_repo(self):
        print('clone_repo')
        print(f"目标目录: {self.extract_to}")

        if not os.path.exists(self.extract_to):
            try:
                os.makedirs(self.extract_to)
                print(f"目录 {self.extract_to} 创建成功")
            except Exception as e:
                print(f"创建目录 {self.extract_to} 失败: {e}")
                raise

        print(f"检查目录权限: {os.access(self.extract_to, os.W_OK)}")
        commit = ScriptManager.objects.get(pk=self.script_pk).commit

        # 使用 token 进行身份验证
        token = settings.GITLAB_TOKEN
        https_url = self.ssh_url.replace('https://', f'https://oauth2:{token}@')

        if commit:
            cmd = f"git clone {https_url} {self.extract_to} && cd {self.extract_to} && git checkout {commit}"
            print(f"执行命令（基于 commit）: {cmd}")
            self.run_command(
                '拉取代码',
                cmd,
                f"克隆仓库 {self.ssh_url} 到 {self.extract_to} 并检出 commit {commit}",
                "克隆仓库并检出 commit 时出错"
            )
        else:
            cmd = f"git clone -b {self.branch} {https_url} {self.extract_to}"
            print(f"执行命令（基于分支）: {cmd}")
            self.run_command(
                '拉取代码',
                cmd,
                f"克隆仓库 {self.ssh_url} 到 {self.extract_to}",
                "克隆仓库时出错"
            )

    def create_virtualenv(self):
        print('create_virtualenv')

        if os.path.exists(self.venv_dir):
            self.delete_virtualenv()

        self.run_command(
            '创建虚拟环境',
            f"{sys.executable} -m venv {self.venv_dir}",
            "创建虚拟环境",
            "创建虚拟环境失败"
        )
        self.activate_virtualenv()

    def activate_virtualenv(self):
        if os.path.exists(self.venv_dir):
            venv_activate_script = os.path.join(self.venv_dir, 'bin', 'activate') if os.name != 'nt' else os.path.join(
                self.venv_dir, 'Scripts', 'activate.bat')
            activate_cmd = f"source {venv_activate_script}" if os.name != 'nt' else venv_activate_script
            print(f"激活虚拟环境: {activate_cmd}")

            os.environ['VIRTUAL_ENV'] = self.venv_dir
            os.environ['PATH'] = f"{os.path.dirname(self.python_executable)}{os.pathsep}{os.environ['PATH']}"

            if os.name != 'nt':
                venv_site_packages = os.path.join(self.venv_dir, 'lib',
                                                  f'python{sys.version_info.major}.{sys.version_info.minor}',
                                                  'site-packages')
            else:
                venv_site_packages = os.path.join(self.venv_dir, 'Lib', 'site-packages')

            if os.path.exists(venv_site_packages):
                sys.path.insert(0, venv_site_packages)
            else:
                raise EnvironmentError(f"无法找到虚拟环境的 site-packages 目录: {venv_site_packages}")

    def install_requirements(self, requirements_path):
        print('install_requirements')

        pip_executable = os.path.join(os.path.dirname(self.python_executable), 'pip')
        commands = [
            (
                f"{pip_executable} install --upgrade pip setuptools -i http://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com",
                "升级 pip 和 setuptools", "升级 pip 和 setuptools 时出错"),
            (
                f"{pip_executable} install wheel -i http://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com",
                "安装 wheel", "安装 wheel 时出错"),
            (
                f"{pip_executable} install --no-cache-dir -r {requirements_path} -i https://pypi-ops.yiwangame.cn/proxpi/index/  --trusted-host pypi-ops.yiwangame.cn --timeout 240",
                "安装依赖包", "安装依赖包时出错"),
            (
                f"{pip_executable} install --no-cache-dir 'urllib3<2' -i http://mirrors.aliyun.com/pypi/simple/ --trusted-host mirrors.aliyun.com",
                "安装特定版本的 urllib3", "安装特定版本的 urllib3 时出错")
        ]

        for cmd, log_message, error_message in commands:
            self.run_command('安装依赖', cmd, log_message, error_message)

    @staticmethod
    def find_file(start_dir, filename):
        for root, dirs, files in os.walk(start_dir):
            if filename in files:
                return os.path.join(root, filename)
        return None

    def print_directory_structure(self, start_dir):
        for root, dirs, files in os.walk(start_dir):
            level = root.replace(start_dir, '').count(os.sep)
            indent = ' ' * 4 * level
            self.log.info_log(f'{indent}{os.path.basename(root)}/')
            subindent = ' ' * 4 * (level + 1)
            for f in files:
                self.log.info_log(f'{subindent}{f}')

    @staticmethod
    def find_methods_in_file(file_path):
        with open(file_path, 'r', encoding='utf-8') as file:
            node = ast.parse(file.read(), filename=file_path)

        methods = [n for n in node.body if isinstance(n, ast.FunctionDef)]
        method_names = [method.name for method in methods]
        return method_names

    def delete_script(self):
        print('delete_script')
        commands = (
            ('切换目录', 'cd /data/apps', '切换到另一个目录', '无法切换到/data/apps目录'),
            ('删除代码文件', f'rm -rf {self.extract_to}', f'删除克隆后的文件和目录: {self.extract_to}',
             '删除克隆后的文件和目录时出错'),
        )
        for type_name, cmd, log_message, error_message in commands:
            self.run_command(type_name, cmd, log_message, error_message)

    def run(self):
        try:
            self.clone_repo()
            self.create_virtualenv()
        except Exception as e:
            self.log.exception_log(f"初始化失败: {e}")
            raise f"初始化失败: {e}"

        requirements_path = self.find_file(self.extract_to, 'requirements.txt')
        if requirements_path:
            setattr(self, 'requirements_path', requirements_path)

            root_dir = os.path.dirname(requirements_path)
            setattr(self, 'root_dir', root_dir)

            try:
                self.install_requirements(requirements_path)
            except Exception as e:
                self.log.exception_log(f"安装依赖包失败: {e}")
                raise f"安装依赖包失败: {e}"
        else:
            self.log.error_log("未找到 requirements.txt 文件")
            raise '未找到 requirements.txt 文件'

        obj = ScriptArgs.objects.get(pk=self.args_pk)
        kwargs = obj.args
        py_name = obj.py_name
        method = obj.method
        env = obj.env_var
        try:
            self.execute_script(py_name, method, env, **kwargs)
        except Exception as e:
            self.log.exception_log(f"执行失败:{e}")
            raise

    def execute_script(self, py_name, method, env, **kwargs):
        try:
            print('开始执行：execute_script')
            main_py_path = self.find_file(self.extract_to, py_name)
            if not main_py_path:
                self.log.error_log(f"未找到 {py_name} 文件")
                return

            super_api_dir = getattr(self, 'root_dir')
            sys.path.insert(0, super_api_dir)
            os.environ['PYTHONPATH'] = os.pathsep.join(sys.path)
            os.chdir(super_api_dir)

            method_names = self.find_methods_in_file(main_py_path)
            print(f'{main_py_path}该文件下所有方法:{method_names}')
            for method_name in method_names:
                if method_name == method:
                    self.run_main_method(main_py_path, method_name, env, **kwargs)
                else:
                    self.handle_missing_method(main_py_path, method_name, **kwargs)

        except Exception as e:
            self.log.exception_log(f"执行失败:{e}")
            raise e

    def run_main_method(self, main_py_path, method_name, env, **kwargs):
        print('run_main_method')
        try:
            if os.name != 'nt':
                venv_site_packages = os.path.join(self.venv_dir, 'lib',
                                                  f'python{sys.version_info.major}.{sys.version_info.minor}',
                                                  'site-packages')
            else:
                venv_site_packages = os.path.join(self.venv_dir, 'Lib', 'site-packages')

            if os.path.exists(venv_site_packages):
                sys.path.insert(0, venv_site_packages)
            else:
                raise EnvironmentError(f"无法找到虚拟环境的 site-packages 目录: {venv_site_packages}")

            kwargs_str = ', '.join([f'{k}={repr(v)}' for k, v in kwargs.items()])
            script_dir = os.path.dirname(main_py_path)
            root_dir = getattr(self, 'root_dir', None)

            if root_dir is None:
                raise AttributeError("无法获取属性 'root_dir'")

            init_module = os.path.splitext(os.path.relpath(main_py_path, root_dir))[0].replace(os.sep, '.')

            python_cmd = (
                f'{self.python_executable} -c "import sys; '
                f'sys.path.insert(0, \'{root_dir}\'); '
                f'sys.path.insert(0, \'{script_dir}\'); '
                f'from {init_module} import {method_name}; '
                f'{method_name}({kwargs_str})"'
            )

            # 切换到 root_dir
            os.chdir(root_dir)

            cmd = f'cd {root_dir} && {python_cmd}'

            if isinstance(env, str):
                env = json.loads(env)

            self.run_command('执行脚本', cmd, f"执行 {main_py_path}", f"执行 {main_py_path} 时出错", env)

        except Exception as e:
            error_output = f"执行 {main_py_path} 时出错: {e}"
            print(error_output)
            self.log.exception_log(error_output)

    def handle_missing_method(self, main_py_path, method_name, **kwargs):
        self.log.info_log(f"未找到名为{method_name}的方法,继续找")

    def create_log_obj(self):
        data = {"script": self.script_pk, "script_args": self.args_pk, "tester": self.tester}
        serializer = ScriptLogSerializer(data=data)
        if serializer.is_valid(raise_exception=True):
            return serializer.save()

    def delete_virtualenv(self):
        print('delete_virtualenv')
        self.run_command(
            '删除虚拟环境',
            f"rm -rf {self.venv_dir}",
            f"删除虚拟环境: {self.venv_dir}",
            "删除虚拟环境时出错"
        )

    @staticmethod
    def ensure_directory_exists(dir_path):
        if not os.path.exists(dir_path):
            os.makedirs(dir_path)
