"""Menu aplikasi: pola Command + Composite.

    ItemMenu (ABC)  ->  satu pilihan menu dengan `jalankan(konteks)`
    Menu(ItemMenu)  ->  kumpulan ItemMenu; sebuah Menu bisa menjadi isi Menu lain (submenu)
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from .exceptions import ModelTidakTersediaError, ScamShieldError
from .models import HasilAnalisis
from .nomor import DaftarNomor, PemeriksaNomor
from .daftar import DaftarDomain


class Konsol:
    """Pembungkus input/output supaya menu bisa diuji tanpa keyboard."""

    def tanya(self, prompt: str = "") -> str:
        return input(prompt)

    def cetak(self, teks: str = "") -> None:
        print(teks)


@dataclass
class Konteks:
    """Objek bersama yang dipegang semua menu (hasil perakitan AplikasiScamShield)."""
    konsol: Konsol
    analis: object                 # PenganalisPesan
    pemeriksa_nomor: PemeriksaNomor
    riwayat: object                # RiwayatCSV
    daftar: dict = field(default_factory=dict)   # nama -> (DaftarDomain|DaftarNomor, path)
    terakhir: HasilAnalisis = None

    def simpan_daftar(self) -> None:
        for daftar, path in self.daftar.values():
            daftar.ekspor(path)


class ItemMenu(ABC):
    def __init__(self, judul: str):
        self.judul = judul

    @abstractmethod
    def jalankan(self, ktx: Konteks) -> None:
        ...


class Menu(ItemMenu):
    """Composite: Menu berisi ItemMenu (termasuk Menu lain)."""

    def __init__(self, judul: str, item=(), kembali: str = "Kembali"):
        super().__init__(judul)
        self._item = list(item)
        self._kembali = kembali

    def tambah(self, item: ItemMenu) -> None:
        self._item.append(item)

    def jalankan(self, ktx: Konteks) -> None:
        k = ktx.konsol
        while True:
            k.cetak(f"\n=== {self.judul} ===")
            for i, it in enumerate(self._item, 1):
                k.cetak(f" {i}. {it.judul}")
            k.cetak(f" 0. {self._kembali}")
            try:
                pilih = k.tanya("Pilih: ").strip()
            except EOFError:
                return
            if pilih == "0":
                return
            if not pilih.isdigit() or not 1 <= int(pilih) <= len(self._item):
                k.cetak("Pilihan tidak valid.")
                continue
            try:
                self._item[int(pilih) - 1].jalankan(ktx)
            except ScamShieldError as e:
                k.cetak(f"Error: {e}")


# --------------------------------------------------------------------------- menu utama
def _tampilkan_hasil(k: Konsol, h: HasilAnalisis) -> None:
    k.cetak(f"\nSkor risiko: {h.skor}/100 ({h.tingkat.value}) | Jenis: {h.jenis}")
    for a in h.alasan:
        k.cetak(f"  - {a}")
    if h.pesan.domain:
        k.cetak("  Domain: " + ", ".join(h.pesan.domain))
    if h.pesan.nomor:
        k.cetak("  Nomor : " + ", ".join(h.pesan.nomor))
    if h.mirip:
        k.cetak("  Pesan paling mirip di dataset:")
        for i, t in enumerate(h.mirip, 1):
            k.cetak(f"   {i}. [{t.label}] {t.teks[:70]} (kemiripan {t.kemiripan:.0%})")
    k.cetak("  Langkah yang disarankan:")
    for s in h.tindakan:
        k.cetak(f"   * {s}")


def _ya(k: Konsol, pertanyaan: str) -> bool:
    return k.tanya(f"{pertanyaan} (y/n): ").strip().lower() in ("y", "ya")


class MenuPeriksaPesan(ItemMenu):
    def __init__(self):
        super().__init__("Periksa pesan (WhatsApp/SMS)")

    def jalankan(self, ktx: Konteks) -> None:
        k = ktx.konsol
        teks = k.tanya("Tempel pesan: ")
        ktx.terakhir = ktx.analis.periksa(teks)
        _tampilkan_hasil(k, ktx.terakhir)
        h = ktx.terakhir
        if h.skor >= 40 and (h.pesan.domain or h.pesan.nomor) and _ya(k, "\nLaporkan domain/nomor di pesan ini?"):
            baru = ktx.analis.laporkan(h)
            baru_nomor = [n for n in h.pesan.nomor if ktx.pemeriksa_nomor.laporkan(n, h.jenis)]
            ktx.simpan_daftar()
            k.cetak(f"{len(baru)} domain dan {len(baru_nomor)} nomor baru masuk daftar hitam.")


class MenuPeriksaNomor(ItemMenu):
    def __init__(self):
        super().__init__("Periksa nomor telepon")

    def jalankan(self, ktx: Konteks) -> None:
        k = ktx.konsol
        h = ktx.pemeriksa_nomor.periksa(k.tanya("Masukkan nomor (mis. 0812-3456-7890 atau +62...): "))
        k.cetak(f"\nNomor   : {h.nomor} ({h.operator})")
        k.cetak(f"Risiko  : {h.skor}/100 ({h.tingkat.value})")
        for a in h.alasan:
            k.cetak(f"  - {a}")
        for g in h.sumber_gagal:
            k.cetak(f"  ! {g}")
        k.cetak(f"Sumber data dipakai: {', '.join(ktx.pemeriksa_nomor.nama_sumber)}")
        if _ya(k, "\nLaporkan nomor ini sebagai penipuan?"):
            kategori = k.tanya("Kategori (boleh kosong): ").strip()
            baru = ktx.pemeriksa_nomor.laporkan(h.nomor, kategori)
            ktx.simpan_daftar()
            k.cetak("Nomor dicatat di daftar hitam." if baru else "Laporan ditambahkan ke nomor yang sudah ada.")


# --------------------------------------------------------------------------- kelola daftar
class _ItemDaftar(ItemMenu):
    def __init__(self, judul: str, nama: str):
        super().__init__(judul)
        self._nama = nama

    def _ambil(self, ktx: Konteks):
        return ktx.daftar[self._nama]


class LihatDaftar(_ItemDaftar):
    def jalankan(self, ktx: Konteks) -> None:
        daftar, _ = self._ambil(ktx)
        isi = daftar.daftar_teks()
        ktx.konsol.cetak(f"{len(daftar)} entri." + (" 20 teratas:" if len(isi) > 20 else ""))
        for x in isi[:20]:
            ktx.konsol.cetak(f"  {x}")


class TambahEntri(_ItemDaftar):
    def jalankan(self, ktx: Konteks) -> None:
        daftar, _ = self._ambil(ktx)
        baru = daftar.tambah(ktx.konsol.tanya("Masukkan entri: "))
        ktx.simpan_daftar()
        ktx.konsol.cetak("Ditambahkan." if baru else "Sudah ada (jumlah laporan dinaikkan untuk nomor).")


class HapusEntri(_ItemDaftar):
    def jalankan(self, ktx: Konteks) -> None:
        daftar, _ = self._ambil(ktx)
        ada = daftar.hapus(ktx.konsol.tanya("Entri yang dihapus: "))
        ktx.simpan_daftar()
        ktx.konsol.cetak("Dihapus." if ada else "Entri tidak ditemukan.")


class ImporEntri(_ItemDaftar):
    def jalankan(self, ktx: Konteks) -> None:
        daftar, _ = self._ambil(ktx)
        n = daftar.impor(ktx.konsol.tanya("Path file: ").strip())
        ktx.simpan_daftar()
        ktx.konsol.cetak(f"{n} entri baru diimpor.")


class EksporEntri(_ItemDaftar):
    def jalankan(self, ktx: Konteks) -> None:
        daftar, _ = self._ambil(ktx)
        path = ktx.konsol.tanya("Simpan ke file: ").strip()
        daftar.ekspor(path)
        ktx.konsol.cetak(f"Diekspor ke {path}.")


def menu_daftar(judul: str, nama: str) -> Menu:
    return Menu(judul, [LihatDaftar("Lihat isi", nama), TambahEntri("Tambah entri", nama),
                        HapusEntri("Hapus entri", nama), ImporEntri("Impor dari file", nama),
                        EksporEntri("Ekspor ke file", nama)])


# --------------------------------------------------------------------------- riwayat & evaluasi
class MenuRiwayat(ItemMenu):
    def __init__(self, berkas_statistik: str):
        super().__init__("Riwayat dan statistik")
        self._berkas = berkas_statistik

    def jalankan(self, ktx: Konteks) -> None:
        k, r = ktx.konsol, ktx.riwayat
        terbaru = r.terbaru(5)
        k.cetak("5 pemeriksaan terakhir:" if terbaru else "Belum ada riwayat.")
        for x in terbaru:
            k.cetak(f"  {x['waktu']} | {x['skor']:>3} {x['tingkat']:<7} | {x['jenis']:<24} | {x['cuplikan']}")
        if terbaru:
            k.cetak("Tren jenis penipuan: " + str(dict(r.tren_jenis().most_common()) or "-"))
            k.cetak("Domain teratas     : " + str(r.domain_teratas() or "-"))
            k.cetak("Nomor teratas      : " + str(r.nomor_teratas() or "-"))
            r.ekspor_statistik_txt(self._berkas)
            k.cetak(f"(Statistik diekspor ke {self._berkas})")


class MenuEvaluasi(ItemMenu):
    """Membandingkan metode deteksi. `pabrik_penilai` menghasilkan [(judul, PenilaiMetode)]."""

    def __init__(self, pabrik_penilai, strategi):
        super().__init__("Evaluasi dan bandingkan metode")
        self._pabrik, self._strategi = pabrik_penilai, strategi  # strategi: callable -> [(s, ambang)]

    def jalankan(self, ktx: Konteks) -> None:
        k = ktx.konsol
        k.cetak("Menghitung (butuh beberapa detik)...")
        daftar = self._strategi()
        for judul, penilai in self._pabrik():
            k.cetak(f"\n{judul}")
            k.cetak(f"  {'Metode':<26}{'ambang':>7}{'precision':>11}{'recall':>9}{'akurasi':>9}")
            for (s, ambang), m in zip(daftar, penilai.bandingkan(daftar)):
                k.cetak(f"  {m.nama:<26}{ambang:>7}{m.precision:>11.1%}{m.recall:>9.1%}{m.akurasi:>9.1%}")


class MenuModelSiapPakai(ItemMenu):
    """Memasang model Hugging Face sebagai strategi tambahan pada gabungan."""

    def __init__(self, gabungan, nama_bawaan: str, bobot: float = 0.4, pabrik_model=None):
        super().__init__("Model siap pakai (Hugging Face)")
        self._gabungan, self._bawaan, self._bobot = gabungan, nama_bawaan, bobot
        self._pabrik = pabrik_model  # callable(nama) -> StrategiModelSiapPakai
        self._aktif = None

    def jalankan(self, ktx: Konteks) -> None:
        k = ktx.konsol
        if self._aktif:
            k.cetak(f"Model aktif: {self._aktif.nama_model}")
            return
        nama = k.tanya(f"ID model Hugging Face [{self._bawaan}]: ").strip() or self._bawaan
        k.cetak("Memuat model (unduhan pertama bisa lama, butuh internet)...")
        model = self._pabrik(nama)
        try:
            model.muat()
        except ModelTidakTersediaError as e:
            k.cetak(f"Tidak bisa memakai model: {e}\nAplikasi tetap berjalan dengan aturan + KNN.")
            return
        self._gabungan.tambah(model, self._bobot)
        self._aktif = model
        k.cetak(f"Model '{nama}' aktif dan ikut dihitung pada skor gabungan (bobot {self._bobot}).")
