"""Türkçe metin için küçük yardımcılar."""

import re
import unicodedata


def kucult(metin: str) -> str:
    """Python'un lower() işlevi I harfini i yapar; Türkçede ı olmalı."""
    return metin.replace("I", "ı").replace("İ", "i").lower()


def sadelestir(metin: str) -> str:
    """Alıntı karşılaştırması için: büyük/küçük harf, boşluk ve işaret farkını yok sayar."""
    metin = unicodedata.normalize("NFKC", metin)
    metin = re.sub(r"-\s*\n\s*", "", metin)  # PDF'te satır sonunda bölünen kelime
    return " ".join(re.findall(r"\w+", kucult(metin)))


def alinti_dogru_mu(alinti: str, kaynak: str) -> bool:
    """Modelin alıntısı kaynakta gerçekten kelimesi kelimesine geçiyor mu?"""
    aranan = sadelestir(alinti)
    if len(aranan.split()) < 3:
        return False
    return f" {aranan} " in f" {sadelestir(kaynak)} "
