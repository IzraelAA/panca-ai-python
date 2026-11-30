# Rencana Refaktor Penjadwal Tugas

**Tujuan** Membangun simulasi modular yang dapat dikonfigurasi untuk menjadwalkan beberapa tugas per pengguna, menerapkan kuota, dan mencatat eksekusi.

**Arsitektur** Fungsi utama mengubah kamus konfigurasi menjadi objek tugas. Penjadwal memilih tugas yang dijadwalkan pada menit saat ini, memeriksa kuota melalui pengelola pengguna, lalu menyerahkan tugas kepada eksekutor yang diberikan saat inisialisasi.

**Teknologi** Python 3.9 dan pustaka standarnya, termasuk `dataclasses`, `datetime`, `logging`, dan `unittest`.

**Acuan** Persyaratan refaktor dan perilaku [skrip yang ada](../../../import%20datetime.py).

## Perilaku awal dan keputusan desain

- Pertahankan perintah `python3 "import datetime.py"`. Skrip memeriksa waktu lokal sekali dan memproses tugas yang jadwal `HH:MM`-nya cocok dengan menit tersebut.
- Satu pengguna dapat memiliki beberapa tugas yang dijadwalkan pada menit yang sama. Jalankan tugas tersebut satu per satu sesuai urutan konfigurasi. Eksekusi paralel bersifat opsional.
- Simpan pemakaian kuota di memori selama objek `UserManager` digunakan. Kurangi kuota satu unit setiap kali tugas berhasil. Setiap pemanggilan `run()` pada skrip demo memulai simulasi baru. Jika `Scheduler.run_due()` dipanggil kembali pada objek yang sama, penjadwal memeriksa ulang tugas yang cocok dengan waktu dan menggunakan sisa kuota dari pemanggilan sebelumnya.
- Eksekutor bawaan menyimulasikan aksi melalui pesan log. Nilai `target` diperlakukan sebagai data, termasuk untuk aksi `delete`.

## Struktur berkas

| Lokasi | Tanggung jawab |
| --- | --- |
| `task_scheduler/__init__.py` | Penanda paket Python |
| `task_scheduler/models.py` | Data tugas dan konversi dari kamus konfigurasi |
| `task_scheduler/users.py` | Kuota dan jumlah eksekusi per pengguna |
| `task_scheduler/executor.py` | Simulasi bawaan, dukungan fungsi penangan, dan log eksekusi |
| `task_scheduler/scheduler.py` | Pencocokan jadwal, pemeriksaan kuota, dan penerusan tugas ke eksekutor |
| `task_scheduler/strategies.py` | Strategi aksi dan pemilih strategi (opsional 1) |
| `task_scheduler/async_executor.py` | Eksekutor asinkron dengan fungsi penangan yang ditunggu (opsional 2) |
| `task_scheduler/async_scheduler.py` | Penjadwal asinkron dengan pencadangan kuota per pengguna (opsional 2) |
| `import datetime.py` | Contoh konfigurasi dan cara menjalankan skrip dari terminal |
| `tests/` | Pengujian unit dan pengujian fungsi utama skrip |

## 1. Definisikan model tugas

- [x] Di `tests/test_models.py`, uji data valid `{"user": "alice", "time": "12:00", "action": "sync", "target": "/data/x"}`. Pastikan waktu jadwal menjadi `time(12, 0)` dan nilai lain tetap sama. Pastikan `target` yang hilang, `user` yang kosong, dan waktu seperti `9:00` atau `24:00` masing-masing memicu `ValueError`.
- [x] Tambahkan berkas penanda paket. Di `task_scheduler/models.py`, buat dataclass `Task` dengan atribut `user: str`, `scheduled_time: datetime.time`, `action: str`, dan `target: str` yang hanya dapat diisi saat objek dibuat. Implementasikan `Task.from_dict(data: Mapping[str, object]) -> Task`. Wajibkan nilai teks yang tetap berisi setelah spasi di kedua ujung dihapus dan waktu yang valid dengan dua digit untuk jam dan menit dalam format `HH:MM`. Sertakan nama kolom yang bermasalah dalam pesan kesalahan.
- [x] Jalankan `python3 -m unittest discover -s tests -p test_models.py` dan pastikan pengujian untuk data valid dan tidak valid lulus.

## 2. Implementasikan pengelolaan pengguna dan kuota

- [x] Di `tests/test_users.py`, gunakan kuota `{"alice": 1, "bob": 5, "carol": 0}`. Pastikan pencatatan keberhasilan pertama Alice menyisakan kuota nol, pencatatan kedua memicu `ValueError`, dan kuota Bob tetap lima. Pastikan kuota nol diterima dan pengguna yang tidak terdaftar memperoleh `None` saat memanggil `remaining()`. Pastikan kuota `-1`, `1.5`, dan `True` masing-masing memicu `ValueError` saat inisialisasi.
- [x] Di `task_scheduler/users.py`, implementasikan `UserManager(quotas: Mapping[str, int])`, `remaining(user: str) -> Optional[int]`, dan `record_success(user: str) -> None`. Salin konfigurasi kuota dan tetapkan jumlah eksekusi awal setiap pengguna ke nol. Terima bilangan bulat nonnegatif, dengan pengecualian nilai boolean. Buat `record_success()` memicu `KeyError` untuk pengguna yang tidak terdaftar dan `ValueError` jika kuota habis.
- [x] Jalankan `python3 -m unittest discover -s tests -p test_users.py`.

## 3. Tambahkan eksekutor dan log

- [x] Di `tests/test_executor.py`, pastikan eksekutor bawaan mengembalikan `True` dan mencatat pengguna, aksi, target, serta keberhasilan pada tingkat `INFO`. Pastikan fungsi penangan yang diberikan menerima tugas sesuai konfigurasi. Jika fungsi penangan memicu `RuntimeError`, pastikan eksekutor mengembalikan `False` dan mencatat jejak kesalahan pada tingkat `ERROR`.
- [x] Di `task_scheduler/executor.py`, implementasikan `TaskExecutor(handler: Optional[Callable[[Task], None]] = None)` dan `execute(task: Task) -> bool`. Gunakan logger pada tingkat modul untuk mencatat awal dan keberhasilan eksekusi. Panggil fungsi penangan jika diberikan. Catat pengecualian dari fungsi tersebut dengan `logger.exception()` sebelum mengembalikan `False`. Simulasi bawaan cukup menghasilkan pesan log.
- [x] Jalankan `python3 -m unittest discover -s tests -p test_executor.py`.

## 4. Jalankan tugas sesuai jadwal dan kuota

- [x] Di `tests/test_scheduler.py`, gunakan fungsi penangan yang mencatat urutan eksekusi. Dengan tiga tugas contoh dan waktu 12:00:30, pastikan urutannya `sync`, `backup`, `delete` serta sisa kuota Alice 1 dan Bob 4. Gunakan pengelola kuota baru untuk pengujian pukul 12:01. Pastikan fungsi penangan dipanggil nol kali dan kuota tetap utuh.
- [x] Tambahkan kasus ketika kuota Alice 1, ketika tugas pengguna yang tidak terdaftar muncul sebelum tugas valid, dan ketika fungsi penangan gagal sebelum tugas lain milik pengguna yang sama dijalankan. Pastikan penjadwal mencatat alasan pelewatan tugas pada tingkat `WARNING` jika kuota habis atau pengguna tidak terdaftar. Pastikan tugas berikutnya yang memenuhi syarat tetap berjalan dan kegagalan tidak mengurangi kuota yang tersedia untuk tugas berikutnya.
- [x] Uji satu tugas yang jadwalnya cocok dengan memanggil penjadwal tiga kali pada menit yang sama, dengan kuota awal 2. Pastikan fungsi penangan dipanggil dua kali dan sisa kuota nol.
- [x] Di `task_scheduler/scheduler.py`, implementasikan `Scheduler(users: UserManager, executor: TaskExecutor)` dan `run_due(tasks: Iterable[Task], *, now: Optional[datetime] = None) -> None`. Baca waktu lokal sekali jika `now` tidak diberikan. Untuk setiap tugas yang jam dan menitnya cocok, periksa kuota, teruskan tugas melalui `execute()`, dan catat keberhasilan hanya ketika eksekutor mengembalikan `True`.
- [x] Jalankan `python3 -m unittest discover -s tests -p test_scheduler.py`.

## 5. Hubungkan modul ke skrip yang ada

- [x] Di `tests/test_entry_point.py`, muat skrip dengan `runpy.run_path()`. Panggil `run(now=datetime(2026, 11, 30, 12, 0))` dan periksa bahwa log mencakup kedua tugas Alice dan satu tugas Bob beserta target awalnya. Berikan konfigurasi terpisah dengan satu pengguna dan dua tugas. Pastikan kuota 1 mengizinkan tugas pertama dan melewatkan tugas kedua. Pastikan kamus konfigurasi masukan tetap sama setelah pemanggilan.
- [x] Di `import datetime.py`, pertahankan blok `__main__` dan implementasikan `run(config: Optional[Mapping[str, object]] = None, *, now: Optional[datetime] = None) -> None`. Gunakan kuota dan tugas bawaan di bawah ini jika `config` tidak diberikan. Buat pengelola pengguna dan konversi seluruh daftar tugas sebelum penjadwal menjalankannya. Panggil `logging.basicConfig(level=logging.INFO)` di blok yang dijalankan saat skrip dipanggil langsung agar pemanggil dapat mengatur log sendiri ketika mengimpor modul.
- [x] Jalankan `python3 -m unittest discover -s tests -v` dan pastikan semua kasus lulus. Jalankan `python3 "import datetime.py"` untuk memastikan skrip selesai tanpa kesalahan. Pengujian dengan waktu tetap memverifikasi perilaku pukul 12:00 kapan pun skrip dijalankan dari terminal.

```python
{
    "users": {"alice": 3, "bob": 5},
    "tasks": [
        {"user": "alice", "time": "12:00", "action": "sync", "target": "/data/x"},
        {"user": "bob", "time": "12:00", "action": "backup", "target": "/srv/y"},
        {"user": "alice", "time": "12:00", "action": "delete", "target": "/tmp/z"},
    ],
}
```

## Pengembangan opsional

1. **Strategi aksi.** Tambahkan antarmuka `ActionStrategy` dengan metode `execute(task: Task) -> None`. Implementasikan strategi simulasi untuk sinkronisasi, pencadangan, dan penghapusan. Berikan fungsi pemilih strategi ke `TaskExecutor` sebagai fungsi penangan. Gunakan pemetaan dari nama aksi ke strategi dan jalankan simulasi umum untuk aksi yang belum terdaftar. Uji bahwa aksi baru dapat didaftarkan tanpa mengubah penjadwal.
2. **Eksekusi asinkron.** Tambahkan eksekutor dan penjadwal asinkron jika beberapa tugas perlu berjalan bersamaan. Cadangkan kuota per pengguna secara atomik sebelum menunggu fungsi penangan. Catat kuota yang dicadangkan sebagai terpakai saat tugas berhasil, atau lepaskan cadangan saat tugas gagal atau dibatalkan. Jika tugas yang sedang berjalan telah mencadangkan seluruh sisa kuota, tunggu hasilnya sebelum memutuskan apakah tugas berikutnya untuk pengguna tersebut bisa dijalankan. Uji bahwa dua tugas dapat berjalan bersamaan jika kuota mencukupi, bahwa kuota 1 hanya mengizinkan paling banyak satu tugas berjalan pada saat yang sama untuk pengguna tersebut, dan bahwa kegagalan membebaskan kuota bagi tugas yang menunggu.
