#!/usr/bin/env bash
# Featherweight single-threaded runner for older MacBook Air / low-power laptops.
# Keeps fans quiet, avoids global Python installs, and runs strictly at low CPU priority.
set -euo pipefail

export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
export UV_CONCURRENT_DOWNLOADS=2
export UV_CONCURRENT_INSTALLS=1

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ $# -lt 1 ]]; then
  echo "Usage:"
  echo "  ./run.sh inspect-machine"
  echo "  ./run.sh selftest"
  echo "  ./run.sh solve <spec.json> [printer.json]"
  echo "  ./run.sh audit-3mf <out_dir> [printer.json]"
  echo "  ./run.sh audit-gcode <plate.gcode> [material] [printer.json]"
  echo "  ./run.sh preview <assembled.3mf> <out.png>"
  echo "  ./run.sh demo [out_dir]"
  echo "  ./run.sh python <script.py> [args...]"
  exit 1
fi

CMD="$1"
shift

# Zero-install, <0.1s read-only hardware + FlashForge slicer detector so AI never overloads this Mac.
if [[ "$CMD" == "inspect-machine" ]]; then
  OS_NAME="$(uname -s)"
  ARCH="$(uname -m)"
  CPU_MODEL="unknown"
  CPU_CORES="2"
  RAM_GB="unknown"
  OS_VER="unknown"
  if [[ "$OS_NAME" == "Darwin" ]]; then
    CPU_MODEL="$(sysctl -n machdep.cpu.brand_string 2>/dev/null || echo "Apple/Intel Mac")"
    CPU_CORES="$(sysctl -n hw.ncpu 2>/dev/null || echo 2)"
    RAM_BYTES="$(sysctl -n hw.memsize 2>/dev/null || echo 0)"
    RAM_GB="$((RAM_BYTES / 1024 / 1024 / 1024))"
    OS_VER="macOS $(sw_vers -productVersion 2>/dev/null || echo unknown)"
  else
    CPU_CORES="$(nproc 2>/dev/null || echo 2)"
    OS_VER="$OS_NAME"
  fi
  FREE_GB="$(df -g "$SCRIPT_DIR" 2>/dev/null | awk 'NR==2{print $4}' || echo unknown)"
  SLICERS=()
  for app in "Orca-FlashForge.app" "FlashPrint 5.app" "FlashPrint.app" "OrcaSlicer.app" "FlashMaker.app"; do
    if [[ -d "/Applications/$app" || -d "$HOME/Applications/$app" ]]; then
      SLICERS+=("${app%.app}")
    fi
  done
  SLICER_LIST="$(IFS=", "; echo "${SLICERS[*]:-none_detected_in_Applications}")"
  HAS_UV="no"; command -v uv >/dev/null 2>&1 && HAS_UV="yes"
  HAS_PY="no"; command -v python3 >/dev/null 2>&1 && HAS_PY="yes"
  TIER="standard"
  if [[ "$ARCH" == "x86_64" || "$RAM_GB" =~ ^[0-9]+$ && "$RAM_GB" -le 8 || "$CPU_CORES" -le 4 ]]; then
    TIER="ultra_light_laptop"
  fi
  cat <<EOF
{
  "os": "$OS_VER",
  "arch": "$ARCH",
  "cpu": "$CPU_MODEL",
  "cores": $CPU_CORES,
  "ramGb": "$RAM_GB",
  "freeDiskGb": "$FREE_GB",
  "performanceTier": "$TIER",
  "detectedFlashForgeSlicers": "$SLICER_LIST",
  "hasUv": "$HAS_UV",
  "hasPython3": "$HAS_PY",
  "recommendedMaxThreads": 1,
  "recommendedMaxPartTriangles": $( [[ "$TIER" == "ultra_light_laptop" ]] && echo 25000 || echo 50000 )
}
EOF
  exit 0
fi

if ! command -v uv >/dev/null 2>&1; then
  echo "uv is not installed yet. Installing lightweight uv binary (no Homebrew/sudo needed)..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
fi

PRINTER_DEFAULT="$SCRIPT_DIR/printers/flashforge_adventurer_5m_pro.json"
if [[ -f "$SCRIPT_DIR/printers/my_ad5m_pro.json" ]]; then
  PRINTER_DEFAULT="$SCRIPT_DIR/printers/my_ad5m_pro.json"
fi

case "$CMD" in
  selftest)
    exec nice -n 10 uv run --quiet --with numpy --with manifold3d python "$SCRIPT_DIR/tools/cad_preflight.py" selftest "$@"
    ;;
  solve)
    SPEC="$1"
    PRINTER="${2:-$PRINTER_DEFAULT}"
    exec nice -n 10 uv run --quiet --with numpy --with manifold3d python "$SCRIPT_DIR/tools/cad_preflight.py" solve --spec "$SPEC" --printer "$PRINTER"
    ;;
  audit-3mf)
    DIR="$1"
    PRINTER="${2:-$PRINTER_DEFAULT}"
    exec nice -n 10 uv run --quiet --with numpy --with manifold3d python "$SCRIPT_DIR/tools/cad_preflight.py" audit-3mf --project-dir "$DIR" --printer "$PRINTER"
    ;;
  audit-gcode)
    GCODE="$1"
    MAT="${2:-PLA}"
    PRINTER="${3:-$PRINTER_DEFAULT}"
    exec nice -n 10 uv run --quiet --with numpy --with manifold3d python "$SCRIPT_DIR/tools/cad_preflight.py" audit-gcode --gcode "$GCODE" --material "$MAT" --printer "$PRINTER"
    ;;
  preview)
    INP="$1"
    OUT="$2"
    exec nice -n 10 uv run --quiet --with numpy --with matplotlib python "$SCRIPT_DIR/tools/render_preview.py" --input "$INP" --out "$OUT"
    ;;
  demo)
    OUT_DIR="${1:-$SCRIPT_DIR/out/ad5m_demo}"
    nice -n 10 uv run --quiet --with numpy --with manifold3d python "$SCRIPT_DIR/examples/ad5m_fit_coupon_and_snap_box.py" --out "$OUT_DIR"
    nice -n 10 uv run --quiet --with numpy --with manifold3d python "$SCRIPT_DIR/tools/cad_preflight.py" audit-3mf --project-dir "$OUT_DIR" --printer "$PRINTER_DEFAULT"
    nice -n 10 uv run --quiet --with numpy --with matplotlib python "$SCRIPT_DIR/tools/render_preview.py" --input "$OUT_DIR/AD5M_SnapBox_Assembled.3mf" --out "$OUT_DIR/preview.png"
    echo "DEMO_COMPLETE: Open $OUT_DIR/00_AD5M_FitCoupon.3mf in OrcaSlicer / Orca-FlashForge!"
    ;;
  python)
    exec nice -n 10 uv run --quiet --with numpy --with manifold3d python "$@"
    ;;
  *)
    echo "Unknown command: $CMD"
    exit 1
    ;;
esac
