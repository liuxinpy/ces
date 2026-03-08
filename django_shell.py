import os
import sys
import django

# 获取当前环境变量 ENV 的值
env = os.environ.get("ENV")

# 根据 ENV 的值设置 DJANGO_SETTINGS_MODULE
if env == 'production':
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'aotu_test.settings.pro')
elif env == 'Test':
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'aotu_test.settings.test')
else:
    print("Error: The ENV environment variable is not set or has an invalid value.")
    print("Set ENV to 'production' or 'Test' and try again.")
    sys.exit(1)

# 初始化 Django
django.setup()

from projects.models import Project, InterfaceModule, InterFace

# 遍历所有项目
for project in Project.objects.all():
    # 为每个项目创建一个默认的 InterfaceModule
    default_module_name = f"{project.name} 默认"
    default_module, created = InterfaceModule.objects.get_or_create(
        name=default_module_name,
        project=project,
        defaults={
            'create_user_name': 'system',
            'update_user_name': 'system',
        }
    )
    if created:
        print(f"为项目 {project.name} 创建了默认模块")

    # 将该项目下所有 module_id 为 null 的 InterFace 实例关联到新创建的默认模块
    interfaces_without_module = InterFace.objects.filter(project=project, module__isnull=True)
    for interface in interfaces_without_module:
        interface.module = default_module
        interface.save()
        print(f"将接口 {interface.name} 更新到默认模块 {default_module_name}")

print("操作完成。")
