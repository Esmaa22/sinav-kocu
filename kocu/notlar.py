"""Not dosyasını okur ve RAG için parçalara böler."""

import io
import re
from dataclasses import dataclass
from pathlib import Path

PARCA_BOYU = 900  # karakter; yaklaşık bir-iki paragraf
EN_UZUN_NOT = 300_000  # karakter; bunun üstünü sessizce kesmek yerine hata veririz


class NotHatasi(Exception):
    """Kullanıcıya olduğu gibi gösterilebilecek not okuma hatası."""


@dataclass
class Parca:
    kimlik: str  # P1, P2, ...
    metin: str
    yer: str  # "biyoloji.pdf, s. 3" gibi


def dosya_oku(ad: str, veri: bytes) -> list[tuple[str, str]]:
    """Dosyayı (yer, metin) listesine çevirir. PDF'te her sayfa ayrı bir öğedir."""
    uzanti = Path(ad).suffix.lower()
    try:
        if uzanti == ".pdf":
            from pypdf import PdfReader

            sayfalar = PdfReader(io.BytesIO(veri)).pages
            bolumler = [(f"{ad}, s. {i}", s.extract_text() or "") for i, s in enumerate(sayfalar, 1)]
        elif uzanti == ".docx":
            from docx import Document

            bolumler = [(ad, "\n\n".join(_docx_metinleri(Document(io.BytesIO(veri)))))]
        elif uzanti in (".txt", ".md"):
            try:
                metin = veri.decode("utf-8-sig")
            except UnicodeDecodeError:
                metin = veri.decode("cp1254")  # Eski Windows Türkçe kodlaması
            bolumler = [(ad, metin)]
        else:
            raise NotHatasi(f"{ad}: yalnızca PDF, DOCX, TXT ve MD dosyaları okunabilir.")
    except NotHatasi:
        raise
    except Exception as hata:
        raise NotHatasi(f"{ad} okunamadı. Dosya bozuk ya da şifreli olabilir.") from hata

    if not any(metin.strip() for _, metin in bolumler):
        raise NotHatasi(f"{ad} içinde metin bulunamadı. Taranmış (resim) PDF'ler okunamaz.")
    return bolumler


def _docx_metinleri(belge):
    """Paragrafları ve tabloları belgedeki sırasıyla verir."""
    from docx.table import Table

    for oge in belge.iter_inner_content():
        if isinstance(oge, Table):
            yield "\n".join(" | ".join(h.text for h in satir.cells) for satir in oge.rows)
        else:
            yield oge.text


def parcala(bolumler: list[tuple[str, str]]) -> list[Parca]:
    """Paragraf sınırlarını koruyarak ~PARCA_BOYU karakterlik parçalar üretir."""
    if sum(len(metin) for _, metin in bolumler) > EN_UZUN_NOT:
        raise NotHatasi(f"Notlar çok uzun. En fazla {EN_UZUN_NOT:,} karakter yükleyebilirsin; bölüm bölüm dene.")

    parcalar: list[Parca] = []
    for yer, metin in bolumler:
        birikim = ""
        for paragraf in _paragraflar(metin):
            # Yeni başlık yeni parça açar: bir parça iki konuyu karıştırmasın.
            if birikim and (paragraf.startswith("#") or len(birikim) + len(paragraf) >= PARCA_BOYU):
                parcalar.append(Parca(f"P{len(parcalar) + 1}", birikim, yer))
                birikim = ""
            birikim = f"{birikim}\n{paragraf}".strip()
        if birikim:
            parcalar.append(Parca(f"P{len(parcalar) + 1}", birikim, yer))
    return parcalar


def _paragraflar(metin: str):
    for paragraf in re.split(r"\n\s*\n", metin.replace("\r\n", "\n")):
        paragraf = paragraf.strip()
        if len(paragraf) <= PARCA_BOYU:
            if paragraf:
                yield paragraf
            continue
        # Çok uzun paragrafı cümle sonlarından böl.
        birikim = ""
        for cumle in re.split(r"(?<=[.!?])\s+", paragraf):
            while len(cumle) > PARCA_BOYU:  # noktalama içermeyen metin
                if birikim:
                    yield birikim
                    birikim = ""
                kesim = cumle.rfind(" ", 0, PARCA_BOYU)
                kesim = kesim if kesim > 0 else PARCA_BOYU
                yield cumle[:kesim]
                cumle = cumle[kesim:].strip()
            if birikim and len(birikim) + len(cumle) >= PARCA_BOYU:
                yield birikim
                birikim = ""
            birikim = f"{birikim} {cumle}".strip()
        if birikim:
            yield birikim


def etiketle(parcalar: list[Parca]) -> str:
    """Parçaları prompta girecek biçime çevirir."""
    return "\n\n".join(f'<parca id="{p.kimlik}">\n{p.metin}\n</parca>' for p in parcalar)
