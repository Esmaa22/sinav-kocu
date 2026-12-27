"""Sınav Koçu arayüzü. Çalıştır: python -m streamlit run app.py"""

import os

import streamlit as st
from dotenv import load_dotenv

from kocu.demo import DEMO_NOTU, DemoLLM
from kocu.llm import LLM, LLMHatasi
from kocu.notlar import NotHatasi, dosya_oku, parcala
from kocu.promptlar import VARSAYILAN_SURUM, surumler
from kocu.semalar import Konu
from kocu.zincir import HARFLER, cevabi_degerlendir, konulari_cikar, soru_uret, yanlisi_acikla

GECME_PUANI = 60  # Bunun altındaki cevap "yanlış" sayılır ve açıklanır.

load_dotenv()
st.set_page_config(page_title="Sınav Koçu", page_icon="📝", layout="centered")
d = st.session_state


def bastan_basla():
    """Oturumu boş haline döndürür: not, konular, sınav ve çağrı kayıtları silinir."""
    d.ekran = "notlar"
    for ad in ("parcalar", "konular", "sorular", "sonuclar", "elenenler", "uyarilar", "cagrilar", "sorulmus"):
        d[ad] = []


if "ekran" not in d:
    bastan_basla()


# ---------------------------------------------------------------- kenar çubuğu
with st.sidebar:
    st.subheader("Ayarlar")
    ortam_anahtari = os.getenv("GEMINI_API_KEY", "")
    demo = st.toggle(
        "Demo modu",
        value=not ortam_anahtari,
        help="API anahtarı olmadan arayüzü dener. Model çalışmaz; hücre zarı notu için hazır sorular gösterilir.",
        key="demo",
        on_change=bastan_basla,
    )
    anahtar = ortam_anahtari
    if not demo and not ortam_anahtari:
        anahtar = st.text_input("Gemini API anahtarı", type="password", help="Yalnızca bu oturumda tutulur.")
    surum = st.selectbox(
        "Prompt sürümü",
        surumler(),
        index=surumler().index(VARSAYILAN_SURUM),
        help="Aynı notu farklı prompt sürümleriyle deneyip farkı görebilirsin.",
        disabled=demo,
    )
    if d.parcalar:
        st.button("Başka not yükle", width="stretch", on_click=bastan_basla)


def llm_kur() -> LLM:
    llm = DemoLLM() if demo else LLM(anahtar)
    llm.cagrilar = d.cagrilar  # Bütün çağrılar "Perde arkası" sekmesinde toplanır.
    return llm


# ---------------------------------------------------------------- ekran 1: notlar
def ekran_notlar():
    if not d.konular:
        if demo:
            st.info("Demo modu açık: model çalışmıyor, örnek nottan hazır sorular gösterilecek.")
            dosyalar = []
        else:
            dosyalar = st.file_uploader(
                "Ders notun", type=["pdf", "docx", "txt", "md"], accept_multiple_files=True
            )
            st.caption("Kişisel bilgi içeren not yükleme. Metin, sorular üretilirken Google Gemini'ye gönderilir.")
        if st.button("Örnek notla dene" if demo else "Konuları çıkar", type="primary", disabled=not (demo or dosyalar)):
            if not demo and not anahtar:
                st.error("Önce soldaki ayarlardan Gemini API anahtarını gir.")
                return
            notu_isle([(DEMO_NOTU.name, DEMO_NOTU.read_bytes())] if demo else [(f.name, f.getvalue()) for f in dosyalar])
        return

    st.subheader("Neye çalışalım?")
    secilen = st.pills(
        "Konular", [k.ad for k in d.konular], selection_mode="multi", default=[k.ad for k in d.konular][:3]
    )
    for konu in d.konular:
        if konu.ad in secilen:
            st.caption(f"**{konu.ad}:** {konu.ozet}")
    ek = "" if demo else st.text_input("Listede olmayan bir konu (isteğe bağlı)")

    sol, orta, sag = st.columns(3)
    tur = sol.selectbox("Soru türü", ["Test", "Açık uçlu"], disabled=demo)
    zorluk = orta.selectbox("Zorluk", ["kolay", "orta", "zor"], index=1, disabled=demo)
    adet = sag.number_input("Konu başına soru", 1, 5, 2, disabled=demo)

    if st.button("Sınavı hazırla", type="primary", disabled=not (secilen or ek.strip())):
        konular = [k for k in d.konular if k.ad in secilen]
        if ek.strip():
            konular.append(Konu(ad=ek.strip(), ozet="", arama_kelimeleri=[]))
        sinavi_hazirla(konular, "test" if tur == "Test" else "acik", zorluk, adet)


def notu_isle(dosyalar):
    try:
        bolumler = [b for ad, veri in dosyalar for b in dosya_oku(ad, veri)]
        parcalar = parcala(bolumler)
        with st.spinner("Notlar okunuyor, konular çıkarılıyor…"):
            konular = konulari_cikar(llm_kur(), parcalar)
    except (NotHatasi, LLMHatasi) as hata:
        st.error(str(hata))
        return
    if not konular:
        st.error("Bu notta sınav konusu bulunamadı. Daha uzun bir not dene.")
        return
    d.parcalar, d.konular = parcalar, konular
    st.rerun()


def sinavi_hazirla(konular, tur, zorluk, adet):
    sorular, elenenler, eksik, hatalar = [], [], [], []
    with st.status("Sınav hazırlanıyor…", expanded=True) as durum:
        for konu in konular:
            durum.write(f"{konu.ad}: soru yazılıyor ve denetleniyor")
            try:
                sonuc = soru_uret(llm_kur(), d.parcalar, konu, tur, zorluk, adet, surum, d.sorulmus)
            except LLMHatasi as hata:
                hatalar.append(f"{konu.ad}: {hata}")
                continue
            sorular += sonuc.sorular
            elenenler += sonuc.elenenler
            d.sorulmus += [s.metin for s in sonuc.sorular]
            if not sonuc.yeterli_bilgi:
                eksik.append(konu.ad)
    uyarilar = list(hatalar)
    if eksik:
        uyarilar.append("Notlarında yeterli (yeni) bilgi yok: " + ", ".join(eksik))
    if not sorular:
        st.error("\n\n".join(uyarilar) or "Üretilen sorular denetimden geçemedi. Tekrar dene.")
        return
    d.ekran, d.sorular, d.sonuclar = "sinav", sorular, []
    d.elenenler, d.uyarilar = elenenler, uyarilar
    d.ayar = dict(tur=tur, zorluk=zorluk, adet=adet)
    st.rerun()


# ---------------------------------------------------------------- ekran 2: sınav
def ekran_sinav():
    for uyari in d.uyarilar:
        st.warning(uyari)
    cevaplanan = len(d.sonuclar)
    # Son cevabın geri bildirimi, öğrenci "Sonraki soru"ya basana kadar ekranda kalır.
    inceleniyor = bool(d.sonuclar) and not d.sonuclar[-1]["goruldu"]
    no = cevaplanan - 1 if inceleniyor else cevaplanan
    soru = d.sorular[no]

    st.progress(cevaplanan / len(d.sorular), text=f"Soru {no + 1} / {len(d.sorular)}")
    st.caption(f"{soru.konu} · {soru.zorluk}")
    st.subheader(soru.metin)

    if inceleniyor:
        geri_bildirim(soru, d.sonuclar[-1])
        son = cevaplanan == len(d.sorular)
        if st.button("Sonucu gör" if son else "Sonraki soru", type="primary"):
            d.sonuclar[-1]["goruldu"] = True
            if son:
                d.ekran = "sonuc"
            st.rerun()
        return

    with st.form(f"soru-{no}", border=False):
        if soru.tur == "test":
            cevap = st.radio(
                "Cevabın",
                soru.secenekler,
                index=None,
                format_func=lambda s: f"{HARFLER[soru.secenekler.index(s)]}) {s}",
                label_visibility="collapsed",
            )
        else:
            cevap = st.text_area("Cevabın", height=140, placeholder="2-4 cümleyle açıkla")
        if st.form_submit_button("Cevapla", type="primary"):
            if not (cevap or "").strip():
                st.warning("Önce bir cevap ver.")
            else:
                cevabi_isle(soru, cevap)


def cevabi_isle(soru, cevap):
    kayit = {"cevap": cevap, "goruldu": False, "degerlendirme": None, "aciklama": None, "hata": ""}
    with st.spinner("Cevabın inceleniyor…"):
        try:
            if soru.tur == "test":
                kayit["puan"] = 100 if cevap == soru.dogru_cevap else 0
            else:
                kayit["puan"], kayit["degerlendirme"] = cevabi_degerlendir(llm_kur(), soru, cevap, surum)
        except LLMHatasi as hata:
            st.error(str(hata))  # Puan yoksa cevabı kaydetme; öğrenci tekrar gönderebilsin.
            return
        if kayit["puan"] < GECME_PUANI:
            try:
                kayit["aciklama"] = yanlisi_acikla(llm_kur(), soru, cevap, surum)
            except LLMHatasi as hata:
                kayit["hata"] = f"Açıklama alınamadı: {hata}"
    d.sonuclar.append(kayit)
    st.rerun()


def geri_bildirim(soru, kayit):
    if soru.tur == "test":
        if kayit["puan"]:
            st.success(f"Doğru: {soru.dogru_cevap}")
        else:
            st.error(f"Senin cevabın: {kayit['cevap']}")
            st.success(f"Doğru cevap: {soru.dogru_cevap}")
    else:
        st.markdown(f"> {kayit['cevap']}")
        (st.success if kayit["puan"] >= GECME_PUANI else st.error)(f"Puan: {kayit['puan']} / 100")
        if sonuc := kayit["degerlendirme"]:
            for n in sonuc.noktalar:
                st.markdown(f"{ {'var': '✅', 'kismen': '🟡', 'yok': '❌'}[n.durum] } **{n.nokta}**  \n{n.gerekce}")
            if sonuc.yanlis_bilgi.strip():
                st.warning(f"Yanlış bilgi (-20 puan): {sonuc.yanlis_bilgi}")
            st.write(sonuc.geri_bildirim)
        with st.expander("Örnek cevap"):
            st.write(soru.dogru_cevap)

    if kayit["hata"]:
        st.warning(kayit["hata"])
    if a := kayit["aciklama"]:
        with st.container(border=True):
            st.markdown(f"**Nerede karıştı?**  \n{a.neden_yanlis}")
            st.markdown(f"**Doğrusu**  \n{a.dogrusu}")
            with st.expander(f"Kendini yokla: {a.kontrol_sorusu}"):
                st.write(a.kontrol_cevabi)
    # Modelin açıklamadaki alıntısı değil, kodla doğrulanmış soru alıntısı gösterilir.
    st.caption(f"Notundaki yeri ({soru.kaynak.yer}): “{soru.alinti}”")


# ---------------------------------------------------------------- ekran 3: sonuç
def ekran_sonuc():
    puanlar = [k["puan"] for k in d.sonuclar]
    st.subheader("Sınav sonucun")
    sol, sag = st.columns(2)
    sol.metric("Ortalama puan", f"{round(sum(puanlar) / len(puanlar))} / 100")
    sag.metric("Geçer cevap", f"{sum(p >= GECME_PUANI for p in puanlar)} / {len(puanlar)}")

    konu_puanlari = {}
    for soru, puan in zip(d.sorular, puanlar):
        konu_puanlari.setdefault(soru.konu, []).append(puan)
    ortalamalar = {k: sum(p) / len(p) for k, p in konu_puanlari.items()}
    for konu, puan in sorted(ortalamalar.items(), key=lambda x: x[1]):
        st.progress(puan / 100, text=f"{konu}: {round(puan)}")

    zayif = [k for k, puan in ortalamalar.items() if puan < 100]
    sol, sag = st.columns(2)
    if zayif and not demo and sol.button("Zayıf konulardan yeni sınav", type="primary", width="stretch"):
        konular = {k.ad: k for k in d.konular}
        secilen = [konular.get(ad) or Konu(ad=ad, ozet="", arama_kelimeleri=[]) for ad in zayif]
        sinavi_hazirla(secilen, **d.ayar)
    if sag.button("Konu seçimine dön", width="stretch"):
        if demo:
            d.sorulmus = []
        d.ekran = "notlar"
        st.rerun()

    st.divider()
    for no, (soru, kayit) in enumerate(zip(d.sorular, d.sonuclar), 1):
        isaret = "✅" if kayit["puan"] >= GECME_PUANI else "❌"
        with st.expander(f"{isaret} {no}. {soru.metin}"):
            geri_bildirim(soru, kayit)


# ---------------------------------------------------------------- perde arkası
def perde_arkasi():
    st.caption("Her adımda modele gönderilen prompt ve gelen cevap. 2. adım (parça bulma) kodla yapılır.")
    if demo:
        st.info("Demo modunda promptlar gerçek, cevaplar hazırdır. Süreler model süresi değildir.")
    if d.elenenler:
        with st.expander(f"Denetimde elenen sorular ({len(d.elenenler)})"):
            for metin, neden in d.elenenler:
                st.markdown(f"- **{neden}:** {metin}")
    if not d.cagrilar:
        st.write("Henüz model çağrısı yok.")
    for no, c in reversed(list(enumerate(d.cagrilar, 1))):
        with st.expander(f"#{no} · {c.adim} · {c.sure:.1f} sn"):
            st.markdown("**Sistem promptu**")
            st.code(c.sistem, language="markdown", wrap_lines=True)
            st.markdown("**Kullanıcı mesajı**")
            st.code(c.kullanici, language="markdown", wrap_lines=True)
            st.markdown("**Modelin cevabı (JSON)**")
            st.json(c.yanit)


st.title("Sınav Koçu")
st.write("Kendi ders notundan sınav ol, yanlışının nedenini öğren.")
sekme_koc, sekme_perde = st.tabs(["Sınav", "Perde arkası"])
with sekme_koc:
    {"notlar": ekran_notlar, "sinav": ekran_sinav, "sonuc": ekran_sonuc}[d.ekran]()
with sekme_perde:
    perde_arkasi()
