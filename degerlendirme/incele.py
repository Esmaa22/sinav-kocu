"""Son test kaydındaki model cevaplarını gözle incelemek için ekrana yazar.

  python -m degerlendirme.incele v2
"""

import json
import sys
from pathlib import Path

surum = sys.argv[1] if len(sys.argv) > 1 else "v2"
dosya = max((Path(__file__).parent / "sonuclar").glob("*.json"))
print(f"{dosya.name} · {surum}")

for kayit in json.loads(dosya.read_text(encoding="utf-8"))["kayitlar"]:
    if kayit["surum"] != surum:
        continue
    print(f"\n=== {kayit['senaryo']} ({kayit['ayrinti']})")
    for cagri in kayit["cagrilar"]:
        yanit = cagri["yanit"]
        for s in yanit.get("sorular", []):
            print(f"\nSORU: {s['soru']}\n  + {s['dogru_cevap']}")
            for c in s.get("celdiriciler", []):
                print(f"  - {c['metin']}")
            for n in s.get("beklenen_noktalar", []):
                print(f"  * {n}")
            print(f"  alıntı: {s['alinti']}")
        for alan in ("yanlis_bilgi", "geri_bildirim", "alinti", "neden_yanlis", "dogrusu", "kontrol_sorusu", "kontrol_cevabi"):
            if yanit.get(alan):
                print(f"{alan}: {yanit[alan]}")
