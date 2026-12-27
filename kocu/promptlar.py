"""Prompt dosyalarını okur ve {{degisken}} yerlerini doldurur.

Promptlar kodun içinde değil promptlar/ klasöründedir: sürümler yan yana
karşılaştırılabilir ve kodu bilmeyen biri de okuyabilir.
"""

import re
from pathlib import Path

KLASOR = Path(__file__).parent.parent / "promptlar"
VARSAYILAN_SURUM = "v2"


def surumler() -> list[str]:
    return sorted(p.name for p in KLASOR.glob("v*") if p.is_dir())


def prompt(ad: str, surum: str, **degerler) -> tuple[str, str]:
    """(sistem, kullanıcı) mesajlarını döndürür."""
    metin = (KLASOR / surum / f"{ad}.md").read_text(encoding="utf-8")
    _, sistem, kullanici = re.split(r"^# (?:SİSTEM|KULLANICI)[ \t]*$", metin, flags=re.MULTILINE)
    # Tek geçişte doldurulur: notların içinde {{...}} geçse bile yeniden işlenmez.
    doldur = lambda m: re.sub(r"\{\{(\w+)\}\}", lambda e: str(degerler[e.group(1)]), m).strip()
    return doldur(sistem), doldur(kullanici)
