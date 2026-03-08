import json
from concurrent.futures.thread import ThreadPoolExecutor

from django.conf import settings

import gitlab
import redis
from celery import shared_task

GITLAB_HOST_URL = "https://gitlab.yiwangame.cn/"
key_name = 'ssh_urls'

r = redis.from_url(settings.CELERY_BROKER_URL)


class GitLabSshUrl:
    def __init__(self):
        self.ssh_urls_dict = self.main()

    @staticmethod
    def get_project_details(project_id, gl_instance):
        project = gl_instance.projects.get(project_id)
        return project.get_id(), project.name, project.ssh_url_to_repo

    @staticmethod
    @shared_task
    def main(private_token=settings.GITLAB_TOKEN, thread_count=10, *args, **kwargs):
        gl = gitlab.Gitlab(GITLAB_HOST_URL, private_token=private_token)
        project_ids = [
            project.id for project in gl.projects.list(all=True, as_list=False)
        ]

        with ThreadPoolExecutor(max_workers=thread_count) as executor:
            project_details = list(
                executor.map(
                    lambda proj_id: GitLabSshUrl.get_project_details(proj_id, gl), project_ids
                )
            )

        ssh_urls_dict = [{"id": id, "name": name, "url": ssh_url} for id, name, ssh_url in project_details]

        if r.exists(key_name):
            r.delete(key_name)
        r.rpush(key_name, json.dumps(ssh_urls_dict))
        return ssh_urls_dict


main = GitLabSshUrl.main
