"""Data class dan enum: objek yang hanya membawa data."""
from dataclasses import dataclass, field
from enum import Enum


class Tingkat(Enum):
    AMAN = "AMAN"
    WASPADA = "WASPADA"
    BAHAYA = "BAHAYA"

    @classmethod
    def dari_skor(cls, skor: int) -> "Tingkat":
        if skor < 40:
            return cls.AMAN
        if skor < 70:
            return cls.WASPADA
        return cls.BAHAYA


@dataclass(frozen=True)
class Tetangga:
    """Satu pesan dataset yang mirip dengan pesan pengguna."""
    teks: str
    label: str
    kemiripan: float


@dataclass
class Pesan:
    teks_asli: str
    teks_bersih: str
    tautan: list = field(default_factory=list)
    domain: list = field(default_factory=list)
    nomor: list = field(default_factory=list)
    rekening: list = field(default_factory=list)


@dataclass
class LaporanSumber:
    """Penilaian satu sumber data terhadap satu nomor telepon."""
    sumber: str
    skor: int = 0
    alasan: list = field(default_factory=list)
    tepercaya: bool = False


@dataclass
class HasilNomor:
    """Gabungan penilaian semua sumber untuk satu nomor telepon."""
    nomor: str
    operator: str
    skor: int
    tingkat: Tingkat
    alasan: list
    sumber_gagal: list = field(default_factory=list)


@dataclass
class HasilStrategi:
    skor: float = 0.0
    alasan: list = field(default_factory=list)
    mirip: list = field(default_factory=list)


@dataclass
class HasilAnalisis:
    pesan: Pesan
    skor: int
    tingkat: Tingkat
    jenis: str
    alasan: list
    mirip: list
    tindakan: list


@dataclass(frozen=True)
class Metrik:
    nama: str
    precision: float
    recall: float
    akurasi: float
