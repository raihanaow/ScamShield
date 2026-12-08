from .detektor_spam import DetektorDasar, DetektorSpam
from .models import HasilDeteksi


class DetektorScam(DetektorDasar):
    """Deteksi penipuan (scam) berbasis kombinasi model teks dan indikator manipulasi/urgensi."""

    KATA_KUNCI_SCAM = [
        "hadiah", "undian", "pemenang", "klaim", "blokir", "diblokir",
        "verifikasi", "otp", "pin", "password", "sandi", "transfer",
        "biaya admin", "dana kaget", "pinjol", "segera", "batas waktu", "darurat",
    ]

    def __init__(self, detektor_spam: DetektorSpam, ambang_batas: float = 0.65):
        self.detektor_spam = detektor_spam
        self.ambang_batas = ambang_batas

    def periksa(self, input_teks: str) -> HasilDeteksi:
        hasil_teks = self.detektor_spam.periksa(input_teks)
        teks_kecil = input_teks.lower()
        cocok = [kata for kata in self.KATA_KUNCI_SCAM if kata in teks_kecil]

        bobot_kata = min(0.45, len(cocok) * 0.12)
        skor_scam = min(1.0, (hasil_teks.skor * 0.65) + bobot_kata)
        flag = skor_scam >= self.ambang_batas and (len(cocok) >= 1 or hasil_teks.flag)

        info_kata = (
            f"Indikator scam: {', '.join(cocok)}"
            if cocok
            else "Tidak ditemukan kata kunci scam spesifik"
        )
        return HasilDeteksi(
            flag=flag,
            skor=skor_scam,
            label="SCAM" if flag else "NORMAL",
            alasan=f"[Scam] {info_kata} (skor gabungan: {skor_scam:.1%})",
        )