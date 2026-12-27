"""RAG'in "retrieval" adımı: BM25 ile konuya en yakın not parçalarını bulur.

Neden embedding değil? BM25 ek bir API gerektirmez, ücretsizdir ve bir parçanın
neden seçildiği açıklanabilir: ortak kelimeler. Türkçe ekler için kelimelerin ilk
5 harfini alırız: "zarının", "zarından" -> "zarın", "zarın".
"""

import math
import re
from collections import Counter

from .metin import kucult
from .notlar import Parca

K1, B = 1.5, 0.75  # BM25'in yaygın varsayılan ayarları
DOLGU = set("ve veya ile için bir bu şu o da de ki mi ne nasıl neden nedir olan olarak gibi daha en çok her".split())


def kokler(metin: str) -> list[str]:
    return [k[:5] for k in re.findall(r"\w+", kucult(metin)) if k not in DOLGU and len(k) > 1]


def ara(sorgu: str, parcalar: list[Parca], adet: int = 4) -> list[tuple[Parca, float]]:
    """Sorguya en yakın parçaları puanıyla döndürür. Hiç eşleşme yoksa liste boştur."""
    belgeler = [Counter(kokler(p.metin)) for p in parcalar]
    if not belgeler:
        return []
    ortalama = sum(b.total() for b in belgeler) / len(belgeler) or 1
    terimler = set(kokler(sorgu))
    gecen = {t: sum(t in b for b in belgeler) for t in terimler}

    sonuc = []
    for parca, belge in zip(parcalar, belgeler):
        puan = 0.0
        for t in terimler:
            if belge[t]:
                nadirlik = math.log(1 + (len(belgeler) - gecen[t] + 0.5) / (gecen[t] + 0.5))
                uzunluk = K1 * (1 - B + B * belge.total() / ortalama)
                puan += nadirlik * belge[t] * (K1 + 1) / (belge[t] + uzunluk)
        if puan > 0:
            sonuc.append((parca, puan))
    return sorted(sonuc, key=lambda x: -x[1])[:adet]
