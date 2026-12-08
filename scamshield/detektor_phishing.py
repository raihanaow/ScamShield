import os
import re
from urllib.parse import urlparse
from transformers import pipeline
from .detektor_spam import DetektorDasar
from .models import HasilDeteksi


class DetektorLinkPhishing(DetektorDasar):
    """Deteksi URL/link phishing menggunakan model URL Hugging Face + whitelist/blacklist."""

    REGEX_URL = re.compile(r"https?://[^\s<>\"']+|www\.[^\s<>\"']+", re.IGNORECASE)
    REGEX_HP = re.compile(r"(?:\+62|62|0)8[1-9][0-9]{6,11}")

    def __init__(
        self,
        nama_model: str = "CrabInHoney/urlbert-tiny-v4-phishing-classifier",
        ambang_batas: float = 0.70,
        path_aman: str = "data/domain_aman.txt",
        path_bahaya: str = "data/domain_bahaya.txt",
    ):
        self.nama_model = nama_model
        self.ambang_batas = ambang_batas
        self.domain_aman = self._muat_daftar(path_aman)
        self.domain_bahaya = self._muat_daftar(path_bahaya)
        self._pipe = None

    @staticmethod
    def _muat_daftar(path: str) -> set[str]:
        if not os.path.exists(path):
            return set()
        with open(path, "r", encoding="utf-8") as f:
            return {
                baris.strip().lower()
                for baris in f
                if baris.strip() and not baris.strip().startswith("#")
            }

    def _muat_model(self):
        if self._pipe is None:
            self._pipe = pipeline("text-classification", model=self.nama_model)
        return self._pipe

    @classmethod
    def ekstrak_url(cls, teks: str) -> list[str]:
        mentah = cls.REGEX_URL.findall(teks)
        hasil = []
        for u in mentah:
            bersih = u.rstrip(".,!?;:)")
            hasil.append(bersih if bersih.startswith(("http://", "https://")) else f"http://{bersih}")
        return hasil

    @classmethod
    def ekstrak_nomor(cls, teks: str) -> list[str]:
        return cls.REGEX_HP.findall(teks)

    def periksa(self, input_teks: str) -> HasilDeteksi:
        urls = self.ekstrak_url(input_teks)
        if not urls:
            return HasilDeteksi(
                flag=False,
                skor=0.0,
                label="NO_URL",
                alasan="[Phishing] Tidak ada link/URL pada pesan.",
            )

        pipe = self._muat_model()
        skor_tertinggi = 0.0
        flag_terdeteksi = False
        catatan = []

        for url in urls:
            host = (urlparse(url).hostname or "").lower()
            if host in self.domain_aman:
                catatan.append(f"{url} -> domain aman (whitelist)")
                continue

            if host in self.domain_bahaya:
                flag_terdeteksi = True
                skor_tertinggi = 1.0
                catatan.append(f"{url} -> masuk daftar domain berbahaya (100%)")
                continue

            pred = pipe(url)[0]
            label = str(pred["label"]).upper()
            skor_raw = float(pred["score"])
            is_phish = any(k in label for k in ("PHISH", "MALICIOUS", "LABEL_1", "1", "BAD"))

            skor_url = skor_raw if is_phish else (1.0 - skor_raw)
            if skor_url > skor_tertinggi:
                skor_tertinggi = skor_url

            if is_phish and skor_raw >= self.ambang_batas:
                flag_terdeteksi = True
            catatan.append(f"{url} -> {label} ({skor_raw:.1%})")

        return HasilDeteksi(
            flag=flag_terdeteksi,
            skor=skor_tertinggi,
            label="PHISHING" if flag_terdeteksi else "AMAN",
            alasan="[Phishing] " + " | ".join(catatan),
        )