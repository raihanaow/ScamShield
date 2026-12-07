"""Pengecekan nomor telepon.

Beberapa class dengan tanggung jawab sendiri, dirangkai lewat composition:

    NomorTelepon        value object: normalisasi + validasi format
    DaftarNomor (ABC)   basis data nomor (hitam / putih), file handling CSV
    SumberReputasi (ABC)
        SumberFormat        penilaian dari bentuk nomor
        SumberDaftarLokal   penilaian dari daftar hitam/putih lokal
        SumberAPI           adapter ke layanan reputasi nomor eksternal (opsional)
    PemeriksaNomor      menggabungkan semua sumber (polymorphism)
"""
import csv
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass

from .daftar import Pengamat
from .exceptions import (BerkasError, NomorTidakValidError, SumberTidakTersediaError)
from .models import HasilNomor, LaporanSumber, Tingkat

# Awalan seluler Indonesia (tiga digit setelah 0).
OPERATOR = {
    **dict.fromkeys(("811", "812", "813", "821", "822", "823", "851", "852", "853"), "Telkomsel"),
    **dict.fromkeys(("814", "815", "816", "855", "856", "857", "858"), "Indosat"),
    **dict.fromkeys(("817", "818", "819", "859", "877", "878"), "XL"),
    **dict.fromkeys(("831", "832", "833", "838"), "Axis"),
    **dict.fromkeys(("895", "896", "897", "898", "899"), "Tri"),
    **dict.fromkeys(("881", "882", "883", "884", "885", "886", "887", "888", "889"), "Smartfren"),
}


class NomorTelepon:
    """Value object: satu nomor yang sudah dinormalisasi (08xx... atau +kode negara)."""

    def __init__(self, mentah: str):
        if mentah is None or not str(mentah).strip():
            raise NomorTidakValidError("Nomor tidak boleh kosong.")
        bersih = re.sub(r"[\s().-]", "", str(mentah))
        if not re.fullmatch(r"\+?\d{6,15}", bersih):
            raise NomorTidakValidError(f"Format nomor tidak dikenali: '{mentah}'")
        if bersih.startswith("+62"):
            bersih = "0" + bersih[3:]
        elif bersih.startswith("62") and len(bersih) >= 10:
            bersih = "0" + bersih[2:]
        elif bersih.startswith("+"):
            self.__nomor, self.__asing = bersih, True
            return
        elif not bersih.startswith("0"):
            raise NomorTidakValidError(f"Nomor harus diawali 0, 62, atau +kode negara: '{mentah}'")
        self.__nomor, self.__asing = bersih, False

    @property
    def nasional(self) -> str:
        """Bentuk baku: 08xxxxxxxxxx (Indonesia) atau +kodenegara... (luar negeri)."""
        return self.__nomor

    @property
    def internasional(self) -> str:
        return self.__nomor if self.__asing else "+62" + self.__nomor[1:]

    @property
    def asing(self) -> bool:
        return self.__asing

    @property
    def seluler(self) -> bool:
        return not self.__asing and self.__nomor.startswith("08")

    @property
    def operator(self) -> str:
        if self.__asing:
            return "Luar negeri"
        if not self.seluler:
            return "Telepon tetap/lainnya"
        return OPERATOR.get(self.__nomor[1:4], "Tidak dikenal")

    @property
    def panjang_wajar(self) -> bool:
        """Nomor seluler Indonesia biasanya 10-13 digit (termasuk 0)."""
        return 10 <= len(self.__nomor) <= 13

    def __str__(self) -> str:
        return self.__nomor

    def __eq__(self, lain) -> bool:
        return isinstance(lain, NomorTelepon) and self.__nomor == lain.nasional

    def __hash__(self) -> int:
        return hash(self.__nomor)


# --------------------------------------------------------------------------- basis data nomor
@dataclass
class EntriNomor:
    nomor: str
    jumlah: int = 1
    kategori: str = ""
    sumber: str = "pengguna"


class DaftarNomor(ABC):
    """Basis data nomor: nomor -> entri. Atribut data privat (encapsulation)."""

    KOLOM = ["nomor", "jumlah", "kategori", "sumber"]

    def __init__(self):
        self.__data = {}

    def tambah(self, nomor, kategori: str = "", jumlah: int = 1, sumber: str = "pengguna") -> bool:
        """Tambah nomor, atau naikkan jumlah laporannya. True jika nomor baru."""
        n = (nomor if isinstance(nomor, NomorTelepon) else NomorTelepon(nomor)).nasional
        if n in self.__data:
            self.__data[n].jumlah += jumlah
            return False
        self.__data[n] = EntriNomor(n, jumlah, kategori, sumber)
        self._setelah_tambah(self.__data[n])
        return True

    def hapus(self, nomor) -> bool:
        n = NomorTelepon(nomor).nasional
        return self.__data.pop(n, None) is not None

    def cari(self, nomor):
        try:
            n = (nomor if isinstance(nomor, NomorTelepon) else NomorTelepon(nomor)).nasional
        except NomorTidakValidError:
            return None
        return self.__data.get(n)

    def __contains__(self, nomor) -> bool:
        return self.cari(nomor) is not None

    def __len__(self) -> int:
        return len(self.__data)

    @property
    def semua(self) -> list:
        return sorted(self.__data.values(), key=lambda e: (-e.jumlah, e.nomor))

    # ----- file handling (CSV) -----
    def impor_csv(self, path: str) -> int:
        baru = 0
        try:
            with open(path, newline="", encoding="utf-8") as f:
                for baris in csv.DictReader(f):
                    try:
                        baru += int(self.tambah(baris["nomor"], baris.get("kategori", ""),
                                                int(baris.get("jumlah") or 1),
                                                baris.get("sumber", "") or "impor"))
                    except (NomorTidakValidError, KeyError, ValueError):
                        continue  # baris rusak dilewati
        except OSError as e:
            raise BerkasError(f"Gagal membaca '{path}': {e}") from e
        return baru

    def ekspor_csv(self, path: str) -> None:
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(self.KOLOM)
                for e in self.semua:
                    w.writerow([e.nomor, e.jumlah, e.kategori, e.sumber])
        except OSError as e:
            raise BerkasError(f"Gagal menulis '{path}': {e}") from e

    # antarmuka seragam dengan DaftarDomain (dipakai menu secara polimorfik)
    def impor(self, path: str) -> int:
        return self.impor_csv(path)

    def ekspor(self, path: str) -> None:
        self.ekspor_csv(path)

    def daftar_teks(self) -> list:
        return [f"{e.nomor}  ({e.jumlah} laporan{', ' + e.kategori if e.kategori else ''})"
                for e in self.semua]

    @abstractmethod
    def _setelah_tambah(self, entri: EntriNomor) -> None:
        """Template method: perilaku tambahan saat nomor baru masuk."""


class DaftarNomorHitam(DaftarNomor):
    """Nomor yang dilaporkan / terindikasi penipuan. Mendukung observer."""

    def __init__(self):
        super().__init__()
        self._pengamat = []

    def daftarkan(self, pengamat: Pengamat) -> None:
        self._pengamat.append(pengamat)

    def _setelah_tambah(self, entri: EntriNomor) -> None:
        for p in self._pengamat:
            p.perbarui(f"Nomor {entri.nomor}")


class DaftarNomorPutih(DaftarNomor):
    """Nomor tepercaya (kontak resmi, keluarga). Tidak ada peringatan."""

    def _setelah_tambah(self, entri: EntriNomor) -> None:
        pass


# --------------------------------------------------------------------------- sumber reputasi
class SumberReputasi(ABC):
    """Abstraksi satu sumber penilaian nomor. Sumber baru cukup mewarisi kelas ini."""

    def __init__(self, nama: str):
        self._nama = nama

    @property
    def nama(self) -> str:
        return self._nama

    @abstractmethod
    def periksa(self, nomor: NomorTelepon) -> LaporanSumber:
        ...


class SumberFormat(SumberReputasi):
    """Menilai dari bentuk nomor saja (tanpa data eksternal)."""

    def __init__(self):
        super().__init__("Format nomor")

    def periksa(self, nomor: NomorTelepon) -> LaporanSumber:
        lap = LaporanSumber(self.nama)
        if nomor.asing:
            lap.skor += 25
            lap.alasan.append("nomor luar negeri (waspada jika mengaku dari instansi Indonesia)")
        elif nomor.seluler and nomor.operator == "Tidak dikenal":
            lap.skor += 20
            lap.alasan.append("awalan bukan operator seluler Indonesia yang dikenal")
        if nomor.seluler and not nomor.panjang_wajar:
            lap.skor += 15
            lap.alasan.append(f"panjang nomor tidak wajar ({len(nomor.nasional)} digit)")
        return lap


class SumberDaftarLokal(SumberReputasi):
    """Menilai dari daftar hitam dan putih lokal (composition)."""

    def __init__(self, hitam: DaftarNomorHitam, putih: DaftarNomorPutih):
        super().__init__("Daftar lokal")
        self._hitam, self._putih = hitam, putih

    def periksa(self, nomor: NomorTelepon) -> LaporanSumber:
        lap = LaporanSumber(self.nama)
        if nomor in self._putih:
            lap.tepercaya = True
            lap.alasan.append("ada di daftar putih (nomor tepercaya)")
            return lap
        entri = self._hitam.cari(nomor)
        if entri:
            lap.skor = min(85, 45 + 5 * (entri.jumlah - 1))
            ket = f"ada di daftar hitam ({entri.jumlah} laporan"
            ket += f", {entri.kategori})" if entri.kategori else ")"
            lap.alasan.append(ket)
            if entri.sumber and entri.sumber != "pengguna":
                lap.alasan.append(f"sumber data: {entri.sumber}")
        return lap


class SumberAPI(SumberReputasi):
    """Adapter ke layanan reputasi nomor lewat HTTP (opsional, nonaktif secara bawaan).

    Kontrak yang diharapkan dari layanan (JSON, HTTP GET ke `url`, `{nomor}` diganti nomor
    berformat internasional tanpa '+'):
        {"skor": 0-100, "laporan": <int>, "kategori": "<teks, opsional>"}
    Layanan yang bentuk balasannya berbeda cukup dibuatkan subclass yang meng-override
    `_ubah_balasan`. Jika layanan tidak bisa dihubungi, dilempar SumberTidakTersediaError dan
    PemeriksaNomor tetap memakai sumber lain.
    """

    def __init__(self, url: str, kunci: str = None, batas_waktu: float = 5.0, pengambil=None):
        super().__init__("API eksternal")
        self._url, self._kunci, self._batas = url, kunci, batas_waktu
        self._pengambil = pengambil or self._ambil_http  # bisa diganti saat pengujian

    @classmethod
    def dari_lingkungan(cls):
        """Buat dari variabel lingkungan SCAMSHIELD_API_URL / SCAMSHIELD_API_KEY, atau None."""
        url = os.environ.get("SCAMSHIELD_API_URL")
        return cls(url, os.environ.get("SCAMSHIELD_API_KEY")) if url else None

    def _ambil_http(self, url: str) -> dict:
        req = urllib.request.Request(url)
        if self._kunci:
            req.add_header("Authorization", f"Bearer {self._kunci}")
        try:
            with urllib.request.urlopen(req, timeout=self._batas) as r:
                return json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
            raise SumberTidakTersediaError(f"{self.nama} tidak bisa dihubungi: {e}") from e

    def _ubah_balasan(self, data: dict) -> LaporanSumber:
        try:
            skor = max(0, min(100, int(data["skor"])))
        except (KeyError, TypeError, ValueError) as e:
            raise SumberTidakTersediaError(f"Balasan {self.nama} tidak sesuai kontrak.") from e
        lap = LaporanSumber(self.nama, skor)
        if skor > 0:
            ket = f"dilaporkan di layanan eksternal ({int(data.get('laporan', 0))} laporan"
            ket += f", {data['kategori']})" if data.get("kategori") else ")"
            lap.alasan.append(ket)
        return lap

    def periksa(self, nomor: NomorTelepon) -> LaporanSumber:
        url = self._url.replace("{nomor}", urllib.parse.quote(nomor.internasional.lstrip("+")))
        return self._ubah_balasan(self._pengambil(url))


# --------------------------------------------------------------------------- pemeriksa
class PemeriksaNomor:
    """Menggabungkan semua SumberReputasi. Hanya bergantung pada abstraksinya."""

    def __init__(self, sumber, hitam: DaftarNomorHitam = None):
        self._sumber = list(sumber)
        self._hitam = hitam

    @property
    def nama_sumber(self) -> list:
        return [s.nama for s in self._sumber]

    def periksa(self, teks) -> HasilNomor:
        nomor = teks if isinstance(teks, NomorTelepon) else NomorTelepon(teks)
        skor, alasan, gagal, tepercaya = 0, [], [], False
        for s in self._sumber:
            try:
                lap = s.periksa(nomor)  # polymorphism
            except SumberTidakTersediaError as e:
                gagal.append(str(e))
                continue
            skor += lap.skor
            alasan.extend(lap.alasan)
            tepercaya = tepercaya or lap.tepercaya
        if tepercaya:
            skor = 0
        skor = min(100, skor)
        if not alasan:
            alasan.append("tidak ada indikasi mencurigakan dari sumber yang tersedia")
        return HasilNomor(nomor.nasional, nomor.operator, skor, Tingkat.dari_skor(skor), alasan, gagal)

    def laporkan(self, teks, kategori: str = "") -> bool:
        """Catat nomor ke daftar hitam lokal. True jika nomor baru."""
        if self._hitam is None:
            raise SumberTidakTersediaError("Daftar hitam nomor tidak terpasang.")
        return self._hitam.tambah(teks, kategori)
