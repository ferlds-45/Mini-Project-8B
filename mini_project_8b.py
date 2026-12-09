import csv
import datetime
import statistics
import json
import os

# Nama file CSV default
FILE_CSV = "iheq5zumsgcil03ixtjf.csv"

# File penyimpanan akun + riwayat (dipakai bersama oleh semua terminal)
FILE_AKUN = "data_akun.json"

# Daftar nama bulan untuk konversi bulan <-> angka
NAMA_BULAN = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]
ALIAS_BULAN = {
    "jan": 1, "january": 1, "januari": 1,
    "feb": 2, "february": 2, "februari": 2, "pebruari": 2,
    "mar": 3, "march": 3, "maret": 3,
    "apr": 4, "april": 4,
    "mei": 5, "may": 5,
    "jun": 6, "june": 6, "juni": 6,
    "jul": 7, "july": 7, "juli": 7,
    "agu": 8, "agt": 8, "aug": 8, "august": 8, "agustus": 8,
    "sep": 9, "sept": 9, "september": 9,
    "okt": 10, "oct": 10, "october": 10, "oktober": 10,
    "nov": 11, "november": 11, "nopember": 11,
    "des": 12, "dec": 12, "december": 12, "desember": 12,
}


def bulan_ke_angka(teks):
    """Ubah teks bulan (angka / nama Indonesia / Inggris / singkatan) menjadi 1-12. None jika tidak dikenali."""
    t = str(teks).strip().lower().rstrip(".")
    if t.isdigit():
        n = int(t)
        return n if 1 <= n <= 12 else None
    return ALIAS_BULAN.get(t)


def hitung_bulan_target(tahun_akhir, bulan_akhir, bulan_ke):
    """Dari bulan & tahun data terakhir, geser sejauh bulan_ke -> (nomor bulan, tahun)."""
    total = tahun_akhir * 12 + (bulan_akhir - 1) + bulan_ke
    return total % 12 + 1, total // 12


def baca_semua_akun():
    """Baca file akun terbaru dari disk (selalu fresh agar sinkron antar terminal)."""
    akun = {}
    try:
        with open(FILE_AKUN, mode="r", encoding="utf-8") as f:
            akun = json.load(f)
        if not isinstance(akun, dict):
            akun = {}
    except (FileNotFoundError, json.JSONDecodeError):
        akun = {}
    if "admin" not in akun:
        akun["admin"] = {"sandi": "1234", "peran": "Pengelola", "riwayat": []}
    for data in akun.values():
        data.setdefault("riwayat", [])
    return akun


def simpan_semua_akun(akun):
    """Simpan akun secara aman (tulis file sementara lalu ganti)."""
    sementara = FILE_AKUN + ".tmp"
    with open(sementara, mode="w", encoding="utf-8") as f:
        json.dump(akun, f, ensure_ascii=False, indent=2)
    os.replace(sementara, FILE_AKUN)


# Fungsi penyaring data
def validasi(nama_file):
    data_v = []
    data_inv = 0
    try:
        with open(nama_file, mode="r", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            for row in reader:
                try:
                    tahun_str = str(row["Tahun"]).strip()
                    bulan_str = str(row["Bulan"]).strip()
                    penumpang_str = str(row["Penumpang"]).strip()

                    if not tahun_str or not bulan_str or not penumpang_str:
                        data_inv += 1
                        continue

                    if bulan_ke_angka(bulan_str) is None:
                        data_inv += 1
                        continue

                    tahun_val = int(tahun_str)
                    penumpang_val = float(penumpang_str)

                    if penumpang_val < 0:
                        data_inv += 1
                        continue

                    data_v.append({
                        "Tahun": tahun_val,
                        "Bulan": bulan_str,
                        "Penumpang": penumpang_val,
                    })
                except (KeyError, ValueError, TypeError):
                    data_inv += 1
    except FileNotFoundError:
        print("File Tidak Ditemukan : Pastikan Penulisan Nama File CSV Sudah Benar!")
    return data_v, data_inv


def kategori_permintaan(jumlah, rata_rata):
    if jumlah < rata_rata * 0.75:
        return "Rendah"
    elif jumlah <= rata_rata * 1.15:
        return "Sedang"
    else:
        return "Tinggi"


# Fungsi proses regresi, peramalan bulan ke-X, dan evaluasi error
def hitung_regresi(x_data, y_data):
    mean_x = statistics.mean(x_data)
    mean_y = statistics.mean(y_data)

    atas = sum((x_data[i] - mean_x) * (y_data[i] - mean_y) for i in range(len(x_data)))
    bawah = sum((x_data[i] - mean_x) ** 2 for i in range(len(x_data)))

    b = (atas / bawah) if bawah != 0 else 0.0
    a = mean_y - (b * mean_x)
    return mean_x, mean_y, a, b


def ramalkan_bulan_ke(data_valid, bulan_ke):
    x_data = [float(i + 1) for i in range(len(data_valid))]
    y_data = [float(item["Penumpang"]) for item in data_valid]

    if not y_data:
        return None

    _, mean_y, a, b = hitung_regresi(x_data, y_data)
    periode_target = float(len(data_valid) + bulan_ke)
    prediksi = a + b * periode_target
    kategori = kategori_permintaan(prediksi, mean_y)

    # Tambahan: nama bulan & tahun target berdasarkan data terakhir pada CSV
    bulan_target = None
    tahun_target = None
    bulan_akhir = bulan_ke_angka(data_valid[-1]["Bulan"])
    if bulan_akhir:
        bulan_target, tahun_target = hitung_bulan_target(data_valid[-1]["Tahun"], bulan_akhir, bulan_ke)

    return {
        "bulan_ke": bulan_ke,
        "periode_target": int(periode_target),
        "prediksi": prediksi,
        "kategori": kategori,
        "bulan_target": bulan_target,
        "tahun_target": tahun_target,
    }


# Class Utama
class AplikasiFluktasiPenumpang:
    def __init__(self, nama_file):
        self.nama_file = nama_file
        # Akun & riwayat disimpan di file (FILE_AKUN), bukan di memori terminal
        self.akun = baca_semua_akun()
        simpan_semua_akun(self.akun)
        self.pengguna_aktif = ""
        self.peran_aktif = ""

    @property
    def riwayat_penggunaan(self):
        # Riwayat hanya milik akun yang sedang login (berdasarkan username)
        akun = baca_semua_akun()
        return akun.get(self.pengguna_aktif, {}).get("riwayat", [])

    def catat_riwayat(self, aktivitas, detail=""):
        waktu = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # Baca ulang dari file agar tidak menimpa perubahan dari terminal lain
        akun = baca_semua_akun()
        if self.pengguna_aktif not in akun:
            return
        akun[self.pengguna_aktif]["riwayat"].append({
            "waktu": waktu,
            "pengguna": self.pengguna_aktif,
            "peran": self.peran_aktif or "-",
            "aktivitas": aktivitas,
            "detail": detail,
        })
        simpan_semua_akun(akun)
        self.akun = akun

    def registrasi_atau_login(self):
        while True:
            print("\nREGISTRASI / LOGIN")
            print("1. Registrasi")
            print("2. Login")
            pilih = input("Pilih (1/2): ").strip()

            if pilih == "1":
                user_baru = input("Username baru: ").strip()
                sandi_baru = input("Password baru: ").strip()
                peran_baru = input("Peran: ").strip()

                self.akun = baca_semua_akun()
                if user_baru == "" or sandi_baru == "":
                    print("Username dan password tidak boleh kosong.")
                elif user_baru in self.akun:
                    print("Username sudah terdaftar.")
                else:
                    self.akun[user_baru] = {"sandi": sandi_baru, "peran": peran_baru, "riwayat": []}
                    simpan_semua_akun(self.akun)
                    self.pengguna_aktif = user_baru
                    self.peran_aktif = peran_baru
                    self.catat_riwayat("Registrasi", f"Akun '{user_baru}' ({peran_baru})")
                    print("Registrasi berhasil. Selamat datang,", user_baru)
                    break

            elif pilih == "2":
                user = input("Username: ").strip()
                sandi = input("Password: ").strip()

                self.akun = baca_semua_akun()
                if user in self.akun and self.akun[user]["sandi"] == sandi:
                    self.pengguna_aktif = user
                    self.peran_aktif = self.akun[user]["peran"]
                    self.catat_riwayat("Login", f"Masuk sebagai '{user}' ({self.peran_aktif})")
                    print("Login berhasil. Selamat datang,", user)
                    break
                else:
                    print("Username atau password salah.")

            else:
                print("Pilihan tidak valid.")

    def ramalkan_bulan(self):
        print("\nPERAMALAN JUMLAH PENUMPANG BULAN")
        data_v, _ = validasi(self.nama_file)
        if not data_v:
            print("Tidak ada data valid untuk meramalkan.")
            return

        masukan = input(
            "Masukkan bulan ke berapa setelah data terakhir (misal 1 = bulan depan)\n"
            "atau ketik bulan & tahun (misal: April 2026): "
        ).strip()

        bulan_ke = None
        if masukan.isdigit():
            bulan_ke = int(masukan)
        else:
            bagian = masukan.replace(",", " ").split()
            if len(bagian) == 2 and bagian[1].isdigit() and bulan_ke_angka(bagian[0]):
                bulan_akhir = bulan_ke_angka(data_v[-1]["Bulan"])
                if not bulan_akhir:
                    print("Format bulan pada data CSV tidak dikenali, gunakan input angka bulan ke-X.")
                    return
                bulan_ke = (int(bagian[1]) * 12 + bulan_ke_angka(bagian[0])) - (data_v[-1]["Tahun"] * 12 + bulan_akhir)
            else:
                print("Input harus berupa angka bulat atau format 'Bulan Tahun' (misal: April 2026).")
                return

        if bulan_ke <= 0:
            print("Bulan yang diramalkan harus setelah data terakhir pada CSV "
                  f"({data_v[-1]['Bulan']} {data_v[-1]['Tahun']}).")
            return

        hasil = ramalkan_bulan_ke(data_v, bulan_ke)
        if not hasil:
            print("Tidak ada data valid untuk meramalkan.")
            return

        print(f"Periode ke-{hasil['periode_target']} (Bulan ke-{hasil['bulan_ke']} ke depan)")
        if hasil["bulan_target"]:
            print(f"Bulan & Tahun       : {NAMA_BULAN[hasil['bulan_target'] - 1]} {hasil['tahun_target']}")
        print(f"Perkiraan Penumpang : {hasil['prediksi']:,.2f}")
        print(f"Kategori Permintaan : {hasil['kategori']}")

        self.catat_riwayat(
            "Peramalan Bulan",
            f"Bulan ke-{hasil['bulan_ke']} (Per {hasil['periode_target']})"
            + (f" [{NAMA_BULAN[hasil['bulan_target'] - 1]} {hasil['tahun_target']}]" if hasil["bulan_target"] else "")
            + f" -> {hasil['prediksi']:,.2f} ({hasil['kategori']})",
        )

    def tampilkan_riwayat_penggunaan(self):
        print("\nRIWAYAT PENGGUNAAN SISTEM")
        print(f"Pengguna Aktif : {self.pengguna_aktif} ({self.peran_aktif})")
        print(f"Total Interaksi: {len(self.riwayat_penggunaan)}")
        print("-" * 100)
        if not self.riwayat_penggunaan:
            print("Belum ada riwayat penggunaan.")
            return
        for idx, item in enumerate(self.riwayat_penggunaan, start=1):
            print(
                f"{idx}. [{item['waktu']}] {item['pengguna']} ({item['peran']}) "
                f"-> {item['aktivitas']} | {item['detail']}"
            )

    def mulai(self):
        while True:
            self.registrasi_atau_login()

            while True:
                print("\n-- MENU UTAMA --")
                print("1. Riwayat Penggunaan")
                print("2. Peramalan Jumlah Penumpang")
                print("0. Keluar")
                pilihan = input("Pilih menu (0/1/2): ").strip()

                if pilihan == "1":
                    self.catat_riwayat("Lihat Riwayat", "Membuka daftar riwayat penggunaan")
                    self.tampilkan_riwayat_penggunaan()
                elif pilihan == "2":
                    self.ramalkan_bulan()
                elif pilihan == "0":
                    self.catat_riwayat("Logout / Keluar Sesi", f"Keluar dari akun '{self.pengguna_aktif}'")
                    print("\nAnda keluar dari sesi akun:", self.pengguna_aktif)
                    print("1. Kembali ke Portal Registrasi / Login")
                    print("2. Tutup Program")
                    opsi_keluar = input("Pilih (1/2): ").strip()

                    if opsi_keluar == "1":
                        self.pengguna_aktif = ""
                        self.peran_aktif = ""
                        break
                    elif opsi_keluar == "2":
                        print("Program selesai. Terima kasih!")
                        return
                    else:
                        print("Pilihan tidak valid, kembali ke Menu Utama.")
                else:
                    print("Pilihan tidak valid.")


# Pemanggil Fungsi
if __name__ == "__main__":
    aplikasi = AplikasiFluktasiPenumpang(FILE_CSV)
    aplikasi.mulai()
