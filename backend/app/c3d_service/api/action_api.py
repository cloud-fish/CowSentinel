from __future__ import annotations

import datetime as dt
import os
import pickle
import sys
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import torch
import torch.nn.functional as F
import torchvision.transforms as transforms
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from lib.networks.models import mobilenext_eca

APP_TITLE = "C3D Behavior Inference Service"
APP_VERSION = "1.0.0"
DEFAULT_ACTION_NAMES = ["diet", "drinkwater", "lying", "standing", "walking"]
ALLOWED_VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".mkv", ".mpeg", ".mpg"}

WEIGHTS_DIR = ROOT_DIR / "weights"
ARTIFACTS_DIR = ROOT_DIR / "artifacts"
UPLOAD_DIR = ARTIFACTS_DIR / "uploads"
LABELS_PATH = ROOT_DIR / "assets" / "labels" / "cows5actions.pkl"
MODEL_PATH = Path(os.getenv("C3D_MODEL_PATH", str(WEIGHTS_DIR / "3dcnn_epoch99.pth")))
LATEST_VIDEO_NAME = os.getenv("C3D_UPLOAD_VIDEO_NAME", "latest_upload.mp4")
LATEST_VIDEO_PATH = UPLOAD_DIR / LATEST_VIDEO_NAME
NUM_CLASSES = int(os.getenv("C3D_NUM_CLASSES", "5"))
IMG_SIZE = int(os.getenv("C3D_IMG_SIZE", "224"))
BEGIN_FRAME = int(os.getenv("C3D_BEGIN_FRAME", "1"))
END_FRAME = int(os.getenv("C3D_END_FRAME", "48"))
SKIP_FRAME = int(os.getenv("C3D_SKIP_FRAME", "3"))
SELECTED_FRAMES = np.arange(BEGIN_FRAME, END_FRAME, SKIP_FRAME).tolist()

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)

TRANSFORM = transforms.Compose([
    transforms.ToPILImage(),
    transforms.Resize((IMG_SIZE, IMG_SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5]),
])

app = FastAPI(title=APP_TITLE, version=APP_VERSION)
_model_lock = Lock()
_MODEL = None  # type: Optional[torch.nn.Module]


class HealthResponse(BaseModel):
    class Config:
        protected_namespaces = ()

    status: str
    service: str
    version: str
    timestamp: str
    model_path: str
    labels_path: str
    upload_dir: str
    latest_video_path: str
    model_loaded: bool


class UploadResponse(BaseModel):
    success: bool
    message: str
    file_name: str
    stored_path: str
    size_bytes: int
    timestamp: str


class DetectionResult(BaseModel):
    behavior: str
    confidence: float
    probabilities: Dict[str, float]
    frame_count: int


class DetectionResponse(BaseModel):
    success: bool
    message: str
    source_path: str
    timestamp: str
    detection: DetectionResult


class DetectRequest(BaseModel):
    video_path: Optional[str] = Field(default=None, description="Optional absolute or relative video path")


class BehaviorService:
    def __init__(self) -> None:
        self.action_names = self._load_action_names()

    def _load_action_names(self) -> List[str]:
        if LABELS_PATH.exists():
            with open(LABELS_PATH, "rb") as file:
                names = pickle.load(file)
            return list(names)
        return DEFAULT_ACTION_NAMES

    def _load_checkpoint(self) -> Dict[str, Any]:
        checkpoint = torch.load(MODEL_PATH, map_location=torch.device("cpu"))
        if isinstance(checkpoint, dict) and "state_dict" in checkpoint:
            checkpoint = checkpoint["state_dict"]
        if isinstance(checkpoint, dict) and any(key.startswith("module.") for key in checkpoint.keys()):
            checkpoint = {key.replace("module.", "", 1): value for key, value in checkpoint.items()}
        return checkpoint

    def load_model(self) -> torch.nn.Module:
        global _MODEL
        if _MODEL is not None:
            return _MODEL

        with _model_lock:
            if _MODEL is not None:
                return _MODEL
            if not MODEL_PATH.exists():
                raise FileNotFoundError(f"Model weights not found: {MODEL_PATH}")

            model = mobilenext_eca.mobilenext(num_classes=NUM_CLASSES, width_mult=1.0)
            model.load_state_dict(self._load_checkpoint())
            model.eval()
            _MODEL = model
            return _MODEL

    def _resolve_video_path(self, video_path: Optional[str]) -> Path:
        if video_path:
            candidate = Path(video_path)
            if not candidate.is_absolute():
                candidate = ROOT_DIR / candidate
            return candidate
        return LATEST_VIDEO_PATH

    def _sample_frames(self, total_frames: int) -> List[int]:
        if total_frames <= 0:
            return []
        if total_frames <= END_FRAME:
            interval = max(1, total_frames // max(len(SELECTED_FRAMES), 1))
            return list(range(0, total_frames, interval))[: len(SELECTED_FRAMES)]
        return [frame for frame in SELECTED_FRAMES if frame < total_frames]

    def process_video(self, video_path: Path) -> Tuple[torch.Tensor, int]:
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise ValueError(f"Unable to open video: {video_path}")

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        frame_indices = self._sample_frames(total_frames)
        frames = []  # type: List[torch.Tensor]

        for frame_idx in frame_indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            success, frame = cap.read()
            if not success:
                continue
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frames.append(TRANSFORM(frame_rgb))

        cap.release()

        if not frames:
            raise ValueError("No frames could be extracted from the video.")

        tensor = torch.stack(frames).permute(1, 0, 2, 3).unsqueeze(0)
        return tensor, len(frames)

    def predict(self, video_path: Optional[str] = None) -> DetectionResponse:
        source_path = self._resolve_video_path(video_path)
        if not source_path.exists():
            raise FileNotFoundError(f"Video not found: {source_path}")

        model = self.load_model()
        video_tensor, frame_count = self.process_video(source_path)

        with torch.no_grad():
            output = model(video_tensor)
            probabilities = F.softmax(output, dim=1)[0]
            predicted_index = int(torch.argmax(probabilities).item())

        labels = self.action_names
        if predicted_index >= len(labels):
            raise ValueError("Predicted class index exceeds available labels.")

        result = DetectionResult(
            behavior=labels[predicted_index],
            confidence=round(float(probabilities[predicted_index].item()), 4),
            probabilities={labels[i]: round(float(prob.item()), 4) for i, prob in enumerate(probabilities[: len(labels)])},
            frame_count=frame_count,
        )
        return DetectionResponse(
            success=True,
            message="Behavior detection completed",
            source_path=str(source_path),
            timestamp=dt.datetime.now().isoformat(),
            detection=result,
        )


service = BehaviorService()


def _validate_upload_file(file: UploadFile) -> None:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix and suffix not in ALLOWED_VIDEO_SUFFIXES:
        raise HTTPException(status_code=400, detail=f"Unsupported video suffix: {suffix}")


async def _save_upload(file: UploadFile) -> Path:
    _validate_upload_file(file)
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    LATEST_VIDEO_PATH.write_bytes(content)
    return LATEST_VIDEO_PATH


@app.get("/api/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service=APP_TITLE,
        version=APP_VERSION,
        timestamp=dt.datetime.now().isoformat(),
        model_path=str(MODEL_PATH),
        labels_path=str(LABELS_PATH),
        upload_dir=str(UPLOAD_DIR),
        latest_video_path=str(LATEST_VIDEO_PATH),
        model_loaded=_MODEL is not None,
    )


@app.post("/api/behavior/video/upload", response_model=UploadResponse)
async def upload_video(video: UploadFile = File(...)) -> UploadResponse:
    stored_path = await _save_upload(video)
    return UploadResponse(
        success=True,
        message="Video uploaded successfully",
        file_name=video.filename or stored_path.name,
        stored_path=str(stored_path),
        size_bytes=stored_path.stat().st_size,
        timestamp=dt.datetime.now().isoformat(),
    )


@app.post("/api/behavior/detect", response_model=DetectionResponse)
def detect_behavior(payload: Optional[DetectRequest] = None) -> DetectionResponse:
    try:
        requested_path = payload.video_path if payload else None
        return service.predict(requested_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Behavior detection failed: {exc}") from exc


@app.post("/api/behavior/predict", response_model=DetectionResponse)
async def predict_with_upload(video: UploadFile = File(...)) -> DetectionResponse:
    try:
        stored_path = await _save_upload(video)
        return service.predict(str(stored_path))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Behavior detection failed: {exc}") from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=6002, reload=False)

