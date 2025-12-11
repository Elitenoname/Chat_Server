from typing import Dict, Literal, Optional


class Message:

    def __init__(
        self,
        type: Literal["message", "ack", "error"] = "message",
        cmd: Optional[str] = None,
        value: Optional[str] = None,
        level: Literal["message", "whisper", "broadcast"] = "message",
        channel: Optional[str] = None,
        sender: Optional[str] = None,
        timestamp: Optional[str] = None,
    ):
        self.type = type
        self.cmd = cmd
        self.value = value
        self.level = level
        self.channel = channel
        self.sender = sender
        self.timestamp = timestamp

    def to_dict(self) -> Dict:
        return {
            "cmd": self.cmd,
            "type": self.type,
            "value": self.value,
            "channel": self.channel,
            "timestamp": self.timestamp,
            "from": self.sender
        }

    @classmethod
    def from_dict(cls, data: Dict) -> "Message":
        return cls(
            cmd=data.get("cmd"),
            type=data.get("type", "message"),
            value=data["value"],
            channel=data["channel"],
            timestamp=data["timestamp"],
            sender=data["from"]
        )

