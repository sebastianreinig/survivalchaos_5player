#!/usr/bin/env bash
set -euo pipefail

# Provisions local pjass and JASS headers (Patch 1.29.2 & Patch 3.0.0)
# for Survival Chaos Reborn v1.59c unofficial dev & testing workspace.
#
# Usage:
#   bash scripts/setup_tools.sh [--with-doctor] [--rebuild-pjass]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
TOOLS_DIR="${REPO_ROOT}/tools"
JASS_DIR="${TOOLS_DIR}/jass"
SIBLING_HELLHALT="${REPO_ROOT}/../hellhalt_map_dev"
REF_DOCTOR_DIR="${MAP_DOCTOR_DIR:-}"

WITH_DOCTOR=0
REBUILD_PJASS=0

for arg in "$@"; do
  case "${arg}" in
    --with-doctor) WITH_DOCTOR=1 ;;
    --rebuild-pjass) REBUILD_PJASS=1 ;;
    *)
      echo "Unknown option: ${arg}" >&2
      exit 2
      ;;
  esac
done

mkdir -p "${JASS_DIR}/1.29" "${JASS_DIR}/3.0"

# Locate devos-map-doctor reference directory (read-only lookup)
if [ -z "${REF_DOCTOR_DIR}" ]; then
  if [ -d "${TOOLS_DIR}/devos-map-doctor/doctor/ref" ]; then
    REF_DOCTOR_DIR="${TOOLS_DIR}/devos-map-doctor"
  elif [ -d "${SIBLING_HELLHALT}/tools/devos-map-doctor/doctor/ref" ]; then
    REF_DOCTOR_DIR="${SIBLING_HELLHALT}/tools/devos-map-doctor"
  fi
fi

# Optionally clone devos-map-doctor locally
if [ "${WITH_DOCTOR}" -eq 1 ]; then
  LOCAL_DOC="${TOOLS_DIR}/devos-map-doctor"
  if [ -d "${LOCAL_DOC}/.git" ]; then
    echo "Updating local devos-map-doctor in ${LOCAL_DOC}..."
    git -C "${LOCAL_DOC}" pull --ff-only
  else
    echo "Cloning devoltzz/devos-map-doctor into ${LOCAL_DOC}..."
    git clone --depth 1 "https://github.com/devoltzz/devos-map-doctor.git" "${LOCAL_DOC}"
  fi
  if [ ! -d "${LOCAL_DOC}/.venv" ]; then
    PY_BIN="$(command -v python3)"
    "${PY_BIN}" -m venv "${LOCAL_DOC}/.venv"
    "${LOCAL_DOC}/.venv/bin/python" -m pip install --upgrade pip >/dev/null
    "${LOCAL_DOC}/.venv/bin/python" -m pip install --only-binary=:all: numpy pillow pycryptodome >/dev/null
  fi
  REF_DOCTOR_DIR="${LOCAL_DOC}"
fi

# 1. Provision Patch 1.29 and Patch 3.0 JASS headers
if [ -n "${REF_DOCTOR_DIR}" ] && [ -d "${REF_DOCTOR_DIR}/doctor/ref/1.29" ]; then
  echo "Copying 1.29 JASS headers from ${REF_DOCTOR_DIR}/doctor/ref/1.29..."
  cp "${REF_DOCTOR_DIR}/doctor/ref/1.29/common.j" "${JASS_DIR}/1.29/common.j"
  cp "${REF_DOCTOR_DIR}/doctor/ref/1.29/blizzard.j" "${JASS_DIR}/1.29/blizzard.j"
fi

if [ -n "${REF_DOCTOR_DIR}" ] && [ -d "${REF_DOCTOR_DIR}/doctor/ref/3.0" ]; then
  echo "Copying 3.0 JASS headers from ${REF_DOCTOR_DIR}/doctor/ref/3.0..."
  cp "${REF_DOCTOR_DIR}/doctor/ref/3.0/common.j" "${JASS_DIR}/3.0/common.j"
  cp "${REF_DOCTOR_DIR}/doctor/ref/3.0/blizzard.j" "${JASS_DIR}/3.0/blizzard.j"
elif [ -f "${SIBLING_HELLHALT}/tools/jass/common.j" ] && [ -f "${SIBLING_HELLHALT}/tools/jass/Blizzard.j" ]; then
  echo "Copying 3.0 JASS headers from ${SIBLING_HELLHALT}/tools/jass..."
  cp "${SIBLING_HELLHALT}/tools/jass/common.j" "${JASS_DIR}/3.0/common.j"
  cp "${SIBLING_HELLHALT}/tools/jass/Blizzard.j" "${JASS_DIR}/3.0/blizzard.j"
fi

if [ ! -f "${JASS_DIR}/3.0/common.j" ] || [ ! -f "${JASS_DIR}/3.0/blizzard.j" ]; then
  echo "Downloading fallback 3.0 common.j and Blizzard.j..."
  curl -fsSL "https://raw.githubusercontent.com/lep/jassdoc/master/common.j" -o "${JASS_DIR}/3.0/common.j"
  curl -fsSL "https://raw.githubusercontent.com/lep/jassdoc/master/Blizzard.j" -o "${JASS_DIR}/3.0/blizzard.j"
fi

if [ ! -f "${JASS_DIR}/1.29/common.j" ] || [ ! -f "${JASS_DIR}/1.29/blizzard.j" ]; then
  echo "[WARN] Patch 1.29 JASS headers missing. Run with --with-doctor or set MAP_DOCTOR_DIR." >&2
fi

# 2. Provision pjass binary
if [ "${REBUILD_PJASS}" -eq 0 ] && [ ! -x "${JASS_DIR}/pjass" ] && [ -x "${SIBLING_HELLHALT}/tools/jass/pjass" ]; then
  echo "Copying prebuilt pjass from ${SIBLING_HELLHALT}/tools/jass/pjass..."
  cp "${SIBLING_HELLHALT}/tools/jass/pjass" "${JASS_DIR}/pjass"
  chmod +x "${JASS_DIR}/pjass"
fi

if [ "${REBUILD_PJASS}" -eq 1 ] || [ ! -x "${JASS_DIR}/pjass" ]; then
  TMP_DIR="$(mktemp -d)"
  trap 'rm -rf "${TMP_DIR}"' EXIT
  if [ -d "/opt/homebrew/opt/bison/bin" ]; then
    export PATH="/opt/homebrew/opt/bison/bin:${PATH}"
  elif [ -d "/usr/local/opt/bison/bin" ]; then
    export PATH="/usr/local/opt/bison/bin:${PATH}"
  fi
  echo "Cloning and building lep/pjass in ${TMP_DIR}..."
  git clone --depth 1 "https://github.com/lep/pjass.git" "${TMP_DIR}/pjass" >/dev/null
  make -C "${TMP_DIR}/pjass" CC=clang >/dev/null
  cp "${TMP_DIR}/pjass/pjass" "${JASS_DIR}/pjass"
  chmod +x "${JASS_DIR}/pjass"
fi

# 3. Verify StormLib
if [ -f "/opt/homebrew/lib/libStorm.dylib" ]; then
  echo "[OK] StormLib found at /opt/homebrew/lib/libStorm.dylib"
else
  echo "[WARN] StormLib not found at /opt/homebrew/lib/libStorm.dylib (run: brew install stormlib)" >&2
fi

echo "[OK] pjass: $("${JASS_DIR}/pjass" -v 2>&1 || true)"
ls -lh "${JASS_DIR}/1.29/" "${JASS_DIR}/3.0/" "${JASS_DIR}/pjass"
