"""Pembersihan dan ekstraksi pola dari teks pesan."""
import re

from .daftar import DaftarDomain
from .exceptions import DomainTidakValidError, PesanKosongError
from .models import Pesan

TLD = "com|net|org|id|co|me|ly|xyz|top|cc|info|link|site|online|app|io|click|shop|vip"
URL_RE = re.compile(r"(?:https?://)?(?:www\.)?(?:[a-z0-9-]+\.)+(?:" + TLD + r")\b(?:/\S*)?")
PHONE_RE = re.compile(r"(?<!\d)(?:\+62[\s-]?|62|0)8\d{2}[\s-]?\d{3,4}[\s-]?\d{3,5}(?!\d)")
PHONE_ASING_RE = re.compile(r"(?<![\w+])\+(?!62)\d{1,3}(?:[\s-]?\d{2,5}){2,4}(?!\d)")
REKENING_RE = re.compile(r"(?<![\d+])\d{10,16}(?!\d)")


class PraProses:
    def proses(self, teks: str) -> Pesan:
        if teks is None or not teks.strip():
            raise PesanKosongError("Pesan tidak boleh kosong.")
        asli = teks.strip()
        bersih = re.sub(r"\s+", " ", asli.lower())

        tautan = [m.group(0) for m in URL_RE.finditer(bersih)]
        domain = []
        for t in tautan:
            try:
                d = DaftarDomain.normalisasi(t)
            except DomainTidakValidError:
                continue  # cuplikan mirip domain tapi tidak valid (mis. 'www.info')
            if d not in domain:
                domain.append(d)
        nomor = []
        for m in list(PHONE_RE.finditer(bersih)) + list(PHONE_ASING_RE.finditer(bersih)):
            n = re.sub(r"[\s-]", "", m.group(0))
            if n not in nomor:
                nomor.append(n)
        rekening = [m.group(0) for m in REKENING_RE.finditer(bersih) if m.group(0) not in nomor]
        return Pesan(asli, bersih, tautan, domain, nomor, rekening)
