"""Pemuat dataset (file handling CSV)."""
from dataclasses import dataclass

import pandas as pd
from sklearn.model_selection import train_test_split

from .exceptions import DatasetError


@dataclass
class DataLatih:
    teks_latih: list
    teks_uji: list
    y_latih: list
    y_uji: list


class PemuatDataset:
    KOLOM = {"text", "spam_ham_label"}

    def __init__(self, path: str):
        self._path = path

    def muat(self, ukuran_uji: float = 0.2, seed: int = 42) -> DataLatih:
        try:
            df = pd.read_csv(self._path)
        except (FileNotFoundError, pd.errors.ParserError) as e:
            raise DatasetError(f"Dataset '{self._path}' tidak bisa dibaca: {e}") from e
        if not self.KOLOM <= set(df.columns):
            raise DatasetError(f"Dataset harus punya kolom {sorted(self.KOLOM)}.")
        df = df.dropna(subset=["text"])
        df = df[df["text"].str.strip() != ""]
        y = (df["spam_ham_label"] == "spam").astype(int)
        a, b, c, d = train_test_split(df["text"], y, test_size=ukuran_uji, random_state=seed)
        return DataLatih(list(a), list(b), list(c), list(d))
