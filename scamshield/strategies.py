"""Strategi deteksi: abstract class, inheritance, polymorphism, composition."""
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline

from .daftar import DaftarHitam, DaftarPutih
from .exceptions import (ModelBelumDilatihError, ModelTidakTersediaError, NomorTidakValidError)
from .models import HasilStrategi, Pesan, Tetangga
from .nomor import PemeriksaNomor


@dataclass(frozen=True)
class Aturan:
    pola: str
    poin: int
    alasan: str
    untuk_tautan: bool = False

    def cocok(self, teks: str) -> bool:
        return re.search(self.pola, teks) is not None


DAFTAR_ATURAN = [
    Aturan(r"bit\.ly|tinyurl|s\.id|cutt\.ly|\.xyz|\.top|\.vip|\.click|\.link", 20,
           "ada tautan pendek/mencurigakan", True),
    Aturan(r"\b(segera|sekarang juga|24 jam|diblokir|dibekukan|buruan|terakhir|hangus)\b", 15, "bahasa mendesak"),
    Aturan(r"\b(transfer|kirim uang|top up|biaya admin|biaya administrasi|setor)\b", 15, "minta transfer uang"),
    Aturan(r"\b(otp|password|kata sandi|pin|cvv|kode verifikasi|kode rahasia)\b", 20, "minta data sensitif"),
    Aturan(r"\b(selamat anda|anda (?:telah )?(?:menang|terpilih)|hadiah|undian|pemenang)\b", 15,
           "mengaku menang hadiah"),
    Aturan(r"\b(bank|bri|bca|mandiri|bni|petugas|bpjs|polisi|tilang|pajak|kominfo)\b", 10,
           "mengaku dari bank/instansi"),
    Aturan(r"\b(pinjaman|tanpa jaminan|cair|bunga)\b", 10, "tawaran pinjaman cepat"),
    Aturan(r"\.apk\b|\b(pasang|install|unduh|download) aplikasi", 20, "minta pasang aplikasi/APK"),
    Aturan(r"\b(paket|kurir|resi|bea cukai)\b", 10, "mengaku kurir/paket"),
    Aturan(r"\b(investasi|komisi|profit|cuan|lowongan|kerja online|deposit)\b", 15,
           "tawaran investasi/kerja instan"),
    Aturan(r"\b(nomor baru|ganti nomor|hp (?:saya )?(?:rusak|hilang))\b", 15, "mengaku kerabat dengan nomor baru"),
]


class StrategiDeteksi(ABC):
    def __init__(self, nama: str):
        self._nama = nama

    @property
    def nama(self) -> str:
        return self._nama

    @abstractmethod
    def hitung(self, pesan: Pesan) -> HasilStrategi:
        """Kembalikan skor 0-100 beserta alasannya."""


class StrategiAturan(StrategiDeteksi):
    def __init__(self, hitam: DaftarHitam, putih: DaftarPutih, aturan=DAFTAR_ATURAN):
        super().__init__("Aturan")
        self._hitam, self._putih, self._aturan = hitam, putih, aturan  # composition

    def hitung(self, pesan: Pesan) -> HasilStrategi:
        hasil = HasilStrategi()
        semua_putih = bool(pesan.domain) and all(d in self._putih for d in pesan.domain)

        for a in self._aturan:
            if a.untuk_tautan and semua_putih:
                continue
            if a.cocok(pesan.teks_bersih):
                hasil.skor += a.poin
                hasil.alasan.append(a.alasan)
        if semua_putih:
            hasil.alasan.append("semua domain ada di daftar putih")

        for d in pesan.domain:
            if d in self._putih:
                continue
            if d in self._hitam:
                hasil.skor += 40
                hasil.alasan.append(f"domain {d} ada di daftar hitam")
            else:
                mirip = self._hitam.cari_mirip(d)
                if mirip:
                    hasil.skor += 30
                    hasil.alasan.append(f"domain {d} mirip dengan {mirip} di daftar hitam")
        if pesan.nomor:
            hasil.skor += 5
            hasil.alasan.append(f"mencantumkan nomor telepon ({pesan.nomor[0]})")
        if pesan.rekening:
            hasil.skor += 10
            hasil.alasan.append(f"mencantumkan nomor rekening ({pesan.rekening[0]})")

        hasil.skor = min(100, hasil.skor)
        return hasil


class StrategiKNN(StrategiDeteksi):
    def __init__(self, k: int = 5, jumlah_mirip: int = 3):
        super().__init__("KNN TF-IDF")
        self.__k, self.__jumlah_mirip = k, jumlah_mirip
        self.__pipeline = None
        self.__teks, self.__label = [], []

    @property
    def sudah_dilatih(self) -> bool:
        return self.__pipeline is not None

    def latih(self, teks, label) -> None:
        self.__pipeline = make_pipeline(
            TfidfVectorizer(ngram_range=(1, 2), min_df=2),
            KNeighborsClassifier(n_neighbors=self.__k, metric="cosine"),
        ).fit(teks, label)
        self.__teks, self.__label = list(teks), [int(x) for x in label]

    def hitung(self, pesan: Pesan) -> HasilStrategi:
        if not self.sudah_dilatih:
            raise ModelBelumDilatihError("Model KNN belum dilatih.")
        vek = self.__pipeline[0].transform([pesan.teks_asli])
        jarak, idx = self.__pipeline[-1].kneighbors(vek, n_neighbors=self.__k)
        prob = sum(self.__label[i] for i in idx[0]) / len(idx[0])

        hasil = HasilStrategi(skor=prob * 100)
        if prob > 0.6:
            hasil.alasan.append(f"mirip pesan spam di dataset ({prob:.0%})")
        for j, i in list(zip(jarak[0], idx[0]))[: self.__jumlah_mirip]:
            label = "spam" if self.__label[i] == 1 else "normal"
            hasil.mirip.append(Tetangga(self.__teks[i], label, round(1 - float(j), 3)))
        return hasil


class StrategiNomor(StrategiDeteksi):
    """Menilai nomor telepon yang tercantum di pesan lewat PemeriksaNomor (composition)."""

    def __init__(self, pemeriksa: PemeriksaNomor):
        super().__init__("Nomor telepon")
        self._pemeriksa = pemeriksa

    def hitung(self, pesan: Pesan) -> HasilStrategi:
        hasil = HasilStrategi()
        for n in pesan.nomor:
            try:
                h = self._pemeriksa.periksa(n)
            except NomorTidakValidError:
                continue
            if h.skor > hasil.skor:
                hasil.skor = float(h.skor)
            hasil.alasan.extend(f"nomor {h.nomor}: {a}" for a in h.alasan
                                if not a.startswith("tidak ada indikasi"))
        return hasil


class StrategiModelSiapPakai(StrategiDeteksi):
    """Membungkus model klasifikasi teks siap pakai (mis. dari Hugging Face).

    Tidak melatih apa pun. `nama_model` adalah ID model di Hugging Face Hub; `label_penipuan`
    adalah nama label model yang berarti spam/phishing (berbeda per model, cek model card-nya).
    `transformers` dan modelnya baru dimuat saat `muat()` dipanggil, jadi aplikasi tetap bisa
    berjalan tanpa keduanya. `pembuat_pipeline` bisa diganti (dependency injection) untuk uji.
    """

    LABEL_BAWAAN = frozenset({"spam", "phishing", "scam", "malicious", "label_1", "1"})

    def __init__(self, nama_model: str, label_penipuan=None, pembuat_pipeline=None):
        super().__init__(f"Model {nama_model.split('/')[-1]}")
        self._nama_model = nama_model
        self._label = frozenset(x.lower() for x in (label_penipuan or self.LABEL_BAWAAN))
        self._pembuat = pembuat_pipeline or self._pembuat_transformers
        self._klasifikator = None

    @property
    def nama_model(self) -> str:
        return self._nama_model

    @property
    def siap(self) -> bool:
        return self._klasifikator is not None

    def _pembuat_transformers(self, nama_model: str):
        try:
            from transformers import pipeline
        except ImportError as e:
            raise ModelTidakTersediaError("Library 'transformers' belum terpasang "
                                          "(pip install transformers torch).") from e
        try:
            return pipeline("text-classification", model=nama_model)
        except Exception as e:  # unduh gagal, ID model salah, tanpa internet, dsb.
            raise ModelTidakTersediaError(f"Model '{nama_model}' gagal dimuat: {e}") from e

    def muat(self) -> None:
        self._klasifikator = self._pembuat(self._nama_model)

    def hitung(self, pesan: Pesan) -> HasilStrategi:
        if not self.siap:
            raise ModelTidakTersediaError(f"Model '{self._nama_model}' belum dimuat.")
        try:
            keluaran = self._klasifikator(pesan.teks_asli, truncation=True, max_length=512)
            teratas = keluaran[0] if isinstance(keluaran, list) else keluaran
            p = float(teratas["score"])
            prob = p if str(teratas["label"]).lower() in self._label else 1 - p
        except (KeyError, IndexError, TypeError, ValueError) as e:
            raise ModelTidakTersediaError(f"Keluaran model tidak dikenali: {e}") from e
        hasil = HasilStrategi(skor=prob * 100)
        if prob > 0.6:
            hasil.alasan.append(f"model {self._nama_model} menilai mirip penipuan ({prob:.0%})")
        return hasil


class StrategiGabungan(StrategiDeteksi):
    """Composite: beberapa strategi diperlakukan sebagai satu strategi."""

    def __init__(self, komponen):
        super().__init__("Gabungan")
        self._komponen = list(komponen)  # [(strategi, bobot), ...]

    def tambah(self, strategi: StrategiDeteksi, bobot: float) -> None:
        """Pasang strategi baru saat aplikasi berjalan (mis. model Hugging Face)."""
        self._komponen.append((strategi, bobot))

    def hitung(self, pesan: Pesan) -> HasilStrategi:
        total = HasilStrategi()
        for strategi, bobot in self._komponen:
            h = strategi.hitung(pesan)  # polymorphism
            total.skor += h.skor * bobot
            total.alasan.extend(h.alasan)
            total.mirip.extend(h.mirip)
        total.skor = min(100, total.skor)
        return total
