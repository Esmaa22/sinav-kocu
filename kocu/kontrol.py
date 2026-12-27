"""Kurulum kontrolü: anahtar çalışıyor mu, hangi modeller açık?

Çalıştır: python -m kocu.kontrol
"""

import os

from dotenv import load_dotenv
from pydantic import BaseModel

from .llm import LLM, LLMHatasi


class Selam(BaseModel):
    mesaj: str


def main():
    load_dotenv()
    anahtar = os.getenv("GEMINI_API_KEY")
    if not anahtar:
        raise SystemExit("GEMINI_API_KEY bulunamadı. .env dosyasını kontrol et.")
    llm = LLM(anahtar)
    try:
        print("Model:", llm.model)
        print("Cevap:", llm.sor("kontrol", "Türkçe konuş.", "Kısaca selam ver.", Selam).mesaj)
        print("Her şey hazır.")
    except LLMHatasi as hata:
        print("HATA:", hata)
        from google import genai

        try:
            with genai.Client(api_key=anahtar) as istemci:
                adlar = [m.name.removeprefix("models/") for m in istemci.models.list()]
        except Exception:
            raise SystemExit("Model listesi de alınamadı. Anahtarı ve internet bağlantısını kontrol et.")
        print("Anahtarının görebildiği flash modelleri:", ", ".join(a for a in adlar if "flash" in a))
        raise SystemExit("Birini .env dosyasında GEMINI_MODEL= satırına yazıp tekrar dene.")


if __name__ == "__main__":
    main()
