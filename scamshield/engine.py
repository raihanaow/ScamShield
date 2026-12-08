from .cek_nomor import PemeriksaNomorGetContact
from .detektor_phishing import DetektorLinkPhishing
from .detektor_scam import DetektorScam
from .detektor_spam import DetektorSpam
from .models import HasilNomor, HasilPesan


class ScamShieldEngine:
    """Koordinator utama yang menggabungkan 4 fitur deteksi."""

    def __init__(
        self,
        detektor_spam: DetektorSpam | None = None,
        detektor_scam: DetektorScam | None = None,
        detektor_link: DetektorLinkPhishing | None = None,
        pemeriksa_nomor: PemeriksaNomorGetContact | None = None,
    ):
        self.detektor_spam = detektor_spam or DetektorSpam()
        self.detektor_scam = detektor_scam or DetektorScam(self.detektor_spam)
        self.detektor_link = detektor_link or DetektorLinkPhishing()
        self.pemeriksa_nomor = pemeriksa_nomor or PemeriksaNomorGetContact()

    def analisis_pesan(self, teks: str) -> HasilPesan:
        bersih = teks.strip()
        urls = self.detektor_link.ekstrak_url(bersih)
        nomor_hp = self.detektor_link.ekstrak_nomor(bersih)

        res_spam = self.detektor_spam.periksa(bersih)
        res_scam = self.detektor_scam.periksa(bersih)
        res_link = self.detektor_link.periksa(bersih)

        skor_mentah = max(
            res_spam.skor * 0.85 if res_spam.flag else res_spam.skor * 0.40,
            res_scam.skor * 1.00 if res_scam.flag else res_scam.skor * 0.45,
            res_link.skor * 1.00 if res_link.flag else res_link.skor * 0.35,
        )
        skor_100 = int(round(min(100.0, skor_mentah * 100)))

        kategori_aktif = []
        if res_scam.flag:
            kategori_aktif.append("SCAM")
        if res_spam.flag:
            kategori_aktif.append("SPAM")
        if res_link.flag:
            kategori_aktif.append("LINK PHISHING")

        if skor_100 >= 70 or "SCAM" in kategori_aktif or "LINK PHISHING" in kategori_aktif:
            status = "BAHAYA"
        elif skor_100 >= 40 or kategori_aktif:
            status = "WASPADA"
        else:
            status = "AMAN"

        kategori = " + ".join(kategori_aktif) if kategori_aktif else "NORMAL"
        alasan = [res_spam.alasan, res_scam.alasan, res_link.alasan]

        return HasilPesan(
            teks=bersih,
            skor_risiko=skor_100,
            status=status,
            kategori=kategori,
            urls=urls,
            nomor_hp=nomor_hp,
            alasan=alasan,
        )

    def cek_nomor(self, nomor: str) -> HasilNomor:
        return self.pemeriksa_nomor.periksa(nomor)