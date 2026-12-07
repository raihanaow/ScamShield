"""Riwayat pemeriksaan dalam CSV + statistik (file handling)."""
import csv
import os
from collections import Counter
from datetime import datetime

from .exceptions import BerkasError
from .models import HasilAnalisis

KOLOM = ["waktu", "skor", "tingkat", "jenis", "domain", "nomor", "cuplikan"]


class RiwayatCSV:
    def __init__(self, path: str):
        self._path = path

    def simpan(self, hasil: HasilAnalisis) -> None:
        baru = not os.path.exists(self._path)
        try:
            with open(self._path, "a", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                if baru:
                    w.writerow(KOLOM)
                w.writerow([datetime.now().isoformat(timespec="seconds"), hasil.skor,
                            hasil.tingkat.value, hasil.jenis, ";".join(hasil.pesan.domain),
                            ";".join(hasil.pesan.nomor), hasil.pesan.teks_asli[:60]])
        except OSError as e:
            raise BerkasError(f"Gagal menyimpan riwayat: {e}") from e

    def baca(self) -> list:
        if not os.path.exists(self._path):
            return []
        try:
            with open(self._path, newline="", encoding="utf-8") as f:
                return list(csv.DictReader(f))
        except OSError as e:
            raise BerkasError(f"Gagal membaca riwayat: {e}") from e

    def tren_jenis(self) -> Counter:
        return Counter(r["jenis"] for r in self.baca() if r["jenis"] not in ("-", ""))

    def domain_teratas(self, n: int = 5) -> list:
        c = Counter(d for r in self.baca() for d in (r.get("domain") or "").split(";") if d)
        return c.most_common(n)

    def nomor_teratas(self, n: int = 5) -> list:
        c = Counter(x for r in self.baca() for x in (r.get("nomor") or "").split(";") if x)
        return c.most_common(n)

    def terbaru(self, n: int = 5) -> list:
        return self.baca()[-n:]

    def ekspor_statistik_txt(self, path: str) -> None:
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("Tren jenis penipuan:\n")
                for j, n in self.tren_jenis().most_common():
                    f.write(f"  {j}: {n}\n")
                f.write("Domain paling sering muncul:\n")
                for d, n in self.domain_teratas():
                    f.write(f"  {d}: {n}\n")
                f.write("Nomor paling sering muncul:\n")
                for d, n in self.nomor_teratas():
                    f.write(f"  {d}: {n}\n")
        except OSError as e:
            raise BerkasError(f"Gagal menulis '{path}': {e}") from e
