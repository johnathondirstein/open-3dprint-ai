#!/usr/bin/env bash
# Featherweight, zero-surprise helper for Bash users with a FlashForge Adventurer 5M Pro.
# - NEVER silently installs software (no hidden curl | sh, no Xcode popup!)
# - Validates commands & arguments BEFORE touching Python or uv
# - Uses prebuilt wheels only (--no-build) when optional local CAD tools are requested
# - Runs at low OS priority (nice -n 10) with single-threaded BLAS/OpenMP defaults
set -euo pipefail

export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
export UV_CONCURRENT_DOWNLOADS=2
export UV_CONCURRENT_INSTALLS=1

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
  cat <<'EOF'
Usage:
  ./run.sh inspect-machine
  ./run.sh make designs/name.py
  ./run.sh hardware-spec [--nozzle 0.4|0.6] [--material PLA] [--size M3] [--magnet 8x3]
  ./run.sh hardware-coupon [out_dir] [0.4|0.6] [PLA]
  ./run.sh inventory [list|add|weigh|deduct|selftest ...]
  ./run.sh printer-connect <ip> [--prompt]
  ./run.sh printer-status
  ./run.sh camera-snap [out.jpg]
  ./run.sh printer-selftest
  ./run.sh solve <spec.json> [printer.json] [--shelf shelf.json]
  ./run.sh audit-gcode <plate.gcode> [material] [printer.json] [--origin center|corner] [--nozzle-mm mm]
  ./run.sh audit-3mf <out_dir> [printer.json]
  ./run.sh preview <assembled.3mf> <out.png>
  ./run.sh demo [out_dir]
  ./run.sh selftest
  ./run.sh python <script.py> [args...]
EOF
}

# Detect a REAL python3 without ever triggering Apple's /usr/bin/python3 Xcode CLT dialog!
find_real_python3() {
  for cand in \
    "$HOME/.local/bin/python3" \
    "/opt/homebrew/bin/python3" \
    "/usr/local/bin/python3" \
    "/Library/Frameworks/Python.framework/Versions/Current/bin/python3"; do
    if [[ -x "$cand" ]]; then
      echo "$cand"
      return 0
    fi
  done
  if [[ "$(uname -s)" == "Darwin" ]]; then
    # Only allow /usr/bin/python3 if Command Line Tools are ALREADY installed (avoids popup!)
    if xcode-select -p >/dev/null 2>&1 && [[ -x "/usr/bin/python3" ]]; then
      echo "/usr/bin/python3"
      return 0
    fi
    return 1
  fi
  if command -v python3 >/dev/null 2>&1; then
    command -v python3
    return 0
  fi
  if command -v uv >/dev/null 2>&1; then
    local uv_py
    if uv_py="$(uv python find --offline --no-python-downloads 3.12 2>/dev/null)" && [[ -x "$uv_py" ]]; then
      echo "$uv_py"
      return 0
    fi
  fi
  return 1
}

require_arg() {
  if [[ $# -lt 2 || -z "${2:-}" ]]; then
    echo "Missing required argument: $1" >&2
    usage >&2
    exit 2
  fi
}

require_real_python() {
  local py
  if ! py="$(find_real_python3)"; then
    echo "No usable local Python 3 runtime was found." >&2
    echo "No problem: you can use the ready-to-print STL/3MF files in examples/ready_to_print/ or ask Gemini to help with zero local installs." >&2
    exit 1
  fi
  echo "$py"
}

require_uv() {
  if ! command -v uv >/dev/null 2>&1; then
    echo "Optional local CAD tool 'uv' is not installed yet." >&2
    echo "We NEVER install software automatically. Ask the user for permission first, OR use examples/ready_to_print/ and Browser Gemini with zero installs." >&2
    exit 1
  fi
}

if [[ $# -lt 1 ]]; then
  usage >&2
  exit 2
fi

CMD="$1"
shift

PRINTER_DEFAULT="$SCRIPT_DIR/printers/flashforge_adventurer_5m_pro.json"
if [[ -f "$SCRIPT_DIR/printers/my_ad5m_pro.json" ]]; then
  PRINTER_DEFAULT="$SCRIPT_DIR/printers/my_ad5m_pro.json"
fi

case "$CMD" in
  make)
    require_arg "<design.py>" "${1:-}"
    require_uv
    exec nice -n 10 uv run --no-build --no-python-downloads --quiet --script "$SCRIPT_DIR/tools/make.py" "$@"
    ;;

  hardware-spec)
    if PY="$(find_real_python3)"; then
      exec nice -n 10 "$PY" "$SCRIPT_DIR/tools/hardware_kit.py" spec "$@"
    fi
    require_uv
    exec nice -n 10 uv run --quiet --no-build --no-python-downloads --python 3.12 python "$SCRIPT_DIR/tools/hardware_kit.py" spec "$@"
    ;;

  hardware-coupon)
    OUT_DIR="${1:-$SCRIPT_DIR/out/hardware_coupon}"
    NOZZLE="${2:-0.4}"
    MAT="${3:-PLA}"
    require_uv
    exec nice -n 10 uv run --quiet --no-build --no-python-downloads --python 3.12 --with "numpy>=1.26,<3" --with "manifold3d>=2.5,<4" python "$SCRIPT_DIR/tools/hardware_kit.py" coupon --out "$OUT_DIR" --nozzle "$NOZZLE" --material "$MAT"
    ;;

  inventory)
    if PY="$(find_real_python3)"; then
      exec nice -n 10 "$PY" "$SCRIPT_DIR/tools/filament_shelf.py" "$@"
    fi
    require_uv
    exec nice -n 10 uv run --quiet --no-build --no-python-downloads --python 3.12 python "$SCRIPT_DIR/tools/filament_shelf.py" "$@"
    ;;

  inspect-machine)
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
    for app in \
      "Flash Studio Desktop.app" \
      "Flash Studio.app" \
      "Orca-FlashForge.app" \
      "FlashPrint 5.app" \
      "FlashPrint.app" \
      "OrcaSlicer.app" \
      "FlashMaker.app"; do
      if [[ -d "/Applications/$app" || -d "$HOME/Applications/$app" ]]; then
        SLICERS+=("${app%.app}")
      fi
    done
    SLICER_LIST="$(IFS=", "; echo "${SLICERS[*]:-none_detected_in_Applications}")"
    HAS_UV="no"; command -v uv >/dev/null 2>&1 && HAS_UV="yes"
    HAS_PY="no"; find_real_python3 >/dev/null 2>&1 && HAS_PY="yes"
    TIER="standard"
    if [[ "$ARCH" == "x86_64" || ( "$RAM_GB" =~ ^[0-9]+$ && "$RAM_GB" -le 8 ) || "$CPU_CORES" -le 4 ]]; then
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
  "hasRealPython3": "$HAS_PY",
  "recommendedMaxPartTriangles": $( [[ "$TIER" == "ultra_light_laptop" ]] && echo 25000 || echo 50000 )
}
EOF
    exit 0
    ;;

  printer-connect)
    require_arg "<ip>" "${1:-}"
    PY="$(require_real_python)"
    exec nice -n 10 "$PY" "$SCRIPT_DIR/tools/ad5m_wifi.py" connect "$@"
    ;;

  printer-status)
    PY="$(require_real_python)"
    exec nice -n 10 "$PY" "$SCRIPT_DIR/tools/ad5m_wifi.py" status "$@"
    ;;

  camera-snap)
    PY="$(require_real_python)"
    OUT_JPG="${1:-$SCRIPT_DIR/out/ad5m_camera.jpg}"
    exec nice -n 10 "$PY" "$SCRIPT_DIR/tools/ad5m_wifi.py" camera --out "$OUT_JPG"
    ;;

  printer-selftest)
    PY="$(require_real_python)"
    exec nice -n 10 "$PY" "$SCRIPT_DIR/tools/ad5m_wifi.py" selftest
    ;;

  solve)
    require_arg "<spec.json>" "${1:-}"
    SPEC="$1"
    shift
    PRINTER="$PRINTER_DEFAULT"
    if [[ $# -gt 0 && "${1:-}" != -* ]]; then
      PRINTER="$1"
      shift
    fi
    if PY="$(find_real_python3)"; then
      exec nice -n 10 "$PY" "$SCRIPT_DIR/tools/cad_preflight.py" solve --spec "$SPEC" --printer "$PRINTER" "$@"
    fi
    require_uv
    exec nice -n 10 uv run --quiet --no-build --no-python-downloads --python 3.12 python "$SCRIPT_DIR/tools/cad_preflight.py" solve --spec "$SPEC" --printer "$PRINTER" "$@"
    ;;

  audit-gcode)
    require_arg "<plate.gcode>" "${1:-}"
    GCODE="$1"
    MAT="${2:-PLA}"
    PRINTER="${3:-$PRINTER_DEFAULT}"
    if PY="$(find_real_python3)"; then
      exec nice -n 10 "$PY" "$SCRIPT_DIR/tools/cad_preflight.py" audit-gcode --gcode "$GCODE" --material "$MAT" --printer "$PRINTER" "${@:4}"
    fi
    require_uv
    exec nice -n 10 uv run --quiet --no-build --no-python-downloads --python 3.12 python "$SCRIPT_DIR/tools/cad_preflight.py" audit-gcode --gcode "$GCODE" --material "$MAT" --printer "$PRINTER" "${@:4}"
    ;;

  audit-3mf)
    require_arg "<out_dir>" "${1:-}"
    DIR="$1"
    shift
    PRINTER="$PRINTER_DEFAULT"
    if [[ $# -gt 0 && "${1:-}" != -* ]]; then
      PRINTER="$1"
      shift
    fi
    require_uv
    exec nice -n 10 uv run --quiet --no-build --no-python-downloads --python 3.12 --with "numpy>=1.26,<3" --with "manifold3d>=2.5,<4" python "$SCRIPT_DIR/tools/cad_preflight.py" audit-3mf --project-dir "$DIR" --printer "$PRINTER" "$@"
    ;;

  preview)
    require_arg "<assembled.3mf>" "${1:-}"
    require_arg "<out.png>" "${2:-}"
    INP="$1"
    OUT="$2"
    require_uv
    exec nice -n 10 uv run --quiet --no-build --no-python-downloads --python 3.12 --with "numpy>=1.26,<3" --with "matplotlib>=3.8,<4" python "$SCRIPT_DIR/tools/render_preview.py" --input "$INP" --out "$OUT"
    ;;

  demo)
    OUT_DIR="${1:-$SCRIPT_DIR/out/ad5m_demo}"
    require_uv
    nice -n 10 uv run --quiet --no-build --no-python-downloads --python 3.12 --with "numpy>=1.26,<3" --with "manifold3d>=2.5,<4" python "$SCRIPT_DIR/examples/ad5m_fit_coupon_and_snap_box.py" --out "$OUT_DIR"
    nice -n 10 uv run --quiet --no-build --no-python-downloads --python 3.12 --with "numpy>=1.26,<3" --with "manifold3d>=2.5,<4" python "$SCRIPT_DIR/tools/cad_preflight.py" audit-3mf --project-dir "$OUT_DIR" --printer "$PRINTER_DEFAULT"
    echo "DEMO_COMPLETE: Review $OUT_DIR/AD5M_DropIn_Organizer_Assembled.3mf before slicing the individual plates."
    ;;

  selftest)
    require_uv
    exec nice -n 10 uv run --quiet --no-build --no-python-downloads --python 3.12 --with "numpy>=1.26,<3" --with "manifold3d>=2.5,<4" python "$SCRIPT_DIR/tools/cad_preflight.py" selftest "$@"
    ;;

  python)
    require_arg "<script.py>" "${1:-}"
    require_uv
    exec nice -n 10 uv run --quiet --no-build --no-python-downloads --python 3.12 --with "numpy>=1.26,<3" --with "manifold3d>=2.5,<4" python "$@"
    ;;

  *)
    echo "Unknown command: $CMD" >&2
    usage >&2
    exit 2
    ;;
esac
