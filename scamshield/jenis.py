"""Jenis penipuan: abstract class + Factory."""
from abc import ABC, abstractmethod

from .models import Tingkat

LANGKAH_UMUM_BAHAYA = [
    "Blokir nomor pengirim.",
    "Laporkan ke pihak berwenang atau layanan resmi lembaga terkait.",
]


class JenisPenipuan(ABC):
    def __init__(self, nama: str, kata_kunci: tuple):
        self.nama = nama
        self._kata_kunci = kata_kunci

    def hitung_kecocokan(self, teks: str) -> int:
        return sum(k in teks for k in self._kata_kunci)

    @abstractmethod
    def _langkah_khusus(self) -> list:
        ...

    def panduan(self, tingkat: Tingkat) -> list:
        """Template method: langkah khusus jenis + langkah umum jika BAHAYA."""
        langkah = list(self._langkah_khusus())
        if tingkat is Tingkat.BAHAYA:
            langkah += LANGKAH_UMUM_BAHAYA
        return langkah


class Phishing(JenisPenipuan):
    def __init__(self):
        super().__init__("Phishing", ("verifikasi", "diblokir", "otp", "password", "login"))

    def _langkah_khusus(self):
        return ["Jangan klik tautan di pesan.",
                "Jangan bagikan OTP, PIN, atau password kepada siapa pun.",
                "Buka aplikasi atau situs resmi dengan mengetik alamatnya sendiri."]


class HadiahPalsu(JenisPenipuan):
    def __init__(self):
        super().__init__("Hadiah palsu", ("selamat", "menang", "hadiah", "undian", "klaim"))

    def _langkah_khusus(self):
        return ["Abaikan: hadiah asli tidak meminta biaya atau data pribadi.",
                "Jangan klik tautan klaim hadiah.",
                "Cek keaslian undian lewat kanal resmi penyelenggara."]


class PinjolIlegal(JenisPenipuan):
    def __init__(self):
        super().__init__("Pinjol", ("pinjaman", "cair", "tanpa jaminan", "bunga"))

    def _langkah_khusus(self):
        return ["Jangan unduh aplikasi dari tautan di pesan.",
                "Jangan izinkan akses kontak atau galeri ke aplikasi pinjaman tak dikenal.",
                "Pastikan pinjaman berasal dari penyelenggara yang terdaftar resmi."]


class Impersonasi(JenisPenipuan):
    def __init__(self):
        super().__init__("Impersonasi", ("mama", "papa", "nomor baru", "petugas", "bank", "transfer"))

    def _langkah_khusus(self):
        return ["Hubungi orang atau lembaga tersebut lewat nomor resmi yang sudah kamu simpan.",
                "Jangan transfer uang sebelum identitas terverifikasi."]


class PaketApk(JenisPenipuan):
    def __init__(self):
        super().__init__("Paket/APK palsu", ("paket", "kurir", "resi", "apk", "bea cukai", "lampiran"))

    def _langkah_khusus(self):
        return ["Jangan pasang file .apk atau aplikasi dari tautan di pesan.",
                "Cek resi langsung di aplikasi atau situs resmi ekspedisi.",
                "Jika sudah terpasang, putuskan internet dan hapus aplikasinya, lalu ganti password."]


class InvestasiLowongan(JenisPenipuan):
    def __init__(self):
        super().__init__("Investasi/lowongan palsu",
                         ("investasi", "komisi", "profit", "cuan", "lowongan", "kerja online", "deposit"))

    def _langkah_khusus(self):
        return ["Waspada janji untung besar atau kerja mudah dengan setoran di muka.",
                "Cek legalitas perusahaan di OJK atau kanal resmi sebelum menyetor uang."]


class JenisTidakDiketahui(JenisPenipuan):
    def __init__(self):
        super().__init__("Tidak diketahui", ())

    def _langkah_khusus(self):
        return ["Jangan klik tautan atau membalas pesan sebelum yakin keasliannya."]


class PabrikJenis:
    """Factory: memilih objek jenis penipuan dari kata kunci terbanyak."""

    def __init__(self):
        self._daftar = [Phishing(), HadiahPalsu(), PinjolIlegal(), Impersonasi(), PaketApk(),
                        InvestasiLowongan()]

    def buat(self, teks: str) -> JenisPenipuan:
        terbaik = max(self._daftar, key=lambda j: j.hitung_kecocokan(teks))
        return terbaik if terbaik.hitung_kecocokan(teks) > 0 else JenisTidakDiketahui()
