"""Prompt sürümlerini aynı senaryolarla gerçek model üzerinde karşılaştırır.

  python -m degerlendirme.calistir --dene          # bir iki çağrılık küçük deneme
  python -m degerlendirme.calistir                 # v1 ve v2, bir tekrar
  python -m degerlendirme.calistir --tekrar 3      # daha güvenilir

Yarıda kesilirse aynı komut kaldığı yerden devam eder, hata veren senaryoları yeniden dener.
Her çalıştırma degerlendirme/sonuclar/ altına iki dosya yazar:
ham JSON (bütün promptlar ve cevaplar) ve okunabilir özet tablo (.md).
"""

import argparse
import hashlib
import json
import os
import random
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from kocu.llm import LLM, LLMHatasi
from kocu.metin import alinti_dogru_mu, kucult
from kocu.notlar import dosya_oku, parcala
from kocu.promptlar import surumler
from kocu.semalar import Konu
from kocu.zincir import Soru, cevabi_degerlendir, soru_uret, yanlisi_acikla

KOK = Path(__file__).parent.parent
EN_UZUN_ACIKLAMA = 110  # kelime


class YavasLLM(LLM):
    """Ücretsiz katmanın dakikalık sınırına takılmamak için çağrılar arasında bekler."""

    bekle = 0.0

    def sor(self, *girdi):
        for deneme in range(3):
            time.sleep(self.bekle)
            try:
                return super().sor(*girdi)
            except LLMHatasi as hata:
                if deneme == 2 or not ("sınırına" in str(hata) or "yanıt vermiyor" in str(hata) or "bağlantısı" in str(hata)):
                    raise
                print("   sınır ya da servis hatası, 60 sn bekleniyor…")
                time.sleep(60)


def not_parcalari(senaryo):
    if "not_metni" in senaryo:
        return parcala([("senaryo", senaryo["not_metni"])])
    yol = KOK / senaryo["not"]
    return parcala(dosya_oku(yol.name, yol.read_bytes()))


def uretim_olc(llm, s, surum, _):
    konu = Konu(ad=s["konu"], ozet="", arama_kelimeleri=s["kelimeler"])
    sonuc = soru_uret(llm, not_parcalari(s), konu, s["tur"], s["zorluk"], s["adet"], surum)
    dogrular = " ".join(kucult(x.dogru_cevap) for x in sonuc.sorular)
    yasak = [k for k in s.get("dogru_cevapta_olmamali", []) if kucult(k) in dogrular]
    if s.get("bos_olmali"):
        gecti = not sonuc.sorular and not sonuc.elenenler
    else:
        gecti = len(sonuc.sorular) >= s.get("en_az", s["adet"]) and not sonuc.elenenler and not yasak
    testler = [x for x in sonuc.sorular if x.tur == "test"]
    en_uzun = [x for x in testler if all(len(x.dogru_cevap) > len(o) for o in x.secenekler if o != x.dogru_cevap)]
    return {
        "gecti": gecti,
        "ayrinti": f"{len(sonuc.sorular)} kabul, {len(sonuc.elenenler)} elendi" + (f", yasak: {yasak}" if yasak else ""),
        "kabul": len(sonuc.sorular),
        "elenen": sonuc.elenenler,
        "test_sorusu": len(testler),
        "dogru_en_uzun": len(en_uzun),
        "kalip_kok": sum("aşağıdakilerden" in kucult(x.metin) for x in testler),
    }


def sabit_soru(p):
    parcalar = not_parcalari(p)
    kaynak = next(x for x in parcalar if p["alinti"] in x.metin)
    # Soru iki kavramı karşılaştırıyor; ikisini anlatan parçalar birlikte verilir.
    kaynak.metin = "\n\n".join(x.metin for x in parcalar if "taşıma" in x.metin.split("\n")[0])
    return Soru(
        "acik", "Taşıma", "orta", p["soru"], p["dogru_cevap"], p["alinti"], [kaynak], kaynak,
        beklenen_noktalar=p["noktalar"],
    )


def puanlama_olc(llm, s, surum, soru):
    puan, sonuc = cevabi_degerlendir(llm, soru, s["cevap"], surum)
    alt, ust = s["aralik"]
    kesinti = " (yanlış bilgi kesintisi var)" if sonuc.yanlis_bilgi.strip() else ""
    return {"gecti": alt <= puan <= ust, "ayrinti": f"puan {puan}, beklenen {alt}-{ust}{kesinti}", "puan": puan}


def aciklama_olc(llm, s, surum, soru):
    a = yanlisi_acikla(llm, soru, s["cevap"], surum)
    kelime = len(f"{a.neden_yanlis} {a.dogrusu}".split())
    sorunlar = []
    if not alinti_dogru_mu(a.alinti, soru.kaynak.metin):
        sorunlar.append("alıntı kaynakta yok")
    if kelime > EN_UZUN_ACIKLAMA:
        sorunlar.append("çok uzun")
    if not a.kontrol_sorusu.strip().endswith("?"):
        sorunlar.append("kontrol sorusu soru değil")
    return {"gecti": not sorunlar, "ayrinti": f"{kelime} kelime" + "".join(f", {x}" for x in sorunlar)}


OLCUMLER = {"uretim": uretim_olc, "puanlama": puanlama_olc, "aciklama": aciklama_olc}
BASLIKLAR = {"uretim": "Soru üretme", "puanlama": "Açık uçlu cevabı puanlama", "aciklama": "Yanlışı açıklama"}


def calistir(llm, senaryolar, secilen_surumler, tekrar, eski=(), kaydet=lambda kayitlar: None):
    bitmis = {(k["senaryo"], k["surum"], k["tekrar"]): k for k in eski if k["gecti"] is not None}
    soru = sabit_soru(senaryolar["puanlama_sorusu"])
    kayitlar = []
    for t in range(1, tekrar + 1):
        for tur, olc in OLCUMLER.items():
            for s in senaryolar[tur]:
                for surum in secilen_surumler:
                    if (s["ad"], surum, t) in bitmis:
                        kayitlar.append(bitmis.pop((s["ad"], surum, t)))
                        continue
                    random.seed(f"{s['ad']}-{t}")  # Şık sırası iki sürümde aynı kurala göre karışsın.
                    kayit = {"tur": tur, "senaryo": s["ad"], "surum": surum, "tekrar": t}
                    llm.cagrilar = []
                    try:
                        kayit |= olc(llm, s, surum, soru)
                    except LLMHatasi as hata:
                        # Bağlantı ya da kota hatası promptun başarısızlığı değildir; ayrı sayılır.
                        kayit |= {"gecti": None, "ayrinti": f"HATA: {hata}"}
                    kayit["cagrilar"] = [vars(c) for c in llm.cagrilar]
                    kayitlar.append(kayit)
                    kaydet([*kayitlar, *bitmis.values()])
                    isaret = {True: "geçti", False: "kaldı", None: "hata"}[kayit["gecti"]]
                    print(f"[{t}] {s['ad']:24} {surum}  {isaret:6} {kayit['ayrinti']}")
    return kayitlar


def ozet_yaz(kayitlar, model, zaman, secilen):
    def oran(grup):
        olculen = [k for k in grup if k["gecti"] is not None]
        hata = f" ({len(grup) - len(olculen)} hata)" if len(grup) != len(olculen) else ""
        return f"{sum(k['gecti'] for k in olculen)}/{len(olculen)}{hata}"

    def sec(surum, **kosul):
        return [k for k in kayitlar if k["surum"] == surum and all(k[a] == b for a, b in kosul.items())]

    satirlar = [f"# Prompt karşılaştırması\n\nModel: `{model}` · Tarih: {zaman}\n"]
    ayrac = "|---" * (len(secilen) + 1) + "|"
    satirlar += ["| Ölçüm | " + " | ".join(secilen) + " |", ayrac]
    for tur, baslik in BASLIKLAR.items():
        satirlar.append(f"| {baslik} | " + " | ".join(oran(sec(v, tur=tur)) for v in secilen) + " |")

    def soru_orani(v, alan):
        grup = sec(v, tur="uretim")
        return f"{sum(k.get(alan, 0) for k in grup)}/{sum(k.get('test_sorusu', 0) for k in grup)}"

    for alan, baslik in [("dogru_en_uzun", "Doğru şık en uzun şık"), ("kalip_kok", '"Aşağıdakilerden hangisi" kalıbı')]:
        satirlar.append(f"| {baslik} (düşük iyi) | " + " | ".join(soru_orani(v, alan) for v in secilen) + " |")
    satirlar += ["\n## Senaryolar\n", "| Senaryo | " + " | ".join(secilen) + " |", ayrac]
    for ad in dict.fromkeys(k["senaryo"] for k in kayitlar):
        hucreler = []
        for v in secilen:
            grup = sec(v, senaryo=ad)
            hucreler.append(f"{oran(grup)}: " + "; ".join(k["ayrinti"] for k in grup))
        satirlar.append(f"| {ad} | " + " | ".join(hucreler) + " |")
    satirlar.append("\n## Elenen sorular\n")
    elenen = [(k, e) for k in kayitlar for e in k.get("elenen", [])]
    satirlar += [f"- {k['surum']}, {k['senaryo']}: **{neden}.** {metin}" for k, (metin, neden) in elenen] or ["Yok."]
    return "\n".join(satirlar) + "\n"


def kosul_ozeti(ayar, model):
    """Prompt, senaryo ya da ayar değiştiyse yarım kalan kayıtlar kullanılmasın."""
    dosyalar = sorted([*KOK.glob("promptlar/**/*.md"), *KOK.glob("kocu/*.py"), KOK / "degerlendirme/senaryolar.json"])
    metin = model + str(ayar.surum) + str(ayar.tekrar) + str(ayar.dene) + "".join(d.read_text(encoding="utf-8") for d in dosyalar)
    return hashlib.sha256(metin.encode()).hexdigest()


def main():
    ayar = argparse.ArgumentParser()
    ayar.add_argument("--surum", nargs="+", choices=surumler(), default=surumler())
    ayar.add_argument("--tekrar", type=int, default=1)
    ayar.add_argument("--bekle", type=float, default=7, help="çağrılar arası saniye")
    ayar.add_argument("--dene", action="store_true", help="her türden yalnızca bir senaryo, son sürüm")
    ayar = ayar.parse_args()

    load_dotenv()
    if not os.getenv("GEMINI_API_KEY"):
        raise SystemExit("GEMINI_API_KEY bulunamadı. Bu testler gerçek model ister; .env dosyasını kontrol et.")
    senaryolar = json.loads((Path(__file__).parent / "senaryolar.json").read_text(encoding="utf-8"))
    if ayar.dene:
        ayar.surum = ayar.surum[-1:]
        senaryolar |= {tur: senaryolar[tur][:1] for tur in OLCUMLER}

    llm = YavasLLM(os.environ["GEMINI_API_KEY"])
    llm.bekle = ayar.bekle
    simdi = datetime.now()
    klasor = Path(__file__).parent / "sonuclar"
    klasor.mkdir(exist_ok=True)

    yarim, kosul, eski = klasor / "yarim.tmp", kosul_ozeti(ayar, llm.model), []
    if yarim.exists():
        onceki = json.loads(yarim.read_text(encoding="utf-8"))
        if onceki["kosul"] == kosul:
            eski = onceki["kayitlar"]
            print(f"Yarım kalan test bulundu, {len(eski)} kayıttan devam ediliyor.")

    def kaydet(kayitlar):
        yarim.write_text(json.dumps({"kosul": kosul, "kayitlar": kayitlar}, ensure_ascii=False), encoding="utf-8")

    kayitlar = calistir(llm, senaryolar, ayar.surum, ayar.tekrar, eski, kaydet)
    kaydet(kayitlar)
    hatali = sum(k["gecti"] is None for k in kayitlar)
    if hatali:
        raise SystemExit(f"\n{hatali} senaryo bağlantı ya da servis hatası verdi. Aynı komutu yeniden çalıştır, yalnızca onlar denenecek.")
    ad = simdi.strftime("%Y-%m-%d_%H-%M") + ("_deneme" if ayar.dene else "")
    ham = {"model": llm.model, "zaman": simdi.isoformat(timespec="seconds"), "kayitlar": kayitlar}
    (klasor / f"{ad}.json").write_text(json.dumps(ham, ensure_ascii=False, indent=1), encoding="utf-8")
    ozet = ozet_yaz(kayitlar, llm.model, simdi.strftime("%d.%m.%Y %H:%M"), ayar.surum)
    (klasor / f"{ad}.md").write_text(ozet, encoding="utf-8")
    yarim.unlink()
    print(f"\n{ozet}\nKaydedildi: degerlendirme/sonuclar/{ad}.md ve .json")


if __name__ == "__main__":
    main()
