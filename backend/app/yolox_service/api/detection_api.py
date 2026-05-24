from __future__ import annotations

import argparse
import json
import logging
from contextlib import asynccontextmanager
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import torch
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse
from mmengine.config import Config, DictAction
from mmdet.apis import inference_detector, init_detector

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORK_DIR = PROJECT_ROOT / 'workdir' / 'YOLOx_latest1'
DEFAULT_UPLOAD_DIR = PROJECT_ROOT / 'uploads'
DEFAULT_OUTPUT_JSON = DEFAULT_WORK_DIR / 'detection_results.json'
DEFAULT_IMAGE_PATH = DEFAULT_WORK_DIR / 'images.png'
DEFAULT_CONFIG = DEFAULT_WORK_DIR / 'yolox_s_8xb8-300e_coco.py'
DEFAULT_CHECKPOINT = DEFAULT_WORK_DIR / 'epoch_300.pth'
ALLOWED_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.bmp'}
DEFAULT_SCORE_THR = 0.3
DEFAULT_HOST = '0.0.0.0'
DEFAULT_PORT = 6000
DEFAULT_CLASSES = tuple(
    name.strip()
    for name in os.getenv('DETECTION_CLASSES', 'Cow').split(',')
    if name.strip()
)

logger = logging.getLogger('detection_api')


def str2bool(value: str) -> bool:
    return str(value).strip().lower() in {'1', 'true', 'yes', 'on'}


def is_cuda_device(device: str) -> bool:
    return str(device).strip().lower().startswith('cuda')


def safe_cuda_is_available() -> bool:
    try:
        return bool(torch.cuda.is_available())
    except Exception as exc:
        logger.warning('CUDA availability check failed; using CPU: %s', exc)
        return False


def is_cuda_runtime_error(exc: BaseException) -> bool:
    message = str(exc).lower()
    return isinstance(exc, RuntimeError) and ('cuda' in message or 'cudnn' in message)


def choose_default_device() -> str:
    return 'cuda:0' if safe_cuda_is_available() else 'cpu'


def resolve_path(env_name: str, default_path: Path) -> Path:
    configured = os.getenv(env_name)
    return Path(configured).expanduser().resolve() if configured else default_path.resolve()


def strip_annotation_transforms(pipeline: Any) -> Any:
    if not isinstance(pipeline, list):
        return pipeline

    cleaned = []
    for transform in pipeline:
        if isinstance(transform, dict):
            if transform.get('type') == 'LoadAnnotations':
                continue
            transform = dict(transform)
            if 'transforms' in transform:
                transform['transforms'] = strip_annotation_transforms(transform['transforms'])
        cleaned.append(transform)
    return cleaned


def prepare_inference_config(config_path: Path) -> Config:
    cfg = Config.fromfile(str(config_path))

    if hasattr(cfg, 'test_pipeline'):
        cfg.test_pipeline = strip_annotation_transforms(cfg.test_pipeline)
    if hasattr(cfg, 'test_dataloader') and 'dataset' in cfg.test_dataloader:
        dataset_cfg = cfg.test_dataloader.dataset
        if 'pipeline' in dataset_cfg:
            dataset_cfg.pipeline = strip_annotation_transforms(dataset_cfg.pipeline)
        dataset_cfg.metainfo = {'classes': DEFAULT_CLASSES}

    return cfg


CONFIG_PATH = resolve_path('DETECTION_CONFIG', DEFAULT_CONFIG)
CHECKPOINT_PATH = resolve_path('DETECTION_CHECKPOINT', DEFAULT_CHECKPOINT)
WORK_DIR = resolve_path('DETECTION_WORK_DIR', DEFAULT_WORK_DIR)
UPLOAD_DIR = resolve_path('DETECTION_UPLOAD_DIR', DEFAULT_UPLOAD_DIR)
OUTPUT_JSON_PATH = resolve_path('DETECTION_JSON_OUT', DEFAULT_OUTPUT_JSON)
PERSIST_IMAGE_PATH = resolve_path('DETECTION_IMAGE_PATH', DEFAULT_IMAGE_PATH)
MODEL_DEVICE = os.getenv('DETECTION_DEVICE') or choose_default_device()
AUTO_LOAD_MODEL = str2bool(os.getenv('DETECTION_AUTO_LOAD', 'false'))
CUDA_FALLBACK_TO_CPU = str2bool(os.getenv('DETECTION_CUDA_FALLBACK_TO_CPU', 'true'))

@asynccontextmanager
async def lifespan(app: FastAPI):
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    if AUTO_LOAD_MODEL:
        service.load_model()
    yield


app = FastAPI(title='YOLOX Detection API', version='1.0.0', lifespan=lifespan)


class DetectorService:
    def __init__(self, config_path: Path, checkpoint_path: Path, device: str) -> None:
        self.config_path = config_path
        self.checkpoint_path = checkpoint_path
        self.requested_device = device
        self.device = device
        self._model = None
        self._lock = threading.Lock()
        self._latest_image_path: Optional[Path] = PERSIST_IMAGE_PATH

    def _validate_model_files(self) -> None:
        if not self.config_path.exists():
            raise FileNotFoundError(f'Config file not found: {self.config_path}')
        if not self.checkpoint_path.exists():
            raise FileNotFoundError(f'Checkpoint file not found: {self.checkpoint_path}')

    def load_model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    self._validate_model_files()
                    try:
                        self._model = self._init_model(self.device)
                    except Exception as exc:
                        if not (CUDA_FALLBACK_TO_CPU and is_cuda_device(self.device) and is_cuda_runtime_error(exc)):
                            raise
                        logger.warning(
                            'Failed to initialize detector on %s; falling back to CPU: %s',
                            self.device,
                            exc,
                        )
                        self.device = 'cpu'
                        self._model = self._init_model(self.device)
                    self._model.dataset_meta['classes'] = DEFAULT_CLASSES
        return self._model

    def _init_model(self, device: str):
        cfg = prepare_inference_config(self.config_path)
        return init_detector(
            cfg,
            str(self.checkpoint_path),
            palette='random',
            device=device,
        )

    def save_upload(self, upload: UploadFile, persist_as_default: bool = False) -> Path:
        suffix = Path(upload.filename or '').suffix.lower()
        if suffix not in ALLOWED_EXTENSIONS:
            allowed = ', '.join(sorted(ALLOWED_EXTENSIONS))
            raise ValueError(f'File type not allowed. Allowed extensions: {allowed}')

        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        WORK_DIR.mkdir(parents=True, exist_ok=True)

        target_path = PERSIST_IMAGE_PATH if persist_as_default else UPLOAD_DIR / f'{int(time.time() * 1000)}_{Path(upload.filename).name}'
        with target_path.open('wb') as buffer:
            buffer.write(upload.file.read())

        self._latest_image_path = target_path
        return target_path

    def detect(self, image_path: Path, score_thr: float = DEFAULT_SCORE_THR, save_json: bool = True) -> Dict[str, Any]:
        if not image_path.exists():
            raise FileNotFoundError(f'Image file not found: {image_path}')

        model = self.load_model()
        start_time = time.time()
        result = inference_detector(model, str(image_path))
        processing_time = int((time.time() - start_time) * 1000)

        detections: List[Dict[str, Any]] = []
        if hasattr(result, 'pred_instances'):
            pred_instances = result.pred_instances
            bboxes = pred_instances.bboxes.detach().cpu().numpy()
            scores = pred_instances.scores.detach().cpu().numpy()
            labels = pred_instances.labels.detach().cpu().numpy()

            classes = ()
            if hasattr(model, 'dataset_meta') and isinstance(model.dataset_meta, dict):
                classes = model.dataset_meta.get('classes', ())

            for bbox, score, label in zip(bboxes, scores, labels):
                if float(score) < score_thr:
                    continue
                label_int = int(label)
                class_name = classes[label_int] if label_int < len(classes) else f'class_{label_int}'
                detections.append(
                    {
                        'bbox': [float(coord) for coord in bbox.tolist()],
                        'confidence': int(float(score) * 100),
                        'score': round(float(score), 6),
                        'label': label_int,
                        'class_name': class_name,
                    }
                )

        output_data: Dict[str, Any] = {
            'success': True,
            'image_path': str(image_path),
            'uploaded_filename': image_path.name,
            'processingTime': processing_time,
            'device': self.device,
            'scoreThreshold': score_thr,
            'results': detections,
        }

        if save_json:
            OUTPUT_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
            with OUTPUT_JSON_PATH.open('w', encoding='utf-8') as file:
                json.dump(output_data, file, ensure_ascii=False, indent=2)
            output_data['json_output_path'] = str(OUTPUT_JSON_PATH)

        return output_data

    @property
    def latest_image_path(self) -> Optional[Path]:
        if self._latest_image_path and self._latest_image_path.exists():
            return self._latest_image_path
        if PERSIST_IMAGE_PATH.exists():
            return PERSIST_IMAGE_PATH
        return None


service = DetectorService(CONFIG_PATH, CHECKPOINT_PATH, MODEL_DEVICE)


@app.get('/health')
def health() -> Dict[str, Any]:
    return {
        'success': True,
        'model_loaded': service._model is not None,
        'config_path': str(CONFIG_PATH),
        'checkpoint_path': str(CHECKPOINT_PATH),
        'requested_device': service.requested_device,
        'device': service.device,
        'cuda_available': safe_cuda_is_available(),
        'cuda_fallback_to_cpu': CUDA_FALLBACK_TO_CPU,
    }


@app.post('/api/detection/images/upload')
async def upload_image(image: UploadFile = File(...)) -> JSONResponse:
    if not image.filename:
        raise HTTPException(status_code=400, detail='No selected file')
    try:
        saved_path = service.save_upload(image, persist_as_default=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return JSONResponse(
        {
            'success': True,
            'message': 'Image uploaded successfully',
            'saved_path': str(saved_path),
            'filename': saved_path.name,
        }
    )


@app.post('/api/detection/images/detect')
async def detect_image(
    image: Optional[UploadFile] = File(default=None),
    score_thr: float = Query(default=DEFAULT_SCORE_THR, ge=0.0, le=1.0),
) -> JSONResponse:
    try:
        if image is not None:
            if not image.filename:
                raise HTTPException(status_code=400, detail='No selected file')
            image_path = service.save_upload(image, persist_as_default=True)
        else:
            image_path = service.latest_image_path
            if image_path is None:
                raise HTTPException(status_code=400, detail='No image file found, please upload first')

        result = service.detect(image_path=image_path, score_thr=score_thr, save_json=True)
        return JSONResponse(result)
    except HTTPException:
        raise
    except FileNotFoundError as exc:
        logger.exception('Detection file error')
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception('Detection failed')
        raise HTTPException(status_code=500, detail=f'Detection failed: {exc}') from exc


@app.post('/api/detection/images/predict')
async def predict_image(
    image: UploadFile = File(...),
    score_thr: float = Query(default=DEFAULT_SCORE_THR, ge=0.0, le=1.0),
) -> JSONResponse:
    return await detect_image(image=image, score_thr=score_thr)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Unified FastAPI detection service')
    parser.add_argument('--host', default=os.getenv('DETECTION_HOST', DEFAULT_HOST))
    parser.add_argument('--port', type=int, default=int(os.getenv('DETECTION_PORT', DEFAULT_PORT)))
    parser.add_argument('--config', default=str(CONFIG_PATH), help='Detection config path')
    parser.add_argument('--checkpoint', default=str(CHECKPOINT_PATH), help='Checkpoint path')
    parser.add_argument('--device', default=MODEL_DEVICE, help='Inference device, e.g. cpu or cuda:0')
    parser.add_argument('--score-thr', type=float, default=DEFAULT_SCORE_THR, help='Default score threshold')
    parser.add_argument('--reload', action='store_true', help='Enable uvicorn reload mode')
    parser.add_argument('--image', type=str, help='Run one-off CLI detection on a single image')
    parser.add_argument('--json-out', type=str, default=str(OUTPUT_JSON_PATH), help='Where to write CLI detection JSON')
    parser.add_argument('--cfg-options', nargs='+', action=DictAction, help='Reserved for compatibility; not used by the API startup path')
    return parser.parse_args()


def run_cli_detection(args: argparse.Namespace) -> Dict[str, Any]:
    global CONFIG_PATH, CHECKPOINT_PATH, OUTPUT_JSON_PATH, MODEL_DEVICE, service

    CONFIG_PATH = Path(args.config).expanduser().resolve()
    CHECKPOINT_PATH = Path(args.checkpoint).expanduser().resolve()
    OUTPUT_JSON_PATH = Path(args.json_out).expanduser().resolve()
    MODEL_DEVICE = args.device
    service = DetectorService(CONFIG_PATH, CHECKPOINT_PATH, MODEL_DEVICE)

    result = service.detect(Path(args.image).expanduser().resolve(), score_thr=args.score_thr, save_json=True)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def main() -> None:
    args = parse_args()
    if args.image:
        run_cli_detection(args)
        return

    import uvicorn

    uvicorn.run(app, host=args.host, port=args.port, reload=False)


if __name__ == '__main__':
    main()

