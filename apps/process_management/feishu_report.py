import json

from testplans.feishu_secret import FeiShuBot


class SendFeiShuReport:
    def __init__(self, secret, host, header, msg):
        self.feishu_bot = FeiShuBot(secret)
        self.feishu_msg = self.handle_msg(header, msg)

        self.response = self.feishu_bot.send_msg(url=host, content=self.feishu_msg)

    def handle_msg(self, header, msg):
        content = {
            "msg_type": "interactive",
            "card": {
                "config": {
                    "wide_screen_mode": True,
                    "width_mode": "fill"
                },
                "context": {
                    "backgroundColor": "#d0d3d6"
                }
            },
        }
        if msg:
            content.get('card').update({'elements': msg})
        if header:
            content.get('card').update({'header': header})
        return content
