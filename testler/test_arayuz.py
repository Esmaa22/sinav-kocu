"""Açık uçlu akışı arayüzde baştan sona dener. Model yerine sabit cevaplar kullanılır."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from kocu.demo import DEMO_NOTU
from kocu.llm import LLM
from kocu.notlar import dosya_oku, parcala
from kocu.semalar import Konu

ALINTI = "Osmoz, suyun seçici geçirgen bir zardan geçerek yayılmasıdır."
PARCALAR = parcala(dosya_oku(DEMO_NOTU.name, DEMO_NOTU.read_bytes()))
KAYNAK = next(p.kimlik for p in PARCALAR if ALINTI in p.metin)
YANITLAR = {
    "AcikSet": {
        "yeterli_bilgi": True,
        "sorular": [
            {"kaynak_parca": KAYNAK, "alinti": ALINTI, "soru": "Osmozu açıkla.",
             "beklenen_noktalar": ["Su geçer", "Zar seçici geçirgendir"], "dogru_cevap": "Örnek"}
        ],
    },
    "Degerlendirme": {
        "noktalar": [
            {"nokta": "Su geçer", "gerekce": "Yazmış", "durum": "var"},
            {"nokta": "Zar seçici geçirgendir", "gerekce": "Yazmamış", "durum": "yok"},
        ],
        "yanlis_bilgi": "", "geri_bildirim": "Zarı da anlat.",
    },
    "Aciklama": {"alinti": ALINTI, "neden_yanlis": "Zar eksik.", "dogrusu": "Zar da gerekir.",
                 "kontrol_sorusu": "Zar olmasaydı?", "kontrol_cevabi": "Difüzyon olurdu."},
}


def dugme(at, ad):
    next(b for b in at.button if b.label == ad).click().run()
    assert not at.exception


def test_acik_uclu_akis(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(LLM, "_cagir", lambda self, s, k, sema: sema.model_validate(YANITLAR[sema.__name__]))
    at = AppTest.from_file(str(Path(__file__).parent.parent / "app.py")).run()
    at.session_state.parcalar = PARCALAR
    at.session_state.konular = [Konu(ad="Osmoz", ozet="Su geçişi", arama_kelimeleri=["osmoz"])]
    at.run()
    next(s for s in at.selectbox if s.label == "Soru türü").set_value("Açık uçlu").run()
    dugme(at, "Sınavı hazırla")
    at.text_area[0].set_value("Su geçer.")
    dugme(at, "Cevapla")
    assert "Puan: 50 / 100" in at.error[0].value
    dugme(at, "Sonucu gör")
    assert at.metric[0].value == "50 / 100"
    dugme(at, "Zayıf konulardan yeni sınav")  # aynı soru gelirse denetim eler
    assert "denetimden geçemedi" in at.error[0].value
    at.toggle[0].set_value(True).run()  # moda geçince eski sınav temizlenir
    assert at.session_state.konular == [] and not at.exception
