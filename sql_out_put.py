import os
import subprocess
import django
from django.conf import settings

# 设置 Django 环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'aotu_test.settings.pro')
django.setup()

from django.db.migrations.loader import MigrationLoader

app_name = 'script_manager'  # 替换为你的应用名

# 获取所有迁移文件
loader = MigrationLoader(None, ignore_no_migrations=True)
graph = loader.graph

# 获取指定应用的所有迁移文件
migrations = [node for node in graph.nodes if node[0] == app_name]

for migration in migrations:
    migration_name = migration[1]
    print(f"SQL for migration {migration_name}:\n")
    result = subprocess.run(
        ['python', 'manage.py', 'sqlmigrate', app_name, migration_name],
        capture_output=True,
        text=True
    )
    print(result.stdout)
    print("\n" + "="*80 + "\n")
