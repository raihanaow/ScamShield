from abc import ABC, abstractmethod
from transformers import pipeline
from .models import HasilDeteksi


class DetektorDasar(ABC):
    @abstractmethod
    def periksa(self, input_teks: str) -> HasilDeteksi:
        raise NotImplementedError


class DetektorSpam(DetektorDasar):
    """Deteksi pesan spam menggunakan model Hugging Face multilingual."""

    def __init__(
        self,
        nama_model: str = "nahiar/spam-detection-xlm-roberta-v1",
        ambang_batas: float = 0.70,
    ):
        self.nama_model = nama_model
        self.ambang_batas = ambang_batas
        self._pipe = None

    def _muat_model(self):
        if self._pipe is None:
            self._pipe = pipeline("text-classification", model=self.nama_model)
        return self._pipe

    def periksa(self, input_teks: str) -> HasilDeteksi:
        pred = self._muat_model()(input_teks[:512])[0]
        label = str(pred["label"]).upper()
        skor_raw = float(pred["score"])

        is_spam_label = any(k in label for k in ("SPAM", "SCAM", "LABEL_1", "1"))
        skor_spam = skor_raw if is_spam_label else (1.0 - skor_raw)
        flag = is_spam_label and skor_raw >= self.ambang_batas

        return HasilDeteksi(
            flag=flag,
            skor=skor_spam,
            label=label,
            alasan=f"[Spam - {self.nama_model}] Prediksi {label} ({skor_raw:.1%})",
        )