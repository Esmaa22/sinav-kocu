"""Prompt zinciri: her adım bir öncekinin çıktısını kullanır.

  notlar -> [1] konuları çıkar -> [2] ilgili parçaları bul (kod, BM25)
         -> [3] soru üret -> [4] denetle (kod + kör çözüm) -> öğrenci cevaplar
         -> [5] açık uçlu cevabı değerlendir -> [6] yanlışı açıkla
"""

import random
from dataclasses import dataclass, field

from .arama import ara
from .llm import LLM
from .metin import alinti_dogru_mu, sadelestir
from .notlar import Parca, etiketle
from .promptlar import VARSAYILAN_SURUM, prompt
from .semalar import AcikSet, Aciklama, Degerlendirme, Konu, KonuListesi, KorCozum, TestSeti

HARFLER = "ABCD"
YANLIS_BILGI_KESINTISI = 20


@dataclass
class Soru:
    """Öğrenciye gösterilen, denetimden geçmiş soru."""

    tur: str  # "test" ya da "acik"
    konu: str
    zorluk: str
    metin: str
    dogru_cevap: str
    alinti: str
    kaynaklar: list[Parca]
    kaynak: Parca
    secenekler: list[str] = field(default_factory=list)
    yanilgilar: dict[str, str] = field(default_factory=dict)
    beklenen_noktalar: list[str] = field(default_factory=list)


@dataclass
class UretimSonucu:
    sorular: list[Soru]
    elenenler: list[tuple[str, str]]  # (soru metni, elenme nedeni)
    yeterli_bilgi: bool


def konulari_cikar(llm: LLM, parcalar: list[Parca]) -> list[Konu]:
    sistem, kullanici = prompt("konu_cikar", "ortak", notlar=etiketle(parcalar))
    return llm.sor("1. Konuları çıkar", sistem, kullanici, KonuListesi).konular


def soru_uret(
    llm: LLM,
    parcalar: list[Parca],
    konu: Konu,
    tur: str,
    zorluk: str,
    adet: int,
    surum: str = VARSAYILAN_SURUM,
    onceki_sorular: list[str] = (),
) -> UretimSonucu:
    bulunan = [p for p, _ in ara(" ".join([konu.ad, *konu.arama_kelimeleri]), parcalar)]
    if not bulunan:
        return UretimSonucu([], [], False)  # Notta geçmeyen konu için modeli hiç çağırma.

    sistem, kullanici = prompt(
        "soru_test" if tur == "test" else "soru_acik",
        surum,
        kaynak=etiketle(bulunan),
        konu=konu.ad,
        zorluk=zorluk,
        adet=adet,
        onceki="\n".join(f"- {s}" for s in onceki_sorular) or "- (yok)",
    )
    seti = llm.sor("3. Soru üret", sistem, kullanici, TestSeti if tur == "test" else AcikSet)
    if not seti.yeterli_bilgi:
        return UretimSonucu([], [], False)

    sorular, elenenler = [], []
    for ham in seti.sorular[:adet]:
        kaynak = next((p for p in bulunan if p.kimlik == ham.kaynak_parca), None)
        neden = _kod_denetimi(ham, kaynak, tur, [*onceki_sorular, *(s.metin for s in sorular)])
        if neden:
            elenenler.append((ham.soru, neden))
            continue
        ortak = dict(konu=konu.ad, zorluk=zorluk, metin=ham.soru, dogru_cevap=ham.dogru_cevap)
        ortak |= dict(alinti=ham.alinti, kaynak=kaynak, kaynaklar=bulunan)
        if tur == "test":
            secenekler = [ham.dogru_cevap, *(c.metin for c in ham.celdiriciler)]
            random.shuffle(secenekler)  # Doğru şık hep aynı harfe gelmesin.
            yanilgilar = {c.metin: c.yanilgi for c in ham.celdiriciler}
            sorular.append(Soru("test", secenekler=secenekler, yanilgilar=yanilgilar, **ortak))
        else:
            sorular.append(Soru("acik", beklenen_noktalar=ham.beklenen_noktalar, **ortak))

    if tur == "test" and sorular:
        sorular, tutarsiz = kor_denetim(llm, sorular)
        elenenler += tutarsiz
    return UretimSonucu(sorular, elenenler, True)


def _kod_denetimi(ham, kaynak: Parca | None, tur: str, eski: list[str]) -> str:
    """Kodla kesin olarak kontrol edilebilenler. Sorun yoksa boş metin döner."""
    if kaynak is None:
        return "Gösterdiği kaynak parça yok"
    if not alinti_dogru_mu(ham.alinti, kaynak.metin):
        return "Alıntısı notta geçmiyor"
    if sadelestir(ham.soru) in {sadelestir(s) for s in eski}:
        return "Aynı soru daha önce soruldu"
    if tur == "test":
        siklar = {sadelestir(s) for s in [ham.dogru_cevap, *(c.metin for c in ham.celdiriciler)]}
        if len(ham.celdiriciler) != 3 or len(siklar) != 4:
            return "Dört farklı şıkkı yok"
    elif not ham.beklenen_noktalar:
        return "Puanlama noktaları yok"
    return ""


def kor_denetim(llm: LLM, sorular: list[Soru]) -> tuple[list[Soru], list[tuple[str, str]]]:
    """Model kendi sorusunu cevap anahtarını görmeden çözer. Tutmazsa soru belirsizdir."""
    metin = "\n\n".join(
        f"Soru {i}: {s.metin}\n" + "\n".join(f"{h}) {m}" for h, m in zip(HARFLER, s.secenekler))
        for i, s in enumerate(sorular, 1)
    )
    sistem, kullanici = prompt("kor_coz", "ortak", kaynak=etiketle(sorular[0].kaynaklar), sorular=metin)
    cozum = llm.sor("4. Kör çözümle denetle", sistem, kullanici, KorCozum)
    dogrular = {c.soru_no: {s.harf for s in c.siklar if s.dogru} for c in cozum.cevaplar}

    gecen, elenen = [], []
    for i, soru in enumerate(sorular, 1):
        anahtar = HARFLER[soru.secenekler.index(soru.dogru_cevap)]
        bulunan = dogrular.get(i, set())
        if bulunan == {anahtar}:
            gecen.append(soru)
        elif anahtar in bulunan:
            elenen.append((soru.metin, "Birden fazla doğru şık var"))
        else:
            elenen.append((soru.metin, "Kör çözümde cevap anahtarı doğrulanamadı"))
    return gecen, elenen


def cevabi_degerlendir(
    llm: LLM, soru: Soru, cevap: str, surum: str = VARSAYILAN_SURUM
) -> tuple[int, Degerlendirme | None]:
    """Açık uçlu cevabı değerlendirir. Puanı model değil kod hesaplar."""
    if not cevap.strip():
        return 0, None
    sistem, kullanici = prompt(
        "degerlendir",
        surum,
        kaynak=etiketle([soru.kaynak]),
        soru=soru.metin,
        noktalar="\n".join(f"{i}. {n}" for i, n in enumerate(soru.beklenen_noktalar, 1)),
        cevap=cevap,
    )
    sonuc = llm.sor("5. Cevabı değerlendir", sistem, kullanici, Degerlendirme)
    return puanla(sonuc, len(soru.beklenen_noktalar)), sonuc


def puanla(sonuc: Degerlendirme, nokta_sayisi: int) -> int:
    kazanilan = sum({"var": 1, "kismen": 0.5, "yok": 0}[n.durum] for n in sonuc.noktalar[:nokta_sayisi])
    puan = 100 * kazanilan / nokta_sayisi
    if sonuc.yanlis_bilgi.strip():
        puan -= YANLIS_BILGI_KESINTISI
    return max(0, round(puan))


def yanlisi_acikla(llm: LLM, soru: Soru, cevap: str, surum: str = VARSAYILAN_SURUM) -> Aciklama:
    sistem, kullanici = prompt(
        "acikla",
        surum,
        kaynak=etiketle([soru.kaynak]),
        soru=soru.metin,
        dogru=soru.dogru_cevap,
        cevap=cevap.strip() or "(boş bıraktı)",
        yanilgi=soru.yanilgilar.get(cevap) or "(bilinmiyor)",
    )
    return llm.sor("6. Yanlışı açıkla", sistem, kullanici, Aciklama)
