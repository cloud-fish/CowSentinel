from __future__ import annotations

import asyncio
import math
import shutil
from pathlib import Path
from typing import Any

from ..config import config
from ..utils.rtsp_utils import inject_rtsp_credentials, extract_query_params
from ..utils.time_utils import (
    parse_rtsp_time,
    seconds_to_hms,
    calculate_progress_percent,
)


class FFmpegService:
    """FFmpeg 下载服务。"""

    def __init__(self):
        self.ffmpeg_bin = config.FFMPEG_BIN

    def check_ffmpeg_available(self) -> None:
        """检查 ffmpeg 是否可用。"""
        if shutil.which(self.ffmpeg_bin) is None:
            raise FileNotFoundError(
                f"未找到 {self.ffmpeg_bin}，请确保已安装并添加到 PATH"
            )

    def build_ffmpeg_command(
        self,
        rtsp_url: str,
        output_path: str | Path,
        duration_seconds: float | None = None,
        disable_audio: bool = False,
    ) -> list[str]:
        """构建 ffmpeg 命令参数列表。"""
        cmd = [
            self.ffmpeg_bin,
            "-y",
            "-rtsp_transport",
            "tcp",
            "-i",
            rtsp_url,
        ]

        if duration_seconds and duration_seconds > 0:
            cmd.extend(["-t", str(max(1, math.ceil(duration_seconds)))])

        cmd.extend(["-c:v", "copy"])

        if disable_audio:
            cmd.append("-an")
        else:
            cmd.extend(["-c:a", "aac", "-b:a", "64k"])

        cmd.extend([
            "-movflags",
            "+faststart",
            "-progress",
            "pipe:1",
            "-nostats",
            str(output_path),
        ])

        return cmd

    def capture_frame(self, rtsp_url: str, timeout: int = 10) -> bytes | None:
        """从 RTSP 流抓取一帧图片。"""
        import subprocess

        cmd = [
            self.ffmpeg_bin,
            "-y",
            "-rtsp_transport",
            "tcp",
            "-timeout",
            str(timeout * 1_000_000),
            "-i",
            rtsp_url,
            "-frames:v",
            "1",
            "-f",
            "image2pipe",
            "-pix_fmt",
            "yuvj420p",
            "-c:v",
            "mjpeg",
            "-",
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                timeout=timeout + 2,
            )

            if result.returncode == 0 and result.stdout:
                return result.stdout

            return None

        except subprocess.TimeoutExpired:
            return None
        except Exception:
            return None

    def parse_progress_line(self, line: str) -> dict[str, Any]:
        """解析单行 ffmpeg 进度输出。"""
        if "=" not in line:
            return {}

        key, value = line.strip().split("=", 1)
        return {key: value}

    async def collect_stderr(self, stream, limit: int = 200) -> list[str]:
        """持续消费 stderr，避免 ffmpeg 因缓冲区写满而阻塞。"""
        lines: list[str] = []
        if stream is None:
            return lines

        while True:
            line_bytes = await stream.readline()
            if not line_bytes:
                break

            line = line_bytes.decode("utf-8", errors="ignore").strip()
            if not line:
                continue

            lines.append(line)
            if len(lines) > limit:
                lines.pop(0)

        return lines

    async def run_download(
        self,
        playback_uri: str,
        username: str,
        password: str,
        output_path: Path,
        progress_callback=None,
        disable_audio: bool = False,
    ) -> dict[str, Any]:
        """执行异步下载任务。"""
        self.check_ffmpeg_available()

        auth_url = inject_rtsp_credentials(playback_uri, username, password)

        params = extract_query_params(playback_uri)
        total_seconds = 0.0

        try:
            start_time_str = params.get("starttime", "")
            end_time_str = params.get("endtime", "")

            if start_time_str and end_time_str:
                start_dt = parse_rtsp_time(start_time_str)
                end_dt = parse_rtsp_time(end_time_str)
                total_seconds = (end_dt - start_dt).total_seconds()
        except (ValueError, KeyError):
            total_seconds = 0.0

        cmd = self.build_ffmpeg_command(
            auth_url,
            output_path,
            duration_seconds=total_seconds if total_seconds > 0 else None,
            disable_audio=disable_audio,
        )

        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stderr_task = asyncio.create_task(self.collect_stderr(process.stderr))

        status = {
            "status": "downloading",
            "progress_percent": 0.0 if total_seconds > 0 else None,
            "downloaded_duration": "00:00:00",
            "total_duration": seconds_to_hms(total_seconds) if total_seconds > 0 else None,
            "speed": "0.00x",
            "total_size_bytes": 0,
            "error_message": None,
        }

        try:
            while True:
                line_bytes = await process.stdout.readline()
                if not line_bytes:
                    break

                line = line_bytes.decode("utf-8", errors="ignore").strip()
                if not line:
                    continue

                progress_data = self.parse_progress_line(line)
                if not progress_data:
                    continue

                if "out_time_us" in progress_data:
                    downloaded_us = int(progress_data["out_time_us"])
                    status["downloaded_duration"] = seconds_to_hms(downloaded_us / 1_000_000)

                    if total_seconds > 0:
                        status["progress_percent"] = calculate_progress_percent(downloaded_us, total_seconds)

                if "total_size" in progress_data:
                    status["total_size_bytes"] = int(progress_data["total_size"])

                if "speed" in progress_data:
                    status["speed"] = progress_data["speed"]

                if progress_callback:
                    progress_callback(status)

            await process.wait()
            stderr_lines = await stderr_task

            if process.returncode == 0:
                status["status"] = "completed"
                if total_seconds > 0:
                    status["progress_percent"] = 100.0
            else:
                error_msg = "\n".join(stderr_lines).strip()
                status["status"] = "failed"
                status["error_message"] = f"ffmpeg exited with code {process.returncode}: {error_msg[:500]}"

            if progress_callback:
                progress_callback(status)

        except asyncio.CancelledError:
            process.kill()
            stderr_task.cancel()
            status["status"] = "cancelled"
            status["error_message"] = "download cancelled"
            raise

        except Exception as e:
            stderr_task.cancel()
            status["status"] = "failed"
            status["error_message"] = str(e)

        return status


ffmpeg_service = FFmpegService()
