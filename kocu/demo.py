"""Anahtarsız deneme modu. MODEL ÇALIŞTIRMAZ; ornekler/demo.json'daki elle yazılmış cevapları okur.

Yalnızca arayüzü göstermek içindir, test sonuçlarında kullanılmaz.
"""

import json
import re
from pathlib import Path

from .llm import LLM, LLMHatasi

ORNEKLER = Path(__file__).parent.parent / "ornekler"
DEMO_NOTU = ORNEKLER / "hucre-zari.md"


class DemoLLM(LLM):
    def __init__(self):
        super().__init__(anahtar="", model="demo (hazır cevaplar)")
        self._veri = json.loads((ORNEKLER / "demo.json").read_text(encoding="utf-8"))

    def _cagir(self, sistem, kullanici, sema):
        yanit = getattr(self, f"_{sema.__name__.lower()}", None)
        if yanit is None:
            raise LLMHatasi("Demo modunda bu adım yok. Gerçek kullanım için API anahtarı gir.")
        return sema.model_validate(yanit(kullanici))

    def _konulistesi(self, _):
        return {"konular": self._veri["konular"]}

    def _testseti(self, kullanici):
        parcalar = re.findall(r'<parca id="(\w+)">\n(.*?)\n</parca>', kullanici, re.DOTALL)
        sorular = [
            s | {"kaynak_parca": next(k for k, metin in parcalar if s["alinti"] in metin)}
            for s in self._veri["sorular"]
            if f"Konu: {s['konu']}\n" in kullanici and f"- {s['soru']}" not in kullanici
        ]
        return {"yeterli_bilgi": bool(sorular), "sorular": sorular}

    def _korcozum(self, kullanici):
        cevaplar = []
        for no, blok in re.findall(r"Soru (\d+): (.*?)(?=\n\nSoru |\n</sorular>)", kullanici, re.DOTALL):
            soru = next(s for s in self._veri["sorular"] if blok.startswith(s["soru"]))
            harf = re.search(rf"^([A-D])\) {re.escape(soru['dogru_cevap'])}$", blok, re.MULTILINE)
            cevaplar.append({"soru_no": int(no), "siklar": [{"harf": h, "gerekce": "", "dogru": h == harf.group(1)} for h in "ABCD"]})
        return {"cevaplar": cevaplar}

    def _aciklama(self, kullanici):
        soru = next(s for s in self._veri["sorular"] if s["soru"] in kullanici)
        cevap = kullanici.split("Öğrencinin cevabı: ")[-1].split("<ogrenci_cevabi>\n")[-1]
        secilen = next(c for c in soru["celdiriciler"] if cevap.startswith(c["metin"]))
        return soru | {"neden_yanlis": secilen["neden"]}
