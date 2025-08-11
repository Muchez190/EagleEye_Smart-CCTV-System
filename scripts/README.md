# Eagle Eye Backend (CPU-only)

This is the offline Python engine that powers detection and alerts. It uses YOLOv8 for object and pose, and simple heuristics for actions (sleeping, fighting, trespassing).

Quick start:
1) Python 3.10+
2) Create venv and install deps:
   python -m venv .venv && source .venv/bin/activate   # Windows: .venv\\Scripts\\activate
   pip install --upgrade pip
   pip install -r scripts/requirements.txt
3) Run:
   python scripts/eagle_eye_backend.py
4) Open http://127.0.0.1:7860
5) In the web dashboard, set backend URL to http://127.0.0.1:7860 and click "Check connection".

Notes:
- Source: set SOURCE in the script to 0 (webcam) or an RTSP URL.
- Add a restricted ROI rectangle to detect trespassing (see RESTRICTED_ROI in the script).
- Everything runs on CPU and offline. No cloud dependencies.
