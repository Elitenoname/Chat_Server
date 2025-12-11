import asyncio
import json
import sys
import websockets
from datetime import datetime, timezone
from typing import Dict, Set, Tuple
from pathlib import Path
from datetime import datetime
from websockets.server import WebSocketServerProtocol

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Custom Code
from Utils.message import Message
from Utils.logger import create_logger

# Globals

log_filename = f"server_{datetime.now().strftime('%d_%m_%y')}.log"
logger = create_logger(log_file=log_filename, console=True)

HOST: str = "localhost"
PORT: int = 42069

CONNECTED: Dict[WebSocketServerProtocol, Dict] = {}
CHANNELS: Dict[str, Set[WebSocketServerProtocol]] = {}


def load_config() -> None:
    global HOST
    global PORT

    candidates = [ROOT / "config.json", Path(__file__).parent / "config.json"]
    for cfg in candidates:
        try:
            if cfg.exists():
                with open(cfg, "r", encoding="utf-8") as f:
                    data = json.load(f)

                if isinstance(data, dict):
                    HOST = data["Server"].get("Host", HOST)
                    PORT = int(data["Server"].get("Port", PORT))

        except Exception as e:
            logger.error(f"Failed to load config from {cfg}: {e}")
    # fallback
    logger.info("Using default host/port")

async def send_json(ws: WebSocketServerProtocol, obj: Message):
    try:
        data = obj.to_dict()
        logger.debug(f"Sending: {data}")
        await ws.send(json.dumps(data))
    except Exception as e:
        logger.debug(f"Send error: {e}")


async def broadcast_channel(channel: str, obj: Message):
    members = CHANNELS.get(channel, set())
    if not members:
        return
    data = obj.to_dict()
    logger.debug(f"Broadcasting to channel '{channel}': {data}")
    await asyncio.gather(*[m.send(json.dumps(data)) for m in members], return_exceptions=True)


async def handle_message(ws: WebSocketServerProtocol, msg: Message):
    cmd = msg.cmd
    if not cmd:
        msg.type = "error"
        msg.value = "Missing 'cmd' field"
        await send_json(ws, msg)
        return

    if cmd == "set_username":
        username = msg.value
        if not username:
            msg.type = "error"
            msg.value = "Missing 'username'"
            await send_json(ws, msg)
            return
        CONNECTED[ws]["username"] = username
        msg.type = "ack"
        msg.value = username
        await send_json(ws, msg)

    elif cmd == "create_channel":
        channel = msg.value
        if not channel:
            msg.type = "error"
            msg.value = "Missing 'channel'"
            await send_json(ws, msg)
            return
        CHANNELS.setdefault(channel, set())
        msg.type = "ack"
        msg.value = channel
        await send_json(ws, msg)

    elif cmd == "list_channels":
        msg.type = "ack"
        msg.value = list(CHANNELS.keys())
        await send_json(ws, msg)

    elif cmd == "join_channel":
        channel = msg.value
        if not channel:
            msg.type = "error"
            msg.value = "Missing 'channel'"
            await send_json(ws, msg)
            return
        CHANNELS.setdefault(channel, set()).add(ws)
        msg.type = "ack"
        msg.value = channel
        await send_json(ws, msg)
        username = CONNECTED[ws].get("username") or "<anonymous>"
        msg.type = "system"
        msg.channel = channel
        msg.value = f"{username} joined"
        await broadcast_channel(channel, msg)

    elif cmd == "leave_channel":
        channel = msg.value
        if not channel:
            msg.type = "error"
            msg.value = "Missing 'channel'"
            await send_json(ws, msg)
            return
        members = CHANNELS.get(channel)
        if members and ws in members:
            members.remove(ws)
            msg.type = "ack"
            msg.value = f"Left channel: {channel}"
            await send_json(ws, msg)
            username = CONNECTED[ws].get("username") or "<anonymous>"
            msg.type = "system"
            msg.channel = channel
            msg.value = f"{username} left"
            await broadcast_channel(channel, msg)
        else:
            msg.type = "error"
            msg.value = "Not a member of channel"
            await send_json(ws, msg)

    elif cmd == "send_message":
        channel = msg.channel
        message = msg.value
        if not channel or message is None:
            msg.type = "error"
            msg.value = "Missing 'channel' or 'message'"
            await send_json(ws, msg)
            return
        members = CHANNELS.get(channel)
        if not members or ws not in members:
            msg.type = "error"
            msg.value = "You are not a member of this channel"
            await send_json(ws, msg)
            return
        msg.type = "message"
        msg.channel = channel
        msg.sender = CONNECTED[ws].get("username") or "<anonymous>"
        msg.value = message
        msg.timestamp = datetime.now(timezone.utc).isoformat()
        await broadcast_channel(channel, msg)

    else:
        msg.type = "error"
        msg.value = f"Unknown cmd '{cmd}'"
        await send_json(ws, msg)


async def unregister(ws: WebSocketServerProtocol):
    # Remove from CONNECTED
    info = CONNECTED.pop(ws, None)
    # Remove from all channels
    if info is None:
        return
    username = info.get("username") or "<anonymous>"
    to_cleanup = []
    for channel, members in list(CHANNELS.items()):
        if ws in members:
            members.remove(ws)
            to_cleanup.append((channel, username))
        if not members:
            CHANNELS.pop(channel, None)
    for channel, username in to_cleanup:
        msg = Message()
        msg.type = "system"
        msg.channel = channel
        msg.value = f"{username} disconnected"
        await broadcast_channel(channel, msg)


async def handler(ws: WebSocketServerProtocol, path: str):
    # Register connection
    CONNECTED[ws] = {"username": None}
    logger.info(f"{str(ws.remote_address)} connected")
    try:
        async for raw in ws:
            try:
                logger.debug(f"Received: {raw}")
                _data = Message.from_dict(json.loads(raw))
            except Exception as e:
                logger.error(f"Invalid JSON received: {e}")
                await send_json(ws, {"type": "error", "value": "Invalid JSON"})
                continue
            await handle_message(ws, _data)
    except websockets.exceptions.ConnectionClosed:
        logger.info(f"{str(ws.remote_address)}  disconnected")
    finally:
        await unregister(ws)


async def run_server():
    load_config()
    logger.info(f"Starting server on {HOST}:{PORT}")
    async with websockets.serve(handler, HOST, PORT):
        await asyncio.Future()


def main():
    try:
        asyncio.run(run_server())
    except KeyboardInterrupt:
        logger.info("Server shutting down")


if __name__ == "__main__":
    main()
