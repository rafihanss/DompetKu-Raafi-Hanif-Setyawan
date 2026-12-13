"""DompetKu - Sistem Pengelolaan Keuangan Pribadi Mahasiswa (versi Streamlit).
Jalankan: streamlit run streamlit_app.py
"""
from abc import ABC, abstractmethod
from datetime import date, timedelta


# =====================================================================
#  MODEL OOP (sama dengan versi web sebelumnya)
# =====================================================================
class Kategori:
    def __init__(self, nama, jenis):
        self.__nama = nama
        self.__jenis = jenis  # "pemasukan" / "pengeluaran"

    @property
    def nama(self):
        return self.__nama

    @property
    def jenis(self):
        return self.__jenis


class Dompet:
    def __init__(self, id, nama, jenis, saldo=0):
        self.id = id
        self.__nama = nama
        self.__jenis = jenis
        self.__saldo = saldo

    @property
    def nama(self):
        return self.__nama

    @property
    def jenis(self):
        return self.__jenis

    @property
    def saldo(self):
        return self.__saldo

    def tambah_saldo(self, n):
        self.__saldo += n

    def kurangi_saldo(self, n):
        if n > self.__saldo:
            raise ValueError(f"Saldo {self.__nama} tidak cukup")
        self.__saldo -= n


class Transaksi(ABC):
    def __init__(self, id, tanggal, nominal, deskripsi, kategori, dompet):
        if nominal <= 0:
            raise ValueError("Nominal harus lebih dari 0")
        self.id, self.tanggal, self.nominal = id, tanggal, nominal
        self.deskripsi, self.kategori, self.dompet = deskripsi, kategori, dompet

    @abstractmethod
    def terapkan(self):
        """Memperbarui saldo dompet (polimorfisme)."""

    def to_dict(self):
        return {"id": self.id, "tanggal": str(self.tanggal), "nominal": self.nominal,
                "deskripsi": self.deskripsi, "kategori": self.kategori.nama,
                "dompet": self.dompet.nama, "jenis": self.kategori.jenis}


class Pemasukan(Transaksi):
    def terapkan(self):
        self.dompet.tambah_saldo(self.nominal)


class Pengeluaran(Transaksi):
    def terapkan(self):
        self.dompet.kurangi_saldo(self.nominal)


class Setoran(Transaksi):
    """Setoran dari dompet ke target: saldo dompet berkurang, tetapi bukan pengeluaran biasa."""
    def terapkan(self):
        self.dompet.kurangi_saldo(self.nominal)

    def to_dict(self):
        d = super().to_dict()
        d["jenis"] = "setoran"
        return d


class Anggaran:
    def __init__(self, kategori, batas):
        self.kategori, self.batas = kategori, batas

    def hitung_terpakai(self, transaksi):
        return sum(t.nominal for t in transaksi
                   if isinstance(t, Pengeluaran) and t.kategori is self.kategori)

    def persentase(self, terpakai):
        return round(terpakai / self.batas * 100, 1)

    def melebihi(self, terpakai):
        return terpakai > self.batas


class TargetKeuangan(ABC):
    """Kelas dasar semua target (abstraksi)."""
    def __init__(self, nama, kategori, target, tenggat, terkumpul=0):
        self.nama, self.kategori, self.target = nama, kategori, target
        self.tenggat, self.terkumpul = tenggat, terkumpul

    def setor(self, nominal):
        if nominal <= 0:
            raise ValueError("Nominal setoran harus lebih dari 0")
        self.terkumpul += nominal

    def progres(self):
        return round(min(self.terkumpul / self.target * 100, 100), 1)

    def sisa(self):
        return max(self.target - self.terkumpul, 0)

    @abstractmethod
    def jenis(self):
        """Nama jenis target (polimorfisme)."""


class TargetTabungan(TargetKeuangan):
    def jenis(self):
        return "Tabungan"


class TargetInvestasi(TargetKeuangan):
    def __init__(self, nama, kategori, target, tenggat, estimasi_return, terkumpul=0):
        super().__init__(nama, kategori, target, tenggat, terkumpul)
        self.estimasi_return = estimasi_return  # persen per tahun

    def jenis(self):
        return "Investasi"

    def proyeksi_nilai(self):
        """Perkiraan nilai dana saat tenggat dengan imbal hasil majemuk."""
        try:
            tahun = max((date.fromisoformat(str(self.tenggat)) - date.today()).days, 0) / 365
        except ValueError:
            tahun = 0
        return round(self.terkumpul * (1 + self.estimasi_return / 100) ** tahun)


class Pengguna:
    def __init__(self, nama, email, jurusan):
        self.nama, self.email, self.jurusan = nama, email, jurusan
        self.daftar_dompet = []

    def tambah_dompet(self, dompet):
        self.daftar_dompet.append(dompet)

    def total_saldo(self):
        return sum(d.saldo for d in self.daftar_dompet)


class PengelolaKeuangan:
    def __init__(self, pengguna):
        self.pengguna = pengguna
        self.kategori = {}
        self.transaksi = []
        self.anggaran = []
        self.target = []

    def _dompet(self, id):
        return next(d for d in self.pengguna.daftar_dompet if d.id == id)

    def catat_transaksi(self, nama_kategori, dompet_id, nominal, deskripsi, tanggal=None):
        kat = self.kategori[nama_kategori]
        kelas = Pemasukan if kat.jenis == "pemasukan" else Pengeluaran
        t = kelas(len(self.transaksi) + 1, tanggal or date.today(), nominal,
                  deskripsi, kat, self._dompet(dompet_id))
        t.terapkan()  # polimorfisme: tiap subclass punya aturan sendiri
        self.transaksi.append(t)
        return t

    def setor_tabungan(self, idx, dompet_id, nominal):
        t = self.target[int(idx)]
        if nominal <= 0:
            raise ValueError("Nominal setoran harus lebih dari 0")
        trx = Setoran(len(self.transaksi) + 1, date.today(), nominal, f"Setor ke {t.nama}",
                      Kategori(f"{t.jenis()} · {t.kategori}", "setoran"), self._dompet(dompet_id))
        trx.terapkan()  # gagal di sini bila saldo kurang, sebelum target diubah
        t.setor(nominal)
        self.transaksi.append(trx)

    def tambah_target(self, jenis, nama, kategori, nominal, tenggat=None, estimasi_return=0):
        nominal = float(nominal or 0)
        if not str(nama).strip() or nominal <= 0:
            raise ValueError("Nama dan nominal target wajib diisi")
        tenggat = tenggat or "-"
        if jenis == "Investasi":
            t = TargetInvestasi(nama.strip(), kategori, nominal, tenggat, float(estimasi_return or 0))
        else:
            t = TargetTabungan(nama.strip(), kategori, nominal, tenggat)
        self.target.append(t)

    def hapus_target(self, idx):
        del self.target[int(idx)]

    def peringatan(self):
        hasil = []
        for a in self.anggaran:
            p = a.persentase(a.hitung_terpakai(self.transaksi))
            if p > 100:
                hasil.append(f"Anggaran {a.kategori.nama} terlampaui ({p}%)!")
            elif p >= 80:
                hasil.append(f"Anggaran {a.kategori.nama} hampir habis ({p}%)")
        return hasil

    def ke_dict(self):
        """Serialisasi seluruh data (untuk cadangan JSON)."""
        p = self.pengguna
        return {
            "pengguna": {"nama": p.nama, "email": p.email, "jurusan": p.jurusan},
            "dompet": [{"id": d.id, "nama": d.nama, "jenis": d.jenis, "saldo": d.saldo} for d in p.daftar_dompet],
            "kategori": [{"nama": k.nama, "jenis": k.jenis} for k in self.kategori.values()],
            "anggaran": [{"kategori": a.kategori.nama, "batas": a.batas} for a in self.anggaran],
            "target": [{"jenis": t.jenis(), "nama": t.nama, "kategori": t.kategori, "target": t.target,
                        "tenggat": str(t.tenggat), "terkumpul": t.terkumpul,
                        "return": getattr(t, "estimasi_return", 0)} for t in self.target],
            "transaksi": [{"tipe": type(t).__name__, "tanggal": str(t.tanggal), "nominal": t.nominal,
                           "deskripsi": t.deskripsi, "kategori": t.kategori.nama,
                           "jenis_kat": t.kategori.jenis, "dompet": t.dompet.id} for t in self.transaksi]}

    @staticmethod
    def dari_dict(d):
        """Membangun kembali seluruh objek dari data cadangan."""
        p = Pengguna(**d["pengguna"])
        app = PengelolaKeuangan(p)
        for x in d["dompet"]:
            p.tambah_dompet(Dompet(x["id"], x["nama"], x["jenis"], x["saldo"]))
        for k in d["kategori"]:
            app.kategori[k["nama"]] = Kategori(k["nama"], k["jenis"])
        for x in d["anggaran"]:
            app.anggaran.append(Anggaran(app.kategori[x["kategori"]], x["batas"]))
        for t in d["target"]:
            if t["jenis"] == "Investasi":
                app.target.append(TargetInvestasi(t["nama"], t["kategori"], t["target"], t["tenggat"],
                                                  t["return"], t["terkumpul"]))
            else:
                app.target.append(TargetTabungan(t["nama"], t["kategori"], t["target"], t["tenggat"], t["terkumpul"]))
        kelas = {"Pemasukan": Pemasukan, "Pengeluaran": Pengeluaran, "Setoran": Setoran}
        for i, t in enumerate(d["transaksi"], 1):
            kat = app.kategori.get(t["kategori"]) or Kategori(t["kategori"], t["jenis_kat"])
            app.transaksi.append(kelas[t["tipe"]](i, date.fromisoformat(t["tanggal"]), t["nominal"],
                                                  t["deskripsi"], kat, app._dompet(t["dompet"])))
        return app

    def tambah_kategori(self, nama, jenis="pengeluaran", batas=None):
        nama = nama.strip()
        if not nama:
            raise ValueError("Nama kategori wajib diisi")
        if jenis not in ("pemasukan", "pengeluaran"):
            raise ValueError("Jenis kategori tidak valid")
        if nama not in self.kategori:
            self.kategori[nama] = Kategori(nama, jenis)
        kat, batas = self.kategori[nama], float(batas or 0)
        if batas > 0 and kat.jenis == "pengeluaran":
            for a in self.anggaran:
                if a.kategori is kat:
                    a.batas = batas  # kategori sudah punya anggaran: perbarui
                    return
            self.anggaran.append(Anggaran(kat, batas))

    def hapus_anggaran(self, idx):
        del self.anggaran[int(idx)]

    def daftar_objek(self):
        p = self.pengguna
        o = [{"objek": p.nama, "class": "Pengguna",
              "atribut": {"nama": p.nama, "email": p.email, "jurusan": p.jurusan},
              "method": ["tambahDompet()", "totalSaldo()"]}]
        for d in p.daftar_dompet:
            o.append({"objek": d.nama, "class": "Dompet",
                      "atribut": {"nama": d.nama, "jenis": d.jenis, "saldo": d.saldo},
                      "method": ["tambahSaldo()", "kurangiSaldo()"]})
        for a in self.anggaran:
            o.append({"objek": "Anggaran " + a.kategori.nama, "class": "Anggaran",
                      "atribut": {"kategori": a.kategori.nama, "batas": a.batas},
                      "method": ["hitungTerpakai()", "persentase()", "melebihi()"]})
        for t in self.target:
            atr = {"nama": t.nama, "kategori": t.kategori, "target": t.target,
                   "terkumpul": t.terkumpul, "tenggat": t.tenggat}
            mtd = ["setor()", "progres()", "sisa()", "jenis()"]
            if isinstance(t, TargetInvestasi):
                atr["estimasiReturn"] = t.estimasi_return
                mtd.append("proyeksiNilai()")
            o.append({"objek": t.nama, "class": type(t).__name__, "atribut": atr, "method": mtd})
        for t in self.transaksi[-5:]:
            o.append({"objek": f"Transaksi #{t.id}", "class": type(t).__name__,
                      "atribut": {"nominal": t.nominal, "deskripsi": t.deskripsi,
                                  "kategori": t.kategori.nama, "dompet": t.dompet.nama},
                      "method": ["terapkan()"]})
        return o

    def ringkasan(self):
        masuk = sum(t.nominal for t in self.transaksi if isinstance(t, Pemasukan))
        keluar = sum(t.nominal for t in self.transaksi if isinstance(t, Pengeluaran))
        per_kat = {}
        for t in self.transaksi:
            if isinstance(t, Pengeluaran):
                per_kat[t.kategori.nama] = per_kat.get(t.kategori.nama, 0) + t.nominal
        return {
            "terdaftar": True, "objek": self.daftar_objek(),
            "pengguna": self.pengguna.nama,
            "total_saldo": self.pengguna.total_saldo(),
            "pemasukan": masuk, "pengeluaran": keluar,
            "di_target": sum(t.terkumpul for t in self.target),
            "dompet": [{"id": d.id, "nama": d.nama, "jenis": d.jenis, "saldo": d.saldo}
                       for d in self.pengguna.daftar_dompet],
            "per_kategori": per_kat,
            "anggaran": [{"kategori": a.kategori.nama, "batas": a.batas,
                          "terpakai": (u := a.hitung_terpakai(self.transaksi)),
                          "persen": a.persentase(u)} for a in self.anggaran],
            "target": [{"nama": t.nama, "jenis": t.jenis(), "kategori": t.kategori,
                        "target": t.target, "terkumpul": t.terkumpul, "sisa": t.sisa(),
                        "progres": t.progres(), "tenggat": str(t.tenggat),
                        "return": getattr(t, "estimasi_return", None),
                        "proyeksi": t.proyeksi_nilai() if isinstance(t, TargetInvestasi) else None}
                       for t in self.target],
            "peringatan": self.peringatan(),
            "kategori": [{"nama": k.nama, "jenis": k.jenis} for k in self.kategori.values()],
            "transaksi": [t.to_dict() for t in reversed(self.transaksi)][:15],
        }


def buat_sistem(d):
    pengguna = Pengguna(d["nama"].strip(), d.get("email", "").strip(), d.get("jurusan", "").strip())
    app = PengelolaKeuangan(pengguna)
    for i, (nm, jn) in enumerate([("Tunai", "tunai"), ("Rekening Bank", "bank"), ("E-Wallet", "ewallet")], 1):
        pengguna.tambah_dompet(Dompet(i, nm, jn, float(d.get(jn) or 0)))
    for nama, jenis in [("Uang Saku", "pemasukan"), ("Freelance", "pemasukan"),
                        ("Lainnya", "pengeluaran")]:
        app.kategori[nama] = Kategori(nama, jenis)
    for item in d.get("anggaran", []):
        if not str(item.get("kategori", "")).strip():
            continue  # lewati baris kosong
        app.tambah_kategori(item["kategori"], "pengeluaran", item.get("batas"))
    tg = d.get("target")
    if tg and str(tg.get("nama", "")).strip():
        app.tambah_target(tg.get("jenis", "Tabungan"), tg["nama"], tg.get("kategori", "Lainnya"),
                          tg.get("nominal"), tg.get("tenggat"), tg.get("return"))
    return app


# =====================================================================
#  TAMPILAN STREAMLIT
# =====================================================================
import json
import re

import altair as alt
import pandas as pd
import streamlit as st

st.set_page_config(page_title="DompetKu", page_icon=":material/pets:", layout="wide")

# Tema awal: light. Streamlit belum punya opsi untuk ini kalau mode terang dan gelap sama-sama disediakan,
# jadi selama pilihan di browser masih kosong atau "System", diganti "Light". Pilihan "Dark" tetap diingat.
st.iframe("""<script>
try {
  const w = parent, kunci = 'stActiveTheme-' + w.location.pathname + '-v2';
  const pilihan = w.localStorage.getItem(kunci);
  const terakhir = Number(w.sessionStorage.getItem('dompetku-muat') || 0);
  if ((pilihan === null || pilihan === JSON.stringify('System')) && Date.now() - terakhir > 15000) {
    w.sessionStorage.setItem('dompetku-muat', Date.now());  // cegah muat ulang berulang
    w.localStorage.setItem(kunci, JSON.stringify('Light'));
    w.location.reload();
  }
} catch (e) {}
</script>""", height=1)
CSS_APP = """<style>
@import url('https://fonts.googleapis.com/css2?family=Fredoka:wght@500;600;700&family=Nunito:wght@500;600;700;800&display=swap');
/* light-dark(warna terang, warna gelap): browser memilih sendiri mengikuti color-scheme
   yang dipasang Streamlit, jadi warna langsung berganti saat tema diubah, tanpa rerun. */
:root{--bg:light-dark(#FAF9F3,#0F1A14);
--cream:light-dark(#FFF0D6,#2D2A1E);
--mint:light-dark(#D9F0DF,#1F3A2C);
--sage:light-dark(#A8C9A5,#4D6B55);
--or:#F5A64A;
--ink:light-dark(#3b2a1f,#EADFC2);
--shc:light-dark(#3b2a1f,#050A07);
--tx:light-dark(#1f3a2b,#EAF3EC);
--mut:light-dark(#6b7d6f,#9DB3A4);
--card:light-dark(#ffffff,#1A2A21);
--field:light-dark(#ffffff,#12201A);
--bub:light-dark(#ffffff,#243629);
--c2:light-dark(#D9F0DF,#1F3A2C);
--bd:light-dark(#A8C9A5,#4D6B55);
--g:light-dark(#245C43,#6FD0A0);
--r:light-dark(#C8553D,#FF8F7A);
--y:light-dark(#C97A1E,#F5A64A);
--onp:light-dark(#FAF9F3,#0F1A14);
--badbg:light-dark(#FFD9D0,#4A2620);
--tile3:light-dark(#E6EFE0,#26382C);
--ic3:light-dark(#FBD9A8,#5A4320);
--dot:light-dark(rgba(168,201,165,.55),rgba(111,208,160,.14));
--sh:5px 5px 0 var(--shc)}
/* mode gelap: kucing diberi garis tepi krem seperti stiker */
.kc{filter:drop-shadow(2px 0 0 light-dark(transparent,#F0E6CC)) drop-shadow(-2px 0 0 light-dark(transparent,#F0E6CC)) drop-shadow(0 2px 0 light-dark(transparent,#F0E6CC)) drop-shadow(0 -2px 0 light-dark(transparent,#F0E6CC))}
.stApp,.stApp p,.stApp label,.stApp li,.stApp input,.stApp textarea,.stApp button,.stApp td,.stApp th,.stApp a,.stApp [data-baseweb],.card,.card *,.toast,.toast *,.welcome,.welcome *,.empty,.empty *,.ph,.ph *,.al,.al *{font-family:'Nunito',sans-serif}
.stApp h1,.stApp h2,.stApp h3,.stApp h4,.brand,.big,.card h3,.ph h2,.welcome .hi,.stButton button,.stDownloadButton button{font-family:'Fredoka','Nunito',sans-serif}
[data-testid="stIconMaterial"],span.material-icons,span.material-symbols-rounded,.stApp span[class*="material"]{font-family:'Material Symbols Rounded'!important}
.stApp{background-color:var(--bg);background-image:radial-gradient(var(--dot) 1.6px,transparent 1.6px);background-size:24px 24px;color:var(--tx)}
header[data-testid="stHeader"]{background:transparent}
.block-container{max-width:1100px;padding-top:4.5rem}
footer{visibility:hidden}
.stApp label,.stApp .stMarkdown p,.stApp h1,.stApp h2,.stApp h3,.stApp h4{color:var(--tx)}
.stApp h1,.stApp h2,.stApp h3{font-weight:700}
.stApp [data-testid="stCaptionContainer"]{color:var(--mut)}
div[data-baseweb="input"],div[data-baseweb="select"]>div,div[data-baseweb="textarea"],[data-testid="stTextInputRootElement"],[data-testid="stNumberInputContainer"],[data-testid="stSelectbox"] [role="group"],[data-testid="stDateInputField"]{background:var(--field)!important;border:2.5px solid var(--ink)!important;border-radius:12px!important}
div[data-baseweb="base-input"]{background:var(--field)!important;border:0!important}
.stApp input{color:var(--tx)!important}
[data-testid="stExpander"]{border:0!important;background:transparent}
[data-testid="stExpander"] details{border:3px solid var(--ink)!important;border-radius:16px;background:var(--card);box-shadow:4px 4px 0 var(--shc);margin-bottom:6px}
[data-testid="stExpander"] summary{font-weight:700;background:var(--mint)!important;color:var(--tx)!important;border-radius:13px 13px 0 0}
[data-testid="stExpander"] summary *{color:var(--tx)!important}
[data-testid="stFileUploaderDropzone"]{background:var(--cream)!important;border:2.5px dashed var(--ink);border-radius:14px}
[data-testid="stFileUploaderDropzone"] button{background:var(--field)!important;color:var(--tx)!important;border:2.5px solid var(--ink)!important;border-radius:12px!important;font-weight:700}
[data-testid="stFileUploaderDropzone"] button *{color:var(--tx)!important}
[data-testid="stFileUploaderDropzone"] small,[data-testid="stFileUploaderDropzone"] span,[data-testid="stFileUploaderDropzoneInstructions"] *{color:var(--mut)!important}
[data-testid="stFileUploaderFile"] *{color:var(--tx)!important}
.stApp input::placeholder{color:var(--mut)!important;opacity:1}
[data-testid="stDataFrame"],[data-testid="stDataFrameResizable"]{border:3px solid var(--ink);border-radius:14px;overflow:hidden}
[data-testid="stVerticalBlockBorderWrapper"],[class*="st-key-kotak"]{background:var(--card);border:3px solid var(--ink)!important;border-radius:22px!important;box-shadow:var(--sh);margin-bottom:24px}
.stButton button,.stDownloadButton button{border:3px solid var(--ink);border-radius:14px;background:var(--cream);color:var(--tx);font-weight:600;box-shadow:4px 4px 0 var(--shc);transition:transform .08s,box-shadow .08s}
.stButton button:hover,.stDownloadButton button:hover{transform:translate(-2px,-2px);box-shadow:6px 6px 0 var(--shc);border-color:var(--ink);color:var(--tx)}
.stButton button:active,.stDownloadButton button:active{transform:translate(3px,3px);box-shadow:1px 1px 0 var(--shc)}
.stButton button[kind="primary"],.stButton button[data-testid="stBaseButton-primary"]{background:var(--g);color:var(--bg)}
.stDownloadButton button *,.stButton button[data-testid="stBaseButton-secondary"] *{color:var(--tx)!important}
.stButton button[kind="primary"] p,.stButton button[data-testid="stBaseButton-primary"] p{color:var(--onp)!important}
[data-testid^="stBaseButton-segmented_control"],button[data-variant="segmented_control"]{border:3px solid var(--ink)!important;border-radius:12px!important;background:var(--field)!important;color:var(--tx)!important;font-weight:700;box-shadow:3px 3px 0 var(--shc)}
[data-testid="stBaseButton-segmented_controlActive"],button[data-variant="segmented_control"][data-selected="true"]{background:var(--or)!important;color:#2b1d12!important}
[data-testid="stBaseButton-segmented_controlActive"] *,button[data-variant="segmented_control"][data-selected="true"] *{color:#2b1d12!important}
.top{display:flex;align-items:center;justify-content:space-between;padding:4px 0 16px}
.brand{font-weight:700;font-size:24px;display:flex;align-items:center;gap:8px;color:var(--tx)}
.brand svg{width:46px;height:46px}
.me{display:flex;align-items:center;gap:10px;font-weight:700;color:var(--tx);background:var(--cream);border:3px solid var(--ink);border-radius:999px;padding:4px 5px 4px 16px;box-shadow:3px 3px 0 var(--shc)}
.av{width:42px;height:42px;border-radius:50%;border:3px solid var(--ink);background:var(--sage);overflow:hidden;display:grid;place-items:end center}
.av svg{width:50px;height:50px;margin-bottom:-6px}
.card{background:var(--card);border:3px solid var(--ink);border-radius:22px;padding:22px;margin-bottom:24px;color:var(--tx);box-shadow:var(--sh);position:relative}
.card h3{display:inline-block;margin:0 0 14px;font-size:15px;font-weight:600;background:var(--mint);border:2.5px solid var(--ink);border-radius:999px;padding:3px 14px;color:var(--tx)}
.hero{background:var(--mint)}
.hero .nm{padding-right:104px}
.hero .mascot{position:absolute;right:16px;top:10px}
.mut{color:var(--mut);font-size:12px;font-weight:700}
.big{font-size:32px;font-weight:700;letter-spacing:-.5px}
.chip{display:inline-block;padding:3px 12px;border:2px solid var(--ink);border-radius:999px;font-weight:700;font-size:12px;margin-left:10px;vertical-align:middle}
.up{color:var(--g)}.dn{color:var(--r)}.ys{color:var(--y)}
.chip.up{background:var(--mint);color:var(--g)}.chip.dn{background:var(--badbg);color:var(--r)}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-top:18px}
.stats>div{background:var(--field);border:2.5px solid var(--ink);border-radius:14px;padding:12px;box-shadow:3px 3px 0 var(--shc)}
.stats>div:nth-child(2){background:var(--cream)}
.stats>div:nth-child(3){background:var(--tile3)}
.li{display:flex;align-items:center;gap:12px;padding:12px 0;border-bottom:2px dashed var(--sage)}
.li:last-child{border:0}
.ic{width:40px;height:40px;border-radius:50%;border:2.5px solid var(--ink);background:var(--cream);display:grid;place-items:center;font-weight:700;color:var(--tx);font-family:'Fredoka',sans-serif}
.li:nth-child(2) .ic{background:var(--mint)}
.li:nth-child(3) .ic{background:var(--ic3)}
.li .m{flex:1;min-width:0}.li .r{text-align:right;font-weight:700}.li b{font-weight:700}
.bar{height:14px;background:var(--field);border:2.5px solid var(--ink);border-radius:999px;margin-top:7px;overflow:hidden}.bar i{display:block;height:100%;border-radius:999px}
.al{display:flex;align-items:center;gap:10px;padding:8px 16px 8px 10px;border:3px solid var(--ink);border-radius:16px;margin-bottom:12px;background:var(--cream);color:var(--tx);font-weight:700;box-shadow:4px 4px 0 var(--shc)}
.al.bad{background:var(--badbg)}
.al svg{flex:none}
.card table{width:100%;border-collapse:collapse;font-size:13px}
.card th,.card td{padding:10px 8px;border-bottom:2px dashed var(--sage);text-align:left}
.card th{color:var(--mut);font-weight:700}
.welcome{display:flex;align-items:center;gap:18px;background:var(--cream);border:3px solid var(--ink);border-radius:26px;box-shadow:var(--sh);padding:14px 22px;margin-bottom:26px}
.welcome svg{flex:none}
.bubble{position:relative;background:var(--bub);border:3px solid var(--ink);border-radius:20px;padding:12px 18px;color:var(--tx);font-weight:600}
.bubble:before{content:"";position:absolute;left:-11px;top:50%;width:16px;height:16px;background:var(--bub);border-left:3px solid var(--ink);border-bottom:3px solid var(--ink);transform:translateY(-50%) rotate(45deg)}
.welcome .hi{font-size:20px;font-weight:700;margin-bottom:2px}
.ph{display:flex;align-items:center;gap:12px;margin:4px 0 14px}
.ph h2{margin:0;padding:0;font-size:28px}
.empty{display:flex;flex-direction:column;align-items:center;gap:4px;padding:10px 0 4px;color:var(--mut);font-weight:700;text-align:center}
.toast{display:flex;align-items:center;gap:12px;padding:6px 18px 6px 10px;border:3px solid var(--ink);border-radius:18px;box-shadow:4px 4px 0 var(--shc);font-weight:700;margin-bottom:16px;color:var(--tx);animation:pop .35s ease-out}
.toast.ok{background:var(--mint)}.toast.err{background:var(--badbg)}
.toast svg{flex:none}
@keyframes pop{0%{transform:scale(.9);opacity:0}100%{transform:scale(1);opacity:1}}
@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}
.wig{animation:bob 2.6s ease-in-out infinite}
@media(prefers-reduced-motion:reduce){.wig,.toast{animation:none}}
@media(max-width:700px){.stats{grid-template-columns:1fr}.hero .mascot{display:none}.hero .nm{padding-right:0}.welcome{flex-direction:column;text-align:center}.bubble:before{display:none}}
</style>"""
st.markdown(CSS_APP, unsafe_allow_html=True)

S = st.session_state
STAT = r'''classDiagram
  class Pengguna {
    +nama: str
    +email: str
    +jurusan: str
    +tambahDompet(dompet)
    +totalSaldo() float
  }
  class Dompet {
    -nama: str
    -jenis: str
    -saldo: float
    +tambahSaldo(n)
    +kurangiSaldo(n)
  }
  class Transaksi {
    <<abstract>>
    +id: int
    +tanggal: date
    +nominal: float
    +deskripsi: str
    +terapkan()*
  }
  class Pemasukan {
    +terapkan()
  }
  class Pengeluaran {
    +terapkan()
  }
  class Setoran {
    +terapkan()
  }
  class Kategori {
    -nama: str
    -jenis: str
  }
  class Anggaran {
    +batas: float
    +hitungTerpakai()
    +persentase()
    +melebihi()
  }
  class TargetKeuangan {
    <<abstract>>
    +nama: str
    +kategori: str
    +target: float
    +terkumpul: float
    +tenggat: date
    +setor(nominal)
    +progres()
    +sisa()
    +jenis()*
  }
  class TargetTabungan {
    +jenis()
  }
  class TargetInvestasi {
    +estimasiReturn: float
    +jenis()
    +proyeksiNilai()
  }
  class PengelolaKeuangan {
    +catatTransaksi()
    +setorTabungan()
    +tambahTarget()
    +tambahKategori()
    +ringkasan()
    +peringatan()
    +daftarObjek()
  }
  Transaksi <|-- Pemasukan
  Transaksi <|-- Pengeluaran
  Transaksi <|-- Setoran
  Pengguna "1" --> "*" Dompet
  Dompet "1" --> "*" Transaksi
  Kategori "1" --> "*" Transaksi
  Kategori "1" --> "0..1" Anggaran
  Pengguna "1" --> "*" TargetKeuangan
  TargetKeuangan <|-- TargetTabungan
  TargetKeuangan <|-- TargetInvestasi
  PengelolaKeuangan o-- Dompet
  PengelolaKeuangan o-- Transaksi
  PengelolaKeuangan o-- Anggaran
  PengelolaKeuangan o-- TargetKeuangan'''
PALET = ["#4FB286", "#F5A64A", "#F2D27A", "#E5806B", "#9CC7E8", "#B9A2E0"]
CH_INK = "#8A7458"  # garis tepi grafik, terbaca di latar terang maupun gelap
HALAMAN = ["Dashboard", "Transaksi", "Anggaran", "Target", "Diagram Class"]
KAT = {"Tabungan": ["Dana Darurat", "Liburan", "Pendidikan", "Gadget / Laptop", "Kendaraan",
                    "Rumah / Properti", "Pernikahan", "Lainnya"],
       "Investasi": ["Reksa Dana", "Saham", "Emas", "Obligasi / SBN", "Deposito", "Crypto"]}


# ---------- maskot kucing (SVG kawaii, garis tebal cokelat tua) ----------
INK = "#3b2a1f"
KUCING = {
    "oranye": {"c": "#F5A64A", "b": "#FFE2B8", "p": "#F6B7A8", "s": "#C97A1E"},
    "krem": {"c": "#FFF0D6", "b": "#FFFFFF", "p": "#F6B7A8", "s": None},
    "abu": {"c": "#B7BDC4", "b": "#E8EBEE", "p": "#F0B6B6", "s": "#868D95"},
    "putih": {"c": "#FFFFFF", "b": "#FFF6EA", "p": "#F6B7A8", "s": None},
}


def _bintang(cx, cy, r):
    k = r * 0.32
    t = [(cx, cy - r), (cx + k, cy - k), (cx + r, cy), (cx + k, cy + k),
         (cx, cy + r), (cx - k, cy + k), (cx - r, cy), (cx - k, cy - k)]
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in t) + " Z"


def kucing(pose="senang", warna="oranye", ukuran=80):
    """Maskot kucing kawaii. pose: senang, kedip, ngantuk, kaget, sedih, koin, bintang."""
    k = KUCING.get(warna, KUCING["oranye"])
    L = f'stroke="{INK}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"'
    T = f'fill="none" stroke="{INK}" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"'
    ekor = "M92 100 Q118 100 108 72"
    p = [
        f'<path d="{ekor}" fill="none" stroke="{INK}" stroke-width="13" stroke-linecap="round"/>',
        f'<path d="{ekor}" fill="none" stroke="{k["c"]}" stroke-width="6" stroke-linecap="round"/>',
        f'<ellipse cx="60" cy="96" rx="30" ry="20" fill="{k["c"]}" {L}/>',
        f'<ellipse cx="60" cy="102" rx="15" ry="11" fill="{k["b"]}"/>',
        f'<path d="M22 46 L24 12 L52 28 Z" fill="{k["c"]}" {L}/>',
        f'<path d="M98 46 L96 12 L68 28 Z" fill="{k["c"]}" {L}/>',
        f'<path d="M29 37 L30 21 L44 29 Z" fill="{k["p"]}"/>',
        f'<path d="M91 37 L90 21 L76 29 Z" fill="{k["p"]}"/>',
        f'<ellipse cx="60" cy="58" rx="42" ry="35" fill="{k["c"]}" {L}/>',
        f'<ellipse cx="45" cy="111" rx="10" ry="7" fill="{k["b"]}" {L}/>',
        f'<ellipse cx="75" cy="111" rx="10" ry="7" fill="{k["b"]}" {L}/>',
    ]
    if k["s"]:
        p.append(f'<path d="M54 27 L54 36 M60 25 L60 35 M66 27 L66 36" fill="none" stroke="{k["s"]}" '
                 'stroke-width="3.5" stroke-linecap="round"/>')
    p.append('<ellipse cx="34" cy="68" rx="7" ry="4.5" fill="#FF9E9E" opacity=".55"/>'
             '<ellipse cx="86" cy="68" rx="7" ry="4.5" fill="#FF9E9E" opacity=".55"/>')
    p.append(f'<path d="M20 62 L8 59 M20 69 L8 71 M100 62 L112 59 M100 69 L112 71" {T} stroke-width="2.5"/>')
    mata_senang = f'<path d="M39 59 Q45 49 51 59" {T}/><path d="M69 59 Q75 49 81 59" {T}/>'
    mulut_w = f'<path d="M52 70 Q56 76 60 70 Q64 76 68 70" {T} stroke-width="3"/>'
    hidung = f'<ellipse cx="60" cy="65" rx="3.5" ry="2.6" fill="#E88A8A" stroke="{INK}" stroke-width="2.5"/>'

    def bulat(x):
        return (f'<circle cx="{x}" cy="58" r="5" fill="{INK}"/>'
                f'<circle cx="{x + 1.8}" cy="56" r="1.7" fill="#fff"/>')

    if pose == "kedip":
        wajah = f'<path d="M39 59 Q45 49 51 59" {T}/>' + bulat(75) + mulut_w
    elif pose == "ngantuk":
        wajah = (f'<path d="M39 56 Q45 63 51 56" {T}/><path d="M69 56 Q75 63 81 56" {T}/>'
                 f'<path d="M55 71 Q60 75 65 71" {T} stroke-width="3"/>'
                 f'<text x="101" y="30" font-family="Fredoka,sans-serif" font-weight="700" font-size="17" fill="{INK}">z</text>'
                 f'<text x="109" y="15" font-family="Fredoka,sans-serif" font-weight="700" font-size="11" fill="{INK}">z</text>')
    elif pose == "kaget":
        wajah = (f'<circle cx="45" cy="58" r="7" fill="#fff" stroke="{INK}" stroke-width="3"/>'
                 f'<circle cx="75" cy="58" r="7" fill="#fff" stroke="{INK}" stroke-width="3"/>'
                 f'<circle cx="45" cy="58" r="3" fill="{INK}"/><circle cx="75" cy="58" r="3" fill="{INK}"/>'
                 f'<ellipse cx="60" cy="74" rx="4" ry="5" fill="#7a3b2e" stroke="{INK}" stroke-width="3"/>'
                 f'<path d="M108 40 Q114 49 108 54 Q102 49 108 40 Z" fill="#BFE6FF" stroke="{INK}" stroke-width="2.5" '
                 'stroke-linejoin="round"/>')
    elif pose == "sedih":
        wajah = (bulat(46) + bulat(74) + f'<path d="M38 48 L52 53 M82 48 L68 53" {T} stroke-width="3"/>'
                 f'<path d="M52 76 Q60 68 68 76" {T} stroke-width="3"/>'
                 f'<path d="M43 64 Q48 73 43 77 Q38 73 43 64 Z" fill="#BFE6FF" stroke="{INK}" stroke-width="2.5" '
                 'stroke-linejoin="round"/>')
    else:
        wajah = mata_senang + mulut_w
    p.append(wajah)
    p.append(hidung)
    if pose == "koin":
        p.append(f'<circle cx="94" cy="100" r="14" fill="#FFD25E" stroke="{INK}" stroke-width="3.5"/>'
                 f'<text x="94" y="105" text-anchor="middle" font-family="Fredoka,sans-serif" font-weight="700" '
                 f'font-size="12" fill="{INK}">Rp</text>')
    if pose == "bintang":
        for cx, cy, r in ((106, 22, 10), (12, 34, 7)):
            p.append(f'<path d="{_bintang(cx, cy, r)}" fill="#FFD25E" stroke="{INK}" stroke-width="2.5" '
                     'stroke-linejoin="round"/>')
    return (f'<svg class="kc" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="{ukuran}" '
            f'height="{ukuran}" role="img" aria-label="kucing">{"".join(p)}</svg>')


LOGO = kucing("senang", "oranye", 46)


def kosong(teks, pose="ngantuk", warna="krem"):
    return f'<div class="empty">{kucing(pose, warna, 92)}<div>{esc(teks)}</div></div>'


def judul(teks, pose="senang", warna="oranye"):
    return f'<div class="ph">{kucing(pose, warna, 64)}<h2>{esc(teks)}</h2></div>'


def toast(jenis, teks):
    ok = jenis != "error"
    pose, warna = ("bintang", "oranye") if ok else ("sedih", "abu")
    return f'<div class="toast {"ok" if ok else "err"}">{kucing(pose, warna, 52)}<div>{esc(teks)}</div></div>'


def banner(d):
    if any("terlampaui" in x for x in d["peringatan"]):
        pose, warna, msg = "kaget", "oranye", "Waduh, ada anggaran yang terlampaui. Yuk cek lagi pengeluaranmu!"
    elif d["peringatan"]:
        pose, warna, msg = "kedip", "krem", "Ada anggaran yang hampir habis. Pelan-pelan ya!"
    elif not d["transaksi"]:
        pose, warna, msg = "senang", "krem", "Belum ada transaksi. Yuk catat yang pertama!"
    else:
        pose, warna, msg = "koin", "oranye", f"Total saldomu {rp(d['total_saldo'])}. Terus semangat menabung!"
    return (f'<div class="welcome"><div class="wig">{kucing(pose, warna, 104)}</div><div class="bubble">'
            f'<div class="hi">Selamat datang kembali!</div><div>{esc(msg)}</div></div></div>')


# ---------- helper angka (titik ribuan) ----------
def fmt(n):
    return f"{int(round(n)):,}".replace(",", ".")


def rp(n):
    return "Rp" + fmt(n)


def angka(s):
    digit = "".join(c for c in str(s) if c.isdigit())
    return int(digit) if digit else 0


def _titik(key):
    n = angka(S[key])
    S[key] = fmt(n) if n else ""


def uang(label, key, awal=0):
    """Input nominal: titik ribuan muncul otomatis setelah Enter / pindah kolom."""
    if key not in S:
        S[key] = fmt(awal) if awal else ""
    st.text_input(label, key=key, on_change=_titik, args=(key,), placeholder="0")


def jalankan(fn, sukses, *args):
    try:
        fn(*args)
        S.pesan = ("ok", sukses)
    except (ValueError, KeyError, IndexError, StopIteration, TypeError) as e:
        S.pesan = ("error", str(e) or "Data tidak valid")


def tampil_pesan():
    if "pesan" in S:
        jenis, teks = S.pop("pesan")
        st.markdown(toast(jenis, teks), unsafe_allow_html=True)


# ---------- helper HTML (kartu kawaii) ----------
import html as _html


def esc(x):
    return _html.escape(str(x))


def kartu(judul, isi):
    return f'<div class="card"><h3>{judul}</h3>{isi}</div>'


def html_hero(d):
    net = d["pemasukan"] - d["pengeluaran"]
    naik = net >= 0
    return (f'<div class="card hero"><div class="mascot wig">{kucing("koin", "oranye", 88)}</div>'
            '<div class="nm"><div class="mut">Total Saldo</div><div>'
            f'<span class="big">{rp(d["total_saldo"])}</span>'
            f'<span class="chip {"up" if naik else "dn"}">{"▲ +" if naik else "▼ -"}{rp(abs(net))}</span></div></div>'
            '<div class="stats">'
            f'<div><div class="mut">Pemasukan</div><b class="up">{rp(d["pemasukan"])}</b></div>'
            f'<div><div class="mut">Pengeluaran</div><b class="dn">{rp(d["pengeluaran"])}</b></div>'
            f'<div><div class="mut">Di Target</div><b>{rp(d["di_target"])}</b></div>'
            '</div></div>')


def html_dompet(d):
    return "".join(f'<div class="li"><div class="ic">{esc(x["nama"][:1])}</div><div class="m"><b>{esc(x["nama"])}</b>'
                   f'<div class="mut">{esc(x["jenis"])}</div></div><div class="r">{rp(x["saldo"])}</div></div>'
                   for x in d["dompet"])


def html_anggaran(d):
    if not d["anggaran"]:
        return kosong("Belum ada anggaran.", "ngantuk", "krem")
    baris = ""
    for x in d["anggaran"]:
        warna = "var(--r)" if x["persen"] > 100 else "var(--y)" if x["persen"] >= 80 else "var(--g)"
        baris += (f'<div class="li"><div class="m"><b>{esc(x["kategori"])}</b>'
                  f'<div class="mut">{rp(x["terpakai"])} dari {rp(x["batas"])}</div>'
                  f'<div class="bar"><i style="width:{min(x["persen"], 100)}%;background:{warna}"></i></div></div>'
                  f'<div class="r" style="color:{warna}">{x["persen"]}%</div></div>')
    return baris


def html_target(d):
    if not d["target"]:
        return kosong("Belum ada target. Tambahkan di halaman Target.", "kedip", "putih")
    baris = ""
    for t in d["target"]:
        proyeksi = (f'<div class="mut">Estimasi {t["return"]}%/tahun, proyeksi nilai saat tenggat {rp(t["proyeksi"])}</div>'
                    if t["proyeksi"] is not None else "")
        baris += ('<div style="margin-bottom:14px"><div style="display:flex;justify-content:space-between;align-items:center">'
                  f'<div><b>{esc(t["nama"])}</b><span class="chip" style="background:var(--c2);color:var(--mut)">'
                  f'{esc(t["jenis"])} · {esc(t["kategori"])}</span></div><b class="up">{t["progres"]}%</b></div>'
                  f'<div class="bar"><i style="width:{t["progres"]}%;background:var(--g)"></i></div>'
                  f'<div class="mut" style="margin-top:6px">{rp(t["terkumpul"])} dari {rp(t["target"])} | tenggat {esc(t["tenggat"])}</div>'
                  f'{proyeksi}</div>')
    return baris


def html_tabel(sis, n=None, jenis=None, dompet=None):
    baris = [t.to_dict() for t in reversed(sis.transaksi)]
    baris = [t for t in baris if (jenis is None or t["jenis"] == jenis)
             and (dompet is None or t["dompet"] == dompet)][:n]
    if not baris:
        return kosong("Belum ada transaksi.", "ngantuk", "abu")
    isi = ""
    for t in baris:
        kelas = {"pemasukan": "up", "setoran": "ys"}.get(t["jenis"], "dn")
        tanda = "+" if t["jenis"] == "pemasukan" else "-"
        isi += (f'<tr><td>{t["tanggal"]}</td><td>{esc(t["deskripsi"])}</td><td>{esc(t["kategori"])}</td>'
                f'<td>{esc(t["dompet"])}</td><td class="{kelas}" style="text-align:right;font-weight:600">'
                f'{tanda}{rp(t["nominal"])}</td></tr>')
    return ('<table><thead><tr><th>Tanggal</th><th>Deskripsi</th><th>Kategori</th><th>Dompet</th>'
            '<th style="text-align:right">Nominal</th></tr></thead><tbody>' + isi + '</tbody></table>')


# ---------- form target (dipakai di pendaftaran & dashboard) ----------
def form_target(p):
    jenis = st.selectbox("Jenis target", list(KAT), key=f"{p}_tg_jenis")
    st.selectbox("Kategori", KAT[jenis], key=f"{p}_tg_kat_{jenis}")
    st.text_input("Nama target", key=f"{p}_tg_nama", placeholder="cth: Laptop baru, Beli emas")
    uang("Nominal target (Rp)", f"{p}_tg_nominal")
    st.date_input("Tenggat", value=date.today() + timedelta(days=365), key=f"{p}_tg_tenggat")
    if jenis == "Investasi":
        st.number_input("Estimasi imbal hasil (% per tahun)", 0.0, 100.0, 8.0, 0.5, key=f"{p}_tg_ret")


def baca_target(p):
    jenis = S[f"{p}_tg_jenis"]
    return {"jenis": jenis, "kategori": S[f"{p}_tg_kat_{jenis}"], "nama": S[f"{p}_tg_nama"],
            "nominal": angka(S[f"{p}_tg_nominal"]), "tenggat": str(S[f"{p}_tg_tenggat"]),
            "return": S.get(f"{p}_tg_ret", 0) if jenis == "Investasi" else 0}


# ---------- diagram ----------
def diagram_dinamis(objek):
    bersih = lambda s: re.sub(r"[^\w .@-]", "", str(s))[:28]
    kel = {}
    for o in objek:
        kel.setdefault(o["class"], o)
    m = "classDiagram\n"
    for c, o in kel.items():
        m += f"class {c} {{\n"
        tanda = "-" if c in ("Dompet", "Kategori") else "+"  # - private, + publik
        m += "".join(f"{tanda}{k}\n" for k in o["atribut"]) + "".join(f"+{f}\n" for f in o["method"]) + "}\n"
    for i, o in enumerate(objek):
        m += f'class o{i}["{bersih(o["objek"])} : {o["class"]}"] {{\n<<objek>>\n'
        for k, v in o["atribut"].items():
            m += f"{k} = {bersih(v) or '-'}\n"
        m += f"}}\no{i} ..> {o['class']} : instance\n"
    return m


def gambar(teks, tinggi):
    muat = kucing("ngantuk", "krem", 84)
    warna = {
        "terang": "--lat:#FFFFFF;--gar:#3b2a1f;--tek:#1f3a2b;--mut:#6b7d6f",
        "gelap": "--lat:#1A2A21;--gar:#EADFC2;--tek:#EAF3EC;--mut:#9DB3A4",
    }
    tv = {
        "terang": {"primaryColor": "#D9F0DF", "primaryBorderColor": "#3b2a1f", "primaryTextColor": "#1f3a2b",
                   "secondaryColor": "#FFF0D6", "tertiaryColor": "#FAF9F3", "lineColor": "#245C43",
                   "textColor": "#1f3a2b", "fontFamily": "Nunito, sans-serif"},
        "gelap": {"darkMode": True, "primaryColor": "#1F3A2C", "primaryBorderColor": "#EADFC2",
                  "primaryTextColor": "#EAF3EC", "secondaryColor": "#2D2A1E", "tertiaryColor": "#0F1A14",
                  "lineColor": "#6FD0A0", "textColor": "#EAF3EC", "fontFamily": "Nunito, sans-serif"},
    }
    stiker = ("html.gelap #g svg.kc{filter:drop-shadow(2px 0 0 #F0E6CC) drop-shadow(-2px 0 0 #F0E6CC) "
              "drop-shadow(0 2px 0 #F0E6CC) drop-shadow(0 -2px 0 #F0E6CC)}")
    html = f"""<style>@import url('https://fonts.googleapis.com/css2?family=Nunito:wght@500;700&family=Fredoka:wght@600&display=swap');
html{{{warna["terang"]}}}html.gelap{{{warna["gelap"]}}}
body{{margin:0}}#w{{background:var(--lat);border:3px solid var(--gar);padding:14px;border-radius:22px;overflow:auto;
color:var(--tek);font-family:'Nunito',sans-serif}}#g svg{{max-width:100%;height:auto}}
.ld{{display:flex;flex-direction:column;align-items:center;gap:6px;padding:24px;font-weight:700;color:var(--mut)}}{stiker}</style>
<div id="w"><div id="g"><div class="ld">{muat}<div>Memuat diagram...</div></div></div></div>
<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>
const TV = {json.dumps(tv)};
function temaAktif() {{
  let skema = '';
  try {{ skema = parent.getComputedStyle(parent.document.querySelector('.stApp')).colorScheme; }} catch (e) {{}}
  if (skema !== 'dark' && skema !== 'light') skema = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  return skema === 'dark' ? 'gelap' : 'terang';
}}
let tema = '', sibuk = false, coba = 0, nomor = 0;
async function gambar() {{
  const baru = temaAktif();
  document.documentElement.className = baru;
  if (sibuk || baru === tema || coba >= 4 || document.documentElement.clientWidth < 100) return;
  sibuk = true;
  const id = 'svgdiagram' + (++nomor);
  try {{
    mermaid.initialize({{startOnLoad:false, theme:'base', suppressErrorRendering:true, themeVariables:TV[baru]}});
    const r = await mermaid.render(id, {json.dumps(teks)});
    document.getElementById('g').innerHTML = r.svg;
    tema = baru; coba = 0;
  }} catch (e) {{
    const sisa = document.getElementById('d' + id); if (sisa) sisa.remove();
    if (++coba >= 4) document.getElementById('g').textContent = 'Diagram gagal dibuat: ' + e.message;
  }}
  sibuk = false;
}}
window.addEventListener('load', gambar);
window.addEventListener('resize', gambar);
setInterval(gambar, 500);
</script>"""
    if hasattr(st, "iframe"):  # Streamlit terbaru
        st.iframe(html, height=tinggi)
    else:  # Streamlit lama
        import streamlit.components.v1 as components
        components.html(html, height=tinggi, scrolling=True)


# ---------- aksi (callback tombol) ----------
def aksi_daftar():
    def kerja():
        if not S.r_nama.strip():
            raise ValueError("Nama wajib diisi")
        ang = []
        for _, r in S["_ang"].iterrows():
            nama = r["Kategori"]
            if pd.notna(nama) and str(nama).strip():
                batas = r["Batas per bulan (Rp)"]
                ang.append({"kategori": str(nama), "batas": float(batas) if pd.notna(batas) else 0})
        S.sistem = buat_sistem({
            "nama": S.r_nama, "email": S.r_email, "jurusan": S.r_jurusan,
            "tunai": angka(S.r_tunai), "bank": angka(S.r_bank), "ewallet": angka(S.r_ewallet),
            "anggaran": ang, "target": baca_target("r")})
    jalankan(kerja, "Berhasil masuk")


def keluar():
    for k in list(S.keys()):
        del S[k]


def aksi_catat():
    def kerja():
        S.sistem.catat_transaksi(S.t_kat, S.t_dompet, angka(S.t_nominal), S.t_desk.strip() or "-")
        S.t_nominal, S.t_desk = "", ""
    jalankan(kerja, "Transaksi tersimpan")


def aksi_kategori():
    def kerja():
        S.sistem.tambah_kategori(S.k_nama, S.k_jenis, angka(S.k_batas))
        S.k_nama, S.k_batas = "", ""
    jalankan(kerja, "Kategori disimpan")


def aksi_target():
    t = baca_target("g")

    def kerja():
        S.sistem.tambah_target(t["jenis"], t["nama"], t["kategori"], t["nominal"], t["tenggat"], t["return"])
        S.g_tg_nama, S.g_tg_nominal = "", ""
    jalankan(kerja, "Target ditambahkan")


def aksi_hapus_ang():
    jalankan(S.sistem.hapus_anggaran, "Anggaran dihapus", S.h_ang)
    S.h_ang = 0


def aksi_hapus_tgt():
    jalankan(S.sistem.hapus_target, "Target dihapus", S.h_tgt)
    S.h_tgt, S.s_target = 0, 0


def aksi_pulihkan():
    def kerja():
        berkas = S.get("r_file")
        if berkas is None:
            raise ValueError("Pilih file cadangan (.json) terlebih dahulu")
        S.sistem = PengelolaKeuangan.dari_dict(json.loads(berkas.getvalue().decode("utf-8")))
    jalankan(kerja, "Data berhasil dipulihkan")


def aksi_setor():
    def kerja():
        S.sistem.setor_tabungan(S.s_target, S.s_dompet, angka(S.s_nominal))
        S.s_nominal = ""
    jalankan(kerja, "Setoran berhasil")


# ---------- halaman pendaftaran ----------
def halaman_daftar():
    st.markdown(f'<div class="top"><div class="brand">{LOGO}DompetKu</div></div>', unsafe_allow_html=True)
    st.markdown(judul("Selamat datang!", "senang", "oranye"), unsafe_allow_html=True)
    st.caption("Isi data berikut untuk membuat dashboard keuanganmu. Data ini menjadi objek di dalam sistem.")
    tampil_pesan()
    with st.expander("Punya file cadangan? Pulihkan data"):
        st.caption("Opsional. Pakai file dari tombol Unduh cadangan (.json), bukan CSV. "
                   "Kalau belum punya, lewati saja dan isi data di bawah.")
        st.file_uploader("File cadangan (.json)", type="json", key="r_file")
        st.button("Pulihkan data", on_click=aksi_pulihkan)
    st.subheader("Data diri")
    c = st.columns(3)
    c[0].text_input("Nama lengkap", key="r_nama")
    c[1].text_input("Email", key="r_email")
    c[2].text_input("Jurusan", key="r_jurusan")
    st.subheader("Saldo awal dompet")
    c = st.columns(3)
    with c[0]:
        uang("Tunai (Rp)", "r_tunai")
    with c[1]:
        uang("Rekening Bank (Rp)", "r_bank")
    with c[2]:
        uang("E-Wallet (Rp)", "r_ewallet")
    st.subheader("Anggaran bulanan (bebas pilih kategori)")
    st.caption("Klik baris kosong paling bawah untuk menambah kategori, pilih baris lalu tekan Delete untuk menghapus.")
    awal = pd.DataFrame({"Kategori": ["Makan", "Transport", "Hiburan", "Kuliah"],
                         "Batas per bulan (Rp)": [600000, 200000, 150000, 300000]})
    S["_ang"] = st.data_editor(awal, num_rows="dynamic", hide_index=True, key="r_ang", column_config={
        "Batas per bulan (Rp)": st.column_config.NumberColumn(min_value=0, step=10000, format="localized")})
    st.subheader("Target keuangan (opsional)")
    form_target("r")
    st.button("Masuk ke Dashboard", type="primary", on_click=aksi_daftar)


# ---------- halaman dashboard ----------
def daftar_target(d):
    st.markdown(html_target(d), unsafe_allow_html=True)


def halaman_dashboard():
    sis = S.sistem
    d = sis.ringkasan()
    nama_dompet = {x["id"]: x["nama"] for x in d["dompet"]}
    h1, h2, h3 = st.columns([7, 2, 1])
    h1.markdown(f'<div class="top"><div class="brand">{LOGO}DompetKu</div><div class="me">Halo, {esc(d["pengguna"])}'
                f'<div class="av">{kucing("senang", "oranye", 50)}</div></div></div>', unsafe_allow_html=True)
    h2.download_button("Unduh cadangan", json.dumps(sis.ke_dict(), indent=2, ensure_ascii=False),
                       "dompetku_cadangan.json", "application/json",
                       help="Simpan file .json ini. Hanya file ini yang bisa dipulihkan lewat halaman pendaftaran.")
    h3.button("Ganti", on_click=keluar)
    if S.get("menu") not in HALAMAN:
        S["menu"] = HALAMAN[0]
    pilih = st.segmented_control("Menu", HALAMAN, key="menu", label_visibility="collapsed") or HALAMAN[0]
    tampil_pesan()

    if pilih == HALAMAN[0]:
        st.markdown(banner(d), unsafe_allow_html=True)
        for p in d["peringatan"]:
            bad = "terlampaui" in p
            st.markdown(f'<div class="al {"bad" if bad else ""}">{kucing("kaget" if bad else "kedip", "oranye", 40)}'
                        f'<span>{esc(p)}</span></div>', unsafe_allow_html=True)
        kiri, kanan = st.columns([3, 2])
        with kiri:
            st.markdown(html_hero(d), unsafe_allow_html=True)
            with st.container(border=True, key="kotak1"):
                st.markdown("**Pengeluaran per Kategori**")
                if d["per_kategori"]:
                    df = pd.DataFrame({"Kategori": list(d["per_kategori"]), "Jumlah": list(d["per_kategori"].values())})
                    st.altair_chart(alt.Chart(df).mark_arc(innerRadius=70, stroke=CH_INK, strokeWidth=2.5).encode(
                        theta="Jumlah:Q",
                        color=alt.Color("Kategori:N", scale=alt.Scale(range=PALET)),
                        tooltip=["Kategori", "Jumlah"]).configure_legend(labelFontSize=14, titleFontSize=13, symbolSize=220, symbolStrokeWidth=2, symbolStrokeColor=CH_INK, padding=6).configure_view(stroke=None).properties(background="transparent"), theme="streamlit")
                else:
                    st.markdown(kosong("Belum ada pengeluaran.", "ngantuk", "oranye"), unsafe_allow_html=True)
            st.markdown(kartu("Transaksi Terbaru", html_tabel(sis, 10)), unsafe_allow_html=True)
        with kanan:
            st.markdown(kartu("Dompet", html_dompet(d)), unsafe_allow_html=True)
            st.markdown(kartu("Anggaran Bulanan", html_anggaran(d)), unsafe_allow_html=True)
            st.markdown(kartu("Target Keuangan", html_target(d)), unsafe_allow_html=True)

    elif pilih == HALAMAN[1]:
        st.markdown(judul("Catat Transaksi", "kedip", "krem"), unsafe_allow_html=True)
        c = st.columns(2)
        c[0].selectbox("Kategori", [k["nama"] for k in d["kategori"]], key="t_kat",
                       format_func=lambda n: f"{n} ({sis.kategori[n].jenis})")
        c[1].selectbox("Dompet", list(nama_dompet), key="t_dompet", format_func=nama_dompet.get)
        c = st.columns(2)
        with c[0]:
            uang("Nominal (Rp)", "t_nominal")
        c[1].text_input("Deskripsi", key="t_desk")
        st.button("Simpan Transaksi", type="primary", on_click=aksi_catat)
        f1, f2 = st.columns(2)
        f1.selectbox("Tampilkan", ["Semua", "Pemasukan", "Pengeluaran", "Setoran"], key="f_jenis")
        f2.selectbox("Dompet", ["Semua"] + list(nama_dompet.values()), key="f_dompet")
        jenis = None if S.f_jenis == "Semua" else S.f_jenis.lower()
        dompet = None if S.f_dompet == "Semua" else S.f_dompet
        st.markdown(kartu("Riwayat Transaksi", html_tabel(sis, None, jenis, dompet)), unsafe_allow_html=True)
        csv = pd.DataFrame([t.to_dict() for t in sis.transaksi]).to_csv(index=False).encode("utf-8")
        st.download_button("Unduh CSV (untuk Excel)", csv, "transaksi_dompetku.csv", "text/csv",
                           help="Hanya riwayat transaksi untuk dibuka di Excel. Bukan file cadangan.")

    elif pilih == HALAMAN[2]:
        st.markdown(judul("Anggaran", "senang", "abu"), unsafe_allow_html=True)
        kiri, kanan = st.columns([2, 3])
        with kiri:
            with st.container(border=True, key="kotak2"):
                st.markdown("**Tambah kategori / anggaran**")
                st.text_input("Nama kategori", key="k_nama", placeholder="cth: Kos, Ngopi, Gaji")
                st.selectbox("Jenis", ["pengeluaran", "pemasukan"], key="k_jenis")
                uang("Batas bulanan (Rp, opsional, hanya pengeluaran)", "k_batas")
                st.button("Simpan Kategori", type="primary", on_click=aksi_kategori)
        with kanan:
            st.markdown(kartu("Anggaran Bulanan", html_anggaran(d)), unsafe_allow_html=True)
            if d["anggaran"]:
                with st.expander("Hapus anggaran"):
                    st.selectbox("Pilih anggaran", list(range(len(d["anggaran"]))), key="h_ang",
                                 format_func=lambda i: d["anggaran"][i]["kategori"])
                    st.button("Hapus", on_click=aksi_hapus_ang)
    elif pilih == HALAMAN[3]:
        st.markdown(judul("Target Keuangan", "koin", "putih"), unsafe_allow_html=True)
        kiri, kanan = st.columns([3, 2])
        with kiri:
            st.markdown(kartu("Target Saya", html_target(d)), unsafe_allow_html=True)
            if d["target"]:
                with st.container(border=True, key="kotak3"):
                    st.markdown("**Setor ke target**")
                    st.selectbox("Target", list(range(len(d["target"]))), key="s_target",
                                 format_func=lambda i: d["target"][i]["nama"])
                    st.selectbox("Dari dompet", list(nama_dompet), key="s_dompet", format_func=nama_dompet.get)
                    uang("Nominal setoran (Rp)", "s_nominal")
                    st.button("Setor", type="primary", on_click=aksi_setor)
                with st.expander("Hapus target"):
                    st.selectbox("Pilih target", list(range(len(d["target"]))), key="h_tgt",
                                 format_func=lambda i: d["target"][i]["nama"])
                    st.button("Hapus target", on_click=aksi_hapus_tgt)
        with kanan:
            with st.container(border=True, key="kotak4"):
                st.markdown("**Tambah target baru**")
                form_target("g")
                st.button("Simpan Target", type="primary", on_click=aksi_target)
    else:
        st.subheader("Class Diagram (rancangan umum)")
        gambar(STAT, 760)
        st.subheader("Diagram Class + Objek (sesuai data yang kamu input)")
        st.caption("Kotak class berisi atribut (+ publik, - private) dan method (+). Kotak objek berisi nilai atribut dari inputmu, "
                   "dan panah putus-putus menunjukkan objek dibuat dari class mana.")
        gambar(diagram_dinamis(d["objek"]), 900)
        st.subheader("Tabel Objek, Class, Atribut, dan Method")
        st.dataframe(pd.DataFrame([{"Objek": o["objek"], "Class": o["class"],
                                    "Atribut = Nilai": "; ".join(f"{k} = {v}" for k, v in o["atribut"].items()),
                                    "Method": ", ".join(o["method"])} for o in d["objek"]]), hide_index=True)


if "sistem" in S:
    halaman_dashboard()
else:
    halaman_daftar()
