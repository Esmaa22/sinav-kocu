"""Model gerektirmeyen testler. Çalıştır: python -m pytest"""

import io

import pytest

from kocu.arama import ara, kokler
from kocu.demo import DEMO_NOTU, DemoLLM
from kocu.metin import alinti_dogru_mu
from kocu.notlar import EN_UZUN_NOT, PARCA_BOYU, NotHatasi, dosya_oku, parcala
from kocu.promptlar import KLASOR, prompt, surumler
from kocu.semalar import Degerlendirme, Konu, KorCozum, TestSeti
from kocu.zincir import konulari_cikar, puanla, soru_uret, yanlisi_acikla

VT_NOTU = DEMO_NOTU.with_name("veritabani-normalizasyon.md")


@pytest.fixture
def parcalar():
    return parcala(dosya_oku(DEMO_NOTU.name, DEMO_NOTU.read_bytes()))


class SahteLLM(DemoLLM):
    """Belirli şemalar için istenen cevabı döndürür."""

    def __init__(self, yanitlar):
        super().__init__()
        self.yanitlar = yanitlar

    def _cagir(self, sistem, kullanici, sema):
        return sema.model_validate(self.yanitlar[sema])


def ham_soru(**degisen):
    soru = {
        "kaynak_parca": "P1",
        "alinti": "Zarın temelini çift katlı fosfolipit tabakası oluşturur.",
        "soru": "Zarın temeli nedir?",
        "dogru_cevap": "Fosfolipit",
        "celdiriciler": [{"metin": m, "yanilgi": "y"} for m in ("Glikoz", "DNA", "Selüloz")],
    }
    return {"yeterli_bilgi": True, "sorular": [soru | degisen]}


def test_turkce_kokler():
    assert kokler("ZARININ zarından IŞIK") == ["zarın", "zarın", "ışık"]


def test_parcalar_siniri_asmaz_ve_metin_kaybetmez():
    metin = "Birinci cümle burada. " * 200 + "x" * 2500
    parcalar = parcala([("a.txt", metin)])
    assert all(len(p.metin) <= PARCA_BOYU for p in parcalar)
    assert "".join("".join(p.metin for p in parcalar).split()) == "".join(metin.split())


def test_cok_uzun_not_sessizce_kesilmez():
    with pytest.raises(NotHatasi):
        parcala([("a.txt", "a" * (EN_UZUN_NOT + 1))])


def test_dosya_turleri():
    assert dosya_oku("a.txt", "ığüşöç".encode("cp1254")) == [("a.txt", "ığüşöç")]
    from docx import Document

    belge, tampon = Document(), io.BytesIO()
    belge.add_paragraph("önce")
    belge.add_table(1, 2).cell(0, 1).text = "hücre"
    belge.add_paragraph("sonra")
    belge.save(tampon)
    assert dosya_oku("a.docx", tampon.getvalue())[0][1].split() == ["önce", "|", "hücre", "sonra"]
    for ad, veri in [("a.pdf", b"bozuk"), ("a.xyz", b"x"), ("a.txt", b"  ")]:
        with pytest.raises(NotHatasi):
            dosya_oku(ad, veri)


@pytest.mark.parametrize(
    "dosya, sorgu, beklenen",
    [
        (DEMO_NOTU, "sodyum potasyum pompası", "üç sodyum iyonunu"),
        (DEMO_NOTU, "osmozda suyun yönü", "Osmoz, suyun"),
        (DEMO_NOTU, "fagositoz ve pinositoz", "yalancı ayaklarla"),
        (VT_NOTU, "geçişli bağımlılık", "Geçişli bağımlılık, anahtar"),
        (VT_NOTU, "silme anomalisi", "Silme anomalisi, bir"),
    ],
)
def test_arama_dogru_parcayi_basa_koyar(dosya, sorgu, beklenen):
    bulunan = ara(sorgu, parcala(dosya_oku(dosya.name, dosya.read_bytes())))
    assert beklenen in bulunan[0][0].metin


def test_notta_olmayan_konu_modeli_cagirmaz(parcalar):
    llm = DemoLLM()
    konu = Konu(ad="Fransız Devrimi", ozet="", arama_kelimeleri=[])
    assert not soru_uret(llm, parcalar, konu, "test", "orta", 2).yeterli_bilgi
    assert llm.cagrilar == []


def test_alinti_denetimi():
    kaynak = "Zar, seçici geçir-\ngendir ve canlıdır."
    assert alinti_dogru_mu("zar seçici  geçirgendir", kaynak)
    assert not alinti_dogru_mu("zar tam geçirgendir ve", kaynak)
    assert not alinti_dogru_mu("canlıdır", kaynak)  # çok kısa, kanıt sayılmaz


@pytest.mark.parametrize("surum", surumler())
@pytest.mark.parametrize("ad", ["soru_test", "soru_acik", "degerlendir", "acikla"])
def test_promptlar_doluyor(surum, ad):
    alanlar = "kaynak konu zorluk adet onceki soru noktalar cevap dogru yanilgi".split()
    sistem, kullanici = prompt(ad, surum, **dict.fromkeys(alanlar, "{{soru}} metni"))
    assert sistem and "{{soru}} metni" in kullanici  # nottaki {{...}} yeniden işlenmedi
    assert (KLASOR / surum / f"{ad}.md").exists()


@pytest.mark.parametrize(
    "degisen, neden",
    [
        ({"alinti": "Zarın temelini tek katlı tabaka oluşturur."}, "Alıntısı notta geçmiyor"),
        ({"kaynak_parca": "P99"}, "Gösterdiği kaynak parça yok"),
        ({"dogru_cevap": "glikoz"}, "Dört farklı şıkkı yok"),
    ],
)
def test_bozuk_soru_elenir(parcalar, degisen, neden):
    llm = SahteLLM({TestSeti: ham_soru(**degisen)})
    sonuc = soru_uret(llm, parcalar, Konu(ad="zarın yapısı", ozet="", arama_kelimeleri=[]), "test", "orta", 1)
    assert sonuc.sorular == [] and sonuc.elenenler[0][1] == neden


@pytest.mark.parametrize(
    "dogrular, neden",
    [("", "Kör çözümde"), ("yanlış", "Kör çözümde"), ("hepsi", "Birden fazla doğru")],
)
def test_kor_cozum_tutmazsa_soru_elenir(parcalar, dogrular, neden):
    class Cozucu(SahteLLM):
        def _cagir(self, sistem, kullanici, sema):
            if sema is not KorCozum:
                return super()._cagir(sistem, kullanici, sema)
            anahtar = kullanici.split(") Fosfolipit")[0][-1]
            secilen = {"": "", "yanlış": "ABCD".replace(anahtar, "")[0], "hepsi": "ABCD"}[dogrular]
            siklar = [{"harf": h, "gerekce": "", "dogru": h in secilen} for h in "ABCD"]
            return sema.model_validate({"cevaplar": [{"soru_no": 1, "siklar": siklar}]})

    sonuc = soru_uret(Cozucu({TestSeti: ham_soru()}), parcalar, Konu(ad="zarın yapısı", ozet="", arama_kelimeleri=[]), "test", "orta", 1)
    assert sonuc.sorular == [] and neden in sonuc.elenenler[0][1]


def test_puanlama():
    def sonuc(*durumlar, yanlis=""):
        noktalar = [{"nokta": "n", "gerekce": "g", "durum": x} for x in durumlar]
        return Degerlendirme.model_validate({"noktalar": noktalar, "yanlis_bilgi": yanlis, "geri_bildirim": ""})

    assert puanla(sonuc("var", "kismen"), 2) == 75
    assert puanla(sonuc("var", "var", yanlis="hata"), 2) == 80
    assert puanla(sonuc("yok", yanlis="hata"), 1) == 0
    assert puanla(sonuc("var"), 2) == 50  # model bir noktayı atlarsa puan şişmez


@pytest.mark.parametrize("surum", surumler())
def test_demo_bastan_sona(parcalar, surum):
    llm = DemoLLM()
    sayi = 0
    for konu in konulari_cikar(llm, parcalar):
        sonuc = soru_uret(llm, parcalar, konu, "test", "orta", 2, surum)
        assert len(sonuc.sorular) == 2 and not sonuc.elenenler
        for soru in sonuc.sorular:
            for yanlis in soru.yanilgilar:
                assert yanlisi_acikla(llm, soru, yanlis, surum).neden_yanlis
                sayi += 1
    assert sayi == 12


def test_degerlendirme_hatayi_basarisizlik_saymaz():
    """Test aracı: anahtarsız sahte modelde bütün çağrılar hata verir, hiçbiri "kaldı" sayılmaz."""
    import json

    from degerlendirme.calistir import KOK, calistir, ozet_yaz

    class BozukLLM(DemoLLM):
        def _cagir(self, *_):
            raise RuntimeError("kota")

    senaryolar = json.loads((KOK / "degerlendirme" / "senaryolar.json").read_text(encoding="utf-8"))
    kayitlar = calistir(BozukLLM(), senaryolar, ["v1", "v2"], 1)
    assert {k["gecti"] for k in kayitlar} == {None}
    assert "0/0 (7 hata)" in ozet_yaz(kayitlar, "sahte", "-", ["v1", "v2"])
