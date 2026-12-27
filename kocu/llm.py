"""Bütün model çağrıları buradan geçer.

Başka bir sağlayıcıya geçmek için yalnızca _cagir() işlevini değiştirmek yeterlidir.
"""

import os
import time
from dataclasses import dataclass, field

from pydantic import BaseModel, ValidationError

EN_COK_TOKEN = 16_000
BEKLEME_SINIRI = 60_000  # milisaniye; model yoğunsa ekran donup kalmasın

VARSAYILAN_MODEL = "gemini-3.5-flash-lite"


class LLMHatasi(Exception):
    """Kullanıcıya gösterilebilecek model hatası."""


@dataclass
class Cagri:
    """Arayüzdeki "Perde arkası" sekmesi ve test kayıtları için bir çağrının izi."""

    adim: str
    sistem: str
    kullanici: str
    yanit: dict
    sure: float


@dataclass
class LLM:
    anahtar: str = field(repr=False)
    model: str = ""
    cagrilar: list[Cagri] = field(default_factory=list)

    def __post_init__(self):
        self.model = self.model or os.getenv("GEMINI_MODEL") or VARSAYILAN_MODEL

    def sor(self, adim: str, sistem: str, kullanici: str, sema: type[BaseModel]):
        """Modele sorar, cevabı şemaya uygun nesne olarak döndürür."""
        baslangic = time.time()
        try:
            sonuc = self._cagir(sistem, kullanici, sema)
        except LLMHatasi:
            raise
        except ValidationError as hata:
            raise LLMHatasi("Model beklenen biçimde cevap vermedi. Tekrar dene.") from hata
        except Exception as hata:
            raise LLMHatasi(_hata_metni(hata)) from hata
        self.cagrilar.append(Cagri(adim, sistem, kullanici, sonuc.model_dump(), time.time() - baslangic))
        return sonuc

    def _cagir(self, sistem: str, kullanici: str, sema: type[BaseModel]):
        from google import genai

        ayar = {"timeout": BEKLEME_SINIRI, "retry_options": {"attempts": 2}}
        with genai.Client(api_key=self.anahtar, http_options=ayar) as istemci:
            yanit = istemci.models.generate_content(
                model=self.model,
                contents=kullanici,
                config={
                    "system_instruction": sistem,
                    "max_output_tokens": EN_COK_TOKEN,
                    "response_mime_type": "application/json",
                    "response_json_schema": sema.model_json_schema(),
                },
            )
        if not yanit.text:
            raise LLMHatasi("Model boş cevap verdi. Tekrar dene.")
        return sema.model_validate_json(yanit.text)


def _hata_metni(hata: Exception) -> str:
    kod = getattr(hata, "code", None)
    if "Connect" in type(hata).__name__:
        return "İnternet bağlantısı kurulamadı. Bağlantını kontrol edip tekrar dene."
    if kod in (401, 403) or "API key not valid" in str(hata):
        return "API anahtarı geçersiz ya da bu modele izni yok."
    if kod == 404:
        return "Model bulunamadı. Model adını kontrol et."
    if kod == 429:
        return "Kullanım sınırına ulaşıldı. Bir dakika bekleyip tekrar dene."
    if (isinstance(kod, int) and kod >= 500) or "Timeout" in type(hata).__name__:
        return "Model servisi şu an yoğun, yanıt vermiyor. Biraz sonra tekrar dene."
    return f"Model çağrısı başarısız oldu ({type(hata).__name__})."
