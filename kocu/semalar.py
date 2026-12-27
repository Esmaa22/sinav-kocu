"""Structured Output: modelin döndürmek zorunda olduğu JSON şekilleri.

Alanların sırası önemlidir. Model JSON'u yukarıdan aşağıya yazar; `alinti` alanı
sorudan önce geldiği için model önce nottan kanıtı seçer, soruyu ona göre kurar.
"""

from typing import Literal

from pydantic import BaseModel


class Konu(BaseModel):
    ad: str
    ozet: str
    arama_kelimeleri: list[str]


class KonuListesi(BaseModel):
    konular: list[Konu]


class Celdirici(BaseModel):
    metin: str
    yanilgi: str  # Bu şıkkı seçen öğrenci neyi yanlış biliyor?


class TestSorusu(BaseModel):
    kaynak_parca: str
    alinti: str
    soru: str
    dogru_cevap: str
    celdiriciler: list[Celdirici]


class TestSeti(BaseModel):
    __test__ = False  # pytest bunu test sınıfı sanmasın
    yeterli_bilgi: bool
    sorular: list[TestSorusu]


class AcikSoru(BaseModel):
    kaynak_parca: str
    alinti: str
    soru: str
    beklenen_noktalar: list[str]
    dogru_cevap: str


class AcikSet(BaseModel):
    yeterli_bilgi: bool
    sorular: list[AcikSoru]


class SikKarari(BaseModel):
    harf: Literal["A", "B", "C", "D"]
    gerekce: str  # Karardan önce gelir: model önce düşünür, sonra karar verir.
    dogru: bool


class KorCevap(BaseModel):
    soru_no: int
    siklar: list[SikKarari]


class KorCozum(BaseModel):
    cevaplar: list[KorCevap]


class Nokta(BaseModel):
    nokta: str
    gerekce: str
    durum: Literal["var", "kismen", "yok"]


class Degerlendirme(BaseModel):
    noktalar: list[Nokta]
    yanlis_bilgi: str  # Yoksa boş metin
    geri_bildirim: str


class Aciklama(BaseModel):
    alinti: str
    neden_yanlis: str
    dogrusu: str
    kontrol_sorusu: str
    kontrol_cevabi: str
