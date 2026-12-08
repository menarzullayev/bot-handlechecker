"""Variant A: uzbek-text-tools / HuggingFace word_freq.json yuklash."""

from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path
from typing import Any

HF_REPO = "Umid0708/uzbek-word-freq"
HF_FILENAME = "word_freq.json"
DEFAULT_DATA_DIR = Path(__file__).resolve().parents[3] / "data"
RAW_PATH = DEFAULT_DATA_DIR / "raw" / "word_freq.json"
META_PATH = DEFAULT_DATA_DIR / "raw" / "word_freq.meta.json"


def resolve_word_freq_source() -> Path:
    """uzbek-text-tools paketidagi word_freq.json yo'lini topish."""
    spec = importlib.util.find_spec("uzbek_text_tools")
    if spec is None or not spec.origin:
        raise FileNotFoundError(
            "uzbek-text-tools o'rnatilmagan. Avval: pip install uzbek-text-tools"
        )
    path = Path(spec.origin).parent / "data" / "word_freq.json"
    if not path.is_file():
        raise FileNotFoundError(f"word_freq.json topilmadi: {path}")
    return path


def _try_hf_download(dest: Path) -> Path | None:
    try:
        from huggingface_hub import hf_hub_download

        cached = hf_hub_download(
            repo_id=HF_REPO,
            filename=HF_FILENAME,
            repo_type="dataset",
            local_dir=str(dest.parent),
        )
        downloaded = Path(cached)
        if downloaded.is_file():
            return downloaded
    except Exception:
        return None
    return None


def fetch_word_freq(
    *,
    dest: Path | None = None,
    try_hf: bool = True,
) -> dict[str, Any]:
    """
    word_freq.json ni data/raw/ ga nusxalaydi.

    Tartib: HF (mavjud bo'lsa) → uzbek-text-tools paketi.
    """
    dest = dest or RAW_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)

    source: Path | None = None
    source_kind = "uzbek-text-tools"

    if try_hf:
        hf_file = _try_hf_download(dest)
        if hf_file and hf_file.is_file():
            source = hf_file
            source_kind = "huggingface"

    if source is None:
        source = resolve_word_freq_source()
        shutil.copy2(source, dest)
    elif source.resolve() != dest.resolve():
        shutil.copy2(source, dest)

    with dest.open(encoding="utf-8") as f:
        data: dict[str, int] = json.load(f)

    meta = {
        "source_kind": source_kind,
        "source_path": str(source),
        "dest_path": str(dest),
        "word_count": len(data),
        "hf_repo": HF_REPO if source_kind == "huggingface" else None,
    }
    META_PATH.parent.mkdir(parents=True, exist_ok=True)
    META_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return meta


def load_word_freq(path: Path | None = None) -> dict[str, int]:
    path = path or RAW_PATH
    if not path.is_file():
        fetch_word_freq(dest=path)
    with path.open(encoding="utf-8") as f:
        data: dict[str, int] = json.load(f)
    return data
