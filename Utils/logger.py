from datetime import datetime
from pathlib import Path
from typing import Optional


class ChatLogger:

    def __init__(
        self,
        log_dir: Optional[Path] = None,
        log_file: str = "chat.log",
        console: bool = True,
    ):
        self.log_dir = log_dir or (Path(__file__).resolve().parent.parent / "logs")
        self.log_dir.mkdir(exist_ok=True)
        self.log_file = self.log_dir / log_file
        self.console = console

    def _write(self, level: str, message: str) -> None:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_line = f"{timestamp} [{level}] {message}\n"
        
        # Write to file
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(log_line)
        except Exception as e:
            if self.console:
                print(f"Error writing to log: {e}")
        
        # Write to console if enabled
        if self.console:
            print(log_line.rstrip())

    def debug(self, message: str) -> None:
        self._write("DEBUG", message)

    def info(self, message: str) -> None:
        self._write("INFO", message)

    def warning(self, message: str) -> None:
        self._write("WARNING", message)

    def error(self, message: str) -> None:
        self._write("ERROR", message)

    def get_log_file(self) -> Path:
        return self.log_file


def create_logger(
    log_dir: Optional[Path] = None,
    log_file: str = "chat.log",
    console: bool = True,
) -> ChatLogger:
    """Factory function to create a new ChatLogger instance."""
    return ChatLogger(log_dir=log_dir, log_file=log_file, console=console)
