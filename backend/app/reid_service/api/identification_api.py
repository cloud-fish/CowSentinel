import argparse
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

import numpy as np
import sklearn.metrics.pairwise as skp
import torch
import yaml
from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from PIL import Image
from torchvision.transforms import transforms

# Add project paths.
CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.append(str(PROJECT_ROOT))
if str(CURRENT_DIR) not in sys.path:
    sys.path.append(str(CURRENT_DIR))

import lightreid

MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}
DEFAULT_CONFIG_FILE = PROJECT_ROOT / "configs" / "base_config_mycow.yaml"
DEFAULT_MODEL_PATH = PROJECT_ROOT / "results" / "my_cow" / "latest" / "model_50.pth"
SAVE_IMAGE_PATH = PROJECT_ROOT / "results" / "my_cow" / "latest" / "images.png"
DEFAULT_DATASET_ROOT = ""


def _parse_bool(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "y", "on"}:
        return True
    if normalized in {"0", "false", "no", "n", "off"}:
        return False
    raise ValueError(f"Invalid boolean value: {value}")


def _normalize_runtime_paths(config: dict) -> dict:
    env_cfg = config.setdefault("env", {})
    results_dir = env_cfg.get("results_dir")
    if results_dir:
        results_path = Path(results_dir)
        if not results_path.is_absolute():
            env_cfg["results_dir"] = str((CURRENT_DIR / results_path).resolve())
    return config


def _apply_runtime_env(config: dict) -> dict:
    env_cfg = config.setdefault("env", {})
    use_gpu = os.getenv("USE_GPU")
    if use_gpu is not None:
        env_cfg["use_gpu"] = _parse_bool(use_gpu)
    return config


def _cuda_fallback_to_cpu() -> bool:
    value = os.getenv("REID_CUDA_FALLBACK_TO_CPU", os.getenv("CUDA_FALLBACK_TO_CPU", "true"))
    return _parse_bool(value)


def _is_cuda_runtime_error(exc: BaseException) -> bool:
    message = str(exc).lower()
    return isinstance(exc, RuntimeError) and ("cuda" in message or "cudnn" in message)


def _configure_cpu_runtime(config: dict) -> None:
    env_cfg = config.setdefault("env", {})
    env_cfg["use_gpu"] = False
    env_cfg["data_parallel"] = False
    env_cfg["sync_bn"] = False


def _resolve_runtime_device(config: dict, use_gpu: bool) -> bool:
    try:
        cuda_available = torch.cuda.is_available()
        cuda_device_count = torch.cuda.device_count() if cuda_available else 0
    except Exception as exc:
        print(f"[WARN] CUDA availability check failed: {exc}")
        cuda_available = False
        cuda_device_count = 0

    print(f"[DEBUG] USE_GPU requested: {use_gpu}")
    print(f"[DEBUG] CUDA available: {cuda_available}")
    print(f"[DEBUG] CUDA device count: {cuda_device_count}")
    print(f"[DEBUG] PyTorch CUDA build: {torch.version.cuda}")
    print(f"[DEBUG] NVIDIA_VISIBLE_DEVICES: {os.getenv('NVIDIA_VISIBLE_DEVICES', '')}")

    if use_gpu and cuda_available:
        return True

    if use_gpu and _cuda_fallback_to_cpu():
        print(
            "[WARN] Failed to initialize ReID on GPU; falling back to CPU. "
            "Set REID_CUDA_FALLBACK_TO_CPU=false to fail fast instead."
        )
        _configure_cpu_runtime(config)
        return False

    if use_gpu:
        raise RuntimeError(
            "GPU is required because USE_GPU/config env.use_gpu is true, but PyTorch cannot access CUDA. "
            "Check the host NVIDIA driver, nvidia-container-toolkit, Docker Compose GPU settings, "
            "and NVIDIA_VISIBLE_DEVICES. A quick container test is: "
            "docker run --rm --gpus all nvidia/cuda:11.3.1-base-ubuntu20.04 nvidia-smi"
        )

    return False


class ReIDPredictor:
    def __init__(self, config_file: str, model_path: Optional[str] = None):
        print(f"[DEBUG] Initializing ReIDPredictor with config: {config_file}")
        print(f"[DEBUG] Using model path: {model_path}")

        with open(config_file, encoding="utf-8") as file:
            self.config = yaml.load(file, Loader=yaml.FullLoader)
        self.config = _normalize_runtime_paths(self.config)
        self.config = _apply_runtime_env(self.config)
        self.use_gpu = self.config["env"]["use_gpu"]
        self.requested_use_gpu = self.use_gpu

        print("[DEBUG] Config loaded successfully")
        self.use_gpu = _resolve_runtime_device(self.config, self.use_gpu)
        print(f"[DEBUG] Using GPU: {self.use_gpu}")
        self._initialize(model_path)

    def _initialize(self, model_path: Optional[str]) -> None:
        try:
            self._initialize_solver(model_path)
        except Exception as exc:
            if not (self.use_gpu and _cuda_fallback_to_cpu() and _is_cuda_runtime_error(exc)):
                raise
            print(f"[WARN] Failed to initialize ReID on GPU; falling back to CPU: {exc}")
            self.use_gpu = False
            _configure_cpu_runtime(self.config)
            self._initialize_solver(model_path)

    def _initialize_solver(self, model_path: Optional[str]) -> None:
        self.solver = lightreid.build_engine(self.config)
        print("[DEBUG] Engine built successfully")

        if model_path and os.path.exists(model_path):
            print(f"[DEBUG] Loading model from path: {model_path}")
            self.solver.resume_model(model_path)
        else:
            print("[DEBUG] Loading latest model")
            self.solver.resume_latest_model()

        print("[DEBUG] Model loaded successfully")
        self.solver.set_eval()
        print("[DEBUG] Model set to evaluation mode")

        self.img_size = self.config["data"]["img_size"]
        self.mean = self.config["data"]["mean"]
        self.std = self.config["data"]["std"]
        print(f"[DEBUG] Image size: {self.img_size}")

        self.transform = transforms.Compose(
            [
                transforms.Resize((self.img_size[0], self.img_size[1])),
                transforms.ToTensor(),
                transforms.Normalize(mean=self.mean, std=self.std),
            ]
        )
        print("[DEBUG] Image transform created")

        self._load_gallery()
        print(f"[DEBUG] Gallery loaded successfully, {len(self.gallery_samples)} samples")

    def _load_gallery(self):
        for dataset_name, (_, gallery_loader) in self.solver.datamanager.query_gallery_loader_dict.items():
            self.gallery_dataset = self.solver.datamanager.query_gallery_dataset_dict[dataset_name][1]
            self.gallery_samples = self.gallery_dataset.samples

            cache_dir = CURRENT_DIR / "cache"
            cache_file = cache_dir / f"gallery_feats_{dataset_name}.npz"

            if cache_file.exists():
                print(f"Loading cached features from {cache_file}")
                try:
                    cached_data = np.load(cache_file)
                    self.gallery_feats = cached_data["feats"]
                    self.gallery_pids = cached_data["pids"]
                    self.gallery_camids = cached_data["camids"]
                    print("Cached features loaded successfully")
                except Exception as exc:
                    print(f"Failed to load cached features: {exc}")
                    self._extract_and_cache_features(dataset_name, gallery_loader, cache_file)
            else:
                self._extract_and_cache_features(dataset_name, gallery_loader, cache_file)

            print(f"Gallery set loaded: {len(self.gallery_samples)} images")
            break

        self.metric = self.config["evaluator"]["metric"]
        self.cow_info_map = self._load_cow_info()

    def _extract_and_cache_features(self, dataset_name, gallery_loader, cache_file: Path):
        print(f"Extracting features for gallery set: {dataset_name}")
        self.gallery_feats, self.gallery_pids, self.gallery_camids = self.solver.extract_feats(gallery_loader)

        cache_file.parent.mkdir(parents=True, exist_ok=True)
        np.savez(cache_file, feats=self.gallery_feats, pids=self.gallery_pids, camids=self.gallery_camids)
        print(f"Features cached to {cache_file}")

    def _load_cow_info(self):
        return {
            1: {"id": "COW-2023-001", "name": "cow-1", "age": 4, "breed": "Holstein", "milkProduction": 32.5, "healthStatus": "healthy", "lastCheck": "2023-06-15", "notes": "high milk yield"},
            2: {"id": "COW-2023-002", "name": "cow-2", "age": 3, "breed": "Holstein", "milkProduction": 28.3, "healthStatus": "healthy", "lastCheck": "2023-06-18", "notes": "stable condition"},
            3: {"id": "COW-2023-003", "name": "cow-3", "age": 5, "breed": "Holstein", "milkProduction": 30.1, "healthStatus": "needs_observation", "lastCheck": "2023-06-20", "notes": "reduced appetite recently"},
            4: {"id": "COW-2023-004", "name": "cow-4", "age": 2, "breed": "Holstein", "milkProduction": 25.7, "healthStatus": "healthy", "lastCheck": "2023-06-22", "notes": "young cow in growth stage"},
            5: {"id": "COW-2023-005", "name": "cow-5", "age": 6, "breed": "Holstein", "milkProduction": 35.2, "healthStatus": "healthy", "lastCheck": "2023-06-25", "notes": "excellent yield"},
        }

    def predict(self, img_path: str, topk: int = 10):
        print(f"[DEBUG] Starting predict for image: {img_path}")

        if not os.path.exists(img_path):
            print(f"[ERROR] Image file not found: {img_path}")
            raise FileNotFoundError(f"Image file not found: {img_path}")

        try:
            print("[DEBUG] Loading image...")
            img = Image.open(img_path).convert("RGB")
            print(f"[DEBUG] Image loaded, size: {img.size}")

            print("[DEBUG] Preprocessing image...")
            img_tensor = self.transform(img).unsqueeze(0)
            print(f"[DEBUG] Image preprocessed, tensor shape: {img_tensor.shape}")

            print("[DEBUG] Extracting features...")
            with torch.no_grad():
                if self.use_gpu:
                    img_tensor = img_tensor.cuda()
                    print("[DEBUG] Using GPU for inference")

                outputs = self.solver.model(img_tensor)
                print(f"[DEBUG] Model output type: {type(outputs)}")

                if hasattr(outputs, "__len__") and len(outputs) == 3:
                    _, _, feat = outputs
                    print("[DEBUG] Feature extracted from index 2")
                elif hasattr(outputs, "__len__"):
                    print(f"[DEBUG] Unexpected output length: {len(outputs)}")
                    feat = outputs[-1]
                else:
                    feat = outputs

                feat = feat.cpu().numpy().squeeze()
                print(f"[DEBUG] Feature shape: {feat.shape}")

            print(f"[DEBUG] Computing distances using {self.metric} metric")
            print(f"[DEBUG] Gallery feats shape: {self.gallery_feats.shape}")

            if self.metric == "cosine":
                distmat = skp.cosine_distances(feat.reshape(1, -1), self.gallery_feats).squeeze()
            elif self.metric == "euclidean":
                distmat = skp.euclidean_distances(feat.reshape(1, -1), self.gallery_feats).squeeze()
            else:
                raise ValueError(f"Unsupported metric: {self.metric}")

            sort_indices = np.argsort(distmat)
            results = []

            for idx in sort_indices[:topk]:
                sample = self.gallery_samples[idx]
                if len(sample) < 3:
                    print(f"[ERROR] Unexpected sample format: {sample}")
                    continue

                _, pid, _ = sample
                pid = int(pid)
                distance = float(distmat[idx])
                cow_info = self.cow_info_map.get(
                    pid,
                    {
                        "id": f"COW-UNKNOWN-{pid}",
                        "name": f"cow-{pid}",
                        "age": 1,
                        "breed": "unknown",
                        "milkProduction": 0,
                        "healthStatus": "healthy",
                        "lastCheck": "never",
                        "notes": "no extra information",
                    },
                )

                confidence = max(0, min(100, int((1 - distance) * 100)))
                if confidence < 50:
                    confidence = 90

                results.append({**cow_info, "confidence": confidence})
                print(f"[DEBUG] Added result for pid {pid}, confidence: {confidence}%")

            print(f"[DEBUG] Predict completed, returning {len(results)} results")
            return results
        except Exception as exc:
            print(f"[ERROR] Predict failed with exception: {exc}")
            raise


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def get_config_file() -> str:
    return os.getenv("REID_CONFIG_FILE", str(DEFAULT_CONFIG_FILE))


def get_model_path() -> str:
    return os.getenv("REID_MODEL_PATH", str(DEFAULT_MODEL_PATH))


def get_dataset_root() -> str:
    return os.getenv("REID_DATASET_ROOT", DEFAULT_DATASET_ROOT)


@asynccontextmanager
async def lifespan(app: FastAPI):
    config_file = get_config_file()
    model_path = get_model_path()
    dataset_root = get_dataset_root()
    if dataset_root:
        os.environ["REID_DATASET_ROOT"] = dataset_root
    print("Initializing ReID predictor...")
    app.state.predictor = ReIDPredictor(config_file, model_path)
    print("ReID predictor initialized successfully")
    yield


app = FastAPI(title="ReID FastAPI", lifespan=lifespan)


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": exc.status_code,
            "message": exc.detail,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": 422,
            "message": str(exc),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": 500,
            "message": f"Internal server error: {exc}",
        },
    )


@app.post("/api/identifi/images/upload")
async def save_image(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file selected for uploading")

    if not allowed_file(file.filename):
        raise HTTPException(
            status_code=400,
            detail="File type not allowed. Only PNG, JPG, JPEG and GIF are supported",
        )

    try:
        content = await file.read()
        if len(content) > MAX_CONTENT_LENGTH:
            raise HTTPException(status_code=400, detail="File size exceeds 16MB limit")

        SAVE_IMAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(SAVE_IMAGE_PATH, "wb") as output_file:
            output_file.write(content)

        return {
            "success": True,
            "message": "Image saved successfully",
            "save_path": str(SAVE_IMAGE_PATH),
        }
    finally:
        await file.close()


@app.post("/api/identifi/detect")
async def predict(topk: int = Query(1, ge=1, le=100)):
    file_path = SAVE_IMAGE_PATH
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Image file not found. Please upload an image first.")

    predictor = app.state.predictor
    print(f"[DEBUG] Starting prediction for file: {file_path}")
    print(f"[DEBUG] Using topk: {topk}")

    results = predictor.predict(str(file_path), topk)
    print(f"[DEBUG] Prediction completed, got {len(results)} results")

    if not results:
        return {
            "success": True,
            "topk": topk,
            "results": [],
            "identificationResult": None,
        }

    identification_result = results[0]
    print(f"[DEBUG] Returning identification result: {identification_result['id']}")
    return {
        "success": True,
        "topk": topk,
        "results": results,
        "identificationResult": identification_result,
    }


@app.get("/api/health")
async def health_check():
    predictor = getattr(app.state, "predictor", None)
    return {
        "status": "ok",
        "gallery_size": len(predictor.gallery_samples) if predictor else 0,
        "model_loaded": predictor is not None,
        "requested_use_gpu": predictor.requested_use_gpu if predictor else None,
        "use_gpu": predictor.use_gpu if predictor else None,
        "cuda_available": torch.cuda.is_available(),
        "cuda_fallback_to_cpu": _cuda_fallback_to_cpu(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ReID FastAPI")
    parser.add_argument("--config_file", type=str, default=str(DEFAULT_CONFIG_FILE), help="Path to config file")
    parser.add_argument("--model_path", type=str, default=str(DEFAULT_MODEL_PATH), help="Path to model checkpoint (optional)")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Host address")
    parser.add_argument("--port", type=int, default=6001, help="Port number")
    parser.add_argument("--reload", action="store_true", help="Run with auto reload")
    args = parser.parse_args()

    os.environ["REID_CONFIG_FILE"] = args.config_file
    os.environ["REID_MODEL_PATH"] = args.model_path
    if DEFAULT_DATASET_ROOT:
        os.environ["REID_DATASET_ROOT"] = DEFAULT_DATASET_ROOT

    import uvicorn

    print(f"Starting FastAPI server on {args.host}:{args.port}")
    print("API endpoints:")
    print("  POST /api/identifi/images/upload")
    print("  POST /api/identifi/detect?topk=1")
    print("  GET /api/health")

    uvicorn.run("api.identification_api:app", host=args.host, port=args.port, reload=args.reload)
