# Sınav Koçu

Öğrencinin kendi ders notundan soru üreten, cevabını değerlendiren ve yanlışının altındaki yanılgıyı açıklayan bir web uygulaması. Prompt Engineering dersi dönem projesi.

Ayrıntılı anlatım: [rapor/rapor.md](rapor/rapor.md) · Promptlar: [promptlar/](promptlar) · Test sonuçları: [degerlendirme/sonuclar/](degerlendirme/sonuclar)

## Ne yapar?

1. PDF, DOCX, TXT ya da MD biçimindeki notu okur ve sınav konularını çıkarır.
2. Seçilen konularda test ya da açık uçlu soru hazırlar. Her soru nottan bir alıntıya bağlıdır.
3. Test sorularını öğrenciye göstermeden önce denetler: alıntı notta geçiyor mu, tek bir doğru şık var mı?
4. Yanlış cevapta neyin karıştırıldığını açıklar ve yeni bir kontrol sorusu verir.
5. Zayıf konulardan yeni sınav hazırlar.

**Perde arkası** sekmesi her adımda modele giden promptu ve gelen cevabı gösterir.

## Kullanılan teknikler

| Teknik | Nerede? |
|---|---|
| RAG | `kocu/arama.py`: konuya en yakın 4 not parçası BM25 ile bulunur, prompta yalnızca bunlar girer |
| Prompt chaining | `kocu/zincir.py`: konu çıkar → parça bul → soru üret → denetle → değerlendir → açıkla |
| Few-shot | `promptlar/v2/*.md` içindeki örnekler |
| Role prompting | `promptlar/v2/*.md` dosyalarının ilk satırları |
| Structured output | `kocu/semalar.py`: model yalnızca bu JSON şekillerinde cevap verebilir |
| Önce gerekçe, sonra karar | `promptlar/ortak/kor_coz.md`: denetimde her şık için önce gerekçe yazılır |
| Zero-shot | `promptlar/v1/*.md`: karşılaştırma için basit başlangıç sürümü |

## Sonuç özeti

18 senaryo, sürüm başına iki tekrar, `gemini-3.5-flash-lite` (27.12.2026):

| Ölçüm | v1 | v2 | v3 |
|---|---|---|---|
| Soru üretme | 12/16 | 15/16 | 14/16 |
| Açık uçlu cevabı puanlama | 5/14 | 14/14 | 14/14 |
| Yanlışı açıklama | 0/6 | 5/6 | 4/6 |
| **Toplam** | **17/36** | **34/36** | **32/36** |

v3, v2'den iyi çıkmadığı için uygulama v2 ile çalışır. Kenar çubuğundan başka sürüm seçilebilir.

## Kurulum

Python 3.10 ya da üstü gerekir. Proje klasöründe:

macOS / Linux:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env

Windows:

    py -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env

[Google AI Studio](https://aistudio.google.com/apikey) sayfasından alınan anahtarı `.env` dosyasındaki `GEMINI_API_KEY=` satırına yapıştır. Bu dosya GitHub'a gönderilmez. Sonra:

    python -m kocu.kontrol
    python -m streamlit run app.py

İlk komut anahtarın ve modelin çalıştığını kontrol eder, ikincisi uygulamayı açar.

Anahtar yoksa uygulama **demo modunda** açılır: model çalışmaz, örnek nottan elle yazılmış hazır sorular gösterilir.

## Testler

| Komut | Ne ölçer? | Anahtar |
|---|---|---|
| `python -m pytest` | Kod: dosya okuma, arama, denetim, puan, arayüz | Gerekmez |
| `python -m degerlendirme.calistir --dene` | Üç senaryoluk hızlı deneme | Gerekir |
| `python -m degerlendirme.calistir --tekrar 2` | Bütün prompt sürümleri, 18 senaryo, iki tekrar | Gerekir |
| `python -m degerlendirme.incele v2` | Son testteki cevapları okumak için ekrana yazar | Gerekmez |
| `python -m degerlendirme.denetim` | Kör çözüm denetimi hatalı soruları yakalıyor mu? | Gerekir |

Karşılaştırma, ücretsiz katmanın dakikalık sınırı için her çağrıdan önce 7 saniye bekler; iki tekrar yaklaşık yarım saat sürer. Yarıda kesilirse aynı komut kaldığı yerden devam eder.

## Dosyalar

| Yol | İçerik |
|---|---|
| `app.py` | Arayüz (Streamlit) |
| `kocu/notlar.py`, `kocu/arama.py` | Dosya okuma, parçalara bölme, BM25 araması |
| `kocu/zincir.py` | Prompt zinciri ve denetimler |
| `kocu/llm.py`, `kocu/semalar.py` | Gemini çağrısı ve çıktı şemaları |
| `kocu/promptlar.py`, `promptlar/` | Prompt okuyucu; v1, v2, v3 ve ortak promptlar |
| `kocu/demo.py`, `ornekler/` | Demo modu ve örnek ders notları |
| `degerlendirme/` | Senaryolar, karşılaştırma araçları, sonuçlar |
| `testler/` | Kod testleri |
| `rapor/rapor.md` | Proje raporu |

## Gizlilik

Yüklenen notlar soru üretmek için Google Gemini'ye gönderilir. [Google'ın fiyat sayfasına](https://ai.google.dev/gemini-api/docs/pricing) göre ücretsiz katmandaki içerik ürünlerini geliştirmek için kullanılabilir. Kişisel bilgi içeren not yüklenmemelidir.
