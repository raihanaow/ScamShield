"""Daftar domain: abstraction, encapsulation, inheritance, observer, file handling."""
import re
from abc import ABC, abstractmethod
from difflib import SequenceMatcher

from .exceptions import BerkasError, DomainTidakValidError


class Pengamat(ABC):
    """Abstraksi observer: dipanggil saat domain/nomor baru masuk daftar hitam."""

    @abstractmethod
    def perbarui(self, item: str) -> None:
        ...


class PemberitahuKonsol(Pengamat):
    def perbarui(self, item: str) -> None:
        print(f"  [PERINGATAN] {item} masuk daftar hitam.")


class DaftarDomain(ABC):
    _POLA = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+$")

    def __init__(self):
        self.__domain = set()  # privat: hanya bisa diubah lewat tambah() / hapus()

    @staticmethod
    def normalisasi(teks: str) -> str:
        d = teks.strip().lower()
        d = re.sub(r"^https?://", "", d)
        d = re.sub(r"^www\.", "", d)
        d = d.split("/")[0].split("?")[0]
        if not DaftarDomain._POLA.match(d):
            raise DomainTidakValidError(f"Domain tidak valid: '{teks}'")
        return d

    @property
    def semua(self) -> frozenset:
        return frozenset(self.__domain)  # salinan read-only

    def tambah(self, teks: str) -> bool:
        d = self.normalisasi(teks)
        if d in self.__domain:
            return False
        self.__domain.add(d)
        self._setelah_tambah(d)  # template method: perilaku tergantung subclass
        return True

    def hapus(self, teks: str) -> bool:
        d = self.normalisasi(teks)
        ada = d in self.__domain
        self.__domain.discard(d)
        return ada

    def __contains__(self, teks: str) -> bool:
        """Cocok pada domain dan subdomain-nya."""
        try:
            d = self.normalisasi(teks)
        except DomainTidakValidError:
            return False
        return any(d == x or d.endswith("." + x) for x in self.__domain)

    def __len__(self) -> int:
        return len(self.__domain)

    def cari_mirip(self, teks: str, ambang: float = 0.85):
        """Cari entri yang mirip (misalnya beda satu huruf) tetapi tidak sama persis."""
        d = self.normalisasi(teks)
        for x in self.__domain:
            if x != d and SequenceMatcher(None, d, x).ratio() >= ambang:
                return x
        return None

    # ----- file handling -----
    def impor_txt(self, path: str) -> int:
        baru = 0
        try:
            with open(path, encoding="utf-8") as f:
                for baris in f:
                    baris = baris.strip()
                    if not baris or baris.startswith("#"):
                        continue
                    try:
                        baru += int(self.tambah(baris))
                    except DomainTidakValidError:
                        continue
        except OSError as e:
            raise BerkasError(f"Gagal membaca '{path}': {e}") from e
        return baru

    def ekspor_txt(self, path: str) -> None:
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(sorted(self.__domain)) + "\n")
        except OSError as e:
            raise BerkasError(f"Gagal menulis '{path}': {e}") from e

    # antarmuka seragam dengan DaftarNomor (dipakai menu secara polimorfik)
    def impor(self, path: str) -> int:
        return self.impor_txt(path)

    def ekspor(self, path: str) -> None:
        self.ekspor_txt(path)

    def daftar_teks(self) -> list:
        return sorted(self.semua)

    @abstractmethod
    def _setelah_tambah(self, domain: str) -> None:
        ...


class DaftarHitam(DaftarDomain):
    def __init__(self):
        super().__init__()
        self._pengamat = []

    def daftarkan(self, pengamat: Pengamat) -> None:
        self._pengamat.append(pengamat)

    def _setelah_tambah(self, domain: str) -> None:
        for p in self._pengamat:
            p.perbarui(f"Domain {domain}")


class DaftarPutih(DaftarDomain):
    def _setelah_tambah(self, domain: str) -> None:
        pass  # daftar putih tidak memberi peringatan
