"""ScamShield - tampilan web (Streamlit).

Tempel file ini sebagai streamlit_app.py. Letakkan di folder yang sama dengan
folder `scamshield/` dan `data/` (atau satu tingkat di atasnya; dicari otomatis).
Logika deteksi TIDAK diubah: file ini hanya memakai paket `scamshield`.

Pengaturan opsional (Secrets di Streamlit Cloud):
    ADMIN_PASSWORD = "kata-sandi-kamu"   # mengaktifkan edit daftar hitam/putih
"""
import hmac
import html
import inspect
import os
import re
import sys
import tempfile
from collections import Counter
from dataclasses import replace
from datetime import datetime
from types import SimpleNamespace

import pandas as pd
import streamlit as st

st.set_page_config(page_title="ScamShield - Cek Pesan & Nomor Penipuan", page_icon="🛡️",
                   layout="centered", initial_sidebar_state="collapsed")


# ----------------------------------------------------------------------------- lokasi proyek
def _cari_proyek() -> str:
    """Cari folder yang berisi paket `scamshield/` dan `data/`."""
    awal = os.path.dirname(os.path.abspath(__file__))
    kandidat = [awal, os.path.join(awal, "Scam-Shield"), os.path.join(awal, "..")]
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

try:
    from scamshield import (AplikasiScamShield, Berkas, Konsol, PenganalisPesan, ScamShieldError)
    from scamshield.preprocess import PHONE_ASING_RE, PHONE_RE, URL_RE
except ImportError as e:  # paket belum terpasang / folder salah
    st.error(f"ScamShield tidak bisa dimulai: {e}")
    st.info("Pastikan folder `scamshield/` dan `data/` ada di repo, dan `requirements.txt` berisi "
            "`streamlit`, `pandas`, `scikit-learn`.")
    st.stop()

# ----------------------------------------------------------------------------- konstanta
AMBANG_LAPOR = 40
LABEL = {"AMAN": "Aman", "WASPADA": "Waspada", "BAHAYA": "Bahaya"}
KELAS = {"AMAN": "aman", "WASPADA": "waspada", "BAHAYA": "bahaya"}
JUDUL_HASIL = {
    "AMAN": "Tampak aman, tetap teliti",
    "WASPADA": "Hati-hati, ada tanda mencurigakan",
    "BAHAYA": "Kemungkinan besar penipuan",
}
JUDUL_DAFTAR = {
    "domain_hitam": "Domain berbahaya (daftar hitam)",
    "domain_putih": "Domain tepercaya (daftar putih)",
    "nomor_hitam": "Nomor berbahaya (daftar hitam)",
    "nomor_putih": "Nomor tepercaya (daftar putih)",
}
CONTOH = {
    "bank": ("🏦 Bank", "PERINGATAN: akun BCA Anda akan diblokir dalam 24 jam. Segera verifikasi di "
                        "bit.ly/bca-verif dan masukkan kode OTP."),
    "hadiah": ("🎁 Hadiah", "Selamat! Anda menang undian Rp50.000.000 dari Shopee. Klaim hadiah di "
                            "cutt.ly/hadiah-shopee, transfer biaya admin Rp250.000."),
    "paket": ("📦 Paket", "Paket Anda tertahan di gudang karena alamat tidak lengkap. Klik s.id/cek-paket "
                          "dan install file resi.apk untuk melacak."),
    "kerabat": ("💬 Kerabat", "Mah ini aku, nomor baru. HP lama rusak. Tolong transfer sekarang 500rb ke "
                              "rekening 1234567890123, jangan bilang papa ya, urgent"),
    "pinjol": ("💸 Pinjol", "Pinjaman cair 10 juta tanpa jaminan, tanpa BI checking! Cukup unggah KTP & "
                            "selfie di pinjam-cepat.top. Hubungi 0857-1111-2233."),
    "investasi": ("📈 Investasi", "Gabung grup VIP kami, modal 1 juta profit 10 juta dalam 3 hari dijamin! "
                                  "Daftar di cuan-kilat.vip sekarang juga."),
    "normal": ("✅ Normal", "Besok rapat jam 10 di ruang 3 ya, jangan lupa bawa laporan mingguan. Makasih!"),
}
KATA_MENDESAK = re.compile(
    r"\b(segera|sekarang juga|urgent|24 jam|otp|pin|password|kata sandi|transfer|diblokir|dibekukan|"
    r"hadiah|undian|klik|verifikasi|kode verifikasi|biaya admin|jangan (?:bilang|beritahu)\w*|rahasia)\b",
    re.I)
URL_I = re.compile(URL_RE.pattern, re.I)
PHONE_I = re.compile(PHONE_RE.pattern, re.I)
PHONE_ASING_I = re.compile(PHONE_ASING_RE.pattern, re.I)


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
.stApp textarea, .stApp input{font-size:16px !important;}   /* cegah zoom otomatis di iPhone */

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

/* pesan dengan sorotan */
.pesan-sorot{padding:.9rem 1rem; border:1px solid var(--garis); border-radius:12px; background:#fff;
  color:var(--tinta); line-height:1.7; white-space:pre-wrap; word-break:break-word;}
.pesan-sorot mark.tautan{background:#FFD3CF; color:#7A120C; padding:0 .2rem; border-radius:4px; font-weight:600;}
.pesan-sorot mark.kata{background:#FFE9A8; color:#5C3B00; padding:0 .2rem; border-radius:4px;}
.legenda{font-size:.85rem; color:var(--pudar); margin:.4rem 0 0;}
.legenda mark{padding:0 .35rem; border-radius:4px;}
.legenda mark.tautan{background:#FFD3CF; color:#7A120C;} .legenda mark.kata{background:#FFE9A8; color:#5C3B00;}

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
    """Argumen 'tombol selebar kolom' yang cocok dengan versi Streamlit terpasang."""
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


def tombol_unduh(label, **kw):
    return st.download_button(label, **_lebar_penuh(st.download_button), **kw)


def kotak(**kw):
    """Container berbingkai; tetap jalan di Streamlit versi lama."""
    try:
        return st.container(border=True, **kw)
    except TypeError:
        return st.container(**kw)


def kartu_skor(skor: int, tingkat: str, judul: str, sub: str = "") -> str:
    k = KELAS[tingkat]
    sub_html = f'<div class="sub">{html.escape(sub)}</div>' if sub else ""
    return (f'<div class="hasil hasil-{k}" role="status">'
            f'<div class="skor"><span class="angka">{skor}</span><span class="dari">dari 100</span></div>'
            f'<div class="badan"><span class="chip">{LABEL[tingkat]}</span>'
            f'<div class="judul">{html.escape(judul)}</div>{sub_html}'
            f'<div class="batang"><i style="left:{max(0, min(100, skor))}%"></i></div></div></div>')


def sorot_pesan(teks: str) -> str:
    """Tandai tautan/nomor (merah) dan kata bernada mendesak (kuning) pada pesan asli."""
    spans = []
    for pola in (URL_I, PHONE_I, PHONE_ASING_I):
        spans += [(m.start(), m.end(), "tautan") for m in pola.finditer(teks)]
    spans.sort()
    utama, akhir = [], -1
    for s, e, k in spans:
        if s >= akhir:
            utama.append((s, e, k))
            akhir = e
    for m in KATA_MENDESAK.finditer(teks):
        if all(m.end() <= s or m.start() >= e for s, e, _ in utama):
            utama.append((m.start(), m.end(), "kata"))
    utama.sort()
    keluar, pos = [], 0
    for s, e, k in utama:
        keluar.append(html.escape(teks[pos:s]))
        keluar.append(f'<mark class="{k}">{html.escape(teks[s:e])}</mark>')
        pos = e
    keluar.append(html.escape(teks[pos:]))
    return "".join(keluar), bool(utama)


def daftar_poin(items) -> str:
    return "\n".join(f"- {x}" for x in items) if items else "- (tidak ada)"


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
        "- Ketik sendiri alamat situs resmi di browser. Ada situs palsu yang memakai nama IASC.")


# ----------------------------------------------------------------------------- mesin deteksi
class KonsolDiam(Konsol):
    """Konsol tanpa keluaran (aplikasi web tidak memakai terminal)."""

    def cetak(self, teks: str = "") -> None:
        pass

    def tanya(self, prompt: str = "") -> str:
        raise EOFError


class KonsolTangkap(KonsolDiam):
    def __init__(self):
        self.baris = []

    def cetak(self, teks: str = "") -> None:
        self.baris.extend(str(teks).split("\n"))


@st.cache_resource(show_spinner="Menyiapkan model deteksi (hanya saat pertama kali)...")
def muat_mesin(root: str):
    app = AplikasiScamShield.bangun(Berkas(os.path.join(root, "data")), konsol=KonsolDiam())
    ktx = app.konteks
    # Analis khusus web: tidak menulis teks pesan ke riwayat.csv bersama (privasi pengunjung).
    try:
        a = ktx.analis
        analis = PenganalisPesan(a._strategi, a._hitam, a._putih, None)
    except AttributeError:
        analis = ktx.analis
    return SimpleNamespace(app=app, ktx=ktx, analis=analis, pemeriksa=ktx.pemeriksa_nomor, daftar=ktx.daftar)


mesin = muat_mesin(ROOT)

# ----------------------------------------------------------------------------- state sesi
S = st.session_state
for k, v in {"teks_pesan": "", "hasil_pesan": None, "teks_dicek": "", "hasil_nomor": None,
             "riwayat": [], "admin": False, "dilaporkan": set(), "evaluasi": None}.items():
    S.setdefault(k, v)


def catat_riwayat(h) -> None:
    S.riwayat.append({"waktu": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "skor": h.skor,
                      "tingkat": h.tingkat.value, "jenis": h.jenis,
                      "domain": ";".join(h.pesan.domain), "nomor": ";".join(h.pesan.nomor),
                      "cuplikan": h.pesan.teks_asli[:60]})


def periksa_pesan(teks: str) -> None:
    try:
        h = mesin.analis.periksa(teks)
    except ScamShieldError as e:
        S.hasil_pesan = None
        st.warning(str(e))
        return
    S.hasil_pesan, S.teks_dicek = h, teks.strip()
    catat_riwayat(h)


def pakai_contoh(kunci: str) -> None:
    S.teks_pesan = CONTOH[kunci][1]
    S.jalankan_pesan = True


def hapus_pesan() -> None:
    S.teks_pesan, S.hasil_pesan = "", None


# ----------------------------------------------------------------------------- halaman
st.markdown(CSS, unsafe_allow_html=True)
st.markdown(HERO, unsafe_allow_html=True)

tab_pesan, tab_nomor, tab_daftar, tab_riwayat, tab_eval, tab_info = st.tabs(
    ["🔎 Pesan", "📞 Nomor", "📋 Daftar", "🕘 Riwayat", "📊 Evaluasi", "ℹ️ Tentang"])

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

    st.text_area("Tempel pesan WhatsApp atau SMS di sini", key="teks_pesan", height=160,
                 placeholder="Contoh: Selamat! Anda menang undian Rp50 juta. Klik bit.ly/klaim-hadiah sekarang juga...")
    st.caption(f"{len(S.teks_pesan)} karakter. Teks pesan tidak disimpan di server.")

    kol_a, kol_b = st.columns([3, 1])
    with kol_a:
        periksa = tombol("Periksa pesan", type="primary", key="btn_periksa")
    with kol_b:
        tombol("Hapus", key="btn_hapus", on_click=hapus_pesan)

    if periksa or S.pop("jalankan_pesan", False):
        with st.spinner("Menganalisis pesan..."):
            periksa_pesan(S.teks_pesan)

    h = S.hasil_pesan
    if h is None:
        st.info("Belum ada hasil. Tempel pesan lalu tekan **Periksa pesan**, atau klik salah satu contoh di atas.")
    else:
        sub = f"Jenis: {h.jenis}" if h.jenis != "-" else "Tidak ada pola penipuan yang menonjol"
        st.markdown(kartu_skor(h.skor, h.tingkat.value, JUDUL_HASIL[h.tingkat.value], sub),
                    unsafe_allow_html=True)

        kiri, kanan = st.columns(2)
        with kiri, kotak():
            st.markdown("**Kenapa hasilnya begini?**")
            st.markdown(daftar_poin(h.alasan))
        with kanan, kotak():
            st.markdown("**Yang sebaiknya kamu lakukan**")
            st.markdown(daftar_poin(h.tindakan))

        teks_sorot, ada = sorot_pesan(S.teks_dicek or h.pesan.teks_asli)
        with st.expander("Bagian pesan yang dicurigai", expanded=ada):
            st.markdown(f'<div class="pesan-sorot">{teks_sorot}</div>'
                        '<p class="legenda"><mark class="tautan">merah</mark> tautan atau nomor &nbsp; '
                        '<mark class="kata">kuning</mark> kata yang sering dipakai untuk mendesak</p>',
                        unsafe_allow_html=True)
            if h.pesan.domain:
                st.caption("Domain: " + ", ".join(h.pesan.domain))
            if h.pesan.nomor:
                st.caption("Nomor: " + ", ".join(h.pesan.nomor))

        if h.mirip:
            with st.expander("Pesan paling mirip di dataset"):
                for t in h.mirip:
                    st.markdown(f"- **{t.label}** ({t.kemiripan:.0%} mirip): {t.teks[:140]}")

        if h.tingkat.value == "BAHAYA":
            with st.expander("Sudah terlanjur klik atau transfer?"):
                panduan_terlanjur()

        if h.skor >= AMBANG_LAPOR and (h.pesan.domain or h.pesan.nomor):
            kunci_lapor = "pesan:" + h.pesan.teks_asli
            if kunci_lapor in S.dilaporkan:
                st.success("Terima kasih, domain dan nomor dari pesan ini sudah dilaporkan.")
            elif tombol("🚩 Laporkan domain dan nomor ini", key="btn_lapor_pesan"):
                try:
                    baru_d = mesin.analis.laporkan(h)
                    baru_n = [n for n in h.pesan.nomor if mesin.pemeriksa.laporkan(n, h.jenis)]
                    mesin.ktx.simpan_daftar()
                except ScamShieldError as e:
                    st.error(str(e))
                else:
                    S.dilaporkan.add(kunci_lapor)
                    st.toast(f"{len(baru_d)} domain dan {len(baru_n)} nomor masuk daftar hitam.", icon="🚩")
                    st.rerun()

# ============================================================================= tab: nomor
with tab_nomor:
    st.markdown("Masukkan nomor yang menghubungimu. Format bebas: `0812-3456-7890`, `+62 812...`, atau `62812...`.")
    with st.form("form_nomor", clear_on_submit=False):
        nomor_in = st.text_input("Nomor telepon", placeholder="0812-3456-7890", key="nomor_in")
        kirim_nomor = tombol_form("Periksa nomor", type="primary")
    if kirim_nomor:
        try:
            S.hasil_nomor = mesin.pemeriksa.periksa(nomor_in)
        except ScamShieldError as e:
            S.hasil_nomor = None
            st.warning(str(e))

    hn = S.hasil_nomor
    if hn is None:
        st.info("Belum ada hasil. Ketik nomor lalu tekan **Periksa nomor** (atau tekan Enter).")
    else:
        judul_n = {"AMAN": "Tidak ada indikasi mencurigakan", "WASPADA": "Hati-hati dengan nomor ini",
                   "BAHAYA": "Nomor ini sangat mencurigakan"}[hn.tingkat.value]
        st.markdown(kartu_skor(hn.skor, hn.tingkat.value, judul_n, f"{hn.nomor} · {hn.operator}"),
                    unsafe_allow_html=True)
        with kotak():
            st.markdown("**Alasan penilaian**")
            st.markdown(daftar_poin(hn.alasan))
            for g in hn.sumber_gagal:
                st.warning(g)
            st.caption("Sumber data: " + ", ".join(mesin.pemeriksa.nama_sumber)
                       + ". Nomor yang belum pernah dilaporkan belum tentu aman.")

        if hn.skor >= 1 or True:
            if ("nomor:" + hn.nomor) in S.dilaporkan:
                st.success("Terima kasih, nomor ini sudah kamu laporkan.")
            else:
                with st.expander("Laporkan nomor ini sebagai penipuan"):
                    kategori = st.selectbox("Jenis penipuan", ["Tidak tahu", "Phishing / akun bank", "Hadiah palsu",
                                                               "Mengaku kerabat", "Pinjol ilegal", "Investasi palsu",
                                                               "Paket / APK palsu", "Lainnya"], key="kat_nomor")
                    if tombol("🚩 Kirim laporan", key="btn_lapor_nomor"):
                        try:
                            mesin.pemeriksa.laporkan(hn.nomor, "" if kategori == "Tidak tahu" else kategori)
                            mesin.ktx.simpan_daftar()
                        except ScamShieldError as e:
                            st.error(str(e))
                        else:
                            S.dilaporkan.add("nomor:" + hn.nomor)
                            st.toast("Nomor dicatat di daftar hitam.", icon="🚩")
                            st.rerun()

# ============================================================================= tab: daftar
with tab_daftar:
    st.markdown("Daftar yang dipakai aplikasi untuk menilai domain dan nomor. Daftar putih (tepercaya) "
                "mengalahkan semua penilaian lain, jadi perubahannya dibatasi untuk admin.")
    kunci_daftar = st.selectbox("Pilih daftar", list(mesin.daftar), format_func=lambda k: JUDUL_DAFTAR[k])
    obj, path_daftar = mesin.daftar[kunci_daftar]
    isi = obj.daftar_teks()
    st.metric("Jumlah entri", len(isi))
    cari = st.text_input("Cari", placeholder="Ketik sebagian domain atau nomor", key="cari_daftar")
    tampil = [x for x in isi if cari.strip().lower() in x.lower()] if cari.strip() else isi
    if tampil:
        st.dataframe(pd.DataFrame({"Entri": tampil}), hide_index=True, height=min(420, 40 + 35 * len(tampil)))
    else:
        st.info("Tidak ada entri yang cocok.")

    with st.expander("🔒 Kelola daftar (khusus admin)"):
        try:
            sandi = st.secrets.get("ADMIN_PASSWORD", "")
        except Exception:
            sandi = ""
        if not sandi:
            st.info("Mode admin belum aktif. Tambahkan `ADMIN_PASSWORD` di **Secrets** (Settings aplikasi di "
                    "Streamlit Cloud) untuk mengaktifkannya.")
        elif not S.admin:
            masuk = st.text_input("Kata sandi admin", type="password", key="sandi_admin")
            if tombol("Masuk", key="btn_admin") and hmac.compare_digest(str(masuk), str(sandi)):
                S.admin = True
                st.rerun()
            elif masuk:
                st.caption("Kata sandi belum cocok.")
        else:
            st.success("Mode admin aktif.")
            with st.form(f"tambah_{kunci_daftar}", clear_on_submit=True):
                baru = st.text_input("Tambah entri", placeholder="contoh.com atau 0812xxxxxxx")
                if tombol_form("Tambah"):
                    try:
                        ok = obj.tambah(baru)
                        mesin.ktx.simpan_daftar()
                        st.toast("Ditambahkan." if ok else "Sudah ada.", icon="✅")
                    except ScamShieldError as e:
                        st.error(str(e))
            hapus = st.multiselect("Hapus entri", [x.split("  (")[0] for x in isi], key=f"hapus_{kunci_daftar}")
            if hapus and tombol("Hapus yang dipilih", key=f"btn_hapus_{kunci_daftar}"):
                try:
                    for x in hapus:
                        obj.hapus(x)
                    mesin.ktx.simpan_daftar()
                except ScamShieldError as e:
                    st.error(str(e))
                else:
                    st.rerun()
            unggah = st.file_uploader("Impor dari file (.txt untuk domain, .csv untuk nomor)", key=f"impor_{kunci_daftar}")
            if unggah is not None and tombol("Impor file", key=f"btn_impor_{kunci_daftar}"):
                with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(unggah.name)[1]) as tmp:
                    tmp.write(unggah.getvalue())
                try:
                    n = obj.impor(tmp.name)
                    mesin.ktx.simpan_daftar()
                    st.toast(f"{n} entri baru diimpor.", icon="📥")
                except ScamShieldError as e:
                    st.error(str(e))
                finally:
                    os.unlink(tmp.name)
            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                pass
            try:
                obj.ekspor(tmp.name)
                with open(tmp.name, "rb") as f:
                    data_ekspor = f.read()
            finally:
                os.unlink(tmp.name)
            tombol_unduh("Unduh daftar ini", data_ekspor, file_name=os.path.basename(path_daftar),
                         key=f"unduh_{kunci_daftar}")
            if tombol("Keluar dari mode admin", key="btn_keluar_admin"):
                S.admin = False
                st.rerun()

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

        pilih = st.multiselect("Tampilkan tingkat", ["BAHAYA", "WASPADA", "AMAN"],
                               default=["BAHAYA", "WASPADA", "AMAN"], format_func=LABEL.get)
        df = pd.DataFrame(rw[::-1])
        df = df[df["tingkat"].isin(pilih)].rename(columns={
            "waktu": "Waktu", "skor": "Skor", "tingkat": "Tingkat", "jenis": "Jenis",
            "domain": "Domain", "nomor": "Nomor", "cuplikan": "Cuplikan"})
        st.dataframe(df, hide_index=True)
        kd, kh = st.columns(2)
        with kd:
            tombol_unduh("Unduh riwayat (.csv)", df.to_csv(index=False).encode("utf-8"),
                         file_name="riwayat_scamshield.csv", mime="text/csv")
        with kh:
            if tombol("Hapus riwayat sesi", key="btn_hapus_riwayat"):
                S.riwayat = []
                st.rerun()

# ============================================================================= tab: evaluasi
def jalankan_evaluasi():
    """Jalankan menu evaluasi bawaan dan ubah keluarannya menjadi tabel."""
    k = KonsolTangkap()
    mesin.app.menu_evaluasi.jalankan(replace(mesin.ktx, konsol=k))
    hasil, judul, baris = [], None, []
    pola = re.compile(r"^\s+(.+?)\s+(\d+)\s+([\d.]+)%\s+([\d.]+)%\s+([\d.]+)%$")
    for teks in k.baris:
        m = pola.match(teks)
        if m:
            baris.append({"Metode": m.group(1), "Ambang": int(m.group(2)), "Precision": float(m.group(3)),
                          "Recall": float(m.group(4)), "Akurasi": float(m.group(5))})
        elif teks.strip() and not teks.startswith(" ") and not teks.startswith("Menghitung"):
            if baris:
                hasil.append((judul, pd.DataFrame(baris)))
            judul, baris = teks.strip(), []
    if baris:
        hasil.append((judul, pd.DataFrame(baris)))
    return hasil


with tab_eval:
    st.markdown("Bandingkan tiga cara deteksi: **Aturan**, **KNN** (dilatih dari dataset), dan **Gabungan**. "
                "Prosesnya butuh beberapa detik.")
    if tombol("Jalankan evaluasi", type="primary", key="btn_eval"):
        with st.spinner("Menghitung precision, recall, dan akurasi..."):
            try:
                S.evaluasi = jalankan_evaluasi()
            except Exception as e:  # evaluasi tidak boleh menjatuhkan seluruh halaman
                S.evaluasi = None
                st.error(f"Evaluasi gagal: {e}")
    if S.evaluasi:
        for judul, tabel in S.evaluasi:
            with kotak():
                st.markdown(f"**{judul}**")
                st.dataframe(tabel.style.format({"Precision": "{:.1f}%", "Recall": "{:.1f}%", "Akurasi": "{:.1f}%"}),
                             hide_index=True)
                st.bar_chart(tabel.set_index("Metode")[["Precision", "Recall", "Akurasi"]])
        st.caption("Precision: dari pesan yang ditandai penipuan, berapa persen yang benar. Recall: dari semua "
                   "penipuan, berapa persen yang tertangkap. Hasil pada contoh pesan buatan tim terlalu optimistis "
                   "karena aturan disusun sambil melihat contoh itu; jangan dipakai sebagai klaim akurasi.")
    else:
        st.info("Tekan **Jalankan evaluasi** untuk melihat hasilnya.")

# ============================================================================= tab: tentang
with tab_info:
    st.markdown("### Cara membaca skor")
    st.markdown('<div class="skala"><span class="a">0 sampai 39: Aman</span>'
                '<span class="w">40 sampai 69: Waspada</span><span class="b">70 sampai 100: Bahaya</span></div>',
                unsafe_allow_html=True)
    st.markdown("### Cara kerja")
    st.markdown("- **Aturan**: mengenali tautan pendek, bahasa mendesak, permintaan data atau transfer, dan pola "
                "penipuan lain.\n"
                "- **Daftar hitam dan putih**: domain dan nomor yang pernah dilaporkan atau yang tepercaya.\n"
                "- **Model KNN**: membandingkan pesanmu dengan ribuan pesan spam dan pesan biasa.\n"
                "- Ketiganya digabung menjadi satu skor, lalu dijelaskan alasannya.")
    st.markdown("### Kenali tanda penipuan")
    st.markdown("- Memaksa bertindak cepat (\"dalam 24 jam\", \"sekarang juga\").\n"
                "- Meminta OTP, PIN, atau kata sandi.\n"
                "- Tautan pendek atau domain aneh yang menyerupai merek resmi.\n"
                "- Mengaku kerabat dengan nomor baru lalu minta uang.\n"
                "- Hadiah atau untung besar yang minta biaya di depan.")
    with st.expander("Sudah terlanjur klik atau transfer?"):
        panduan_terlanjur()
    st.markdown("### Batasan")
    st.markdown("ScamShield alat bantu, bukan jaminan. Hasil bisa keliru, terutama untuk pola penipuan baru. "
                "Aplikasi hanya menilai teks atau nomor yang kamu masukkan dan tidak membaca WhatsApp atau SMS-mu. "
                "Jika ragu, hubungi lembaga terkait lewat kanal resmi dan jangan membalas atau mengklik tautan dari pesan itu.")
    st.markdown("### Status sistem")
    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Domain hitam", len(mesin.daftar["domain_hitam"][0]))
    s2.metric("Domain putih", len(mesin.daftar["domain_putih"][0]))
    s3.metric("Nomor hitam", len(mesin.daftar["nomor_hitam"][0]))
    s4.metric("Nomor putih", len(mesin.daftar["nomor_putih"][0]))
    st.caption("Sumber cek nomor: " + ", ".join(mesin.pemeriksa.nama_sumber))