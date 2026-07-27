import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone


class GroupChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.group_slug = self.scope['url_route']['kwargs']['slug']
        self.room_group_name = f'chat_{self.group_slug}'
        print(f"DEBUG: WebSocket connecting to {self.room_group_name}")

        if not self.scope['user'].is_authenticated:
            print("DEBUG: WebSocket connection rejected: User not authenticated")
            await self.close()
            return

        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()
        print(f"DEBUG: WebSocket accepted for {self.room_group_name}")

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def receive(self, text_data):
        data = json.loads(text_data)
        content = data.get('message', '').strip()
        if not content:
            return

        user = self.scope['user']
        msg = await self.save_message(user, content)

        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'chat_message',
                'id': msg.id,
                'message': content,
                'username': user.username,
                'avatar': user.get_avatar_url(),
                'timestamp': msg.timestamp.strftime('%H:%M'),
                'date': msg.timestamp.strftime('%d.%m.%Y'),
                'date_iso': msg.timestamp.date().isoformat(),
            }
        )

    async def chat_message(self, event):
        await self.send(text_data=json.dumps(event))

    @database_sync_to_async
    def save_message(self, user, content):
        from .models import Group, GroupChatMessage
        group = Group.objects.get(slug=self.group_slug)
        return GroupChatMessage.objects.create(group=group, user=user, content=content)
