"""Combo model: satu nama untuk beberapa model, boleh lintas penyedia, seperti "combo" di 9Router.

Satu permintaan dijawab satu model: yang pertama di daftar, dan bila gagal yang berikutnya. Disimpan di
~/.arve/combos.json: {"nama": ["penyedia:model", ...]}. Hanya pemilik yang membuatnya (perintah /combo), dan
permintaan hanya dikirim ke penyedia yang tertulis di combo yang sedang dipakai.
"""
import json
import os
import pathlib
import re
import time

NAME_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,30}")
MODEL_RE = re.compile(r"[\w.:/@+-]{1,120}")
MAX_COMBOS, MAX_MEMBERS = 20, 8
REST = 120                  # detik: anggota yang baru gagal dicoba paling akhir, supaya tidak menunggu tiap pesan
_FAILED = {}                # "penyedia:model" → waktu gagal


def load(path):
    try:
        data = json.loads(pathlib.Path(path).read_text())
        return {str(n): [str(m) for m in ms] for n, ms in data.items() if ms}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def save(path, combos):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(combos, indent=2, ensure_ascii=False))
    tmp.replace(path)


def split(entry):
    """'penyedia:model' → (penyedia, model). Nama model boleh berisi ':' (mis. qwen2.5-coder:7b)."""
    provider, _, model = entry.strip().partition(":")
    return provider.strip().lower(), model.strip()


def parse(text, providers):
    """Daftar anggota dari 'penyedia:model, penyedia:model'. ValueError bila ada yang tidak dikenal."""
    out = []
    for part in re.split(r"\s*(?:,|→|->)\s*|\s+", text.strip()):
        if not part:
            continue
        provider, model = split(part)
        if provider not in providers:
            raise ValueError(f"penyedia '{provider}' tidak dikenal. Pilihan: {', '.join(providers)}")
        if model and not MODEL_RE.fullmatch(model):
            raise ValueError(f"nama model tidak valid: {model[:60]}")
        out.append(f"{provider}:{model}" if model else provider)
    if not out:
        raise ValueError("isi minimal satu model")
    if len(out) > MAX_MEMBERS:
        raise ValueError(f"paling banyak {MAX_MEMBERS} model per combo")
    return out


def order(entries):
    """Urutan percobaan: sesuai daftar, dengan yang baru gagal dipindah ke belakang."""
    now = time.time()
    return sorted(entries, key=lambda e: now - _FAILED.get(e, 0) < REST)


def failed(entry):
    _FAILED[entry] = time.time()


def worked(entry):
    _FAILED.pop(entry, None)
