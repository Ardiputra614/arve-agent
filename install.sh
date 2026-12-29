#!/usr/bin/env bash
# ==============================================================
#  ARVE AGENT — pemasang otomatis (Linux: Ubuntu/Debian/VPS)
#  Pakai (pilih salah satu):
#    curl -fsSL https://raw.githubusercontent.com/Ardiputra614/arve-agent/main/install.sh | bash
#    git clone https://github.com/Ardiputra614/arve-agent && bash arve-agent/install.sh
#    bash install.sh                       (dari folder hasil ekstrak zip)
#  Repo private: tambahkan GITHUB_TOKEN=ghp_xxx di depan perintah.
#  Tanpa pertanyaan: ARVE_NONINTERACTIVE=1 · Update cepat: arve update
#  Aman dijalankan ulang untuk UPDATE: .env, skill, memori, perusahaan
#  tidak ditimpa.
# ==============================================================
set -euo pipefail
HOME="${HOME:-$(getent passwd "$(id -un)" | cut -d: -f6)}"; export HOME   # mis. dijalankan systemd tanpa HOME

# >>> GANTI dengan repo GitHub kamu sebelum push (atau set ARVE_REPO=user/repo saat menjalankan) <<<
REPO="${ARVE_REPO:-Ardiputra614/arve-agent}"
BRANCH="${ARVE_BRANCH:-main}"
SRC_DIR=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "$(dirname "${BASH_SOURCE[0]}")/arve_agent.py" ]; then
  SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi
c_ok=$'\033[32m'; c_warn=$'\033[33m'; c_err=$'\033[31m'; c_b=$'\033[1m'; c_0=$'\033[0m'
ok()   { echo "${c_ok}✓${c_0} $*"; }
warn() { echo "${c_warn}!${c_0} $*"; }
die()  { echo "${c_err}✗ $*${c_0}" >&2; exit 1; }
step() { echo; echo "${c_b}== $* ==${c_0}"; }

INTERACTIVE=1
if [ "${ARVE_NONINTERACTIVE:-0}" = "1" ] || ! { [ -t 0 ] || [ -r /dev/tty ]; }; then INTERACTIVE=0; fi
IS_ROOT=0; [ "$(id -u)" = "0" ] && IS_ROOT=1
SUDO=""; [ "$IS_ROOT" = "0" ] && command -v sudo >/dev/null 2>&1 && SUDO="sudo"

# Keamanan: kalau dipasang sebagai root, agent dijalankan sebagai user khusus tanpa hak root.
# (ARVE_RUN_AS_ROOT=1 untuk menonaktifkan — tidak disarankan)
RUN_USER="$(id -un)"; RUN_HOME="$HOME"
if [ "$IS_ROOT" = "1" ] && [ "${ARVE_RUN_AS_ROOT:-0}" != "1" ]; then
  if command -v useradd >/dev/null 2>&1 && command -v runuser >/dev/null 2>&1; then
    # akses penuh (gaya Hermes): agent berjalan sebagai user yang menjalankan sudo, bukan user khusus
    DEF_USER=arve
    if [ "${ARVE_FULL_ACCESS:-0}" = "1" ] && [ -n "${SUDO_USER:-}" ] && [ "${SUDO_USER}" != "root" ]; then DEF_USER="$SUDO_USER"; fi
    RUN_USER="${ARVE_USER:-$DEF_USER}"; RUN_HOME="$(getent passwd "$RUN_USER" | cut -d: -f6 || true)"; RUN_HOME="${RUN_HOME:-/home/$RUN_USER}"
  else
    echo "! useradd/runuser tidak tersedia: agent akan jalan sebagai root" >&2
  fi
fi
SEP_USER=0; [ "$RUN_USER" != "$(id -un)" ] && SEP_USER=1
if [ "$IS_ROOT" = "1" ]; then APP_DIR="${ARVE_APP_DIR:-/opt/arve-agent}"; else APP_DIR="${ARVE_APP_DIR:-$HOME/arve-agent}"; fi
CONF_DIR="$RUN_HOME/.arve"
ENV_FILE="$CONF_DIR/.env"
WORK_DIR="${ARVE_WORK_DIR:-$RUN_HOME/arve-workspace}"

# ---------------------------------------------------------------- validasi lokasi (KEAMANAN)
# Installer berjalan sebagai root. Semua operasi di home agent dijalankan SEBAGAI USER AGENT (as_user),
# jadi symlink yang ditanam di sana tidak bisa membuat root menulis/chmod/chown file sistem.
# Tidak ada chown rekursif. Path diperiksa dalam bentuk kanonik (symlink di-resolve).
SYSTEM_DIRS=" / /bin /boot /dev /etc /home /lib /lib32 /lib64 /libx32 /media /mnt /opt /proc /root /run /sbin /snap /srv /sys /tmp /usr /usr/local /var /var/www /var/lib /var/log /var/tmp "
PROTECTED="/bin /boot /dev /etc /lib /lib32 /lib64 /libx32 /proc /run /sbin /snap /srv /sys /usr /var"

canon() {   # path kanonik: symlink di-resolve, '..' dinormalisasi (komponen yang belum ada dibiarkan)
  realpath -m -- "$1" 2>/dev/null || python3 -c 'import os,sys;print(os.path.realpath(sys.argv[1]))' "$1"
}
under() { [ "$1" = "$2" ] || [[ "$1" == "$2"/* ]]; }          # under PATH BASE
is_system() {                                                 # direktori sistem/produksi (atau di dalamnya)?
  local p="$1" d
  [[ "$SYSTEM_DIRS" == *" $p "* ]] && return 0
  for d in $PROTECTED; do under "$p" "$d" && return 0; done
  return 1
}
check_home() {   # check_home PATH SEP_USER IS_ROOT RUN_AS_ROOT  -> 0 aman / 1 + pesan
  local p="$1" sep="$2" root="$3" asroot="${4:-0}" c
  [[ "$p" == /* ]] || { echo "home agent harus path absolut: '$p'"; return 1; }
  [[ "$p" == *$'\n'* ]] && { echo "home agent mengandung baris baru"; return 1; }
  c="$(canon "$p")"
  if [ "$c" = "/root" ] && [ "$root" = "1" ] && [ "$asroot" = "1" ]; then return 0; fi
  if [ "$sep" = "1" ]; then
    [[ "$c" == /home/?* ]] || { echo "home user agent harus di /home/<nama> (sekarang: $c)"; return 1; }
    [ "$c" = "$p" ] || [ "$c/" = "$p" ] || { echo "home user agent tidak boleh lewat symlink ($p -> $c)"; return 1; }
  fi
  is_system "$c" && { echo "home agent menunjuk ke direktori sistem/produksi: $c"; return 1; }
  return 0
}
check_workdir() {   # check_workdir PATH HOME
  local p="$1" h c
  [[ "$p" == /* ]] || { echo "folder kerja harus path absolut: '$p'"; return 1; }
  [[ "$p" == *$'\n'* ]] && { echo "folder kerja mengandung baris baru"; return 1; }
  h="$(canon "$2")"; c="$(canon "$p")"
  is_system "$c" && { echo "folder kerja menunjuk ke direktori sistem/produksi: $c"; return 1; }
  [[ "$c" == "$h"/?* ]] || { echo "folder kerja harus di dalam home agent ($h), sekarang: $c"; return 1; }
  under "$c" "$h/.arve" && { echo "folder kerja tidak boleh di dalam data agent ($h/.arve)"; return 1; }
  return 0
}
check_appdir() {   # check_appdir PATH HOME IS_ROOT
  local p="$1" h c
  [[ "$p" == /* ]] || { echo "folder program harus path absolut: '$p'"; return 1; }
  h="$(canon "$2")"; c="$(canon "$p")"
  [[ "$SYSTEM_DIRS" == *" $c "* ]] && { echo "folder program tidak boleh direktori sistem: $c"; return 1; }
  for d in $PROTECTED; do under "$c" "$d" && { echo "folder program di direktori sistem: $c"; return 1; }; done
  if [ "$3" = "1" ]; then   # root: program dijalankan root -> tidak boleh di lokasi yang bisa ditulis user lain
    for d in /home /tmp /var/tmp /dev/shm "$h"; do under "$c" "$d" && { echo "folder program (dijalankan root) tidak boleh di $d: $c"; return 1; }; done
  fi
  return 0
}

# Mode uji tanpa efek samping (dipakai tes regresi):
#   bash install.sh --check home    PATH SEP_USER IS_ROOT RUN_AS_ROOT
#   bash install.sh --check workdir PATH HOME
#   bash install.sh --check appdir  PATH HOME IS_ROOT
if [ "${1:-}" = "--check" ]; then
  case "${2:-}" in
    home)    check_home "$3" "${4:-1}" "${5:-1}" "${6:-0}" ;;
    workdir) check_workdir "$3" "${4:-}" ;;
    appdir)  check_appdir "$3" "${4:-}" "${5:-1}" ;;
    *) echo "jenis tidak dikenal"; exit 2 ;;
  esac
  exit $?
fi

as_user() {   # jalankan perintah sebagai user agent (bukan root)
  if [ "$SEP_USER" = "1" ]; then runuser -u "$RUN_USER" -- env HOME="$RUN_HOME" "$@"; else "$@"; fi
}
user_write() {   # user_write FILE  (isi dari stdin) — ditulis oleh user agent, umask 077
  as_user sh -c 'umask 077; cat > "$1"' sh "$1"
}
owned_by_agent() {   # path ada & dimiliki user agent, bukan symlink
  [ -e "$1" ] && [ ! -L "$1" ] && [ "$(stat -c %U "$1")" = "$RUN_USER" ]
}

ask() {  # ask "Pertanyaan" "default" [secret]  -> echo jawaban
  local q="$1" def="${2:-}" secret="${3:-}" ans=""
  if [ "$INTERACTIVE" = "0" ]; then echo "$def"; return; fi
  if [ -n "$secret" ]; then
    read -r -s -p "$q${def:+ [tersimpan, Enter=pakai yang lama]}: " ans </dev/tty; echo >/dev/tty
  else
    read -r -p "$q${def:+ [$def]}: " ans </dev/tty
  fi
  echo "${ans:-$def}"
}
yes_no() {  # yes_no "Pertanyaan" Y|N
  local a; a="$(ask "$1 (y/n)" "$2")"; [[ "$a" =~ ^[YyJj] ]]
}
get_env() { [ -f "$ENV_FILE" ] && as_user grep -E "^$1=" "$ENV_FILE" 2>/dev/null | tail -1 | cut -d= -f2- || true; }
set_env() {  # set_env KEY VALUE  (aman untuk karakter khusus; ditulis oleh user agent, bukan root)
  as_user python3 - "$ENV_FILE" "$1" "$2" <<'PY'
import re, sys, pathlib
f, k, v = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
lines = f.read_text().splitlines() if f.exists() else []
for i, l in enumerate(lines):
    if re.match(rf"^#?\s*{re.escape(k)}=", l):
        lines[i] = f"{k}={v}"; break
else:
    lines.append(f"{k}={v}")
f.write_text("\n".join(lines) + "\n")
PY
}

echo "${c_b}ARVE AGENT — instalasi${c_0}"
[ "$(uname -s)" = "Linux" ] || warn "Script ini dibuat untuk Linux. Di Mac/Windows lihat README bagian 'Instalasi manual'."

# ---------------------------------------------------------------- validasi lokasi (SEBELUM operasi filesystem apa pun)
unsafe() { die "Tidak aman: $1
  Instalasi dihentikan. Tidak ada file yang diubah, dipindah, atau dihapus."; }
if [ -n "${ARVE_BASE_URL:-}" ] && ! [[ "$ARVE_BASE_URL" =~ ^https?://[^[:space:]]+$ ]]; then
  die "ARVE_BASE_URL harus diawali http:// atau https:// (tanpa spasi). Tidak ada yang diubah."
fi
msg="$(check_home "$RUN_HOME" "$SEP_USER" "$IS_ROOT" "${ARVE_RUN_AS_ROOT:-0}")" || unsafe "$msg (user: $RUN_USER)"
msg="$(check_appdir "$APP_DIR" "$RUN_HOME" "$IS_ROOT")" || unsafe "$msg"
if [ "$IS_ROOT" = "1" ] && [ -e "$APP_DIR" ] && { [ -L "$APP_DIR" ] || [ "$(stat -c %U "$APP_DIR")" != "root" ]; }; then
  unsafe "folder program $APP_DIR sudah ada tetapi bukan milik root (atau symlink)"
fi
if [ "$SEP_USER" = "1" ] && id "$RUN_USER" >/dev/null 2>&1 && [ -e "$RUN_HOME" ] && ! owned_by_agent "$RUN_HOME"; then
  unsafe "home $RUN_HOME bukan milik user $RUN_USER (atau symlink)"
fi
for f in "$CONF_DIR" "$ENV_FILE" "$CONF_DIR/workdir"; do
  [ -L "$f" ] && unsafe "$f adalah symlink"
done
if [ -e "$CONF_DIR" ]; then
  owned_by_agent "$CONF_DIR" || unsafe "$CONF_DIR bukan milik user $RUN_USER"
  bad="$(find "$CONF_DIR" -xdev ! -user "$RUN_USER" -print -quit 2>/dev/null || true)"
  [ -n "$bad" ] && unsafe "ada file di $CONF_DIR yang bukan milik $RUN_USER ($bad).
  Periksa isinya, lalu bila memang milik agent: sudo chown -R $RUN_USER:$RUN_USER $CONF_DIR"
fi
OLD_WORK=""
# tanpa pipa ke 'head -1': pembaca yang menutup lebih dulu memicu SIGPIPE, dan pipefail menghentikan instalasi
if [ -f "$CONF_DIR/workdir" ]; then OLD_WORK="$(as_user head -c 4096 "$CONF_DIR/workdir")"; OLD_WORK="${OLD_WORK%%$'\n'*}"; fi
WORK_DIR="${ARVE_WORK_DIR:-${OLD_WORK:-$RUN_HOME/arve-workspace}}"
WORK_DIR="${WORK_DIR/#\~/$RUN_HOME}"
msg="$(check_workdir "$WORK_DIR" "$RUN_HOME")" || unsafe "$msg
  Sumber: $( [ -n "${ARVE_WORK_DIR:-}" ] && echo "ARVE_WORK_DIR" || { [ -n "$OLD_WORK" ] && echo "$CONF_DIR/workdir (konfigurasi lama)" || echo default; } ).
  Perbaiki konfigurasi tersebut atau set ARVE_WORK_DIR=$RUN_HOME/arve-workspace"
WORK_DIR="$(canon "$WORK_DIR")"
if [ -e "$WORK_DIR" ] && { [ "$SEP_USER" = "1" ] || [ "$IS_ROOT" = "1" ]; } && ! owned_by_agent "$WORK_DIR"; then
  unsafe "folder kerja $WORK_DIR sudah ada tetapi bukan milik $RUN_USER"
fi

# ---------------------------------------------------------------- 0. ambil kode dari GitHub (kalau dijalankan via curl)
if [ -z "$SRC_DIR" ]; then
  step "0/6 Ambil kode dari GitHub ($REPO)"
  if ! command -v git >/dev/null 2>&1; then
    command -v apt-get >/dev/null 2>&1 && { [ "$IS_ROOT" = "1" ] || [ -n "$SUDO" ]; } \
      && { $SUDO apt-get update -qq && $SUDO apt-get install -y -qq git; } || die "Butuh git: sudo apt install git"
  fi
  if [ -n "${ARVE_REPO_URL:-}" ]; then URL="$ARVE_REPO_URL"
  elif [ -n "${GITHUB_TOKEN:-}" ]; then URL="https://x-access-token:${GITHUB_TOKEN}@github.com/${REPO}.git"
  else URL="https://github.com/${REPO}.git"; fi
  SRC_DIR="$HOME/.arve-src"
  if [ -d "$SRC_DIR/.git" ]; then
    git -C "$SRC_DIR" remote set-url origin "$URL"
    git -C "$SRC_DIR" fetch -q --depth 1 origin "$BRANCH" && git -C "$SRC_DIR" reset -q --hard "origin/$BRANCH"
  else
    git clone -q --depth 1 -b "$BRANCH" "$URL" "$SRC_DIR" || die "Gagal clone $REPO. Repo private? Tambahkan GITHUB_TOKEN=…"
  fi
  git -C "$SRC_DIR" remote set-url origin "https://github.com/${REPO}.git" 2>/dev/null || true   # token tidak disimpan
  ok "kode terbaru di $SRC_DIR ($(git -C "$SRC_DIR" log -1 --format=%h))"
fi
[ -f "$SRC_DIR/arve_agent.py" ] || die "arve_agent.py tidak ditemukan di $SRC_DIR."

# ---------------------------------------------------------------- 1. Python & git
step "1/6 Cek Python"
if ! command -v python3 >/dev/null 2>&1; then
  if command -v apt-get >/dev/null 2>&1 && { [ "$IS_ROOT" = "1" ] || [ -n "$SUDO" ]; }; then
    warn "Python3 belum ada, memasang…"; $SUDO apt-get update -qq && $SUDO apt-get install -y -qq python3
  else
    die "Python 3.9+ belum terpasang. Pasang dulu (mis. 'sudo apt install python3'), lalu ulangi."
  fi
fi
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || die "Butuh Python 3.9 atau lebih baru (sekarang: $(python3 -V))."
ok "$(python3 -V)"
if ! command -v git >/dev/null 2>&1; then
  if command -v apt-get >/dev/null 2>&1 && { [ "$IS_ROOT" = "1" ] || [ -n "$SUDO" ]; }; then
    $SUDO apt-get install -y -qq git >/dev/null 2>&1 && ok "git terpasang" || warn "git gagal dipasang (opsional, untuk divisi Coding)"
  else
    warn "git belum ada (opsional, dibutuhkan divisi Coding)"
  fi
else
  ok "$(git --version)"
fi

# sandbox untuk perintah shell agent (bubblewrap): ringan, tanpa daemon
if ! command -v bwrap >/dev/null 2>&1; then
  if command -v apt-get >/dev/null 2>&1 && { [ "$IS_ROOT" = "1" ] || [ -n "$SUDO" ]; }; then
    $SUDO apt-get install -y -qq bubblewrap >/dev/null 2>&1 && ok "bubblewrap (sandbox shell) terpasang" \
      || warn "bubblewrap gagal dipasang: setiap perintah shell agent akan selalu minta izin"
  else
    warn "bubblewrap belum ada (sudo apt install bubblewrap): perintah shell agent akan selalu minta izin"
  fi
else
  ok "bubblewrap (sandbox shell) tersedia"
fi

# Paket untuk skill poster-sosmed (poster SVG → PNG). Yang sudah terpasang dilewati; tiap paket ±1–3 MB.
APT_OK=0; command -v apt-get >/dev/null 2>&1 && { [ "$IS_ROOT" = "1" ] || [ -n "$SUDO" ]; } && APT_OK=1
APT_FRESH=0
apt_pasang() {   # apt_pasang PAKET… : tanpa paket rekomendasi; daftar paket diperbarui sekali bila pemasangan gagal
  $SUDO apt-get install -y -qq --no-install-recommends "$@" >/dev/null 2>&1 && return 0
  [ "$APT_FRESH" = "1" ] && return 1
  APT_FRESH=1; $SUDO apt-get update -qq >/dev/null 2>&1 || return 1
  $SUDO apt-get install -y -qq --no-install-recommends "$@" >/dev/null 2>&1
}
butuh() {   # butuh "CEK" PAKET "KETERANGAN" : pasang PAKET bila perintah CEK gagal
  if eval "$1" >/dev/null 2>&1; then ok "$3 tersedia"; return 0; fi
  if [ "$APT_OK" = "1" ]; then
    apt_pasang "$2" && ok "$3 terpasang" || warn "$2 gagal dipasang ($3). Pasang manual: sudo apt install $2"
  else
    warn "$3 belum ada. Pasang manual: sudo apt install $2"
  fi
}
butuh "command -v openssl" openssl "openssl (tanda tangan notifikasi HP)"
butuh "command -v rsvg-convert" librsvg2-bin "rsvg-convert (desain SVG → PNG)"
butuh "command -v fc-match" fontconfig "fontconfig (ukur teks poster)"
butuh "fc-list : family | grep -qi '^inter'" fonts-inter "font Inter (poster)"
# Paket untuk video promo (tool video_promo). ffmpeg paling besar (±100 MB).
butuh "python3 -c 'import PIL'" python3-pil "Pillow (gambar video promo)"
butuh "python3 -c 'import numpy'" python3-numpy "numpy (video promo)"
butuh "command -v ffmpeg" ffmpeg "ffmpeg (video promo)"

# ---------------------------------------------------------------- 2. salin program
step "2/6 Pasang program ke $APP_DIR"
if [ "$SEP_USER" = "1" ]; then
  if ! id "$RUN_USER" >/dev/null 2>&1; then
    useradd --system --create-home --home-dir "$RUN_HOME" --shell /bin/bash "$RUN_USER"
    ok "user khusus '$RUN_USER' dibuat — agent TIDAK berjalan sebagai root"
  else
    ok "agent berjalan sebagai user '$RUN_USER' (bukan root)"
  fi
  if [ -f /root/.arve/.env ] && [ ! -e "$CONF_DIR" ]; then
    # salin (bukan pindah) data instalasi lama mode-root; diekstrak OLEH user agent. /root/.arve tidak diubah.
    # 'workdir' lama (di /root) tidak dibawa karena tidak bisa diakses user agent.
    tar -C /root --exclude=.arve/workdir -cf - .arve | as_user tar -C "$RUN_HOME" -xf -
    as_user chmod 700 "$CONF_DIR"
    ok "data lama /root/.arve disalin ke $CONF_DIR (aslinya tetap ada). Salin proyek lama dari /root secara manual bila perlu."
  fi
fi
mkdir -p "$APP_DIR"
# versi sebelumnya disimpan untuk 'arve rollback' (hanya bila kodenya memang berbeda)
if [ -f "$APP_DIR/arve_agent.py" ] && ! cmp -s "$SRC_DIR/arve_agent.py" "$APP_DIR/arve_agent.py"; then
  rm -rf "$APP_DIR/previous" && mkdir -p "$APP_DIR/previous"
  cp "$APP_DIR/arve_agent.py" "$APP_DIR/previous/arve_agent.py"
  [ -d "$APP_DIR/arve" ] && cp -R "$APP_DIR/arve" "$APP_DIR/previous/arve"
fi
cp "$SRC_DIR/arve_agent.py" "$APP_DIR/arve_agent.py"
[ -d "$SRC_DIR/arve" ] || die "folder arve/ tidak ditemukan di $SRC_DIR."
rm -rf "$APP_DIR/arve.new" && cp -R "$SRC_DIR/arve" "$APP_DIR/arve.new" && rm -rf "$APP_DIR/arve.new/__pycache__"
rm -rf "$APP_DIR/arve" && mv "$APP_DIR/arve.new" "$APP_DIR/arve"
# router combo dan pembaca halaman web (Rust, router/): binary siap pakai dari GitHub Releases, jadi server tidak perlu compiler.
# Gagal (belum dirilis, arsitektur lain, offline) tidak menghentikan instalasi: combo tetap jalan tanpa router.
ROUTER_VERSION="$(sed -n 's/^version = "\(.*\)"/\1/p' "$SRC_DIR/router/Cargo.toml" 2>/dev/null | head -n 1)"
if [ -n "$ROUTER_VERSION" ] && [ "$("$APP_DIR/arve-router" --version 2>/dev/null)" != "arve-router $ROUTER_VERSION" ]; then
  ROUTER_FILE="arve-router-$(uname -m)-linux"
  ROUTER_URL="https://github.com/${REPO}/releases/download/router-v${ROUTER_VERSION}"
  TMPD="$(mktemp -d)"
  if command -v curl >/dev/null 2>&1 && curl -fsSL --max-time 120 -o "$TMPD/$ROUTER_FILE" "$ROUTER_URL/$ROUTER_FILE" \
      && curl -fsSL --max-time 30 -o "$TMPD/$ROUTER_FILE.sha256" "$ROUTER_URL/$ROUTER_FILE.sha256" \
      && (cd "$TMPD" && sha256sum -c "$ROUTER_FILE.sha256" >/dev/null 2>&1); then
    install -m 755 "$TMPD/$ROUTER_FILE" "$APP_DIR/arve-router" && ok "router combo $ROUTER_VERSION terpasang"
  else
    warn "router combo $ROUTER_VERSION belum bisa diunduh: combo memakai cara bawaan (coba 'arve update' lagi nanti)"
  fi
  rm -rf "$TMPD"
fi
for f in README.md .env.example; do [ -f "$SRC_DIR/$f" ] && cp "$SRC_DIR/$f" "$APP_DIR/$f"; done
chmod +x "$APP_DIR/arve_agent.py"
if [ "$IS_ROOT" = "1" ]; then BIN=/usr/local/bin/arve; else BIN="$HOME/.local/bin/arve"; mkdir -p "$HOME/.local/bin"; fi
echo "$SRC_DIR" > "$APP_DIR/.source"
# asal update dikunci saat instalasi (file milik root/pemasang). Update berikutnya mengambil kode HANYA dari sini,
# bukan dari folder sumber yang bisa diubah agent — agar agent tidak bisa menyelipkan kode yang dijalankan root.
if [ "$IS_ROOT" = "1" ]; then
  ORIGIN_URL="$(head -n 1 "$APP_DIR/.origin" 2>/dev/null || true)"
  if [ -z "$ORIGIN_URL" ]; then
    ORIGIN_URL="${ARVE_REPO_URL:-https://github.com/${REPO}.git}"
    case "$ORIGIN_URL" in *@*) ORIGIN_URL="https://github.com/${REPO}.git";; esac     # token tidak disimpan
  fi
  printf '%s\n%s\n' "$ORIGIN_URL" "$BRANCH" > "$APP_DIR/.origin"
  chmod 644 "$APP_DIR/.origin"
fi
if [ "$IS_ROOT" = "1" ]; then SVC_CTL="systemctl"; SVC_LOG="journalctl -u arve-agent"; else SVC_CTL="systemctl --user"; SVC_LOG="journalctl --user -u arve-agent"; fi
cat > "$BIN" <<EOF
#!/bin/sh
# Perintah ARVE AGENT. Ketik 'arve help' untuk daftar lengkap.
APP_DIR="$APP_DIR"; RUN_USER="$RUN_USER"; RUN_HOME="$RUN_HOME"; WORK_DIR="$WORK_DIR"
ENV_FILE="$ENV_FILE"; SEP_USER="$SEP_USER"; SYSTEM_SVC="$IS_ROOT"
SRC="\$(cat "\$APP_DIR/.source" 2>/dev/null)"
need_root() {   # layanan sistem butuh root: ulangi perintah dengan sudo bila perlu
  if [ "\$SYSTEM_SVC" = "1" ] && [ "\$(id -u)" != "0" ]; then
    if [ -n "\$GITHUB_TOKEN" ]; then exec sudo GITHUB_TOKEN="\$GITHUB_TOKEN" "\$0" "\$@"; fi
    exec sudo "\$0" "\$@"
  fi
}
run_agent() {   # seperti as_agent, tetapi kembali (tanpa exec)
  if [ "\$SEP_USER" = "1" ] && [ "\$(id -un)" != "\$RUN_USER" ]; then
    if [ "\$(id -u)" = "0" ]; then runuser -u "\$RUN_USER" -- env HOME="\$RUN_HOME" "\$@"; return; fi
    sudo -u "\$RUN_USER" -H "\$@"; return
  fi
  "\$@"
}
set_kv() {      # ubah/tambah KEY=VALUE di .env, ditulis oleh user agent (atomik, izin 600)
  run_agent python3 -c '
import os, sys, tempfile
f, k, v = sys.argv[1:4]
lines = open(f).read().splitlines() if os.path.exists(f) else []
out, done = [], False
for l in lines:
    if l.split("=", 1)[0].strip() == k:
        if not done and v != "":
            out.append(k + "=" + v)
        done = True
    else:
        out.append(l)
if not done and v != "":
    out.append(k + "=" + v)
fd, tmp = tempfile.mkstemp(dir=os.path.dirname(f), prefix=".env.")
os.write(fd, ("\n".join(out) + "\n").encode()); os.close(fd); os.chmod(tmp, 0o600); os.replace(tmp, f)
' "\$ENV_FILE" "\$1" "\$2"
}
get_kv() { run_agent sh -c 'grep -E "^\$1=" "\$2" 2>/dev/null | tail -1 | cut -d= -f2-' sh "\$1" "\$ENV_FILE"; }
as_agent() {    # jalankan sebagai user agent (root tidak pernah membuka file milik agent)
  if [ "\$SEP_USER" = "1" ] && [ "\$(id -un)" != "\$RUN_USER" ]; then
    if [ "\$(id -u)" = "0" ]; then exec runuser -u "\$RUN_USER" -- env HOME="\$RUN_HOME" "\$@"; fi
    exec sudo -u "\$RUN_USER" -H "\$@"
  fi
  exec "\$@"
}
case "\$1" in
  access|allow)
    shift
    case "\$1" in
      full|penuh|on)
        set_kv ARVE_FULL_ACCESS 1 && set_kv ARVE_AUTO 1
        echo "✓ akses penuh + mode otomatis diaktifkan untuk user '\$RUN_USER'"
        [ "\$RUN_USER" = "arve" ] && echo "  catatan: agent berjalan sebagai user khusus 'arve'. Agar aksesnya = akses user-mu, pasang ulang dari akunmu: sudo ARVE_FULL_ACCESS=1 bash install.sh"
        set -- reinstall;;
      normal|off|aman)
        set_kv ARVE_FULL_ACCESS 0 && set_kv ARVE_AUTO 0
        echo "✓ kembali ke mode aman (hanya folder kerja; setiap edit/perintah ditanya)"
        set -- reinstall;;
      smart)
        v=1; [ "\$2" = "off" ] && v=0
        set_kv ARVE_SMART "\$v"; echo "✓ ARVE_SMART=\$v (perintah berisiko dinilai model; daftar blokir tetap)"; set -- restart;;
      mode)
        case "\$2" in manual|auto|coding|smart|all) ;; *) echo "pakai: arve access mode manual|auto|coding|smart|all"; exit 1;; esac
        set_kv ARVE_APPROVAL "\$2"; echo "✓ ARVE_APPROVAL=\$2"; set -- restart;;
      coding)
        v=1; [ "\$2" = "off" ] && v=0
        set_kv ARVE_CODING "\$v"; echo "✓ ARVE_CODING=\$v (workspace tanpa tanya; git push tetap tanya)"; set -- restart;;
      all)
        v=1; [ "\$2" = "off" ] && v=0
        set_kv ARVE_AUTO_ALL "\$v"; echo "✓ ARVE_AUTO_ALL=\$v (sesi pemilik \$( [ "\$v" = 1 ] && echo tanpa tanya izin || echo minta izin lagi ))"; set -- restart;;
      ask)
        case "\$2" in
          "") echo "pakai: arve access ask /path/folder   (selalu ditanya)  ·  arve access ask clear"; exit 1;;
          clear|hapus) set_kv ARVE_ASK_PATHS ""; echo "✓ daftar folder yang selalu ditanya dikosongkan"; set -- restart;;
          /*) cur="\$(get_kv ARVE_ASK_PATHS)"; set_kv ARVE_ASK_PATHS "\${cur:+\$cur,}\$2"; echo "✓ \$2 selalu ditanya"; set -- restart;;
          *) echo "path harus absolut (diawali /)"; exit 1;;
        esac;;
      auto)
        [ "\$2" = "off" ] && v=0 || v=1
        set_kv ARVE_AUTO "\$v"; echo "✓ ARVE_AUTO=\$v"; set -- restart;;
      add|tambah)
        p="\$2"; [ -n "\$p" ] || { echo "pakai: arve access add /path/folder [ro]"; exit 1; }
        case "\$p" in /*) ;; *) echo "path harus absolut (diawali /)"; exit 1;; esac
        p="\${p%/}"; [ -d "\$p" ] || { echo "folder \$p tidak ada"; exit 1; }
        if [ "\$3" = "ro" ]; then k=ARVE_WORKSPACES_RO; else k=ARVE_WORKSPACES; fi
        cur="\$(get_kv \$k)"
        case ":\$cur:" in *":\$p:"*) echo "sudah terdaftar di \$k";; *) set_kv \$k "\${cur:+\$cur:}\$p"; echo "✓ \$p ditambahkan ke \$k";; esac
        if [ "\$3" = "ro" ]; then m=rX; else m=rwX; fi
        echo "  pastikan user '\$RUN_USER' punya izin OS ke folder itu, mis.: sudo setfacl -R -m u:\$RUN_USER:\$m -m d:u:\$RUN_USER:\$m \$p"
        set -- reinstall;;
      remove|hapus)
        p="\${2%/}"; [ -n "\$p" ] || { echo "pakai: arve access remove /path/folder"; exit 1; }
        for k in ARVE_WORKSPACES ARVE_WORKSPACES_RO; do
          cur="\$(get_kv \$k)"; new="\$(printf '%s' "\$cur" | tr ':' '\n' | grep -vxF -- "\$p" | paste -sd: -)"
          [ "\$cur" != "\$new" ] && set_kv \$k "\$new" && echo "✓ \$p dihapus dari \$k"
        done
        set -- reinstall;;
      ""|status)
        echo "Akses ARVE AGENT (user agent: \$RUN_USER)"
        for k in ARVE_FULL_ACCESS ARVE_AUTO ARVE_WORKSPACES ARVE_WORKSPACES_RO ARVE_SHELL_ALLOW TELEGRAM_ALLOWED_USERS; do
          printf '  %-24s %s\n' "\$k" "\$(get_kv \$k)"
        done
        cat <<'HELP'

  arve access full              akses penuh + mode otomatis (seperti Hermes, tanpa root)
  arve access normal            kembali ke mode aman
  arve access auto [off]        hanya mode otomatis (edit di home tanpa izin, ada /undo)
  arve access add /path [ro]    izinkan folder lain (ro = baca-saja)
  arve access remove /path      cabut izin folder
  arve access mode <nama>      satu pengaturan: manual | auto | coding | smart | all (ARVE_APPROVAL)
  arve access coding [off]      workspace tanpa tanya (ARVE_CODING); git push tetap tanya
  arve access smart [off]      perintah shell berisiko dinilai model; blokir tetap berlaku (ARVE_SMART)
  arve access all [off]        semua aksi sesi pemilik tanpa tanya, kecuali batas keras (ARVE_AUTO_ALL)
  arve access ask /path        folder ini selalu ditanya · ask clear hapus daftar
HELP
        exit 0;;
      *) echo "tidak dikenal: \$1 — lihat: arve access"; exit 1;;
    esac;;
  panel-password)
    run_agent python3 "\$APP_DIR/arve_agent.py" --panel-password || exit 1
    set -- restart;;
  push)
    # file kunci sering diunduh ke folder root: dibaca di sini lalu dialirkan ke user agent, tidak disalin
    if [ "\${2:-}" = setup ] && [ \$# -eq 4 ]; then
      { [ -r "\$3" ] && [ -r "\$4" ]; } || { echo "file tidak bisa dibaca: \$3 / \$4"; exit 1; }
      { cat -- "\$3"; echo; cat -- "\$4"; } | run_agent python3 "\$APP_DIR/arve_agent.py" --push setup -
      exit \$?
    fi
    shift; set -- --push "\$@";;
  2fa)
    case "\${2:-status}" in
      on|off) run_agent python3 "\$APP_DIR/arve_agent.py" --panel-2fa "\$2" || exit 1; set -- restart;;
      status) set -- --panel-2fa status;;
      *) echo "pakai: arve 2fa on | off | status"; exit 1;;
    esac;;
esac
case "\$1" in
  reinstall)      # terapkan perubahan akses: pasang ulang tanpa mengambil versi baru (konfigurasi tetap)
    need_root "\$@"
    [ -f "\$SRC/install.sh" ] || { echo "Sumber instalasi tidak ditemukan (\$SRC)."; exit 1; }
    if [ "\$RUN_USER" = "root" ]; then export ARVE_RUN_AS_ROOT=1; fi
    export ARVE_SKIP_CONFIG=1 ARVE_NONINTERACTIVE=1
    ARVE_USER="\${ARVE_USER:-\$RUN_USER}" ARVE_APP_DIR="\${ARVE_APP_DIR:-\$APP_DIR}" exec bash "\$SRC/install.sh";;
  help|-h|--help)
    cat <<'HELP'
ARVE AGENT — perintah
  arve                  chat di terminal (folder saat ini)
  arve "tugas"          kerjakan satu tugas lalu keluar
  arve setup            ulangi pertanyaan konfigurasi (penyedia AI, URL custom/9Router, key, model, Telegram, panel)
  arve config           edit file .env langsung (lalu: arve restart)
  arve restart          restart service 24/7 (wajib setelah mengubah .env)
  arve start | stop     nyalakan / matikan service
  arve status           status service
  arve logs             log service live (Ctrl+C untuk keluar)
  arve doctor           cek koneksi AI, Telegram, integrasi, folder
  arve update           tarik versi terbaru dari GitHub & pasang ulang (konfigurasi tetap)
  arve rollback         kembali ke versi sebelum update terakhir
  arve access           atur akses (full / normal / auto / add / remove) dalam satu perintah
  arve skill cari KATA  cari skill di katalog GitHub, tanpa token AI
  arve skill add URL    pasang skill dari GitHub (owner/repo atau link folder) · update · remove · list
  arve mcp add N URL [TOKEN]   sambungkan server MCP baru · remove · off/on · list
  arve connect github          login GitHub: buka github.com/login/device dan masukkan kode
  arve chatgpt login           pakai kuota ChatGPT Plus/Pro (Sign in with ChatGPT) · logout · status
  arve gemini login            pakai Gemini API lewat login Google (OAuth client sendiri) · logout · status
  arve apikey add NAMA         key API untuk aplikasi luar (arve apikey on untuk menyalakan) · list · revoke
  arve laporan add NAMA [JUDUL] token projek pengirim laporan · rotate · revoke · remove · show · list
  arve backup [FILE]    backup data & konfigurasi agent
  arve restore FILE     pulihkan dari backup
  arve panel-password   ganti password panel (min. 16 karakter), lalu restart; semua perangkat login ulang
  arve 2fa on|off       kode autentikator untuk login panel dan aplikasi · arve 2fa = lihat status
  arve push setup KUNCI.json google-services.json   notifikasi HP lewat Firebase · test · off · arve push = status
  arve hash-password    buat hash password panel untuk .env (tanpa menyimpannya)
  arve version          versi terpasang
Di dalam chat / Telegram: /help, /models, /approvals, /jobs, /skills, /mcp
HELP
    exit 0;;
  update|setup)
    need_root "\$@"
    [ -f "\$SRC/install.sh" ] || { echo "Sumber instalasi tidak ditemukan (\$SRC). Clone repo lalu jalankan install.sh"; exit 1; }
    if [ "\$1" = "update" ] && [ "\$(id -u)" = "0" ] && [ -f "\$APP_DIR/.origin" ]; then
      # layanan sistem: ambil kode dari asal yang dikunci ke folder milik root, lalu pasang dari sana
      ORIGIN="\$(sed -n 1p "\$APP_DIR/.origin")"; BR="\$(sed -n 2p "\$APP_DIR/.origin")"; BR="\${BR:-main}"
      RSRC="\$APP_DIR/src"
      if [ -n "\$GITHUB_TOKEN" ]; then
        AUTH="\$(printf 'x-access-token:%s' "\$GITHUB_TOKEN" | base64 | tr -d '\n')"; set -- -c http.extraHeader="Authorization: Basic \$AUTH"
      else set --; fi
      if [ -d "\$RSRC/.git" ]; then
        git -C "\$RSRC" remote set-url origin "\$ORIGIN"
        git "\$@" -C "\$RSRC" fetch -q --depth 1 origin "\$BR" && git -C "\$RSRC" reset -q --hard "origin/\$BR" || exit 1
      else
        rm -rf "\$RSRC"; git "\$@" clone -q --depth 1 -b "\$BR" "\$ORIGIN" "\$RSRC" || exit 1
      fi
      echo "kode terbaru: \$(git -C "\$RSRC" log -1 --format='%h %s')"
      SRC="\$RSRC"; export ARVE_SKIP_CONFIG=1 ARVE_NONINTERACTIVE=1
    elif [ "\$1" = "update" ]; then
      if [ -d "\$SRC/.git" ]; then
        if [ -n "\$GITHUB_TOKEN" ]; then   # repo private
          AUTH="\$(printf 'x-access-token:%s' "\$GITHUB_TOKEN" | base64 | tr -d '\n')"
          git -C "\$SRC" -c http.extraHeader="Authorization: Basic \$AUTH" pull --ff-only || exit 1
        else
          git -C "\$SRC" pull --ff-only || exit 1
        fi
      else
        echo "Sumber instalasi bukan repo git: versi baru tidak ditarik, hanya dipasang ulang."
      fi
      export ARVE_SKIP_CONFIG=1
    fi
    # user agent tetap sama (mis. mode akses penuh berjalan sebagai user login)
    if [ "\$RUN_USER" = "root" ]; then export ARVE_RUN_AS_ROOT=1; fi
    ARVE_USER="\${ARVE_USER:-\$RUN_USER}" ARVE_APP_DIR="\${ARVE_APP_DIR:-\$APP_DIR}" exec bash "\$SRC/install.sh";;
  restart|start|stop) need_root "\$@"; exec $SVC_CTL "\$1" arve-agent;;
  rollback)
    need_root "\$@"
    [ -f "\$APP_DIR/previous/arve_agent.py" ] || { echo "Belum ada versi sebelumnya untuk dipulihkan."; exit 1; }
    rm -rf "\$APP_DIR/rollback.tmp" && mkdir -p "\$APP_DIR/rollback.tmp"
    cp "\$APP_DIR/arve_agent.py" "\$APP_DIR/rollback.tmp/" && { [ ! -d "\$APP_DIR/arve" ] || cp -R "\$APP_DIR/arve" "\$APP_DIR/rollback.tmp/arve"; }
    cp "\$APP_DIR/previous/arve_agent.py" "\$APP_DIR/arve_agent.py"
    rm -rf "\$APP_DIR/arve"; [ ! -d "\$APP_DIR/previous/arve" ] || cp -R "\$APP_DIR/previous/arve" "\$APP_DIR/arve"
    rm -rf "\$APP_DIR/previous" && mv "\$APP_DIR/rollback.tmp" "\$APP_DIR/previous"
    echo "Kembali ke versi: \$(python3 "\$APP_DIR/arve_agent.py" --version 2>/dev/null)"
    echo "Bila agent menolak membuka database (skema lebih baru), pulihkan arve.db.sebelum-vN di folder data agent."
    $SVC_CTL reset-failed arve-agent 2>/dev/null || true
    $SVC_CTL restart arve-agent 2>/dev/null || true
    exit 0;;
  status) need_root "\$@"; shift; exec $SVC_CTL status arve-agent "\$@";;
  logs) need_root "\$@"; exec $SVC_LOG -f -n 100;;
  config) as_agent "\${EDITOR:-nano}" "\$ENV_FILE";;
  doctor) shift; set -- --doctor "\$@";;
  skill|skills) shift; if [ \$# -eq 0 ]; then set -- --skill list; else set -- --skill "\$@"; fi;;
  mcp) shift; if [ \$# -eq 0 ]; then set -- --mcp list; else set -- --mcp "\$@"; fi;;
  laporan|reports) shift; if [ \$# -eq 0 ]; then set -- --reports list; else set -- --reports "\$@"; fi;;
  chatgpt) shift; set -- --chatgpt "\${1:-status}";;
  gemini) shift; set -- --gemini "\$@";;
  apikey) shift; set -- --apikey "\$@";;
  connect) shift; if [ "\${1:-}" = github ]; then shift; fi; set -- --connect-github;;
  backup) shift; set -- --backup "\$@";;
  restore) shift; set -- --restore "\$@";;
  hash-password) set -- --hash-password;;
  version) set -- --version;;
esac
if [ "\$SEP_USER" = "1" ] && [ "\$(id -u)" = "0" ] && [ -z "\$ARVE_AS_ROOT" ]; then
  # root memanggil 'arve' -> jalankan sebagai user agent (bukan root)
  runuser -u "\$RUN_USER" -- test -w "\$PWD" 2>/dev/null || cd "\$WORK_DIR"
  exec runuser -u "\$RUN_USER" -- env HOME="\$RUN_HOME" python3 "\$APP_DIR/arve_agent.py" "\$@"
fi
exec python3 "\$APP_DIR/arve_agent.py" "\$@"
EOF
chmod +x "$BIN"
ok "program terpasang · perintah: arve"
case ":$PATH:" in *":$(dirname "$BIN"):"*) ;; *) warn "Tambahkan ke PATH: echo 'export PATH=\$HOME/.local/bin:\$PATH' >> ~/.bashrc && source ~/.bashrc";; esac

# ---------------------------------------------------------------- 3. konfigurasi
step "3/6 Konfigurasi ($ENV_FILE)"
as_user mkdir -p "$CONF_DIR"; as_user chmod 700 "$CONF_DIR"
if [ ! -f "$ENV_FILE" ]; then user_write "$ENV_FILE" < "$SRC_DIR/.env.example"; ok "file konfigurasi dibuat"; else ok "file konfigurasi lama dipakai"; fi
as_user chmod 600 "$ENV_FILE"
# skill bawaan repo (folder skills/): dipasang bila belum ada. Skill yang sudah ada tidak ditimpa (suntinganmu aman),
# dan skill yang pernah dipasang lalu kamu hapus tidak dipasang lagi (dicatat di skills/.dari-repo).
if [ -d "$SRC_DIR/skills" ]; then
  as_user mkdir -p "$CONF_DIR/skills"
  for d in "$SRC_DIR"/skills/*/; do
    n="$(basename "$d")"
    [[ "$n" =~ ^[a-z0-9][a-z0-9-]{0,63}$ ]] && [ -f "$d/SKILL.md" ] || continue
    if as_user grep -qx "$n" "$CONF_DIR/skills/.dari-repo" 2>/dev/null; then continue; fi
    if [ ! -e "$CONF_DIR/skills/$n" ]; then
      tar -C "$SRC_DIR/skills" --exclude=__pycache__ -cf - "$n" | as_user tar -C "$CONF_DIR/skills" -xf - \
        && ok "skill $n dipasang" || { warn "skill $n gagal dipasang"; continue; }
    fi
    as_user sh -c 'echo "$1" >> "$2"' sh "$n" "$CONF_DIR/skills/.dari-repo"
  done
fi
if [ "${ARVE_FULL_ACCESS:-}" = "1" ] || [ "${ARVE_FULL_ACCESS:-}" = "0" ]; then
  set_env ARVE_FULL_ACCESS "$ARVE_FULL_ACCESS"
fi
# pemasangan tanpa tanya: konfigurasi AI bisa diberikan lewat variabel lingkungan
# mis. ARVE_PROVIDER=custom ARVE_BASE_URL=http://127.0.0.1:20128/v1 ARVE_MODEL=... bash install.sh
if [ -n "${ARVE_BASE_URL:-}" ]; then
  [[ "$ARVE_BASE_URL" =~ ^https?://[^[:space:]]+$ ]] || die "ARVE_BASE_URL harus diawali http:// atau https://"
  set_env ARVE_BASE_URL "${ARVE_BASE_URL%/}"
fi
for k in ARVE_PROVIDER ARVE_MODEL ARVE_API_KEY; do
  if [ -n "${!k:-}" ]; then set_env "$k" "${!k}"; fi
done
if [ -n "${ARVE_PROVIDER:-}${ARVE_MODEL:-}${ARVE_BASE_URL:-}" ]; then as_user rm -f "$CONF_DIR/state.json"; fi
if [ "$(get_env ARVE_FULL_ACCESS)" = "1" ]; then
  if [ "$RUN_USER" = "root" ]; then
    warn "ARVE_FULL_ACCESS diabaikan: agent berjalan sebagai root (akses penuh hanya untuk user biasa)"
  else
    warn "AKSES PENUH aktif: agent bisa menyentuh semua yang bisa diakses user '$RUN_USER' (bukan root). Setiap aksi di luar folder kerja tetap minta izin."
  fi
fi
if [ "${ARVE_SKIP_CONFIG:-0}" = "1" ] && [ -n "$(get_env ARVE_PROVIDER)" ]; then
  ok "update: konfigurasi lama dipakai tanpa pertanyaan"
elif [ "$INTERACTIVE" = "1" ]; then
  echo
  echo "Pilih penyedia AI:"
  echo "  1) OpenRouter  (disarankan: satu key untuk Claude, GPT, Gemini, DeepSeek, dll.)"
  echo "  2) OpenAI   3) Anthropic   4) Gemini   5) DeepSeek   6) Groq   7) Ollama (lokal, tanpa key)"
  echo "  8) URL sendiri / custom  (endpoint kompatibel OpenAI: 9Router, LiteLLM, vLLM, LM Studio, proxy)"
  case "$(get_env ARVE_PROVIDER)" in
    openai) dn=2;; anthropic) dn=3;; gemini) dn=4;; deepseek) dn=5;; groq) dn=6;; ollama) dn=7;; custom) dn=8;; *) dn=1;;
  esac
  case "$(ask "Nomor" "$dn")" in
    2) PROV=openai; KEYVAR=OPENAI_API_KEY;;
    3) PROV=anthropic; KEYVAR=ANTHROPIC_API_KEY;;
    4) PROV=gemini; KEYVAR=GEMINI_API_KEY;;
    5) PROV=deepseek; KEYVAR=DEEPSEEK_API_KEY;;
    6) PROV=groq; KEYVAR=GROQ_API_KEY;;
    7) PROV=ollama; KEYVAR="";;
    8) PROV=custom; KEYVAR=""
       while :; do
         v="$(ask "URL endpoint (mis. http://127.0.0.1:20128/v1 — lihat dashboard 9Router)" "$(get_env ARVE_BASE_URL)")"
         if [[ "$v" =~ ^https?://[^[:space:]]+$ ]]; then set_env ARVE_BASE_URL "${v%/}"; break; fi
         warn "URL harus diawali http:// atau https://"
       done
       v="$(ask "API key endpoint (kosongkan bila tidak perlu)" "$(get_env ARVE_API_KEY)" secret)"; [ -n "$v" ] && set_env ARVE_API_KEY "$v";;
    *) PROV=openrouter; KEYVAR=OPENROUTER_API_KEY;;
  esac
  set_env ARVE_PROVIDER "$PROV"
  as_user rm -f "$CONF_DIR/state.json"     # pilihan lama dari /models tidak menimpa konfigurasi baru
  if [ -n "$KEYVAR" ]; then
    v="$(ask "API key $PROV" "$(get_env "$KEYVAR")" secret)"; [ -n "$v" ] && set_env "$KEYVAR" "$v"
  fi
  defm="$(get_env ARVE_MODEL)"; [ -z "$defm" ] && [ "$PROV" = "openrouter" ] && defm="anthropic/claude-sonnet-4.5"
  # seperti 'hermes setup': ambil daftar model dari penyedia (sekali, saat setup saja) lalu pilih nomor
  echo "  mengambil daftar model dari $PROV ..."
  MODELS="$(as_user python3 "$APP_DIR/arve_agent.py" --list-models -p "$PROV" 2>/dev/null | head -2000 || true)"
  v=""
  if [ -n "$MODELS" ]; then
    total="$(printf '%s\n' "$MODELS" | wc -l | tr -d ' ')"
    ok "$total model tersedia"
    while :; do
      q="$(ask "Cari model (mis. claude, gpt, gemini; Enter = tampilkan semua)" "")"
      LIST="$(printf '%s\n' "$MODELS" | grep -i -F -- "$q" | head -40 || true)"
      if [ -z "$LIST" ]; then warn "tidak ada yang cocok dengan '$q'"; continue; fi
      printf '%s\n' "$LIST" | nl -w3 -s'. ' | sed 's/^/  /'
      n="$(printf '%s\n' "$LIST" | wc -l | tr -d ' ')"
      [ "$n" -ge 40 ] && echo "  … (maks. 40 ditampilkan; persempit pencarian)"
      a="$(ask "Nomor model (atau ketik nama persis; c = cari lagi)" "${defm}")"
      if [ "$a" = "c" ]; then continue; fi
      if [[ "$a" =~ ^[0-9]+$ ]] && [ "$a" -ge 1 ] && [ "$a" -le "$n" ]; then
        v="$(printf '%s\n' "$LIST" | sed -n "${a}p")"
      else
        v="$a"
      fi
      break
    done
  else
    warn "daftar model tidak bisa diambil (cek key/URL); ketik nama model manual"
    v="$(ask "Nama model (Enter = bawaan; bisa diganti nanti dengan /models)" "${defm}")"
  fi
  [ -n "$v" ] && set_env ARVE_MODEL "$v" && ok "model: $v"

  # generasi gambar: ikut URL & key penyedia chat secara bawaan (seperti pemilihan awal)
  echo
  imgdef=N; [ "$PROV" = "custom" ] && imgdef=Y
  if yes_no "Atur generasi gambar AI juga (pakai endpoint yang sama dengan chat)?" "$imgdef"; then
    if [ "$PROV" = "custom" ]; then
      ib_def="$(get_env ARVE_IMAGE_BASE_URL)"; [ -z "$ib_def" ] && ib_def="$(get_env ARVE_BASE_URL)"
      ik_def="$(get_env ARVE_IMAGE_API_KEY)"; [ -z "$ik_def" ] && ik_def="$(get_env ARVE_API_KEY)"
    else
      ib_def="$(get_env ARVE_IMAGE_BASE_URL)"; ik_def="$(get_env ARVE_IMAGE_API_KEY)"
    fi
    while :; do
      v="$(ask "URL endpoint gambar (Enter = pakai URL chat; kosong = OpenAI bila ada key)" "$ib_def")"
      if [ -z "$v" ] || [[ "$v" =~ ^https?://[^[:space:]]+$ ]]; then break; fi
      warn "URL harus diawali http:// atau https://"
    done
    if [ -n "$v" ]; then set_env ARVE_IMAGE_BASE_URL "${v%/}"; else as_user python3 - "$ENV_FILE" <<'PY2'
import sys, pathlib
p = pathlib.Path(sys.argv[1])
if p.exists():
    p.write_text("".join(l for l in p.read_text().splitlines(True) if not l.startswith("ARVE_IMAGE_BASE_URL=")))
PY2
    fi
    v="$(ask "API key gambar (Enter = pakai key chat)" "$ik_def" secret)"
    [ -n "$v" ] && set_env ARVE_IMAGE_API_KEY "$v"
    v="$(ask "Model gambar (Enter = otomatis dipilih)" "$(get_env ARVE_IMAGE_MODEL)")"
    [ -n "$v" ] && set_env ARVE_IMAGE_MODEL "$v"
    ok "generasi gambar diatur (ubah nanti dengan arve config ARVE_IMAGE_*)"
  fi

  echo
  if yes_no "Pakai bot Telegram (chat dari HP, laporan, tombol persetujuan)?" "Y"; then
    v="$(ask "Token bot dari @BotFather" "$(get_env TELEGRAM_BOT_TOKEN)" secret)"; [ -n "$v" ] && set_env TELEGRAM_BOT_TOKEN "$v"
    echo "  ID Telegram kamu: kirim pesan ke @userinfobot, atau kosongkan dulu lalu chat bot-mu (bot akan membalas ID-mu)."
    v="$(ask "ID Telegram yang diizinkan (pisah koma)" "$(get_env TELEGRAM_ALLOWED_USERS)")"; [ -n "$v" ] && set_env TELEGRAM_ALLOWED_USERS "$v"
  fi

  echo
  if yes_no "Aktifkan admin panel web (kelola semua dari browser)?" "Y"; then
    while :; do
      old="$(get_env ARVE_PANEL_PASSWORD)"
      v="$(ask "Password panel (min. 16 karakter)" "$old" secret)"
      # Enter = password lama tetap dipakai (yang lama boleh 8 karakter; ganti dengan: arve panel-password)
      if [ -n "$v" ] && [ "$v" = "$old" ]; then break; fi
      [ ${#v} -ge 16 ] && { set_env ARVE_PANEL_PASSWORD "$v"; break; }
      [ "$INTERACTIVE" = "0" ] && break; warn "minimal 16 karakter"
    done
    v="$(ask "Port panel" "$(get_env ARVE_PANEL_PORT || true)")"; set_env ARVE_PANEL_PORT "${v:-8090}"
  fi
  if yes_no "Aktifkan mode perusahaan (CEO + divisi Riset/Coding/Marketing)?" "N"; then set_env ARVE_COMPANY 1; else set_env ARVE_COMPANY 0; fi
  echo "  Integrasi opsional (Buffer, Composio, Tavily, Jina) diaktifkan nanti lewat perintah,"
  echo "  mis. /buffer <key> di Telegram/terminal, atau dari admin panel."
  v="$(ask "Batas token harian tugas otomatis" "$(get_env ARVE_DAILY_TOKENS)")"; [ -n "$v" ] && set_env ARVE_DAILY_TOKENS "$v"
  v="$(ask "Zona waktu" "$(get_env TZ)")"; [ -n "$v" ] && set_env TZ "$v"
  WORK_DIR="$(ask "Folder kerja agent (tempat proyek/file)" "$WORK_DIR")"
else
  warn "mode tanpa pertanyaan: isi $ENV_FILE secara manual (nano $ENV_FILE)"
fi
WORK_DIR="${WORK_DIR/#\~/$RUN_HOME}"
msg="$(check_workdir "$WORK_DIR" "$RUN_HOME")" || unsafe "$msg"     # validasi ulang jawaban pengguna
WORK_DIR="$(canon "$WORK_DIR")"
if [ -e "$WORK_DIR" ] && ! owned_by_agent "$WORK_DIR"; then unsafe "folder kerja $WORK_DIR bukan milik $RUN_USER"; fi
as_user mkdir -p "$WORK_DIR"
printf '%s\n' "$WORK_DIR" | user_write "$CONF_DIR/workdir"
ok "folder kerja: $WORK_DIR"

# ---------------------------------------------------------------- 4. cek
step "4/6 Cek koneksi"
( cd "$WORK_DIR" && as_user python3 "$APP_DIR/arve_agent.py" --doctor ) || warn "ada yang perlu dibenahi (lihat ✗ di atas)"

# ---------------------------------------------------------------- 5. service 24/7
step "5/6 Jalan 24/7 (systemd)"
SERVICE_DONE=0
if command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
  if [ "$INTERACTIVE" = "0" ] || [ "${ARVE_SKIP_CONFIG:-0}" = "1" ] || yes_no "Pasang sebagai service agar jalan terus & otomatis hidup setelah reboot?" "Y"; then
    ( cd "$WORK_DIR" && HOME="$RUN_HOME" ARVE_SERVICE_USER="$RUN_USER" python3 "$APP_DIR/arve_agent.py" --install-service ) >/dev/null
    if [ "$IS_ROOT" = "1" ]; then
      # tombol "Update" di admin panel: agent membuat file permintaan, systemd (root) menjalankan 'arve update'
      # (kode diambil dari asal yang dikunci; isi file permintaan diabaikan)
      cat > /etc/systemd/system/arve-update.path <<UNIT
[Unit]
Description=ARVE AGENT: permintaan update dari admin panel
[Path]
PathExists=$CONF_DIR/update-request
Unit=arve-update.service
[Install]
WantedBy=multi-user.target
UNIT
      cat > /etc/systemd/system/arve-update.service <<UNIT
[Unit]
Description=ARVE AGENT: update (ambil versi terbaru & pasang ulang)
[Service]
Type=oneshot
ExecStartPre=$(command -v runuser) -u $RUN_USER -- rm -f $CONF_DIR/update-request
ExecStart=$BIN update
Environment=ARVE_NONINTERACTIVE=1 HOME=/root
UNIT
      systemctl reset-failed arve-agent >/dev/null 2>&1 || true   # restart beruntun (update, rollback) tidak kena batas start systemd
      systemctl daemon-reload && systemctl enable --now arve-agent >/dev/null 2>&1 && systemctl restart arve-agent
      systemctl enable --now arve-update.path >/dev/null 2>&1 || warn "update dari panel tidak aktif (arve-update.path)"
      CTL="systemctl"; LOGS="journalctl -u arve-agent -f"
    else
      systemctl --user daemon-reload && systemctl --user enable --now arve-agent >/dev/null 2>&1 && systemctl --user restart arve-agent
      if command -v loginctl >/dev/null 2>&1; then $SUDO loginctl enable-linger "$USER" 2>/dev/null || warn "jalankan: sudo loginctl enable-linger $USER  (agar tetap jalan setelah logout)"; fi
      CTL="systemctl --user"; LOGS="journalctl --user -u arve-agent -f"
    fi
    sleep 2
    if $CTL is-active --quiet arve-agent; then ok "service arve-agent berjalan"; SERVICE_DONE=1; else warn "service belum jalan; cek: $LOGS"; fi
  fi
else
  warn "systemd tidak tersedia (mis. Termux/Docker/WSL lama). Jalankan manual di tmux: tmux new -s arve 'cd $WORK_DIR && arve --telegram'"
fi

# ---------------------------------------------------------------- 6. selesai
step "6/6 Selesai"
cat <<EOF
Program : $APP_DIR/arve_agent.py   (perintah: arve)
User    : $RUN_USER$( [ "$SEP_USER" = "1" ] && echo "  (agent tidak punya hak root)" )
Config  : $ENV_FILE
Data    : $CONF_DIR   (skill, memori, jadwal, perusahaan)
Kerja   : $WORK_DIR

Langkah berikutnya:
  • Chat di terminal     : cd $WORK_DIR && arve
  • Semua perintah       : arve help
  • Ubah konfigurasi     : arve setup  (tanya ulang)  atau  arve config  (edit .env), lalu arve restart
  • Cek ulang koneksi    : arve doctor
  • Update ke versi baru : arve update
EOF
if [ "$SERVICE_DONE" = "1" ]; then
cat <<EOF
  • Status / log service : $CTL status arve-agent   ·   $LOGS
  • Buka Telegram, chat bot-mu, ketik /start
  • Mode perusahaan      : ARVE_COMPANY=1 di .env, lalu /company profil …, /role …, /company run
EOF
fi
if [ -n "$(get_env ARVE_PANEL_PASSWORD)" ]; then
  PORT="$(get_env ARVE_PANEL_PORT)"; PORT="${PORT:-8090}"
cat <<EOF
  • Admin panel          : http://localhost:$PORT  (hanya dari server ini)
      dari laptop/HP lewat SSH tunnel:  ssh -L $PORT:localhost:$PORT $(whoami)@IP_SERVER
      lalu buka http://localhost:$PORT di browser
EOF
fi
cat <<EOF
  • Integrasi opsional   : /buffer <key> · /composio <key> · /tavily <key> · /jina <key>
EOF
