#!/usr/bin/env python3
"""
Fast MMAction2 setup for CPU (avoids building mmcv from source)

What this does:
- Ensures a CPU-only PyTorch (default 2.2.2) so we can use prebuilt OpenMMLab wheels
- Installs mmengine
- Installs mmcv from the correct "cpu/torch{X.Y}" index (no source build)
- Falls back to mmcv-lite if full mmcv wheel is unavailable
- Installs mmaction2, decord, av
- Optionally downloads a TSN config and checkpoint

Usage:
  python scripts/setup_mmaction.py --cpu              # default, installs torch 2.2.2 CPU
  python scripts/setup_mmaction.py --cpu --torch 2.1  # pick a specific torch minor (2.1 installs 2.1.2 CPU)
  python scripts/setup_mmaction.py --cuda --torch 2.2 --cuda-tag cu121   # advanced, if you have matching CUDA torch
  python scripts/setup_mmaction.py --skip-download    # skip config/ckpt download
"""

import argparse
import os
import subprocess
import sys
import requests
from typing import Optional

BASE = os.path.dirname(__file__)
MODELS_DIR = os.path.join(BASE, "models", "mmaction")
os.makedirs(MODELS_DIR, exist_ok=True)

CFG_URL = "https://raw.githubusercontent.com/open-mmlab/mmaction2/main/configs/recognition/tsn/tsn_r50_video_1x1x8_50e_kinetics400_rgb.py"
CFG_PATH = os.path.join(MODELS_DIR, "tsn_r50_video_1x1x8_50e_kinetics400_rgb.py")
CKPT_URL = "https://download.openmmlab.com/mmaction/v1.0/recognition/tsn/tsn_r50_video_1x1x8_50e_kinetics400_rgb/tsn_r50_video_1x1x8_50e_kinetics400_rgb_20230612-4baf5bdb.pth"
CKPT_PATH = os.path.join(MODELS_DIR, "tsn_r50_video_1x1x8_50e_kinetics400_rgb.pth")

def run(cmd: list[str], check: bool = True) -> tuple[bool, str]:
  print("+", " ".join(cmd), flush=True)
  try:
    out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True)
    print(out, end="")
    return True, out
  except subprocess.CalledProcessError as e:
    print(e.output or str(e), end="")
    if check:
      return False, e.output or str(e)
    return False, e.output or str(e)

def ensure_cpu_torch(torch_minor: str) -> bool:
  """
  Install a CPU-only torch and torchvision that has prebuilt mmcv wheels.
  torch_minor examples: "2.2", "2.1"
  """
  versions = {
    "2.2": ("2.2.2+cpu", "0.17.2+cpu"),
    "2.1": ("2.1.2+cpu", "0.16.2+cpu"),
    "2.0": ("2.0.1+cpu", "0.15.2+cpu"),
  }
  if torch_minor not in versions:
    print(f"[ANTICIPATED] Unsupported torch minor '{torch_minor}'. Falling back to 2.2.", flush=True)
    torch_minor = "2.2"
  torch_ver, tv_ver = versions[torch_minor]
  # Uninstall conflicting torch first to avoid mismatched wheels
  run([sys.executable, "-m", "pip", "uninstall", "-y", "torch", "torchvision", "torchaudio"], check=False)
  ok, _ = run([
    sys.executable, "-m", "pip", "install",
    f"torch=={torch_ver}", f"torchvision=={tv_ver}",
    "--index-url", "https://download.pytorch.org/whl/cpu",
  ])
  return ok

def install_mmengine() -> bool:
  ok, _ = run([sys.executable, "-m", "pip", "install", "-U", "mmengine>=0.10.0"])
  return ok

def install_mmcv_cpu(torch_minor: str) -> bool:
  """
  Try to install full mmcv from prebuilt CPU wheel index for your torch version.
  Falls back to mmcv-lite if full mmcv wheel cannot be found quickly.
  """
  cpu_index = f"https://download.openmmlab.com/mmcv/dist/cpu/torch{torch_minor}/index.html"
  # Try a couple of commonly available versions
  for ver in ["2.1.0", "2.0.1"]:
    ok, _ = run([sys.executable, "-m", "pip", "install", f"mmcv=={ver}", "-f", cpu_index, "--no-cache-dir"], check=False)
    if ok:
      return True

  print("[ANTICIPATED] Prebuilt mmcv wheels not found quickly; trying mmcv-lite (CPU-friendly).", flush=True)
  for ver in ["2.1.0", "2.0.1"]:
    ok, _ = run([sys.executable, "-m", "pip", "install", f"mmcv-lite=={ver}", "--no-cache-dir"], check=False)
    if ok:
      print("Installed mmcv-lite successfully. This is sufficient for TSN/CPU inference.", flush=True)
      return True

  print("[ANTICIPATED] mmcv install failed. Avoiding slow source builds.", flush=True)
  return False

def install_mmaction2() -> bool:
  # Try pinned then latest
  for spec in ["mmaction2==1.0.1", "mmaction2"]:
    ok, _ = run([sys.executable, "-m", "pip", "install", spec, "decord", "av"], check=False)
    if ok:
      return True
  return False

def download(url: str, path: str):
  print(f"Downloading {url} -> {path}", flush=True)
  with requests.get(url, stream=True, timeout=60) as r:
    r.raise_for_status()
    with open(path, "wb") as f:
      for chunk in r.iter_content(1024 * 1024):
        if chunk:
          f.write(chunk)

def main():
  ap = argparse.ArgumentParser()
  g = ap.add_mutually_exclusive_group()
  g.add_argument("--cpu", action="store_true", help="Install CPU-only stack (default)")
  g.add_argument("--cuda", action="store_true", help="Advanced: use CUDA stack that matches your local torch")
  ap.add_argument("--torch", dest="torch_minor", default="2.2", help="Torch minor version to target (2.2, 2.1, 2.0). Default 2.2")
  ap.add_argument("--cuda-tag", default="cu121", help="Advanced: CUDA tag if using --cuda (e.g., cu118, cu121).")
  ap.add_argument("--skip-download", action="store_true", help="Skip config/ckpt download")
  args = ap.parse_args()

  print("== Step 0: Upgrade pip tools ==", flush=True)
  run([sys.executable, "-m", "pip", "install", "--upgrade", "pip", "wheel", "setuptools"], check=False)

  if not args.cuda:
    print("== Step 1: Install CPU Torch that matches OpenMMLab wheels ==", flush=True)
    if not ensure_cpu_torch(args.torch_minor):
      print("[ANTICIPATED] Failed to install CPU torch. You can run this script again or install manually.", flush=True)
      return
  else:
    print("== Step 1 (CUDA): Skipping torch install; ensure your CUDA torch matches OpenMMLab wheels ==", flush=True)
    print(f"Tip: torch 2.2.x + {args.cuda_tag} typically has wheels.", flush=True)

  print("== Step 2: Install mmengine ==", flush=True)
  if not install_mmengine():
    print("[ANTICIPATED] mmengine install failed. Aborting.", flush=True)
    return

  print("== Step 3: Install mmcv (prebuilt wheel, no source build) ==", flush=True)
  if not install_mmcv_cpu(args.torch_minor if not args.cuda else args.torch_minor):
    print("[ANTICIPATED] Could not install mmcv/mmcv-lite quickly. Aborting to avoid long compile.", flush=True)
    print("You can still use the heuristics or External providers in the app without MMAction2.", flush=True)
    return

  print("== Step 4: Install mmaction2 + video deps ==", flush=True)
  if not install_mmaction2():
    print("[ANTICIPATED] mmaction2 install failed. Aborting.", flush=True)
    return

  if not args.skip_download:
    print("== Step 5: Download TSN config and checkpoint ==", flush=True)
    try:
      download(CFG_URL, CFG_PATH)
      print(f"Config: {CFG_PATH}", flush=True)
    except Exception as e:
      print(f"[ANTICIPATED] Config download failed: {e}", flush=True)
    try:
      download(CKPT_URL, CKPT_PATH)
      print(f"Checkpoint: {CKPT_PATH}", flush=True)
    except Exception as e:
      print(f"[ANTICIPATED] Checkpoint download failed: {e}\nYou can download manually:\n{CKPT_URL}", flush=True)

  print("\nDone. Paths:")
  print(f"  Config:     {CFG_PATH}")
  print(f"  Checkpoint: {CKPT_PATH}")
  print("\nNext:")
  print('  - In the Gradio UI > "MMAction2 Setup": press "Check MMAction2"')
  print('  - In "Monitor": set Backend = mmaction2 and press "Start"')
  print()

if __name__ == "__main__":
  main()
