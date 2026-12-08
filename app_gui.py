import threading
import tkinter as tk
from tkinter import messagebox, ttk

from scamshield import ScamShieldEngine

WARNA_STATUS = {
    "AMAN": "#2e7d32",
    "WASPADA": "#ef6c00",
    "BAHAYA": "#c62828",
}


class AplikasiScamShield(tk.Tk):
    def __init__(self, engine: ScamShieldEngine | None = None):
        super().__init__()
        self.title("ScamShield - Deteksi Spam, Scam, Link Phishing & Cek Nomor")
        self.geometry("820x600")

        self.engine = engine or ScamShieldEngine()

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.tab_pesan = ttk.Frame(notebook)
        self.tab_nomor = ttk.Frame(notebook)
        notebook.add(self.tab_pesan, text="Pesan & Link Phishing")
        notebook.add(self.tab_nomor, text="Cek Nomor (GetContact)")

        self._bangun_tab_pesan()
        self._bangun_tab_nomor()

        self.var_status = tk.StringVar(value="Siap digunakan.")
        ttk.Label(self, textvariable=self.var_status, foreground="gray").pack(
            anchor="w", padx=12, pady=(0, 8)
        )

    # -----------------------------------------------------
    # Tab 1: Deteksi Scam, Spam & Link Phishing
    # -----------------------------------------------------
    def _bangun_tab_pesan(self):
        frame = self.tab_pesan
        ttk.Label(frame, text="Masukkan teks pesan atau tautan (URL):").pack(
            anchor="w", padx=8, pady=(8, 2)
        )
        self.txt_pesan = tk.Text(frame, height=7, wrap="word")
        self.txt_pesan.pack(fill="x", padx=8, pady=4)

        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=4)
        self.btn_periksa_pesan = ttk.Button(
            btn_frame, text="Periksa Pesan / Link", command=self._klik_periksa_pesan
        )
        self.btn_periksa_pesan.pack(side="left", padx=4)
        ttk.Button(btn_frame, text="Contoh Scam + Link", command=self._isi_contoh).pack(
            side="left", padx=4
        )

        self.lbl_hasil_pesan = tk.Label(frame, text="", font=("Segoe UI", 14, "bold"))
        self.lbl_hasil_pesan.pack(pady=6)

        self.txt_detail_pesan = tk.Text(frame, wrap="word", state="disabled")
        self.txt_detail_pesan.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def _isi_contoh(self):
        self.txt_pesan.delete("1.0", "end")
        self.txt_pesan.insert(
            "end",
            "SELAMAT! Akun Anda menang hadiah Rp 50.000.000. Segera klaim sebelum blokir "
            "di http://klaim-hadiah-resmi-verif.xyz atau hubungi 081234567890.",
        )

    def _klik_periksa_pesan(self):
        teks = self.txt_pesan.get("1.0", "end").strip()
        if not teks:
            messagebox.showwarning(
                "Peringatan", "Silakan masukkan teks atau link terlebih dahulu.", parent=self
            )
            return

        self.btn_periksa_pesan.config(state="disabled")
        self.var_status.set("Menganalisis teks & link (memuat model jika pertama kali)...")

        def tugas():
            try:
                hasil = self.engine.analisis_pesan(teks)
                self.after(0, lambda: self._tampilkan_hasil_pesan(hasil))
            except Exception as err:
                self.after(0, lambda: self._tampilkan_error(str(err)))

        threading.Thread(target=tugas, daemon=True).start()

    def _tampilkan_hasil_pesan(self, hasil):
        self.btn_periksa_pesan.config(state="normal")
        self.var_status.set("Selesai menganalisis pesan.")
        self.lbl_hasil_pesan.config(
            text=f"{hasil.status} — Skor Risiko: {hasil.skor_risiko}/100 ({hasil.kategori})",
            fg=WARNA_STATUS.get(hasil.status, "#000000"),
        )

        baris = [
            f"Kategori : {hasil.kategori}",
            f"URL      : {', '.join(hasil.urls) if hasil.urls else '-'}",
            f"Nomor HP : {', '.join(hasil.nomor_hp) if hasil.nomor_hp else '-'}",
            "",
            "Rincian Analisis:",
        ]
        baris.extend(f"  • {a}" for a in hasil.alasan)
        self._set_teks_readonly(self.txt_detail_pesan, "\n".join(baris))

    # -----------------------------------------------------
    # Tab 2: Cek Nomor ala GetContact
    # -----------------------------------------------------
    def _bangun_tab_nomor(self):
        frame = self.tab_nomor
        ttk.Label(frame, text="Masukkan nomor telepon (contoh: 081234567890 atau +62812...):").pack(
            anchor="w", padx=8, pady=(8, 2)
        )
        self.ent_nomor = ttk.Entry(frame)
        self.ent_nomor.pack(fill="x", padx=8, pady=4)
        self.ent_nomor.bind("<Return>", lambda _e: self._klik_cek_nomor())

        btn_frame = ttk.Frame(frame)
        btn_frame.pack(pady=4)
        ttk.Button(btn_frame, text="Cek Nomor", command=self._klik_cek_nomor).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="Tambah Tag ke Nomor", command=self._klik_tambah_tag).pack(
            side="left", padx=4
        )

        self.lbl_hasil_nomor = tk.Label(frame, text="", font=("Segoe UI", 14, "bold"))
        self.lbl_hasil_nomor.pack(pady=6)

        self.txt_detail_nomor = tk.Text(frame, wrap="word", state="disabled")
        self.txt_detail_nomor.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def _klik_cek_nomor(self):
        nomor = self.ent_nomor.get().strip()
        if not nomor:
            messagebox.showwarning("Peringatan", "Masukkan nomor telepon terlebih dahulu.", parent=self)
            return

        hasil = self.engine.cek_nomor(nomor)
        self.lbl_hasil_nomor.config(
            text=f"{hasil.status} — Skor Risiko: {hasil.skor_risiko}/100",
            fg=WARNA_STATUS.get(hasil.status, "#000000"),
        )

        baris = [
            f"Nomor Normal : {hasil.nomor}",
            f"Sumber Data  : {hasil.sumber}",
            f"Daftar Tag   : {', '.join(hasil.tags) if hasil.tags else '(belum ada tag)'}",
            "",
            "Catatan:",
        ]
        baris.extend(f"  • {a}" for a in hasil.alasan)
        self._set_teks_readonly(self.txt_detail_nomor, "\n".join(baris))
        self.var_status.set(f"Pengecekan nomor {hasil.nomor} selesai.")

    def _klik_tambah_tag(self):
        nomor = self.ent_nomor.get().strip()
        if not nomor:
            messagebox.showwarning("Peringatan", "Isi nomor telepon terlebih dahulu.", parent=self)
            return

        dialog = tk.Toplevel(self)
        dialog.title("Tambah Tag Kontak")
        dialog.geometry("340x130")
        dialog.transient(self)
        dialog.grab_set()

        ttk.Label(dialog, text="Masukkan tag (mis. Penipu, Pinjol, Kurir):").pack(
            anchor="w", padx=10, pady=(10, 4)
        )
        ent_tag = ttk.Entry(dialog)
        ent_tag.pack(fill="x", padx=10)
        ent_tag.focus_set()

        def simpan():
            tag_val = ent_tag.get().strip()
            dialog.destroy()
            if tag_val:
                self.engine.pemeriksa_nomor.laporkan_tag(nomor, tag_val)
                self._klik_cek_nomor()

        ttk.Button(dialog, text="Simpan", command=simpan).pack(pady=10)

    def _tampilkan_error(self, pesan: str):
        self.btn_periksa_pesan.config(state="normal")
        self.var_status.set("Terjadi error saat analisis.")
        messagebox.showerror("Error", pesan, parent=self)

    @staticmethod
    def _set_teks_readonly(widget: tk.Text, isi: str):
        widget.config(state="normal")
        widget.delete("1.0", "end")
        widget.insert("end", isi)
        widget.config(state="disabled")