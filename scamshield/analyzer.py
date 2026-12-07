"""Kelas utama: mengintegrasikan semua komponen lewat composition."""
from .daftar import DaftarHitam, DaftarPutih
from .jenis import PabrikJenis
from .models import HasilAnalisis, Tingkat
from .preprocess import PraProses
from .riwayat import RiwayatCSV
from .strategies import StrategiDeteksi

AMBANG_PENIPUAN = 40


class PenganalisPesan:
    def __init__(self, strategi: StrategiDeteksi, hitam: DaftarHitam, putih: DaftarPutih,
                 riwayat: RiwayatCSV = None, praproses: PraProses = None, pabrik: PabrikJenis = None):
        self._strategi, self._hitam, self._putih = strategi, hitam, putih
        self._riwayat = riwayat
        self._praproses = praproses or PraProses()
        self._pabrik = pabrik or PabrikJenis()

    def periksa(self, teks: str) -> HasilAnalisis:
        pesan = self._praproses.proses(teks)
        h = self._strategi.hitung(pesan)
        skor = round(h.skor)
        tingkat = Tingkat.dari_skor(skor)

        if skor >= AMBANG_PENIPUAN:
            jenis = self._pabrik.buat(pesan.teks_bersih)
            nama, tindakan = jenis.nama, jenis.panduan(tingkat)
        else:
            nama = "-"
            tindakan = ["Pesan tampak aman, tetap waspada pada tautan dan permintaan data pribadi."]

        hasil = HasilAnalisis(pesan, skor, tingkat, nama, h.alasan, h.mirip, tindakan)
        if self._riwayat:
            self._riwayat.simpan(hasil)
        return hasil

    def laporkan(self, hasil: HasilAnalisis) -> list:
        """Masukkan domain pesan ke daftar hitam; kembalikan domain yang baru ditambahkan."""
        return [d for d in hasil.pesan.domain if self._hitam.tambah(d)]
