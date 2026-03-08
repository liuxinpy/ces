import sys
import os
import django
from contextlib import redirect_stdout, redirect_stderr

# 设置 Django 项目环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'myproject.settings')  # 替换为你的项目名称
django.setup()

from script_manager.tasks import run_script

if __name__ == "__main__":
    script_id = int(sys.argv[1])
    args_pk = int(sys.argv[2])
    channel_name = sys.argv[3]

    # 定义输出文件路径
    output_file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'output.log')

    # 打开输出文件
    with open(output_file_path, 'w') as f:
        # 重定向标准输出和标准错误到文件
        with redirect_stdout(f), redirect_stderr(f):
            # 运行脚本
            run_script(script_id, args_pk, channel_name)

    print(f"Output has been redirected to {output_file_path}")
