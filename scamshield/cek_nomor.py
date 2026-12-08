from abc import ABC, abstractmethod
import json
import os
import re
from .models import HasilNomor


class PenyediaTagNomor(ABC):
    nama_sumber = "Dasar"

    @abstractmethod
    def ambil_tag(self, nomor_normal: str) -> list[str]:
        raise NotImplementedError


class PenyediaTagLokal(PenyediaTagNomor):
    """Penyedia tag kontak lokal (JSON) ala crowd-tag GetContact."""

    nama_sumber = "Database Tag Lokal"

    def __init__(self, path_json: str = "data/tags_nomor.json"):
        self.path_json = path_json
        self.data: dict[str, list[str]] = self._muat()

    def _muat(self) -> dict[str, list[str]]:
        if not os.path.exists(self.path_json):
            os.makedirs(os.path.dirname(self.path_json) or ".", exist_ok=True)
            self._simpan({})
            return {}
        with open(self.path_json, "r", encoding="utf-8") as f:
            konten = f.read().strip()
            return json.loads(konten) if konten else {}

    def _simpan(self, data: dict[str, list[str]]) -> None:
        with open(self.path_json, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def ambil_tag(self, nomor_normal: str) -> list[str]:
        return list(self.data.get(nomor_normal, []))

    def tambah_tag(self, nomor_normal: str, tag: str) -> None:
        tag_bersih = tag.strip()
        if not tag_bersih:
            return
        daftar = self.data.setdefault(nomor_normal, [])
        if tag_bersih not in daftar:
            daftar.append(tag_bersih)
            self._simpan(self.data)


class PemeriksaNomorGetContact:
    """Memeriksa reputasi nomor telepon berdasarkan kumpulan tag kontak."""

    KATA_TAG_BERISIKO = {
        "penipu", "scam", "spam", "pinjol", "judol", "palsu",
        "fraud", "fake", "blokir", "tagih", "ancaman", "phishing",
    }

    def __init__(self, penyedia: PenyediaTagNomor | None = None):
        self.penyedia = penyedia or PenyediaTagLokal()

    @staticmethod
    def normalisasi(nomor: str) -> str:
        angka = re.sub(r"\D", "", nomor)
        if angka.startswith("0"):
            return "62" + angka[1:]
        return angka

    def periksa(self, nomor_mentah: str) -> HasilNomor:
        nomor = self.normalisasi(nomor_mentah)
        if len(nomor) < 8:
            return HasilNomor(
                nomor=nomor_mentah.strip(),
                skor_risiko=0,
                status="AMAN",
                tags=[],
                sumber=self.penyedia.nama_sumber,
                alasan=["Format nomor terlalu pendek atau tidak valid."],
            )

        tags = self.penyedia.ambil_tag(nomor)
        tag_risiko = [
            t for t in tags
            if any(k in t.lower() for k in self.KATA_TAG_BERISIKO)
        ]

        skor = min(100, len(tag_risiko) * 35)
        if skor >= 70:
            status = "BAHAYA"
        elif skor >= 35:
            status = "WASPADA"
        else:
            status = "AMAN"

        alasan = []
        if not tags:
            alasan.append("Belum ada tag tersimpan untuk nomor ini.")
        else:
            alasan.append(f"Ditemukan {len(tags)} tag kontak.")
            if tag_risiko:
                alasan.append(f"Tag berisiko terdeteksi: {', '.join(tag_risiko)}")
            else:
                alasan.append("Tag yang muncul tidak mengarah ke indikasi penipuan.")

        return HasilNomor(
            nomor=nomor,
            skor_risiko=skor,
            status=status,
            tags=tags,
            sumber=self.penyedia.nama_sumber,
            alasan=alasan,
        )

    def laporkan_tag(self, nomor_mentah: str, tag: str) -> HasilNomor:
        nomor = self.normalisasi(nomor_mentah)
        if isinstance(self.penyedia, PenyediaTagLokal):
            self.penyedia.tambah_tag(nomor, tag)
        return self.periksa(nomor)