"""Tampilan web (Streamlit) untuk ScamShield.

Jalankan lokal :  streamlit run streamlit_app.py
Deploy         :  Streamlit Community Cloud -> main file path = Scam-Shield/streamlit_app.py

Logika deteksi TIDAK diubah. File ini hanya memakai objek yang dirakit
AplikasiScamShield (paket `scamshield`), sama seperti app_gui.py (Tkinter) dan main.py (terminal).
"""
import hmac
import html
import inspect
import os
import re
import tempfile
from collections import Counter
from dataclasses import replace
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="ScamShield - Pemeriksa Penipuan", page_icon="🛡️", layout="wide")

from scamshield import AplikasiScamShield, Berkas, Konsol, ScamShieldError  # noqa: E402
from scamshield.preprocess import PHONE_ASING_RE, PHONE_RE, URL_RE  # noqa: E402
from scamshield.strategies import DAFTAR_ATURAN  # noqa: E402

BASE = os.path.dirname(os.path.abspath(__file__))
DIR_DATA = os.path.join(BASE, "data")

WARNA = {"AMAN": "#22c55e", "WASPADA": "#f59e0b", "BAHAYA": "#ef4444"}
EMOJI = {"AMAN": "🟢", "WASPADA": "🟠", "BAHAYA": "🔴"}
VONIS = {"AMAN": "Tampak aman", "WASPADA": "Perlu waspada", "BAHAYA": "Kemungkinan besar penipuan"}
JUDUL_DAFTAR = {
    "domain_hitam": "🚫 Domain hitam",
    "domain_putih": "✅ Domain putih",
    "nomor_hitam": "🚫 Nomor hitam",
    "nomor_putih": "✅ Nomor putih",
}
AMBANG_LAPOR = 40  # sama dengan menu terminal dan GUI Tkinter


def _penuh(fn) -> dict:
    """Streamlit baru memakai width='stretch'; versi lama use_container_width=True."""
    return {"width": "stretch"} if "width" in inspect.signature(fn).parameters else {"use_container_width": True}


TOMBOL_PENUH = _penuh(st.button)
KIRIM_PENUH = _penuh(st.form_submit_button)
UNDUH_PENUH = _penuh(st.download_button)
GRAFIK_PENUH = _penuh(st.plotly_chart)
TABEL_PENUH = _penuh(st.dataframe)

# ------------------------------------------------------------------------------------ gaya (CSS)
st.markdown("""
<style>
.hero{background:linear-gradient(135deg,#0f2027 0%,#203a43 50%,#2c5364 100%);padding:28px 34px;
      border-radius:18px;color:#fff;margin-bottom:18px;box-shadow:0 8px 30px rgba(0,0,0,.25);
      position:relative;overflow:hidden}
.hero:after{content:"🛡️";position:absolute;right:28px;top:6px;font-size:6.5rem;opacity:.18}
.hero h1{margin:0;font-size:2.2rem;color:#fff;padding:0}
.hero p{margin:6px 0 0;opacity:.88;font-size:1.02rem}
.kartu{border:1px solid rgba(128,128,128,.28);border-radius:14px;padding:16px 20px;
       background:rgba(128,128,128,.07);margin-bottom:12px}
.vonis-judul{font-size:1.55rem;font-weight:800;line-height:1.2;margin-bottom:4px}
.chip{display:inline-block;padding:4px 12px;margin:3px 5px 3px 0;border-radius:999px;font-size:.86rem;
      background:rgba(128,128,128,.16);border:1px solid rgba(128,128,128,.32)}
.chip.merah{background:rgba(239,68,68,.14);border-color:rgba(239,68,68,.5)}
.chip.biru{background:rgba(59,130,246,.14);border-color:rgba(59,130,246,.5)}
.chip.hijau{background:rgba(34,197,94,.14);border-color:rgba(34,197,94,.5)}
.pesan-box{line-height:1.9;padding:14px 18px;border-radius:12px;border:1px dashed rgba(128,128,128,.45);
           background:rgba(128,128,128,.05);word-break:break-word}
.mk-kata{background:rgba(245,158,11,.38);padding:1px 4px;border-radius:5px}
.mk-nomor{background:rgba(59,130,246,.38);padding:1px 4px;border-radius:5px}
.mk-tautan{background:rgba(239,68,68,.42);padding:1px 4px;border-radius:5px;font-weight:600}
.legenda{font-size:.82rem;opacity:.85;margin-top:6px}
div.stButton>button, div.stDownloadButton>button, div[data-testid="stFormSubmitButton"]>button{
    border-radius:11px;transition:transform .15s ease, box-shadow .15s ease}
div.stButton>button:hover, div.stDownloadButton>button:hover{
    transform:translateY(-2px);box-shadow:0 6px 16px rgba(0,0,0,.18)}
button[data-baseweb="tab"]{font-weight:600}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------------------------ perakitan
class BerkasWeb(Berkas):
    """Di web, riwayat tidak ditulis ke satu file bersama: pesan pengunjung tidak boleh tercampur.
    Riwayat disimpan per sesi browser (st.session_state)."""

    @property
    def riwayat(self):
        return os.devnull


@st.cache_resource(show_spinner="Melatih model KNN dari dataset...")
def muat_aplikasi() -> AplikasiScamShield:
    return AplikasiScamShield.bangun(BerkasWeb(DIR_DATA))


class KonsolTangkap(Konsol):
    """Menangkap keluaran menu (mis. evaluasi) sebagai teks, tanpa input."""

    def __init__(self):
        self.baris = []

    def cetak(self, teks: str = "") -> None:
        self.baris.append(str(teks))

    def tanya(self, prompt: str = "") -> str:
        raise EOFError


@st.cache_data(show_spinner=False)
def muat_contoh() -> dict:
    """Satu contoh pesan per kategori dari data/contoh_pesan_id.csv."""
    path = os.path.join(DIR_DATA, "contoh_pesan_id.csv")
    if not os.path.exists(path):
        return {}
    df = pd.read_csv(path)
    urut = [("phishing", "🏦 Bank"), ("hadiah", "🎁 Hadiah"), ("paket", "📦 Paket"),
            ("impersonasi", "💬 Kerabat"), ("pinjol", "💸 Pinjol"), ("investasi", "📈 Investasi"),
            ("normal", "✅ Normal")]
    hasil = {}
    for kat, label in urut:
        baris = df[df["category"] == kat]
        if not baris.empty:
            hasil[label] = baris.iloc[0]["text"]
    return hasil


app = muat_aplikasi()
ktx = app.konteks


# ------------------------------------------------------------------------------------ util tampilan
def gauge(skor: int, tingkat: str, judul: str) -> go.Figure:
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=skor,
        number={"suffix": "/100", "font": {"size": 42}},
        title={"text": judul, "font": {"size": 15}},
        gauge={"axis": {"range": [0, 100], "tickwidth": 1},
               "bar": {"color": WARNA[tingkat], "thickness": 0.34},
               "bgcolor": "rgba(0,0,0,0)", "borderwidth": 0,
               "steps": [{"range": [0, 40], "color": "rgba(34,197,94,.22)"},
                         {"range": [40, 70], "color": "rgba(245,158,11,.22)"},
                         {"range": [70, 100], "color": "rgba(239,68,68,.22)"}]}))
    fig.update_layout(height=260, margin=dict(l=25, r=25, t=55, b=5), paper_bgcolor="rgba(0,0,0,0)")
    return fig


def chip(teks: str, gaya: str = "") -> str:
    return f'<span class="chip {gaya}">{html.escape(str(teks))}</span>'


def kartu_vonis(tingkat: str, skor: int, keterangan: str) -> str:
    w = WARNA[tingkat]
    return (f'<div class="kartu" style="border-left:8px solid {w}">'
            f'<div class="vonis-judul" style="color:{w}">{EMOJI[tingkat]} {VONIS[tingkat]}</div>'
            f'<div>Skor risiko <b>{skor}/100</b> &nbsp;·&nbsp; {keterangan}</div></div>')


_ATURAN_RE = [re.compile(a.pola, re.I) for a in DAFTAR_ATURAN]
_NOMOR_RE = [re.compile(PHONE_RE.pattern, re.I), re.compile(PHONE_ASING_RE.pattern, re.I)]
_TAUTAN_RE = re.compile(URL_RE.pattern, re.I)


def pesan_bertanda(teks: str) -> str:
    """Pesan asli dengan penanda warna: kata mencurigakan, nomor, dan tautan (HTML aman)."""
    label = [None] * len(teks)
    for kelompok, pola in ([("kata", p) for p in _ATURAN_RE] + [("nomor", p) for p in _NOMOR_RE]
                           + [("tautan", _TAUTAN_RE)]):  # yang terakhir menimpa yang awal
        for m in pola.finditer(teks):
            for i in range(m.start(), m.end()):
                label[i] = kelompok
    keluar, i = [], 0
    while i < len(teks):
        j = i
        while j < len(teks) and label[j] == label[i]:
            j += 1
        potong = html.escape(teks[i:j]).replace("\n", "<br>")
        keluar.append(f'<span class="mk-{label[i]}">{potong}</span>' if label[i] else potong)
        i = j
    return "".join(keluar)


def catat_riwayat(h) -> None:
    st.session_state.riwayat.append({
        "waktu": datetime.now().strftime("%H:%M:%S"), "skor": h.skor, "tingkat": h.tingkat.value,
        "jenis": h.jenis, "domain": ";".join(h.pesan.domain), "nomor": ";".join(h.pesan.nomor),
        "cuplikan": h.pesan.teks_asli[:60]})


def sandi_admin():
    try:
        return st.secrets.get("ADMIN_PASSWORD")
    except Exception:  # belum ada secrets.toml
        return None


def boleh_ubah() -> bool:
    """Tanpa ADMIN_PASSWORD (pemakaian lokal) semua orang boleh mengubah daftar."""
    return True if not sandi_admin() else st.session_state.get("admin", False)


# ------------------------------------------------------------------------------------ state sesi
for kunci, awal in {"riwayat": [], "hasil_pesan": None, "hasil_nomor": None, "id_hasil": 0,
                    "sudah_lapor": False, "input_pesan": "", "input_nomor": ""}.items():
    st.session_state.setdefault(kunci, awal)


def isi_contoh_pesan(teks: str) -> None:
    st.session_state.input_pesan = teks
    st.session_state.auto_pesan = True


def bersihkan_pesan() -> None:
    st.session_state.input_pesan = ""
    st.session_state.hasil_pesan = None


def isi_contoh_nomor(nomor: str) -> None:
    st.session_state.input_nomor = nomor
    st.session_state.auto_nomor = True


# ------------------------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown("## 🛡️ ScamShield")
    st.caption("Pemeriksa pesan & nomor penipuan WhatsApp/SMS")
    st.divider()
    st.markdown("**Status sistem**")
    kotak_status = st.container()  # diisi di akhir skrip supaya angkanya selalu terbaru
    st.divider()
    st.markdown("**Tips cepat**")
    st.markdown("- Jangan pernah bagikan **OTP / PIN / password**\n"
                "- Bank & kurir resmi tidak minta **transfer lewat chat**\n"
                "- Ketik alamat situs resmi sendiri, **jangan klik tautan**\n"
                "- File **.apk** dari chat = hampir pasti jebakan")
    if sandi_admin():
        st.divider()
        if st.session_state.get("admin"):
            st.success("Mode admin aktif")
        else:
            masuk = st.text_input("Sandi admin (untuk ubah daftar)", type="password")
            if masuk and hmac.compare_digest(masuk, str(sandi_admin())):
                st.session_state.admin = True
                st.rerun()

# ------------------------------------------------------------------------------------ hero
st.markdown("""
<div class="hero">
  <h1>ScamShield</h1>
  <p>Tempel pesan mencurigakan atau nomor asing, lalu lihat skor risikonya dalam sekejap.<br>
  Gabungan aturan, daftar hitam/putih, dan model KNN yang dilatih dari ribuan pesan.</p>
</div>
""", unsafe_allow_html=True)

tab_pesan, tab_nomor, tab_daftar, tab_riwayat, tab_eval, tab_tentang = st.tabs(
    ["🔎 Periksa Pesan", "📞 Periksa Nomor", "🗂️ Daftar Hitam/Putih", "📊 Riwayat", "🧪 Evaluasi", "ℹ️ Tentang"])

# ====================================================================================== PERIKSA PESAN
with tab_pesan:
    contoh = muat_contoh()
    if contoh:
        st.markdown("**Coba contoh** (klik, langsung diperiksa):")
        kolom = st.columns(len(contoh))
        for kol, (label, teks) in zip(kolom, contoh.items()):
            kol.button(label, key=f"contoh_{label}", on_click=isi_contoh_pesan, args=(teks,), **TOMBOL_PENUH)

    st.text_area("Tempel pesan WhatsApp / SMS di sini", key="input_pesan", height=150,
                 placeholder="Contoh: Selamat! Anda menang undian Rp50 juta. Klik bit.ly/klaim-hadiah sekarang juga...")
    b1, b2, _ = st.columns([1.2, 1, 3])
    klik_periksa = b1.button("🔍 Periksa sekarang", type="primary", **TOMBOL_PENUH)
    b2.button("🧹 Bersihkan", on_click=bersihkan_pesan, **TOMBOL_PENUH)

    if klik_periksa or st.session_state.pop("auto_pesan", False):
        try:
            with st.spinner("Menganalisis pesan..."):
                h = ktx.analis.periksa(st.session_state.input_pesan)
        except ScamShieldError as e:
            st.warning(str(e))
        else:
            st.session_state.hasil_pesan = h
            st.session_state.id_hasil += 1
            st.session_state.sudah_lapor = False
            catat_riwayat(h)
            st.toast(f"{EMOJI[h.tingkat.value]} {VONIS[h.tingkat.value]} ({h.skor}/100)")

    h = st.session_state.hasil_pesan
    if h is not None:
        tingkat = h.tingkat.value
        st.divider()
        kiri, kanan = st.columns([1, 1.5], gap="large")
        with kiri:
            st.plotly_chart(gauge(h.skor, tingkat, "Skor risiko"), key=f"g_{st.session_state.id_hasil}",
                            **GRAFIK_PENUH)
        with kanan:
            ket = f"Jenis: <b>{html.escape(h.jenis)}</b>" if h.jenis != "-" else "Tidak terindikasi jenis penipuan tertentu"
            st.markdown(kartu_vonis(tingkat, h.skor, ket), unsafe_allow_html=True)
            st.markdown("**Pesanmu, dengan bagian yang mencurigakan ditandai:**")
            st.markdown(f'<div class="pesan-box">{pesan_bertanda(h.pesan.teks_asli)}</div>'
                        '<div class="legenda"><span class="mk-tautan">tautan</span> &nbsp;'
                        '<span class="mk-nomor">nomor telepon</span> &nbsp;'
                        '<span class="mk-kata">kata/pola penipuan</span></div>', unsafe_allow_html=True)

        a, b = st.columns(2, gap="large")
        with a:
            st.markdown("#### 🧩 Kenapa skornya segini?")
            if h.alasan:
                st.markdown("".join(chip(x, "merah" if h.skor >= 70 else "") for x in h.alasan),
                            unsafe_allow_html=True)
            else:
                st.markdown(chip("tidak ada indikasi mencurigakan", "hijau"), unsafe_allow_html=True)
            if h.pesan.domain or h.pesan.nomor or h.pesan.rekening:
                st.markdown("**Terdeteksi di pesan:**")
                st.markdown("".join([chip(f"🔗 {d}", "merah") for d in h.pesan.domain]
                                    + [chip(f"📞 {n}", "biru") for n in h.pesan.nomor]
                                    + [chip(f"🏦 {r}") for r in h.pesan.rekening]), unsafe_allow_html=True)
        with b:
            st.markdown("#### ✅ Langkah yang disarankan")
            for i, s in enumerate(h.tindakan):
                st.checkbox(s, key=f"lk_{st.session_state.id_hasil}_{i}")

        if h.mirip:
            st.markdown("#### 🔬 Pesan paling mirip di dataset")
            for t in h.mirip:
                ikon = "🚩 spam" if t.label == "spam" else "💬 normal"
                st.progress(max(0.0, min(1.0, t.kemiripan)), text=f"{ikon} · mirip {t.kemiripan:.0%} — {t.teks[:110]}")

        bisa_lapor = h.skor >= AMBANG_LAPOR and bool(h.pesan.domain or h.pesan.nomor)
        if bisa_lapor:
            if st.session_state.sudah_lapor:
                st.success("Terima kasih, laporanmu sudah dicatat.")
            elif st.button("🚨 Laporkan domain/nomor ke daftar hitam"):
                try:
                    baru = ktx.analis.laporkan(h)
                    baru_nomor = [n for n in h.pesan.nomor if ktx.pemeriksa_nomor.laporkan(n, h.jenis)]
                    ktx.simpan_daftar()
                except ScamShieldError as e:
                    st.error(str(e))
                else:
                    st.session_state.sudah_lapor = True
                    st.toast(f"{len(baru)} domain dan {len(baru_nomor)} nomor baru masuk daftar hitam.", icon="🚨")
                    st.rerun()

# ====================================================================================== PERIKSA NOMOR
with tab_nomor:
    daftar_hitam_nomor = ktx.daftar["nomor_hitam"][0]
    contoh_nomor = {"🚨 Daftar hitam": (daftar_hitam_nomor.semua[0].nomor if len(daftar_hitam_nomor)
                                                   else "081234567890"),
                    "🌍 Luar negeri": "+14155550123",
                    "📱 Wajar": "0813-5555-0101"}
    st.markdown("**Coba contoh** (klik, langsung diperiksa):")
    kolom = st.columns(len(contoh_nomor) + 2)
    for kol, (label, nomor) in zip(kolom, contoh_nomor.items()):
        kol.button(label, key=f"cn_{label}", on_click=isi_contoh_nomor, args=(nomor,), **TOMBOL_PENUH)

    n1, n2 = st.columns([3, 1], vertical_alignment="bottom")
    n1.text_input("Nomor telepon (mis. 0812-3456-7890 atau +62...)", key="input_nomor")
    klik_nomor = n2.button("🔍 Periksa nomor", type="primary", **TOMBOL_PENUH)

    if klik_nomor or st.session_state.pop("auto_nomor", False):
        try:
            st.session_state.hasil_nomor = ktx.pemeriksa_nomor.periksa(st.session_state.input_nomor)
            st.session_state.id_hasil += 1
        except ScamShieldError as e:
            st.warning(str(e))
        else:
            hn = st.session_state.hasil_nomor
            st.toast(f"{EMOJI[hn.tingkat.value]} {VONIS[hn.tingkat.value]} ({hn.skor}/100)")

    hn = st.session_state.hasil_nomor
    if hn is not None:
        tingkat = hn.tingkat.value
        st.divider()
        kiri, kanan = st.columns([1, 1.5], gap="large")
        with kiri:
            st.plotly_chart(gauge(hn.skor, tingkat, "Risiko nomor"), key=f"gn_{st.session_state.id_hasil}",
                            **GRAFIK_PENUH)
        with kanan:
            st.markdown(kartu_vonis(tingkat, hn.skor, f"Nomor <b>{html.escape(hn.nomor)}</b>"),
                        unsafe_allow_html=True)
            st.markdown(chip(f"📡 Operator: {hn.operator}", "biru"), unsafe_allow_html=True)
            st.markdown("**Alasan:**")
            st.markdown("".join(chip(x, "merah" if hn.skor >= 70 else "") for x in hn.alasan),
                        unsafe_allow_html=True)
            for g in hn.sumber_gagal:
                st.warning(g)
            st.caption("Sumber data dipakai: " + ", ".join(ktx.pemeriksa_nomor.nama_sumber))

        with st.expander("🚨 Laporkan nomor ini sebagai penipuan"):
            kategori = st.selectbox("Kategori", ["", "phishing", "hadiah", "pinjol", "impersonasi", "paket",
                                                 "investasi", "spam"], key="kat_lapor_nomor")
            if st.button("Kirim laporan"):
                try:
                    baru = ktx.pemeriksa_nomor.laporkan(hn.nomor, kategori)
                    ktx.simpan_daftar()
                except ScamShieldError as e:
                    st.error(str(e))
                else:
                    st.success("Nomor dicatat di daftar hitam." if baru
                               else "Laporan ditambahkan ke nomor yang sudah ada.")

# ====================================================================================== DAFTAR
with tab_daftar:
    st.markdown("Pantau dan kelola basis data yang dipakai sebagai bahan deteksi.")
    ringkas = st.columns(4)
    for kol, (kunci, judul) in zip(ringkas, JUDUL_DAFTAR.items()):
        kol.metric(judul, len(ktx.daftar[kunci][0]))

    kunci = st.selectbox("Pilih daftar", list(JUDUL_DAFTAR), format_func=JUDUL_DAFTAR.get)
    daftar, _path = ktx.daftar[kunci]
    nomor_mode = kunci.startswith("nomor")

    if boleh_ubah():
        with st.expander("➕ Kelola entri (tambah / hapus / impor)"):
            with st.form(f"form_tambah_{kunci}", clear_on_submit=True):
                f1, f2 = st.columns([4, 1], vertical_alignment="bottom")
                nilai = f1.text_input("Nomor telepon" if nomor_mode else "Domain (mis. contoh-jahat.xyz)")
                kirim = f2.form_submit_button("Tambah", **KIRIM_PENUH)
            if kirim and nilai.strip():
                try:
                    baru = daftar.tambah(nilai.strip())
                    ktx.simpan_daftar()
                    st.toast("Ditambahkan." if baru else "Sudah ada (jumlah laporan dinaikkan untuk nomor).",
                             icon="➕")
                except ScamShieldError as e:
                    st.error(str(e))

            pilihan = [e.nomor for e in daftar.semua] if nomor_mode else daftar.daftar_teks()
            hapus = st.multiselect("Hapus entri", pilihan)
            if hapus and st.button(f"🗑️ Hapus {len(hapus)} entri terpilih"):
                try:
                    for x in hapus:
                        daftar.hapus(x)
                    ktx.simpan_daftar()
                except ScamShieldError as e:
                    st.error(str(e))
                else:
                    st.toast(f"{len(hapus)} entri dihapus.", icon="🗑️")
                    st.rerun()

            berkas = st.file_uploader("Impor dari file (.csv untuk nomor, .txt untuk domain)",
                                      type=["csv", "txt"], key=f"imp_{kunci}")
            if berkas is not None and st.button("📥 Impor sekarang"):
                try:
                    with tempfile.NamedTemporaryFile("wb", delete=False, suffix=".tmp") as tmp:
                        tmp.write(berkas.getvalue())
                    n = daftar.impor(tmp.name)
                    ktx.simpan_daftar()
                    os.unlink(tmp.name)
                except ScamShieldError as e:
                    st.error(str(e))
                else:
                    st.toast(f"{n} entri baru diimpor.", icon="📥")
                    st.rerun()
    else:
        st.info("Mengubah daftar butuh sandi admin (isi di sidebar).")

    cari = st.text_input("🔎 Cari di daftar ini", key=f"cari_{kunci}")
    if nomor_mode:
        df = pd.DataFrame([{"nomor": e.nomor, "laporan": e.jumlah, "kategori": e.kategori, "sumber": e.sumber}
                           for e in daftar.semua], columns=["nomor", "laporan", "kategori", "sumber"])
        if cari:
            df = df[df["nomor"].str.contains(cari, case=False) | df["kategori"].str.contains(cari, case=False)]
        st.dataframe(df, hide_index=True, **TABEL_PENUH,
                     column_config={"laporan": st.column_config.ProgressColumn(
                         "Laporan", min_value=0, max_value=max(5, int(df["laporan"].max()) if len(df) else 5),
                         format="%d")})
    else:
        df = pd.DataFrame({"domain": daftar.daftar_teks()})
        if cari:
            df = df[df["domain"].str.contains(cari, case=False)]
        st.dataframe(df, hide_index=True, **TABEL_PENUH)
    st.caption(f"{len(df)} entri ditampilkan.")

    with tempfile.TemporaryDirectory() as tmp:
        ekspor = os.path.join(tmp, "ekspor")
        daftar.ekspor(ekspor)
        with open(ekspor, "rb") as f:
            isi = f.read()
    st.download_button("📤 Unduh daftar ini", isi, file_name=f"{kunci}.{'csv' if nomor_mode else 'txt'}",
                       **UNDUH_PENUH)

# ====================================================================================== RIWAYAT
with tab_riwayat:
    r = st.session_state.riwayat
    if not r:
        st.info("Belum ada pemeriksaan di sesi ini. Coba periksa satu pesan dulu di tab **Periksa Pesan**.")
    else:
        df = pd.DataFrame(r)
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total pemeriksaan", len(df))
        m2.metric("Berbahaya", int((df["tingkat"] == "BAHAYA").sum()))
        m3.metric("Waspada", int((df["tingkat"] == "WASPADA").sum()))
        m4.metric("Rata-rata skor", f"{df['skor'].mean():.0f}")

        g1, g2 = st.columns(2)
        with g1:
            hit = df["tingkat"].value_counts()
            donat = go.Figure(go.Pie(labels=list(hit.index), values=list(hit.values), hole=.55,
                                     marker=dict(colors=[WARNA[x] for x in hit.index]), textinfo="label+value"))
            donat.update_layout(title="Sebaran tingkat risiko", height=300, margin=dict(t=50, b=10, l=10, r=10),
                                paper_bgcolor="rgba(0,0,0,0)", showlegend=False)
            st.plotly_chart(donat, key="donat_riwayat", **GRAFIK_PENUH)
        with g2:
            tren = Counter(x for x in df["jenis"] if x not in ("-", ""))
            if tren:
                bar = go.Figure(go.Bar(x=list(tren.values()), y=list(tren.keys()), orientation="h",
                                       marker_color="#ef4444"))
                bar.update_layout(title="Jenis penipuan terdeteksi", height=300, margin=dict(t=50, b=10, l=10, r=10),
                                  paper_bgcolor="rgba(0,0,0,0)", yaxis=dict(autorange="reversed"))
                st.plotly_chart(bar, key="bar_riwayat", **GRAFIK_PENUH)
            else:
                st.info("Belum ada pesan yang terdeteksi sebagai penipuan.")

        garis = go.Figure(go.Scatter(x=list(range(1, len(df) + 1)), y=df["skor"], mode="lines+markers",
                                     marker=dict(size=10, color=[WARNA[x] for x in df["tingkat"]]),
                                     line=dict(color="rgba(128,128,128,.5)"), text=df["cuplikan"],
                                     hovertemplate="Pemeriksaan %{x}<br>Skor %{y}<br>%{text}<extra></extra>"))
        garis.update_layout(title="Skor tiap pemeriksaan", height=260, margin=dict(t=50, b=10, l=10, r=10),
                            paper_bgcolor="rgba(0,0,0,0)", yaxis=dict(range=[0, 105]), xaxis=dict(dtick=1))
        st.plotly_chart(garis, key="garis_riwayat", **GRAFIK_PENUH)

        tampil = df.iloc[::-1].copy()
        tampil["tingkat"] = tampil["tingkat"].map(lambda x: f"{EMOJI[x]} {x}")
        st.dataframe(tampil, hide_index=True, **TABEL_PENUH,
                     column_config={"skor": st.column_config.ProgressColumn("Skor", min_value=0, max_value=100,
                                                                            format="%d")})
        d1, d2, _ = st.columns([1, 1, 3])
        d1.download_button("📤 Unduh CSV", df.to_csv(index=False).encode("utf-8"), "riwayat.csv", "text/csv",
                           **UNDUH_PENUH)
        if d2.button("🗑️ Hapus riwayat", **TOMBOL_PENUH):
            st.session_state.riwayat = []
            st.rerun()
    st.caption("Riwayat hanya tersimpan di sesi browser kamu dan hilang saat halaman ditutup.")

# ====================================================================================== EVALUASI
BARIS_EVAL = re.compile(r"^\s+(?P<m>.+?)\s+(?P<ambang>\d+)\s+(?P<p>[\d.]+)%\s+(?P<r>[\d.]+)%\s+(?P<a>[\d.]+)%\s*$")


@st.cache_data(show_spinner=False)
def hitung_evaluasi() -> list:
    kons = KonsolTangkap()
    muat_aplikasi().menu_evaluasi.jalankan(replace(muat_aplikasi().konteks, konsol=kons))
    return kons.baris


def urai_evaluasi(baris: list) -> list:
    """[(judul, DataFrame)] dari keluaran teks MenuEvaluasi (hanya memakai API publik)."""
    hasil, judul, rows = [], None, []
    for b in "\n".join(baris).splitlines():
        if not b.strip() or b.startswith("Menghitung"):
            continue
        m = BARIS_EVAL.match(b)
        if m:
            rows.append({"Metode": m["m"], "Ambang": int(m["ambang"]), "Precision": float(m["p"]),
                         "Recall": float(m["r"]), "Akurasi": float(m["a"])})
        elif not b.startswith(" "):
            if judul and rows:
                hasil.append((judul, pd.DataFrame(rows)))
            judul, rows = b.strip(), []
    if judul and rows:
        hasil.append((judul, pd.DataFrame(rows)))
    return hasil


with tab_eval:
    st.markdown("Bandingkan seberapa baik tiap metode mendeteksi spam: **aturan**, **KNN**, dan **gabungan**.")
    if st.button("▶️ Jalankan evaluasi", type="primary"):
        st.session_state.eval_jalan = True
    if st.session_state.get("eval_jalan"):
        with st.spinner("Menghitung precision, recall, dan akurasi..."):
            baris = hitung_evaluasi()
        tabel = urai_evaluasi(baris)
        if not tabel:
            st.code("\n".join(baris))
        for judul, df in tabel:
            st.markdown(f"##### {judul}")
            fig = go.Figure([go.Bar(name=k, x=df["Metode"], y=df[k], text=df[k].map(lambda v: f"{v:.0f}%"),
                                    textposition="outside") for k in ("Precision", "Recall", "Akurasi")])
            fig.update_layout(barmode="group", height=340, yaxis=dict(range=[0, 112], title="%"),
                              margin=dict(t=20, b=10, l=10, r=10), paper_bgcolor="rgba(0,0,0,0)",
                              legend=dict(orientation="h", y=1.12))
            st.plotly_chart(fig, key=f"eval_{judul[:20]}", **GRAFIK_PENUH)
            st.dataframe(df, hide_index=True, **TABEL_PENUH,
                         column_config={k: st.column_config.NumberColumn(format="%.1f%%")
                                        for k in ("Precision", "Recall", "Akurasi")})
        with st.expander("Keluaran mentah"):
            st.code("\n".join(baris))
        st.caption("Model Hugging Face opsional hanya tersedia di versi terminal/Tkinter.")

# ====================================================================================== TENTANG
with tab_tentang:
    st.markdown("""
### Cara kerja
1. **Pra-proses**: pesan dibersihkan, lalu tautan/domain, nomor telepon, dan nomor rekening diekstrak.
2. **Tiga penilai** dijumlahkan menjadi satu skor 0–100:
   - **Aturan**: pola kata khas penipuan (mendesak, minta OTP, tautan pendek, dll.) + daftar hitam/putih domain
   - **Nomor telepon**: reputasi nomor yang tercantum di pesan
   - **KNN TF-IDF**: kemiripan dengan ribuan pesan spam/normal di dataset (bobot 0,4)
3. **Tingkat risiko**: 🟢 AMAN (< 40) · 🟠 WASPADA (40–69) · 🔴 BAHAYA (≥ 70)
4. Jika skor ≥ 40, sistem menebak **jenis penipuan** dan memberi **langkah yang disarankan**.

### Privasi
Isi pesan yang kamu periksa **tidak disimpan** di server. Riwayat hanya ada di sesi browsermu.
Yang tersimpan permanen hanya domain/nomor yang kamu **laporkan** ke daftar hitam.

### Catatan
ScamShield adalah alat bantu, bukan jaminan. Hasil "aman" bukan berarti pasti aman: tetap jangan bagikan
OTP/PIN, dan verifikasi lewat kanal resmi.
""")

# ====================================================================================== SIDEBAR (angka terbaru)
with kotak_status:
    c1, c2 = st.columns(2)
    c1.metric("Domain hitam", len(ktx.daftar["domain_hitam"][0]))
    c2.metric("Nomor hitam", len(ktx.daftar["nomor_hitam"][0]))
    c1.metric("Domain putih", len(ktx.daftar["domain_putih"][0]))
    c2.metric("Cek sesi ini", len(st.session_state.riwayat))
    st.caption("Sumber cek nomor: " + ", ".join(ktx.pemeriksa_nomor.nama_sumber))