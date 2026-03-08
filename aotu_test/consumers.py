import json
import logging
import os
from channels.generic.websocket import AsyncWebsocketConsumer
from collections import defaultdict
from typing import Dict, Union

logger = logging.getLogger('django')


class RarHandlerConsumer(AsyncWebsocketConsumer):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.log_cache: Dict[str, Dict[str, Union[str, int, float]]] = defaultdict(
            lambda: {'last_read': 0, 'last_modified': 0.0})

    async def connect(self):
        await self.accept()
        await self.send(json.dumps({
            'type': 'channel_name',
            'channel_name': self.channel_name
        }))

    async def disconnect(self, close_code):
        pass

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            await self.send_error('No text data received')
            return

        try:
            text_data_json = json.loads(text_data)
            message = text_data_json.get('message', {})
            log_path = message.get('log_path')

            if not log_path:
                await self.send_error('Missing "log_path" in message')
                return

            if not os.path.exists(log_path):
                await self.send_error('Log file does not exist')
                return

            await self.send_log_content(log_path)

        except json.JSONDecodeError:
            await self.send_error('Invalid JSON')
        except KeyError:
            await self.send_error('Missing "message" key')

    async def send_log_content(self, log_path: str):
        try:
            log_info = self.log_cache[log_path]
            current_modified_time: float = os.path.getmtime(log_path)
            new_content = ''

            if current_modified_time > log_info['last_modified']:
                with open(log_path, 'r', encoding='utf-8') as log_file:
                    log_file.seek(log_info['last_read'])
                    new_content = log_file.read()
                    log_info['last_read'] = log_file.tell()
                    log_info['last_modified'] = current_modified_time

            await self.send(json.dumps({
                'log_content': new_content
            }, ensure_ascii=False))
        except Exception as e:
            await self.send_error(f"Error reading log file: {str(e)}")

    async def send_error(self, message: str):
        await self.send(json.dumps({
            'error': message
        }, ensure_ascii=False))

    async def send_message(self, event):
        message = event['message']
        await self.send(json.dumps({
            'message': message
        }, ensure_ascii=False))
