from dataclasses import dataclass, field


@dataclass
class HasilDeteksi:
    flag: bool
    skor: float          # 0.0 - 1.0
    label: str
    alasan: str


@dataclass
class HasilPesan:
    teks: str
    skor_risiko: int     # 0 - 100
    status: str          # "AMAN", "WASPADA", "BAHAYA"
    kategori: str        # "NORMAL", "SPAM", "SCAM", "LINK PHISHING", dst.
    urls: list[str] = field(default_factory=list)
    nomor_hp: list[str] = field(default_factory=list)
    alasan: list[str] = field(default_factory=list)


@dataclass
class HasilNomor:
    nomor: str
    skor_risiko: int     # 0 - 100
    status: str          # "AMAN", "WASPADA", "BAHAYA"
    tags: list[str] = field(default_factory=list)
    sumber: str = "Database Tag Lokal"
    alasan: list[str] = field(default_factory=list)