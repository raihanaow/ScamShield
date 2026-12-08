"""ScamShield - Tampilan Web (Streamlit).

Letakkan file ini di folder yang sama dengan `scamshield/` dan `data/`.
Jalankan dengan:
    python -m streamlit run app_streamlit.py
"""
from collections import Counter
from datetime import datetime
import html
import inspect
import os
import sys

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="ScamShield - Cek Pesan & Nomor Penipuan",
    page_icon="🛡️",
    layout="centered",
    initial_sidebar_state="collapsed",
)


# ----------------------------------------------------------------------------- lokasi proyek
def _cari_proyek() -> str:
    """Cari folder yang berisi paket `scamshield/` dan `data/`."""
    awal = os.path.dirname(os.path.abspath(__file__))
    kandidat = [awal, os.path.join(awal, "scam-shield"), os.path.join(awal, "..")]
    for dasar, dirs, _ in os.walk(awal):
        if dasar[len(awal):].count(os.sep) >= 3:
            dirs[:] = []
        kandidat.append(dasar)
    for c in kandidat:
        if os.path.isdir(os.path.join(c, "scamshield")) and os.path.isdir(os.path.join(c, "data")):
            return os.path.abspath(c)
    return awal


ROOT = _cari_proyek()
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.chdir(ROOT)

try:
    from scamshield import ScamShieldEngine
except ImportError as e:
    st.error(f"ScamShield tidak bisa dimulai: {e}")
    st.info("Pastikan folder `scamshield/` dan `data/` berada di direktori yang sama dengan `app_streamlit.py`.")
    st.stop()


# ----------------------------------------------------------------------------- konstanta
LABEL = {"AMAN": "Aman", "WASPADA": "Waspada", "BAHAYA": "Bahaya"}
KELAS = {"AMAN": "aman", "WASPADA": "waspada", "BAHAYA": "bahaya"}
JUDUL_HASIL = {
    "AMAN": "Tampak aman, tetap teliti",
    "WASPADA": "Hati-hati, ada tanda mencurigakan",
    "BAHAYA": "Kemungkinan besar penipuan",
}
CONTOH = {
    "bank": (
        "🏦 Bank",
        "PERINGATAN: akun BCA Anda akan diblokir dalam 24 jam. Segera verifikasi di "
        "http://klik-bca-verifikasi-akun.xyz dan masukkan kode OTP.",
    ),
    "hadiah": (
        "🎁 Hadiah",
        "SELAMAT! Akun Anda menang hadiah Rp 50.000.000. Segera klaim sebelum blokir "
        "di http://klaim-hadiah-resmi-verif.xyz atau hubungi 081234567890.",
    ),
    "paket": (
        "📦 Paket",
        "Paket Anda tertahan di gudang karena alamat tidak lengkap. Klik www.cek-resi-paket.xyz "
        "dan selesaikan biaya admin sekarang juga.",
    ),
    "kerabat": (
        "💬 Kerabat",
        "Mah ini aku, nomor baru. HP lama rusak. Tolong transfer sekarang 500rb ke "
        "rekening 1234567890123, jangan bilang papa ya, urgent!",
    ),
    "pinjol": (
        "💸 Pinjol",
        "Promo pinjol bunga 0% cair 5 menit tanpa jaminan! Daftar sekarang dan klaim dana kaget "
        "hubungi 085511223344.",
    ),
    "investasi": (
        "📈 Investasi",
        "Gabung grup VIP kami, modal 1 juta profit 10 juta dalam 3 hari dijamin! "
        "Segera transfer sebelum batas waktu habis.",
    ),
    "normal": (
        "✅ Normal",
        "Halo, nanti malam jadi bahas proyek kelompok jam 8 di Discord atau Google Meet?",
    ),
}


# ----------------------------------------------------------------------------- gaya (CSS)
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

:root{
  --tinta:#16232B; --pudar:#5B6B73; --garis:#D9E2DF; --latar:#F6F8F7;
  --teal:#0F5C63; --teal-tua:#0B4248;
  --aman:#1F7A4D; --aman-bg:#E6F4EC;
  --waspada:#9A6100; --waspada-bg:#FFF3D6;
  --bahaya:#B3261E; --bahaya-bg:#FCE8E6;
}
.stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
.stApp textarea, .stApp input, .stApp button p, .stApp [data-testid="stMarkdownContainer"],
.stApp [data-testid="stCaptionContainer"]{
  font-family:'Plus Jakarta Sans', system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif;
}
.block-container{max-width:860px; padding:3.6rem 1rem 4rem;}
footer{visibility:hidden;}

/* tombol: area sentuh besar */
.stApp button{min-height:46px; border-radius:12px; font-weight:600;}
.stApp button[kind="primary"], .stApp button[data-testid="stBaseButton-primary"],
.stApp button[data-testid="stBaseButton-primaryFormSubmit"]{
  background:var(--teal); border-color:var(--teal); color:#fff;}
.stApp button[kind="primary"]:hover, .stApp button[data-testid="stBaseButton-primary"]:hover,
.stApp button[data-testid="stBaseButton-primaryFormSubmit"]:hover{
  background:var(--teal-tua); border-color:var(--teal-tua); color:#fff;}
.stApp textarea, .stApp input{font-size:16px !important;}

/* tab bisa digeser di layar kecil */
.stTabs [data-baseweb="tab-list"]{gap:.2rem; overflow-x:auto; scrollbar-width:none;}
.stTabs [data-baseweb="tab-list"]::-webkit-scrollbar{display:none;}
.stTabs [data-baseweb="tab"]{min-height:46px; padding:0 .85rem; white-space:nowrap;}

/* hero */
.hero{display:flex; gap:1rem; align-items:center; padding:1.25rem 1.4rem; margin-bottom:1rem;
  border-radius:18px; background:linear-gradient(135deg,#0B3C42 0%,#0F5C63 100%); color:#fff;}
.hero svg{flex:0 0 auto; width:54px; height:54px;}
.hero h1{margin:0 0 .2rem; padding:0; font-size:1.7rem; line-height:1.15; color:#fff; font-weight:800;}
.hero p{margin:0; font-size:.98rem; line-height:1.5; color:#D5ECEC;}

/* kartu hasil */
.hasil{display:flex; gap:1.1rem; align-items:center; padding:1.1rem 1.2rem; border-radius:16px;
  border:1.5px solid var(--warna); background:var(--bg); color:var(--tinta); margin:.6rem 0 1rem;}
.hasil-aman{--warna:var(--aman); --bg:var(--aman-bg);}
.hasil-waspada{--warna:var(--waspada); --bg:var(--waspada-bg);}
.hasil-bahaya{--warna:var(--bahaya); --bg:var(--bahaya-bg);}
.hasil .skor{flex:0 0 auto; width:96px; height:96px; border-radius:50%; display:flex; flex-direction:column;
  align-items:center; justify-content:center; background:#fff; border:6px solid var(--warna);}
.hasil .angka{font-size:2rem; font-weight:800; line-height:1; color:var(--warna);}
.hasil .dari{font-size:.72rem; color:var(--pudar); margin-top:2px;}
.hasil .badan{flex:1 1 auto; min-width:0;}
.hasil .chip{display:inline-block; padding:.12rem .65rem; border-radius:999px; background:var(--warna);
  color:#fff; font-size:.8rem; font-weight:700;}
.hasil .judul{font-size:1.28rem; font-weight:800; line-height:1.25; margin:.35rem 0 .15rem;}
.hasil .sub{font-size:.92rem; color:var(--pudar);}
.batang{position:relative; height:10px; border-radius:999px; margin-top:.7rem;
  background:linear-gradient(90deg,#1F7A4D 0 40%,#E0A100 40% 70%,#B3261E 70% 100%); opacity:.9;}
.batang i{position:absolute; top:-4px; width:4px; height:18px; border-radius:2px; background:var(--tinta);
  transform:translateX(-2px); box-shadow:0 0 0 2px #fff;}

/* pill tag & entitas */
.tag-wrap{display:flex; flex-wrap:wrap; gap:.4rem; margin:.35rem 0 .75rem;}
.tag-pill{display:inline-block; padding:.22rem .7rem; border-radius:999px; font-size:.82rem; font-weight:600;
  background:#E6F0F2; color:#0B3C42; border:1px solid #B8D4D8;}
.tag-pill.risiko{background:#FCE8E6; color:#8C1D18; border-color:#F2B8B5;}

.skala{display:flex; gap:.5rem; flex-wrap:wrap; margin:.4rem 0 1rem;}
.skala span{padding:.3rem .7rem; border-radius:999px; font-size:.85rem; font-weight:600;}
.skala .a{background:var(--aman-bg); color:var(--aman);} .skala .w{background:var(--waspada-bg); color:var(--waspada);}
.skala .b{background:var(--bahaya-bg); color:var(--bahaya);}

/* tombol contoh: dua per baris di HP */
.st-key-contoh [data-testid="stHorizontalBlock"]{flex-wrap:wrap !important; gap:.5rem !important;}
.st-key-contoh [data-testid="stColumn"], .st-key-contoh [data-testid="column"]{
  min-width:calc(50% - .5rem) !important; flex:1 1 calc(50% - .5rem) !important;}
@media (min-width:700px){
  .st-key-contoh [data-testid="stColumn"], .st-key-contoh [data-testid="column"]{
    min-width:0 !important; flex:1 1 0 !important;}
}
@media (max-width:640px){
  .block-container{padding:3.2rem .75rem 3rem;}
  .hero{padding:1rem; gap:.75rem;} .hero svg{width:42px; height:42px;} .hero h1{font-size:1.4rem;}
  .hero p{font-size:.9rem;}
  .hasil{flex-direction:column; align-items:flex-start; text-align:left;}
  .hasil .badan{width:100%;}
  .hasil .skor{width:84px; height:84px;} .hasil .angka{font-size:1.7rem;}
  .hasil .judul{font-size:1.15rem;}
}
@media (prefers-reduced-motion:reduce){*{animation:none !important; transition:none !important;}}
</style>
"""

HERO = """
<div class="hero">
  <svg viewBox="0 0 64 64" aria-hidden="true">
    <path d="M32 4 8 13v17c0 15 10 26 24 30 14-4 24-15 24-30V13L32 4Z" fill="#E8F6F5"/>
    <path d="M32 4 8 13v17c0 15 10 26 24 30V4Z" fill="#9AD3D0"/>
    <path d="m22 32 7 7 13-15" fill="none" stroke="#0F5C63" stroke-width="5" stroke-linecap="round"
          stroke-linejoin="round"/>
  </svg>
  <div>
    <h1>ScamShield</h1>
    <p>Tempel pesan atau masukkan nomor yang mencurigakan. Cek dulu sebelum kamu klik, balas, atau transfer.</p>
  </div>
</div>
"""


# ----------------------------------------------------------------------------- util tampilan
def _lebar_penuh(fn) -> dict:
    p = inspect.signature(fn).parameters
    if "width" in p:
        return {"width": "stretch"}
    if "use_container_width" in p:
        return {"use_container_width": True}
    return {}


def tombol(label, **kw):
    return st.button(label, **_lebar_penuh(st.button), **kw)


def tombol_form(label, **kw):
    return st.form_submit_button(label, **_lebar_penuh(st.form_submit_button), **kw)


def tombol_unduh(*args, **kw):
    return st.download_button(*args, **_lebar_penuh(st.download_button), **kw)


def kotak(**kw):
    try:
        return st.container(border=True, **kw)
    except TypeError:
        return st.container(**kw)


def kartu_skor(skor: int, tingkat: str, judul: str, sub: str = "") -> str:
    k = KELAS.get(tingkat, "aman")
    sub_html = f'<div class="sub">{html.escape(sub)}</div>' if sub else ""
    return (
        f'<div class="hasil hasil-{k}" role="status">'
        f'<div class="skor"><span class="angka">{skor}</span><span class="dari">dari 100</span></div>'
        f'<div class="badan"><span class="chip">{LABEL.get(tingkat, tingkat)}</span>'
        f'<div class="judul">{html.escape(judul)}</div>{sub_html}'
        f'<div class="batang"><i style="left:{max(0, min(100, skor))}%"></i></div></div></div>'
    )


def render_pills(items: list[str], kata_risiko: set[str] | None = None, force_risiko: bool = False) -> str:
    pills = []
    for item in items:
        is_bad = force_risiko or (
            kata_risiko is not None and any(k in item.lower() for k in kata_risiko)
        )
        cls = "tag-pill risiko" if is_bad else "tag-pill"
        pills.append(f'<span class="{cls}">{html.escape(item)}</span>')
    return f'<div class="tag-wrap">{"".join(pills)}</div>'


def daftar_poin(items) -> str:
    return "\n".join(f"- {x}" for x in items) if items else "- (tidak ada)"


def saran_tindakan(status: str, urls: list[str], nomor_hp: list[str]) -> list[str]:
    if status == "BAHAYA":
        saran = []
        if urls:
            saran.append("Jangan klik tautan di pesan.")
        saran.append("Jangan bagikan OTP, PIN, atau password kepada siapa pun.")
        saran.append("Buka aplikasi atau situs resmi dengan mengetik alamatnya sendiri.")
        if nomor_hp:
            saran.append("Blokir nomor pengirim maupun kontak yang tercantum.")
        saran.append("Laporkan ke pihak berwenang atau layanan resmi lembaga terkait.")
        return saran
    if status == "WASPADA":
        return [
            "Jangan terburu-buru merespons tekanan atau batas waktu dalam pesan.",
            "Verifikasi kebenaran informasi langsung melalui kontak resmi instansi terkait.",
            "Hindari mengklik tautan atau mengunduh file yang tidak dikenal.",
            "Cek reputasi nomor pengirim di tab **Nomor** sebelum membalas.",
        ]
    return [
        "Tidak ditemukan indikator penipuan yang menonjol.",
        "Tetap jaga kerahasiaan kode OTP, PIN, dan kata sandi akunmu.",
        "Pastikan pengirim memang pihak atau kenalan yang kamu ketahui.",
    ]


def panduan_terlanjur() -> None:
    st.markdown(
        "- **Hubungi bank atau e-wallet** lewat nomor resmi di kartu atau aplikasinya, lalu minta "
        "rekening atau akunmu diamankan.\n"
        "- **Ganti PIN dan kata sandi**, lalu keluar dari semua perangkat yang tidak kamu kenal.\n"
        "- **Jangan bagikan kode OTP** kepada siapa pun, termasuk yang mengaku petugas.\n"
        "- **Laporkan secepatnya** ke Indonesia Anti-Scam Centre (OJK) di **iasc.ojk.go.id**, atau hubungi "
        "Kontak OJK **157** (WhatsApp 081 157 157 157). Makin cepat dilaporkan, makin besar peluang dana "
        "diamankan.\n"
        "- **Simpan bukti**: tangkapan layar pesan, nomor pengirim, dan bukti transfer.\n"
        "- Ketik sendiri alamat situs resmi di browser. Ada situs palsu yang memakai nama IASC."
    )


# ----------------------------------------------------------------------------- mesin deteksi
@st.cache_resource(show_spinner="Memuat ScamShield & model AI ke memori...")
def muat_mesin() -> ScamShieldEngine:
    return ScamShieldEngine()


engine = muat_mesin()

# ----------------------------------------------------------------------------- state sesi
S = st.session_state
for k, v in {
    "teks_pesan": "",
    "hasil_pesan": None,
    "hasil_nomor": None,
    "riwayat": [],
}.items():
    S.setdefault(k, v)


def catat_riwayat(h) -> None:
    S.riwayat.append({
        "waktu": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "skor": h.skor_risiko,
        "tingkat": h.status,
        "jenis": h.kategori if h.kategori != "NORMAL" else "-",
        "url": ";".join(h.urls),
        "nomor": ";".join(h.nomor_hp),
        "cuplikan": h.teks[:60],
    })


def periksa_pesan(teks: str) -> None:
    bersih = teks.strip()
    if not bersih:
        S.hasil_pesan = None
        st.warning("Silakan masukkan teks pesan atau link terlebih dahulu.")
        return
    h = engine.analisis_pesan(bersih)
    S.hasil_pesan = h
    catat_riwayat(h)


def pakai_contoh(kunci: str) -> None:
    S.teks_pesan = CONTOH[kunci][1]
    S.jalankan_pesan = True


def hapus_pesan() -> None:
    S.teks_pesan = ""
    S.hasil_pesan = None


# ----------------------------------------------------------------------------- halaman
st.markdown(CSS, unsafe_allow_html=True)
st.markdown(HERO, unsafe_allow_html=True)

tab_pesan, tab_nomor, tab_riwayat, tab_info = st.tabs(
    ["🔎 Pesan", "📞 Nomor", "🕘 Riwayat", "ℹ️ Tentang"]
)

# ============================================================================= tab: pesan
with tab_pesan:
    st.markdown("**Coba contoh** (klik, langsung diperiksa):")
    try:
        wadah = st.container(key="contoh")
    except TypeError:
        wadah = st.container()
    with wadah:
        for kol, (kunci, (nama, _)) in zip(st.columns(len(CONTOH)), CONTOH.items()):
            with kol:
                tombol(nama, key=f"contoh_{kunci}", on_click=pakai_contoh, args=(kunci,))

    st.text_area(
        "Tempel pesan WhatsApp atau SMS di sini",
        key="teks_pesan",
        height=160,
        placeholder="Tempelkan pesan WhatsApp, SMS, email, atau URL di sini...",
    )
    st.caption(f"{len(S.teks_pesan)} karakter. Teks pesan tidak disimpan di server.")

    kol_a, kol_b = st.columns([3, 1])
    with kol_a:
        periksa = tombol("Periksa pesan", type="primary", key="btn_periksa")
    with kol_b:
        tombol("Hapus", key="btn_hapus", on_click=hapus_pesan)

    if periksa or S.pop("jalankan_pesan", False):
        with st.spinner("Menganalisis spam, scam, dan link phishing..."):
            periksa_pesan(S.teks_pesan)

    h = S.hasil_pesan
    if h is None:
        st.info("Belum ada hasil. Tempel pesan lalu tekan **Periksa pesan**, atau klik salah satu contoh di atas.")
    else:
        sub = f"Jenis: {h.kategori}" if h.kategori != "NORMAL" else "Tidak ada pola penipuan yang menonjol"
        st.markdown(
            kartu_skor(h.skor_risiko, h.status, JUDUL_HASIL[h.status], sub),
            unsafe_allow_html=True,
        )

        kiri, kanan = st.columns(2)
        with kiri, kotak():
            st.markdown("**Rincian Analisis**")
            st.markdown(daftar_poin(h.alasan))

            st.markdown("**URL terdeteksi**")
            if h.urls:
                st.markdown(render_pills(h.urls, force_risiko=(h.status != "AMAN")), unsafe_allow_html=True)
            else:
                st.caption("-")

            st.markdown("**Nomor HP terdeteksi**")
            if h.nomor_hp:
                st.markdown(render_pills(h.nomor_hp), unsafe_allow_html=True)
            else:
                st.caption("-")

        with kanan, kotak():
            st.markdown("**Yang sebaiknya kamu lakukan**")
            st.markdown(daftar_poin(saran_tindakan(h.status, h.urls, h.nomor_hp)))

        if h.status == "BAHAYA":
            with st.expander("Sudah terlanjur klik atau transfer?"):
                panduan_terlanjur()

# ============================================================================= tab: nomor
with tab_nomor:
    st.markdown(
        "Masukkan nomor telepon untuk mengecek reputasi berdasarkan tag kontak (`data/tags_nomor.json`)."
    )
    with st.form("form_nomor", clear_on_submit=False):
        nomor_in = st.text_input(
            "Nomor telepon",
            placeholder="Contoh: 081234567890 atau +6281234567890",
            key="nomor_in",
        )
        kirim_nomor = tombol_form("Cek Nomor", type="primary")

    if kirim_nomor:
        if not nomor_in.strip():
            S.hasil_nomor = None
            st.warning("Silakan masukkan nomor telepon terlebih dahulu.")
        else:
            S.hasil_nomor = engine.cek_nomor(nomor_in.strip())

    hn = S.hasil_nomor
    if hn is None:
        st.info("Belum ada hasil. Ketik nomor lalu tekan **Cek Nomor** (atau tekan Enter).")
    else:
        judul_n = {
            "AMAN": "Nomor berstatus AMAN / belum ada tag berisiko",
            "WASPADA": "Nomor berstatus WASPADA — perhatikan tag yang muncul",
            "BAHAYA": "Nomor memiliki indikasi risiko BAHAYA berdasarkan tag",
        }[hn.status]
        st.markdown(
            kartu_skor(hn.skor_risiko, hn.status, judul_n, f"Nomor Normal: {hn.nomor} · {hn.sumber}"),
            unsafe_allow_html=True,
        )
        with kotak():
            st.markdown("**Tag kontak**")
            if hn.tags:
                st.markdown(
                    render_pills(hn.tags, kata_risiko=engine.pemeriksa_nomor.KATA_TAG_BERISIKO),
                    unsafe_allow_html=True,
                )
            else:
                st.caption("(belum ada tag tersimpan)")

            st.markdown("**Catatan**")
            st.markdown(daftar_poin(hn.alasan))
            st.caption(f"Sumber data: {hn.sumber}")

    st.divider()
    with kotak():
        st.markdown("**Tambah Tag Baru ke Nomor**")
        st.caption("Simpan tag kontak baru ke `data/tags_nomor.json`")
        with st.form("form_tambah_tag", clear_on_submit=True):
            f_col1, f_col2 = st.columns(2)
            no_tag = f_col1.text_input("Nomor HP", placeholder="081234567890")
            tag_baru = f_col2.text_input("Tag / Label", placeholder="Contoh: Penipu, Pinjol, Kurir")
            simpan_tag = tombol_form("Simpan Tag")

            if simpan_tag:
                if not no_tag.strip() or not tag_baru.strip():
                    st.warning("Isi nomor HP dan tag terlebih dahulu.")
                else:
                    updated = engine.pemeriksa_nomor.laporkan_tag(no_tag.strip(), tag_baru.strip())
                    if S.hasil_nomor is not None and S.hasil_nomor.nomor == updated.nomor:
                        S.hasil_nomor = updated
                    st.success(
                        f"Tag '{tag_baru.strip()}' tersimpan untuk nomor {updated.nomor} "
                        f"(Status saat ini: {updated.status}, Skor: {updated.skor_risiko}/100)."
                    )

# ============================================================================= tab: riwayat
with tab_riwayat:
    st.caption("Riwayat hanya ada di sesi browsermu dan hilang saat halaman ditutup.")
    rw = S.riwayat
    if not rw:
        st.info("Belum ada pemeriksaan di sesi ini. Coba periksa sebuah pesan di tab **Pesan**.")
    else:
        hitung = Counter(r["tingkat"] for r in rw)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total", len(rw))
        m2.metric("Bahaya", hitung.get("BAHAYA", 0))
        m3.metric("Waspada", hitung.get("WASPADA", 0))
        m4.metric("Aman", hitung.get("AMAN", 0))

        tren = Counter(r["jenis"] for r in rw if r["jenis"] not in ("-", ""))
        if tren:
            st.markdown("**Jenis penipuan yang terdeteksi**")
            st.bar_chart(pd.DataFrame({"Jumlah": dict(tren)}))

        pilih = st.multiselect(
            "Tampilkan tingkat",
            ["BAHAYA", "WASPADA", "AMAN"],
            default=["BAHAYA", "WASPADA", "AMAN"],
            format_func=LABEL.get,
        )
        df = pd.DataFrame(rw[::-1])
        df = df[df["tingkat"].isin(pilih)].rename(
            columns={
                "waktu": "Waktu",
                "skor": "Skor",
                "tingkat": "Tingkat",
                "jenis": "Jenis",
                "url": "URL",
                "nomor": "Nomor",
                "cuplikan": "Cuplikan",
            }
        )
        st.dataframe(df, hide_index=True)
        kd, kh = st.columns(2)
        with kd:
            tombol_unduh(
                "Unduh riwayat (.csv)",
                df.to_csv(index=False).encode("utf-8"),
                file_name="riwayat_scamshield.csv",
                mime="text/csv",
            )
        with kh:
            if tombol("Hapus riwayat sesi", key="btn_hapus_riwayat"):
                S.riwayat = []
                st.rerun()

# ============================================================================= tab: tentang
with tab_info:
    st.markdown("### Cara membaca skor")
    st.markdown(
        '<div class="skala"><span class="a">0 sampai 39: Aman</span>'
        '<span class="w">40 sampai 69: Waspada</span><span class="b">70 sampai 100: Bahaya</span></div>',
        unsafe_allow_html=True,
    )
    st.markdown("### Cara kerja")
    st.markdown(
        "- **Deteksi Spam (`xlm-roberta`)**: model AI multibahasa untuk mengenali pola pesan spam.\n"
        "- **Deteksi Scam & Kata Kunci**: menggabungkan skor model teks dengan indikator urgensi, hadiah, "
        "permintaan OTP/PIN, atau transfer.\n"
        "- **Deteksi Link Phishing (`urlbert`)**: memeriksa tautan menggunakan model klasifikasi URL serta "
        "whitelist/blacklist domain.\n"
        "- **Cek Nomor ala GetContact**: memeriksa reputasi nomor telepon berdasarkan tag kontak di `data/tags_nomor.json`."
    )
    st.markdown("### Kenali tanda penipuan")
    st.markdown(
        "- Memaksa bertindak cepat (\"dalam 24 jam\", \"sekarang juga\").\n"
        "- Meminta OTP, PIN, atau kata sandi.\n"
        "- Tautan pendek atau domain aneh yang menyerupai merek resmi.\n"
        "- Mengaku kerabat dengan nomor baru lalu minta uang.\n"
        "- Hadiah atau untung besar yang minta biaya di depan."
    )
    with st.expander("Sudah terlanjur klik atau transfer?"):
        panduan_terlanjur()