"""Perakit aplikasi: membuat semua objek dan menghubungkannya (integrasi antar-class)."""
import os
from dataclasses import dataclass

from .analyzer import PenganalisPesan
from .daftar import DaftarHitam, DaftarPutih, PemberitahuKonsol
from .dataset import PemuatDataset
from .evaluasi import PenilaiMetode
from .menu import (Konsol, Konteks, Menu, MenuEvaluasi, MenuModelSiapPakai, MenuPeriksaNomor,
                   MenuPeriksaPesan, MenuRiwayat, menu_daftar)
from .nomor import (DaftarNomorHitam, DaftarNomorPutih, PemeriksaNomor, SumberAPI, SumberDaftarLokal,
                    SumberFormat)
from .preprocess import PraProses
from .riwayat import RiwayatCSV
from .strategies import (StrategiAturan, StrategiGabungan, StrategiKNN, StrategiModelSiapPakai,
                         StrategiNomor)

MODEL_HF_BAWAAN = "mrm8488/bert-tiny-finetuned-sms-spam-detection"


@dataclass(frozen=True)
class Berkas:
    """Lokasi semua file data (satu tempat, mudah diganti saat pengujian)."""
    dir_data: str = "data"

    def _p(self, nama):
        return os.path.join(self.dir_data, nama)

    @property
    def dataset(self): return self._p("combined_sms_spam_ham.csv")
    @property
    def contoh_id(self): return self._p("contoh_pesan_id.csv")
    @property
    def domain_hitam(self): return self._p("daftar_hitam.txt")
    @property
    def domain_putih(self): return self._p("daftar_putih.txt")
    @property
    def nomor_hitam(self): return self._p("nomor_hitam.csv")
    @property
    def nomor_putih(self): return self._p("nomor_putih.csv")
    @property
    def riwayat(self): return self._p("riwayat.csv")
    @property
    def statistik(self): return self._p("statistik.txt")


class AplikasiScamShield:
    def __init__(self, ktx: Konteks, menu_utama: Menu):
        self._ktx, self._menu = ktx, menu_utama

    @property
    def konteks(self) -> Konteks:
        return self._ktx

    @classmethod
    def bangun(cls, berkas: Berkas = None, konsol: Konsol = None, pembuat_pipeline=None):
        b = berkas or Berkas()
        konsol = konsol or Konsol()
        os.makedirs(b.dir_data, exist_ok=True)

        # data + model KNN
        data = PemuatDataset(b.dataset).muat()
        knn = StrategiKNN()
        knn.latih(data.teks_latih, data.y_latih)

        # daftar domain dan nomor (file handling)
        hitam, putih = DaftarHitam(), DaftarPutih()
        n_hitam, n_putih = DaftarNomorHitam(), DaftarNomorPutih()
        daftar = {"domain_hitam": (hitam, b.domain_hitam), "domain_putih": (putih, b.domain_putih),
                  "nomor_hitam": (n_hitam, b.nomor_hitam), "nomor_putih": (n_putih, b.nomor_putih)}
        for d, path in daftar.values():
            if os.path.exists(path):
                d.impor(path)
        pengamat = PemberitahuKonsol()  # observer dipasang setelah muat awal
        hitam.daftarkan(pengamat)
        n_hitam.daftarkan(pengamat)

        # pengecekan nomor: beberapa sumber, API hanya jika dikonfigurasi
        sumber = [SumberFormat(), SumberDaftarLokal(n_hitam, n_putih)]
        api = SumberAPI.dari_lingkungan()
        if api:
            sumber.append(api)
        pemeriksa = PemeriksaNomor(sumber, n_hitam)

        # strategi deteksi digabung (composite)
        aturan = StrategiAturan(hitam, putih)
        gabungan = StrategiGabungan([(aturan, 1.0), (StrategiNomor(pemeriksa), 1.0), (knn, 0.4)])
        riwayat = RiwayatCSV(b.riwayat)
        analis = PenganalisPesan(gabungan, hitam, putih, riwayat)

        ktx = Konteks(konsol, analis, pemeriksa, riwayat, daftar)

        def penilai():
            praproses = PraProses()
            hasil = [("Data uji dataset (SMS spam/ham, 20% terpisah)",
                      PenilaiMetode(data.teks_uji, data.y_uji, praproses))]
            if os.path.exists(b.contoh_id):
                import pandas as pd
                df = pd.read_csv(b.contoh_id)
                hasil.append(("Contoh pesan Indonesia (buatan tim; aturan disusun sambil melihat contoh ini, jadi BUKAN uji independen)",
                              PenilaiMetode(list(df["text"]), list((df["spam_ham_label"] == "spam").astype(int)),
                                            praproses)))
            return hasil

        def metode():
            return [(aturan, 20), (knn, 50), (gabungan, 40)] + [
                (s, 50) for s, _ in gabungan._komponen if isinstance(s, StrategiModelSiapPakai)]

        menu_evaluasi = MenuEvaluasi(penilai, metode)
        menu_hf = MenuModelSiapPakai(gabungan, MODEL_HF_BAWAAN,
                                     pabrik_model=lambda nama: StrategiModelSiapPakai(
                                         nama, pembuat_pipeline=pembuat_pipeline))
        menu = Menu("ScamShield - Pemeriksa Pesan Penipuan", [
            MenuPeriksaPesan(),
            MenuPeriksaNomor(),
            Menu("Kelola daftar hitam / putih", [
                menu_daftar("Daftar hitam domain", "domain_hitam"),
                menu_daftar("Daftar putih domain", "domain_putih"),
                menu_daftar("Daftar hitam nomor telepon", "nomor_hitam"),
                menu_daftar("Daftar putih nomor telepon", "nomor_putih"),
            ]),
            MenuRiwayat(b.statistik),
            menu_evaluasi,
            menu_hf,
        ], kembali="Keluar")
        app = cls(ktx, menu)
        app.menu_evaluasi, app.menu_hf = menu_evaluasi, menu_hf  # dipakai tampilan GUI
        konsol.cetak(f"Model KNN dilatih dari {len(data.teks_latih)} pesan. "
                     f"Basis nomor: {len(n_hitam)} nomor. Sumber cek nomor: {', '.join(pemeriksa.nama_sumber)}.")
        return app

    def jalankan(self) -> None:
        self._menu.jalankan(self._ktx)
        self._ktx.konsol.cetak("Sampai jumpa. Tetap waspada!")
