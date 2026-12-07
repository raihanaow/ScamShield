"""Perbandingan metode deteksi dengan precision dan recall."""
from sklearn.metrics import accuracy_score, precision_score, recall_score

from .models import Metrik
from .preprocess import PraProses
from .strategies import StrategiDeteksi


class PenilaiMetode:
    def __init__(self, teks_uji, y_uji, praproses: PraProses):
        self._pesan = [praproses.proses(t) for t in teks_uji]
        self._y = list(y_uji)

    def evaluasi(self, strategi: StrategiDeteksi, ambang: float) -> Metrik:
        pred = [int(strategi.hitung(p).skor >= ambang) for p in self._pesan]
        return Metrik(strategi.nama,
                      precision_score(self._y, pred, zero_division=0),
                      recall_score(self._y, pred, zero_division=0),
                      accuracy_score(self._y, pred))

    def bandingkan(self, daftar) -> list:
        """daftar: [(strategi, ambang), ...]"""
        return [self.evaluasi(s, a) for s, a in daftar]
