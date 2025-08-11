#!/usr/bin/env python3
"""
Eagle Eye Backend — YOLO + optional MMAction2 + Multi-Feed (CPU-friendly)

Highlights:
- Live Monitor with YOLO detection, optional MMAction2 action recognition, or External provider
- One-click MMAction2 setup: Install, Download Config/Checkpoint, Check
- Multi-Feed: run up to 4 concurrent camera feeds
- Timeline clips: 10s pre + 10s post around alerts (saved under scripts/data/clips)
- Watchlist: CPU-only (Haar + ORB) to flag missing/suspended students
- Analytics counters; simple text view

All expected issues log with [ANTICIPATED].
"""

import os
import sys
import json
import time
import glob
import base64
import subprocess
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone, date
from typing import Dict, List, Tuple, Optional

import cv2
import numpy as np
from ultralytics import YOLO
import gradio as gr
import requests

from sklearn.linear_model import SGDClassifier
from sklearn.preprocessing import StandardScaler


# -------------------- Utilities --------------------

def log_anticipated(msg: str):
    print(f"[ANTICIPATED] {msg}", file=sys.stderr, flush=True)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def today_key() -> str:
    return date.today().isoformat()


# -------------------- Paths and constants --------------------

BASE_DIR = os.path.dirname(__file__)
DATA_DIR = os.path.join(BASE_DIR, "data")
MODELS_DIR = os.path.join(BASE_DIR, "models", "mmaction")
CLIPS_DIR = os.path.join(DATA_DIR, "clips")
WATCHLIST_DIR = os.path.join(DATA_DIR, "watchlist")
TRAIN_DIR = os.path.join(DATA_DIR, "training")
ANALYTICS_FILE = os.path.join(DATA_DIR, "analytics.json")
TMP_DIR = os.path.join(DATA_DIR, "tmp")

for p in [DATA_DIR, MODELS_DIR, CLIPS_DIR, WATCHLIST_DIR, TRAIN_DIR, TMP_DIR]:
    os.makedirs(p, exist_ok=True)

# MMAction2 defaults (TSN baseline)
CFG_URL = "https://raw.githubusercontent.com/open-mmlab/mmaction2/main/configs/recognition/tsn/tsn_r50_video_1x1x8_50e_kinetics400_rgb.py"
CFG_PATH = os.path.join(MODELS_DIR, "tsn_r50_video_1x1x8_50e_kinetics400_rgb.py")
CKPT_URL = "https://download.openmmlab.com/mmaction/v1.0/recognition/tsn/tsn_r50_video_1x1x8_50e_kinetics400_rgb/tsn_r50_video_1x1x8_50e_kinetics400_rgb_20230612-4baf5bdb.pth"
CKPT_PATH = os.path.join(MODELS_DIR, "tsn_r50_video_1x1x8_50e_kinetics400_rgb.pth")

SOURCE_DEFAULT = "0"
CONF_THRES = 0.25
IOU_THRES = 0.45

DET_CHOICES = ["yolov8n.pt", "yolov8s.pt", "yolov10n.pt"]
POSE_CHOICES = ["yolov8n-pose.pt", "yolov8s-pose.pt"]


# -------------------- Data types --------------------

@dataclass
class Alert:
    label: str
    type: str
    conf: float
    camera: str
    at: str
    threat: float
    level: str

    def as_dict(self):
        return {
            "label": self.label,
            "type": self.type,
            "confidence": float(self.conf),
            "camera": self.camera,
            "at": self.at,
            "threat": float(self.threat),
            "level": self.level,
        }


# -------------------- Managers: Clips / Watchlist / Analytics --------------------

class ClipsManager:
    def __init__(self, pre_seconds: int = 10, post_seconds: int = 10, fps_hint: float = 25.0):
        self.pre_s = pre_seconds
        self.post_s = post_seconds
        self.fps_hint = fps_hint
        self.buffer: deque = deque(maxlen=int(self.pre_s * self.fps_hint) + 1)
        self.active_writer = None
        self.post_frames_remaining = 0
        self.fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        self.size = None

    def push(self, frame_bgr: np.ndarray):
        if self.size is None:
            self.size = (frame_bgr.shape[1], frame_bgr.shape[0])
        self.buffer.append((time.time(), frame_bgr.copy()))
        if self.active_writer is not None and self.post_frames_remaining > 0:
            self.active_writer.write(frame_bgr)
            self.post_frames_remaining -= 1
            if self.post_frames_remaining <= 0:
                self._close_writer()

    def trigger(self, label: str, camera: str, fps: float):
        try:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            name = f"{ts}_{label.replace(' ','_')}_{camera.replace(' ','_')}.mp4"
            path = os.path.join(CLIPS_DIR, name)
            writer = cv2.VideoWriter(path, self.fourcc, max(5.0, fps or self.fps_hint), self.size or (960, 540))
            for _, f in list(self.buffer):
                writer.write(f)
            self.active_writer = writer
            self.post_frames_remaining = int((fps or self.fps_hint) * self.post_s)
        except Exception as e:
            log_anticipated(f"Clip trigger failed: {e}")
            self._close_writer()

    def _close_writer(self):
        if self.active_writer is not None:
            self.active_writer.release()
        self.active_writer = None
        self.post_frames_remaining = 0

    @staticmethod
    def list_clips() -> List[str]:
        files = sorted(glob.glob(os.path.join(CLIPS_DIR, "*.mp4")), reverse=True)
        return [os.path.basename(f) for f in files]


class WatchlistManager:
    def __init__(self):
        self.cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        self.orb = cv2.ORB_create(nfeatures=1000)
        self.bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)

    def add_face(self, name: str, img_bgr: np.ndarray) -> str:
        dest = os.path.join(WATCHLIST_DIR, name.replace(" ", "_"))
        os.makedirs(dest, exist_ok=True)
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        faces = self.cascade.detectMultiScale(gray, 1.2, 4)
        if len(faces) == 0:
            return "[ANTICIPATED] No face detected."
        x, y, w, h = faces[0]
        face = cv2.resize(gray[y:y + h, x:x + w], (160, 160))
        kp, des = self.orb.detectAndCompute(face, None)
        if des is None:
            return "[ANTICIPATED] Could not compute descriptor."
        npy = os.path.join(dest, f"{int(time.time())}.npy")
        np.save(npy, des)
        return f"Added {name} ({npy})"

    def match(self, frame_bgr: np.ndarray, thresh: int = 30) -> Optional[str]:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        faces = self.cascade.detectMultiScale(gray, 1.2, 4)
        for (x, y, w, h) in faces:
            face = cv2.resize(gray[y:y + h, x:x + w], (160, 160))
            kp, des = self.orb.detectAndCompute(face, None)
            if des is None or len(des) < 8:
                continue
            for person in os.listdir(WATCHLIST_DIR):
                d = os.path.join(WATCHLIST_DIR, person)
                if not os.path.isdir(d):
                    continue
                for npy in glob.glob(os.path.join(d, "*.npy")):
                    try:
                        db = np.load(npy)
                        matches = self.bf.knnMatch(des, db, k=2)
                        good = 0
                        for m, n in matches:
                            if m.distance < 0.75 * n.distance:
                                good += 1
                        if good >= thresh:
                            return person
                    except Exception:
                        continue
        return None


class Analytics:
    def __init__(self):
        self.path = ANALYTICS_FILE
        self.data = self._load()

    def _load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, "r") as f:
                    return json.load(f)
            except Exception as e:
                log_anticipated(f"Analytics parse error: {e}")
        return {"counts": {}, "by_hour": {}, "by_camera": {}}

    def _save(self):
        with open(self.path, "w") as f:
            json.dump(self.data, f, indent=2)

    def log(self, a: Alert):
        day = a.at[:10]
        hour = a.at[11:13]
        self.data["counts"].setdefault(day, {})
        self.data["counts"][day][a.type] = self.data["counts"][day].get(a.type, 0) + 1
        self.data["by_hour"].setdefault(hour, {})
        self.data["by_hour"][hour][a.type] = self.data["by_hour"][hour].get(a.type, 0) + 1
        self.data["by_camera"].setdefault(a.camera, {})
        self.data["by_camera"][a.camera][a.type] = self.data["by_camera"][a.camera].get(a.type, 0) + 1
        self._save()

    def summary_today(self) -> Dict[str, int]:
        return self.data.get("counts", {}).get(today_key(), {})


# -------------------- Online Learner --------------------

class OnlineLearner:
    def __init__(self):
        self.classes = np.array(["normal", "fighting", "sleeping", "trespassing", "loitering", "distress", "tampering", "watchlist"])
        self.scaler = StandardScaler()
        self.clf = SGDClassifier(loss="log_loss", random_state=42, max_iter=1, warm_start=True)
        self.trained = False
        self._n = 0

    def features(self, boxes_full, kpts_all, trespass, fps, distress_s, loiter_s, tamper_s):
        persons = [b for b in boxes_full if int(b[5]) == 0]
        n = len(persons)
        dist = 9999.0
        if n >= 2:
            p1, p2 = persons[0], persons[1]
            cx1, cy1 = (p1[0] + p1[2]) / 2, (p1[1] + p1[3]) / 2
            cx2, cy2 = (p2[0] + p2[2]) / 2, (p2[1] + p2[3]) / 2
            dist = float(np.hypot(cx1 - cx2, cy1 - cy2))
        sleepy = 0
        for k in kpts_all:
            if k.shape[0] >= 7:
                nose, ls, rs = k[0], k[5], k[6]
                if nose[2] > 0.3 and ls[2] > 0.3 and rs[2] > 0.3 and nose[1] > ((ls[1] + rs[1]) / 2) + 12:
                    sleepy = 1
                    break
        avg = float(np.mean([b[4] for b in persons])) if persons else 0.0
        return np.array([n, dist, sleepy, float(trespass), avg, fps, distress_s, loiter_s, tamper_s], dtype=np.float32)

    def partial(self, X, y):
        X2 = X.reshape(1, -1)
        y2 = np.array([y])
        if not self.trained:
            self.scaler.partial_fit(X2)
            Xs = self.scaler.transform(X2)
            self.clf.partial_fit(Xs, y2, classes=self.classes)
            self.trained = True
        else:
            self.scaler.partial_fit(X2)
            Xs = self.scaler.transform(X2)
            self.clf.partial_fit(Xs, y2)
        self._n += 1

    def predict(self, X):
        if not self.trained:
            return "normal", 0.0
        Xs = self.scaler.transform(X.reshape(1, -1))
        probs = self.clf.predict_proba(Xs)[0]
        i = int(np.argmax(probs))
        return str(self.classes[i]), float(probs[i])

    @property
    def ready(self):
        return self.trained and self._n >= 10


# -------------------- Heuristics and scoring --------------------

def threat_from_flags(fighting, trespass, sleeping, distress, loitering, tampering, mode):
    weights = {
        "morning": {"fighting": 1, "trespassing": 1, "sleeping": 1.2, "distress": 1, "loitering": 0.8, "tampering": 1},
        "break": {"fighting": 1.2, "trespassing": 1, "sleeping": 0.5, "distress": 1, "loitering": 1.2, "tampering": 1},
        "evening": {"fighting": 1.2, "trespassing": 1.3, "sleeping": 0.6, "distress": 1, "loitering": 0.7, "tampering": 1.2},
    }.get(mode, {"fighting": 1, "trespassing": 1, "sleeping": 1, "distress": 1, "loitering": 1, "tampering": 1})
    base = []
    if fighting:
        base.append(95 * weights["fighting"])
    if trespass:
        base.append(82 * weights["trespassing"])
    if distress:
        base.append(78 * weights["distress"])
    if loitering:
        base.append(55 * weights["loitering"])
    if sleeping:
        base.append(50 * weights["sleeping"])
    if tampering:
        base.append(88 * weights["tampering"])
    return max(base) if base else 10.0


def level_from_threat(s):
    if s >= 67:
        return "danger"
    if s >= 33:
        return "caution"
    return "normal"


def current_mode_by_time():
    h = datetime.now().hour
    if 6 <= h < 11:
        return "morning"
    if 11 <= h < 16:
        return "break"
    return "evening"


# -------------------- MMAction2 (optional) --------------------

try:
    from mmaction.apis import init_recognizer, inference_recognizer  # type: ignore
    MMACTION_AVAILABLE = True
except Exception:
    MMACTION_AVAILABLE = False


class MMActionAgent:
    def __init__(self, config_path: str, checkpoint_path: str, device: str = "cpu"):
        if not MMACTION_AVAILABLE:
            raise RuntimeError("MMAction2 not installed.")
        self.model = init_recognizer(config_path, checkpoint_path, device=device)
        self.window_sec = 2.0
        self.fps = 12.0
        self.window_frames = int(self.window_sec * self.fps)
        self.buffer: deque = deque(maxlen=self.window_frames)
        self.last_infer = 0.0
        self.cooldown = 1.5
        self.map = {
            "fight": "fighting",
            "punch": "fighting",
            "kick": "fighting",
            "push": "fighting",
            "fall_down": "distress",
        }

    def push(self, frame_bgr: np.ndarray):
        self.buffer.append(frame_bgr.copy())

    def maybe_infer(self) -> Optional[Tuple[str, float]]:
        now = time.time()
        if len(self.buffer) < max(8, int(0.8 * self.window_frames)):
            return None
        if now - self.last_infer < self.cooldown:
            return None
        self.last_infer = now
        tmp = os.path.join(TMP_DIR, f"mma_{int(now)}.mp4")
        try:
            frames = list(self.buffer)
            h, w = frames[0].shape[:2]
            writer = cv2.VideoWriter(tmp, cv2.VideoWriter_fourcc(*"mp4v"), self.fps, (w, h))
            idxs = np.linspace(0, len(frames) - 1, num=min(self.window_frames, len(frames))).astype(int)
            for i in idxs:
                writer.write(frames[i])
            writer.release()
            res = inference_recognizer(self.model, tmp)
            if isinstance(res, list) and res:
                label, score = res[0]
            else:
                try:
                    scores = res.pred_scores.tolist()
                    score = float(max(scores))
                    label = "unknown"
                except Exception:
                    label, score = "unknown", 0.0
            return self.map.get(str(label).lower(), "unknown"), float(score)
        except Exception as e:
            log_anticipated(f"MMAction2 inference error: {e}")
            return None
        finally:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except Exception:
                pass


# -------------------- MMAction2 setup helpers (Install/Download/Check) --------------------

def _run(cmd: List[str]) -> Tuple[bool, str]:
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=True)
        return True, proc.stdout
    except subprocess.CalledProcessError as e:
        return False, e.stdout or str(e)


def install_mmaction(cpu: bool = True) -> str:
    steps = [
        [sys.executable, "-m", "pip", "install", "--upgrade", "pip", "wheel", "setuptools"],
        [sys.executable, "-m", "pip", "install", "-U", "openmim"],
        [sys.executable, "-m", "mim", "install", "mmengine>=0.10.0"],
        [sys.executable, "-m", "mim", "install", "mmcv>=2.0.0"],
        [sys.executable, "-m", "pip", "install", "mmaction2", "decord", "av"],
    ]
    log = []
    for cmd in steps:
        ok, out = _run(cmd)
        log.append(f"$ {' '.join(cmd)}\n{out}")
        if not ok:
            log.append("[ANTICIPATED] A step failed. You can re-run this or install manually following MMAction2 docs.")
            break
    return "\n".join(log)


def download_cfg() -> str:
    try:
        r = requests.get(CFG_URL, timeout=60)
        r.raise_for_status()
        with open(CFG_PATH, "wb") as f:
            f.write(r.content)
        return f"Downloaded config:\n{CFG_PATH}"
    except Exception as e:
        return f"[ANTICIPATED] Config download failed: {e}"


def download_ckpt() -> str:
    try:
        with requests.get(CKPT_URL, stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(CKPT_PATH, "wb") as f:
                for chunk in r.iter_content(1024 * 1024):
                    if chunk:
                        f.write(chunk)
        return f"Downloaded checkpoint:\n{CKPT_PATH}"
    except Exception as e:
        return f"[ANTICIPATED] Checkpoint download failed: {e}\nURL:\n{CKPT_URL}"


def check_mmaction(config_path: str, ckpt_path: str) -> str:
    try:
        from mmaction.apis import init_recognizer  # type: ignore
    except Exception as e:
        return f"[ANTICIPATED] Import failed. Run Install MMAction2.\n{e}"
    cfg = config_path or CFG_PATH
    ckpt = ckpt_path or CKPT_PATH
    if not os.path.isfile(cfg):
        return f"[ANTICIPATED] Config not found: {cfg}"
    if not os.path.isfile(ckpt):
        return f"[ANTICIPATED] Checkpoint not found: {ckpt}"
    try:
        _ = init_recognizer(cfg, ckpt, device="cpu")
        return "MMAction2 OK: model initialized on CPU."
    except Exception as e:
        return f"[ANTICIPATED] Model init failed: {e}"

import subprocess as _subprocess

def auto_setup(mode: str, torch_minor_sel: str):
  """
  Runs scripts/setup_mmaction.py with CPU/CUDA and streams stdout to the UI.
  Returns:
    - setup_md (Markdown log as it grows)
    - mm_cfg (Textbox update)
    - mm_ckpt (Textbox update)
  """
  script_path = os.path.join(BASE_DIR, "setup_mmaction.py")
  args = [sys.executable, script_path, "--torch", torch_minor_sel]
  if mode == "cuda":
    args.append("--cuda")
  else:
    args.append("--cpu")

  log = ""
  try:
    proc = _subprocess.Popen(args, stdout=_subprocess.PIPE, stderr=_subprocess.STDOUT, text=True, bufsize=1)
    # Stream lines as they arrive
    while True:
      line = proc.stdout.readline() if proc.stdout else ""
      if not line and proc.poll() is not None:
        break
      if line:
        log += line
        # Stream the log as Markdown, don't update paths yet
        yield f"\`\`\`\n{log}\n\`\`\`", gr.update(), gr.update()
  except Exception as e:
    log_msg = f"{log}\n[ANTICIPATED] Auto-setup failed to start: {e}"
    yield f"\`\`\`\n{log_msg}\n\`\`\`", gr.update(), gr.update()
    return

  # After process ends, try to fill discovered paths
  cfg = CFG_PATH if os.path.isfile(CFG_PATH) else ""
  ckpt = CKPT_PATH if os.path.isfile(CKPT_PATH) else ""
  log_done = f"{log}\n\n== Auto-setup complete ==\nConfig: {cfg or '(not found)'}\nCheckpoint: {ckpt or '(not found)'}\n"
  yield f"\`\`\`\n{log_done}\n\`\`\`", gr.update(value=cfg), gr.update(value=ckpt)


# -------------------- Engine (per-camera) --------------------

class Engine:
    def __init__(self, camera_label: str, source: str):
        self.camera_label = camera_label
        self.source = source
        self.det = DET_CHOICES[0]
        self.pose = POSE_CHOICES[0]
        self.model_det = None
        self.model_pose = None
        self.running = False
        self.cap = None
        self.fps = 0.0
        self.t_last = time.time()
        self.alerts: List[Dict] = []

        self.learner = OnlineLearner()
        self.clips = ClipsManager()
        self.analytics = Analytics()
        self.watch = WatchlistManager()
        self.watch_thresh = 30

        self.backend = "heuristics"  # "heuristics" | "mmaction2" | "external"
        self.mm_agent: Optional[MMActionAgent] = None
        self.ext_provider = "openai"
        self.ext_endpoint = "http://127.0.0.1:3000/api/vision/analyze"
        self.ext_model = ""
        self._ext_last = 0.0
        self._ext_cd = 1.0

    def load_models(self, det: str, pose: str):
        self.det, self.pose = det, pose
        try:
            self.model_det = YOLO(det)
        except Exception as e:
            log_anticipated(f"Load det failed {det}. Using {DET_CHOICES[0]}: {e}")
            self.model_det = YOLO(DET_CHOICES[0])
            self.det = DET_CHOICES[0]
        try:
            self.model_pose = YOLO(pose)
        except Exception as e:
            log_anticipated(f"Load pose failed {pose}. Using {POSE_CHOICES[0]}: {e}")
            self.model_pose = YOLO(POSE_CHOICES[0])
            self.pose = POSE_CHOICES[0]

    def ensure_mmaction_defaults(self) -> Tuple[str, str]:
        cfg = CFG_PATH if os.path.isfile(CFG_PATH) else ""
        ckpt = CKPT_PATH if os.path.isfile(CKPT_PATH) else ""
        return cfg, ckpt

    def init_mmaction(self, cfg: str, ckpt: str) -> str:
        if not MMACTION_AVAILABLE:
            return "[ANTICIPATED] MMAction2 not installed. Use Install MMAction2."
        try:
            self.mm_agent = MMActionAgent(cfg, ckpt, device="cpu")
            return "MMAction2 initialized (CPU)."
        except Exception as e:
            self.mm_agent = None
            return f"[ANTICIPATED] MMAction2 init failed: {e}"

    def start(self):
        src = int(self.source) if str(self.source).isdigit() else self.source
        self.cap = cv2.VideoCapture(src)
        if not self.cap or not self.cap.isOpened():
            log_anticipated(f"Camera '{self.camera_label}' source '{self.source}' could not be opened.")
            self.running = False
            return
        self.running = True

    def stop(self):
        self.running = False
        if self.cap:
            self.cap.release()
            self.cap = None

    def _external_analyze(self, frame_rgb: np.ndarray):
        now = time.time()
        if now - self._ext_last < self._ext_cd:
            return None
        self._ext_last = now
        try:
            ok, buf = cv2.imencode(".jpg", cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR))
            if not ok:
                return None
            payload = {
                "imageBase64": base64.b64encode(buf.tobytes()).decode("ascii"),
                "provider": self.ext_provider,
                "model": self.ext_model or None,
                "context": {"camera": self.camera_label},
            }
            r = requests.post(self.ext_endpoint, json=payload, timeout=8)
            if r.status_code == 200:
                j = r.json()
                return str(j.get("type", "unknown")), float(j.get("confidence", 0.5))
            else:
                log_anticipated(f"External analyze failed: {r.status_code} {r.text[:120]}")
                return None
        except Exception as e:
            log_anticipated(f"External analyze error: {e}")
            return None

    def step(self, frame_bgr: np.ndarray):
        now = time.time()
        dt = now - self.t_last
        self.t_last = now
        if dt > 0:
            self.fps = 0.9 * self.fps + 0.1 * (1.0 / dt)
        self.clips.push(frame_bgr)

        det_res = self.model_det.predict(frame_bgr, conf=CONF_THRES, iou=IOU_THRES, verbose=False)[0]
        boxes = det_res.boxes.xyxy.cpu().numpy() if det_res.boxes is not None else np.zeros((0, 4))
        confs = det_res.boxes.conf.cpu().numpy() if det_res.boxes is not None else np.zeros((0,))
        clss = det_res.boxes.cls.cpu().numpy() if det_res.boxes is not None else np.zeros((0,))
        boxes_full = np.hstack([boxes, confs.reshape(-1, 1), clss.reshape(-1, 1)]) if boxes.shape[0] else np.zeros((0, 6))

        # Pose for sleeping heuristic
        kpts_all = []
        sleeping = False
        if boxes_full.shape[0] > 0:
            pose_res = self.model_pose.predict(frame_bgr, conf=CONF_THRES, iou=IOU_THRES, verbose=False)[0]
            if hasattr(pose_res, "keypoints") and pose_res.keypoints is not None:
                k = pose_res.keypoints.data.cpu().numpy()
                kpts_all = k
                for kp in k:
                    if kp.shape[0] >= 7:
                        nose, ls, rs = kp[0], kp[5], kp[6]
                        if nose[2] > 0.3 and ls[2] > 0.3 and rs[2] > 0.3 and nose[1] > ((ls[1] + rs[1]) / 2) + 12:
                            sleeping = True
                            break

        # Heuristic fighting
        persons = [b for b in boxes_full if int(b[5]) == 0]
        fighting_h = False
        if len(persons) >= 2:
            p1, p2 = persons[0], persons[1]
            cx1, cy1 = (p1[0] + p1[2]) / 2, (p1[1] + p1[3]) / 2
            cx2, cy2 = (p2[0] + p2[2]) / 2, (p2[1] + p2[3]) / 2
            fighting_h = np.hypot(cx1 - cx2, cy1 - cy2) < 120

        distress = False  # simplified
        loiter = False
        tamper = False
        trespass = False  # ROI not wired in this version

        # Backends
        alert_type = None
        mm_conf = 0.0
        ext_conf = 0.0

        if self.backend == "mmaction2" and self.mm_agent is not None:
            self.mm_agent.push(frame_bgr)
            out = self.mm_agent.maybe_infer()
            if out:
                alert_type, mm_conf = out

        if self.backend == "external":
            out = self._external_analyze(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
            if out:
                alert_type, ext_conf = out

        if not alert_type:
            if fighting_h:
                alert_type = "fighting"
            elif sleeping:
                alert_type = "sleeping"

        # Watchlist
        try:
            match = self.watch.match(frame_bgr, thresh=self.watch_thresh)
            if match:
                alert_type = "watchlist"
        except Exception as e:
            log_anticipated(f"Watchlist error: {e}")

        # Threat + alert
        mode = current_mode_by_time()
        threat = threat_from_flags(
            fighting=(alert_type == "fighting" or fighting_h),
            trespass=trespass,
            sleeping=(alert_type == "sleeping"),
            distress=(alert_type == "distress"),
            loitering=loiter,
            tampering=tamper,
            mode=mode,
        )

        alert = None
        if alert_type:
            label_map = {
                "fighting": "🚨 Fighting detected",
                "sleeping": "😴 Sleeping detected",
                "trespassing": "🚧 Trespassing detected",
                "loitering": "⏳ Loitering detected",
                "distress": "🆘 Distress detected",
                "tampering": "🛑 Camera tampering",
                "watchlist": "🧑‍🎓 Watchlist match",
            }
            conf = max(0.75, mm_conf, ext_conf)
            alert = Alert(label_map.get(alert_type, alert_type), alert_type, conf, self.camera_label, now_iso(), threat, level_from_threat(threat))
            self.alerts.append(alert.as_dict())
            self.alerts[:] = self.alerts[-300:]
            self.analytics.log(alert)
            try:
                self.clips.trigger(alert.type, self.camera_label, self.fps or 25.0)
            except Exception as e:
                log_anticipated(f"Clip trigger error: {e}")

        # Overlay
        overlay = frame_bgr.copy()
        for b in boxes_full:
            x1, y1, x2, y2, c, cls = b
            color = (0, 255, 255) if int(cls) == 0 else (50, 150, 255)
            cv2.rectangle(overlay, (int(x1), int(y1)), (int(x2), int(y2)), color, 2)
            cv2.putText(overlay, f"{int(cls)} {float(c):.2f}", (int(x1), int(y1) - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)

        banner = f"{self.camera_label} • Det: {self.det} • Pose: {self.pose} • Backend: {self.backend} • FPS: {self.fps:.1f}"
        if alert:
            bar = (0, 0, 255) if alert.level == "danger" else (0, 215, 255) if alert.level == "caution" else (0, 200, 0)
            banner = f"{alert.label} • Threat: {int(round(alert.threat))}%"
        else:
            bar = (34, 211, 238)
        H, W = overlay.shape[:2]
        cv2.rectangle(overlay, (0, 0), (W, 38), bar, -1)
        cv2.putText(overlay, banner, (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (255, 255, 255), 2, cv2.LINE_AA)
        return overlay


# -------------------- Engines (multi-feed) --------------------

engines: Dict[str, Engine] = {}
camera_profiles: Dict[str, str] = {"Camera 1": "0"}


def get_engine(label: str) -> Engine:
    if label not in engines:
        src = camera_profiles.get(label, SOURCE_DEFAULT)
        engines[label] = Engine(label, src)
    return engines[label]


def stop_engine(label: str):
    e = engines.get(label)
    if e:
        e.stop()


def aggregate_alerts(limit=50) -> List[Dict]:
    all_al = []
    for e in engines.values():
        all_al.extend(e.alerts[-limit:])
    all_al.sort(key=lambda a: a.get("at", ""), reverse=True)
    return all_al[:limit]


# -------------------- Gradio UI --------------------

with gr.Blocks(title="Eagle Eye – Smart CCTV (CPU) • Neon") as demo:
    gr.Markdown("# Eagle Eye — YOLO + MMAction2 + Multi-Feed")

    with gr.Tabs():
        with gr.Tab("Monitor"):
            with gr.Row():
                profiles_txt = gr.Textbox(value=json.dumps({"Camera 1": "0"}, indent=2), label="Camera Profiles (JSON)")
                profile_status = gr.Markdown()
                load_profiles = gr.Button("Load Profiles")

                active = gr.Dropdown(
                    choices=list(camera_profiles.keys()),
                    value=(list(camera_profiles.keys())[0] if camera_profiles else None),
                    label="Active Camera",
                )

                def _apply_profiles_and_update(txt: str):
                    global camera_profiles
                    try:
                        m = json.loads(txt)
                        if not isinstance(m, dict):
                            return "[ANTICIPATED] Provide a JSON object of {label: source}.", gr.update()
                        camera_profiles = m
                        first = next(iter(m.keys()), None)
                        return f"Loaded {len(m)} profiles.", gr.update(choices=list(m.keys()), value=first)
                    except Exception as e:
                        return f"[ANTICIPATED] Invalid JSON: {e}", gr.update()

                load_profiles.click(fn=_apply_profiles_and_update, inputs=profiles_txt, outputs=[profile_status, active])

            with gr.Row():
                det = gr.Dropdown(DET_CHOICES, value=DET_CHOICES[0], label="Detection Model")
                pose = gr.Dropdown(POSE_CHOICES, value=POSE_CHOICES[0], label="Pose Model")
                backend = gr.Radio(choices=["heuristics", "mmaction2", "external"], value="heuristics", label="Behavior Backend")

            with gr.Accordion("MMAction2 Setup (one-click)", open=False):
                cpu_gpu = gr.Radio(choices=["cpu", "cuda"], value="cpu", label="Install Target")
                install_btn = gr.Button("Install MMAction2")
                cfg_btn = gr.Button("Download Config (TSN)")
                ckpt_btn = gr.Button("Download Checkpoint (TSN, large)")
                check_btn = gr.Button("Check MMAction2")
                setup_md = gr.Markdown()
                mm_cfg = gr.Textbox(value=CFG_PATH if os.path.isfile(CFG_PATH) else "", label="MMAction2 Config Path")
                mm_ckpt = gr.Textbox(value=CKPT_PATH if os.path.isfile(CKPT_PATH) else "", label="MMAction2 Checkpoint Path")
                torch_minor = gr.Dropdown(choices=["2.2","2.1","2.0"], value="2.2", label="Torch minor (CPU wheels)")
                auto_btn = gr.Button("Auto Setup (Full, streams log)")

                def do_install(mode: str):
                    return install_mmaction(cpu=(mode == "cpu"))

                install_btn.click(fn=do_install, inputs=cpu_gpu, outputs=setup_md)

                def dl_cfg():
                    msg = download_cfg()
                    path = CFG_PATH if os.path.isfile(CFG_PATH) else ""
                    return msg, gr.update(value=path)

                cfg_btn.click(fn=dl_cfg, inputs=None, outputs=[setup_md, mm_cfg])

                def dl_ckpt():
                    msg = download_ckpt()
                    path = CKPT_PATH if os.path.isfile(CKPT_PATH) else ""
                    return msg, gr.update(value=path)

                ckpt_btn.click(fn=dl_ckpt, inputs=None, outputs=[setup_md, mm_ckpt])

                def do_check(cfg_path: str, ckpt_path: str):
                    return check_mmaction(cfg_path or CFG_PATH, ckpt_path or CKPT_PATH)

                check_btn.click(fn=do_check, inputs=[mm_cfg, mm_ckpt], outputs=setup_md)

                auto_btn.click(
                  fn=auto_setup,
                  inputs=[cpu_gpu, torch_minor],
                  outputs=[setup_md, mm_cfg, mm_ckpt]
                )

            with gr.Row(visible=False) as ext_row:
                provider = gr.Dropdown(choices=["openai", "gemini"], value="openai", label="External Provider")
                endpoint = gr.Textbox(value="http://127.0.0.1:3000/api/vision/analyze", label="External Endpoint")
                ext_model = gr.Textbox(value="", label="External Model (optional)")

            def toggle_rows(b: str):
                return gr.update(visible=(b == "external"))

            backend.change(toggle_rows, inputs=backend, outputs=ext_row)

            start = gr.Button("Start")
            stop = gr.Button("Stop")
            video = gr.Image(label="Live Feed", streaming=True, height=540)
            alerts = gr.Dataframe(headers=["label", "type", "confidence", "camera", "at", "threat", "level"], interactive=False, row_count=10)
            refresh = gr.Button("Refresh Alerts")

            def run_single(cam_label, detm, posem, bkd, cfg_path, ckpt_path, prov, endp, mdl):
                e = get_engine(cam_label)
                e.source = camera_profiles.get(cam_label, SOURCE_DEFAULT)
                e.load_models(detm, posem)
                e.backend = bkd
                if bkd == "mmaction2":
                    cfg0, ckpt0 = e.ensure_mmaction_defaults()
                    cfg_use = cfg_path or cfg0
                    ckpt_use = ckpt_path or ckpt0
                    msg = e.init_mmaction(cfg_use, ckpt_use)
                    log_anticipated(msg)
                elif bkd == "external":
                    e.ext_provider = prov
                    e.ext_endpoint = endp or e.ext_endpoint
                    e.ext_model = mdl or ""
                e.stop()
                e.start()
                if not e.cap or not e.cap.isOpened():
                    log_anticipated("Camera could not be opened.")
                    return
                warned = False
                try:
                    while e.running and e.cap and e.cap.isOpened():
                        ok, frame = e.cap.read()
                        if not ok:
                            if not warned:
                                log_anticipated(f"Failed to read frame from {cam_label}. Retrying...")
                                warned = True
                            time.sleep(0.05)
                            continue
                        warned = False
                        frame = cv2.resize(frame, (960, 540))
                        out = e.step(frame)
                        yield cv2.cvtColor(out, cv2.COLOR_BGR2RGB)
                finally:
                    e.stop()

            start.click(
                fn=run_single,
                inputs=[active, det, pose, backend, mm_cfg, mm_ckpt, provider, endpoint, ext_model],
                outputs=video,
            )
            stop.click(lambda lbl: stop_engine(lbl), inputs=active, outputs=None)
            refresh.click(lambda: aggregate_alerts(50), None, alerts)
            if hasattr(gr, "Timer"):
                gr.Timer(2.0, active=True).tick(lambda: aggregate_alerts(50), outputs=alerts)

        with gr.Tab("Multi-Feed"):
            gr.Markdown("Start up to four concurrent feeds. Use Monitor to set backend/models, then Start All.")
            cams = list(camera_profiles.keys())
            camA = gr.Dropdown(choices=cams, value=(cams[0] if cams else None), label="Feed A Camera")
            camB = gr.Dropdown(choices=cams, value=None, label="Feed B Camera")
            camC = gr.Dropdown(choices=cams, value=None, label="Feed C Camera")
            camD = gr.Dropdown(choices=cams, value=None, label="Feed D Camera")

            start_all = gr.Button("Start All")
            stop_all = gr.Button("Stop All")
            vidA = gr.Image(label="Feed A", streaming=True, height=260)
            vidB = gr.Image(label="Feed B", streaming=True, height=260)
            vidC = gr.Image(label="Feed C", streaming=True, height=260)
            vidD = gr.Image(label="Feed D", streaming=True, height=260)

            def start_feed(lbl, detm, posem, bkd, cfg_path, ckpt_path):
                if not lbl:
                    return gr.update()
                return run_single(lbl, detm, posem, bkd, cfg_path, ckpt_path, "openai", "http://127.0.0.1:3000/api/vision/analyze", "")

            start_all.click(start_feed, inputs=[camA, det, pose, backend, mm_cfg, mm_ckpt], outputs=vidA)
            start_all.click(start_feed, inputs=[camB, det, pose, backend, mm_cfg, mm_ckpt], outputs=vidB)
            start_all.click(start_feed, inputs=[camC, det, pose, backend, mm_cfg, mm_ckpt], outputs=vidC)
            start_all.click(start_feed, inputs=[camD, det, pose, backend, mm_cfg, mm_ckpt], outputs=vidD)

            def stop_all_fn(a, b, c, d):
                for lbl in [a, b, c, d]:
                    if lbl:
                        stop_engine(lbl)

            stop_all.click(stop_all_fn, inputs=[camA, camB, camC, camD], outputs=None)

        with gr.Tab("Clips"):
            clips_list = gr.Dropdown(choices=[], label="Saved Clips")
            clip_video = gr.Video(label="Playback", interactive=False)
            reload_clips = gr.Button("Reload Clips")
            load_selected = gr.Button("Load Selected Clip")

            reload_clips.click(fn=ClipsManager.list_clips, inputs=None, outputs=clips_list)

            def load_clip(filename: str):
                if not filename:
                    return "[ANTICIPATED] Select a clip."
                path = os.path.join(CLIPS_DIR, filename)
                if not os.path.exists(path):
                    return "[ANTICIPATED] Clip not found."
                return path

            load_selected.click(fn=load_clip, inputs=clips_list, outputs=clip_video)

        with gr.Tab("Watchlist"):
            nm = gr.Textbox(label="Student Name")
            img = gr.Image(type="numpy", label="Upload ID Photo")
            add = gr.Button("Add to Watchlist")
            status = gr.Markdown()

            def add_watch(n, i):
                if i is None or not str(n).strip():
                    return "[ANTICIPATED] Provide name and image."
                eng = get_engine(next(iter(camera_profiles.keys())))
                return eng.watch.add_face(str(n), cv2.cvtColor(i, cv2.COLOR_RGB2BGR))

            add.click(fn=add_watch, inputs=[nm, img], outputs=status)

        with gr.Tab("Analytics"):
            out = gr.Markdown()

            def analytics_text():
                try:
                    with open(ANALYTICS_FILE, "r") as f:
                        data = json.load(f)
                    return f"Counts today: {data.get('counts', {}).get(today_key(), {})}\nBy hour: {data.get('by_hour', {})}"
                except Exception as e:
                    return f"[ANTICIPATED] No analytics yet: {e}"

            if hasattr(gr, "Timer"):
                gr.Timer(10.0, active=True).tick(fn=analytics_text, outputs=out)
            else:
                out.value = analytics_text()


if __name__ == "__main__":
    try:
        demo.queue().launch(server_name="127.0.0.1", server_port=7860, share=False, inbrowser=False, show_api=False)
    except Exception as e:
        log_anticipated(f"Failed to launch Gradio app. Error: {e}")
