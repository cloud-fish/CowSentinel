from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import yaml

from ..config import config
from ..schemas.hikvision import (
    CameraItem,
    CameraListResponse,
    CameraRouteResponse,
    LayoutSlot,
    LayoutResponse,
)


class CameraConfig:
    """单路摄像头配置"""

    def __init__(self, data: dict[str, Any]):
        self.camera_code: str = data.get("camera_code", "")
        self.slot_no: int = data.get("slot_no", 0)
        self.barn_id: str = data.get("barn_id", "")
        self.barn_name: str = data.get("barn_name", "")
        self.camera_name: str = data.get("camera_name", "")
        self.device_ip: str = data.get("device_ip", "")
        self.channel_no: int = data.get("channel_no", 0)
        self.track_id: str = str(data.get("track_id", ""))
        self.stream_name: str = data.get("stream_name", "")
        self.rtsp_source_url: str = data.get("rtsp_source_url", "")
        self.public_hls_url: Optional[str] = data.get("public_hls_url")
        self.snapshot_url: Optional[str] = data.get("snapshot_url")
        self.playback_supported: bool = data.get("playback_supported", True)
        self.enabled: bool = data.get("enabled", True)
        self._raw_data = data

    @property
    def status(self) -> str:
        """返回摄像头状态（简化版，后续可接入真实检测）"""
        return "online" if self.enabled else "offline"

    @property
    def status_text(self) -> str:
        """返回状态文本"""
        return "在线" if self.enabled else "离线"

    def to_camera_item(self) -> CameraItem:
        """转换为 API 响应的 CameraItem 对象"""
        return CameraItem(
            camera_code=self.camera_code,
            slot_no=self.slot_no,
            barn_id=self.barn_id,
            barn_name=self.barn_name,
            camera_name=self.camera_name,
            status=self.status,
            status_text=self.status_text,
            player="hls",
            live_url=self.public_hls_url,
            snapshot_url=self.snapshot_url,
            playback_supported=self.playback_supported,
        )


class CameraService:
    """
    摄像头注册表服务
    
    负责加载和管理 7 路摄像头的配置信息，
    提供 camera_code 到设备参数的映射能力。
    """

    def __init__(self, registry_path: Optional[str | Path] = None):
        if registry_path is None:
            registry_path = Path(__file__).parent.parent / "camera_registry.yaml"
        
        self.registry_path = Path(registry_path)
        self.cameras: dict[str, CameraConfig] = {}
        self.nvr_username: str = ""
        self.nvr_password: str = ""
        
        self._load_registry()

    def _load_registry(self) -> None:
        """从 YAML 文件加载摄像头注册表"""
        if not self.registry_path.exists():
            raise FileNotFoundError(f"摄像头注册表文件不存在: {self.registry_path}")
        
        with open(self.registry_path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        
        cameras_list = data.get("cameras", [])
        for cam_data in cameras_list:
            config_obj = CameraConfig(cam_data)
            if config_obj.enabled:
                self.cameras[config_obj.camera_code] = config_obj
        
        credentials = data.get("nvr_credentials", {})
        self.nvr_username = credentials.get("username", "admin")
        self.nvr_password = credentials.get("password", "")

    def get_all_cameras(self) -> list[CameraItem]:
        """
        获取所有启用的摄像头列表
        
        按 slot_no 排序返回
        """
        items = [cam.to_camera_item() for cam in self.cameras.values()]
        items.sort(key=lambda x: x.slot_no)
        return items

    def get_camera(self, camera_code: str) -> CameraConfig | None:
        """
        根据 camera_code 获取摄像头配置
        
        返回完整配置对象（包含敏感信息如密码）
        """
        return self.cameras.get(camera_code)

    def get_camera_safe(self, camera_code: str) -> CameraItem | None:
        """
        根据 camera_code 获取摄像头公开信息
        
        只返回前端需要的字段，不暴露设备IP和密码等
        """
        cam = self.cameras.get(camera_code)
        if cam is None:
            return None
        return cam.to_camera_item()

    def get_camera_route(self, camera_code: str) -> CameraRouteResponse | None:
        """
        获取单路摄像头的播放路由信息
        """
        cam = self.cameras.get(camera_code)
        if cam is None:
            return None
        
        return CameraRouteResponse(
            success=True,
            camera_code=cam.camera_code,
            slot_no=cam.slot_no,
            player="hls",
            live_url=cam.public_hls_url,
            status=cam.status,
            status_text=cam.status_text,
        )

    def get_layout(self) -> LayoutResponse:
        """
        获取固定布局配置
        
        返回按 slot_no 排序的所有槽位
        """
        slots = [
            LayoutSlot(slot_no=cam.slot_no, camera_code=cam.camera_code)
            for cam in sorted(self.cameras.values(), key=lambda x: x.slot_no)
        ]
        return LayoutResponse(success=True, layout=slots)

    def resolve_device_params(self, camera_code: str) -> dict[str, str]:
        """
        根据 camera_code 解析出设备参数
        
        用于历史录像查询和下载时内部使用
        
        返回：
        - device_ip
        - track_id
        - username
        - password
        """
        cam = self.cameras.get(camera_code)
        if cam is None:
            raise ValueError(f"未找到摄像头: {camera_code}")
        
        return {
            "device_ip": cam.device_ip,
            "track_id": cam.track_id,
            "username": self.nvr_username,
            "password": self.nvr_password,
        }

    def get_rtsp_url(self, camera_code: str) -> str | None:
        """
        获取摄像头的 RTSP 源地址（带认证）
        
        用于抓拍等需要直接访问 RTSP 流的场景
        """
        cam = self.cameras.get(camera_code)
        if cam is None:
            return None
        
        from ..utils.rtsp_utils import inject_rtsp_credentials
        return inject_rtsp_credentials(cam.rtsp_source_url, self.nvr_username, self.nvr_password)

    def reload(self) -> None:
        """重新加载注册表（用于运行时更新）"""
        self.cameras.clear()
        self._load_registry()


camera_service = CameraService()
