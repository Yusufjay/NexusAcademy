from django.core.management.base import BaseCommand
from academy.models import CourseContent, QuizQuestion, SubscriptionPlan


PLAN_DEFINITIONS = [
    # 1. Individu (Termurah)
    ("individu", 1, 99000, "Akses penuh seluruh kursus teknologi|Kuis interaktif per modul|Sertifikat kelulusan terverifikasi|Kalender & target belajar pribadi"),
    ("individu", 3, 249000, "Akses penuh seluruh kursus teknologi|Kuis interaktif & sertifikat resmi|Sertifikat spesialisasi jalur belajar|Hemat 16% dibanding bulanan"),
    ("individu", 6, 449000, "Akses penuh seluruh kursus teknologi|Sertifikat kursus & spesialisasi|Prioritas diskusi bersama mentor|Hemat 24% dibanding bulanan"),
    ("individu", 12, 799000, "Akses penuh seluruh kursus selama 1 tahun|Semua sertifikat kursus & spesialisasi|Akses materi & modul terbaru|Hemat 33% dibanding bulanan"),
    # 2. Universitas
    ("universitas", 1, 299000, "Akses penuh seluruh kursus untuk civitas akademik|Integrasi silabus & tugas modul|Sertifikat terverifikasi kampus|Dashboard pemantauan progres belajar"),
    ("universitas", 3, 799000, "Akses penuh seluruh kursus & spesialisasi|Integrasi praktikum & kuis evaluasi|Sertifikat terverifikasi kampus|Hemat 11% untuk paket kuartal"),
    ("universitas", 6, 1499000, "Akses penuh 1 semester akademik|Semua sertifikat spesialisasi mahasiswa|Analitik capaian pembelajaran|Dukungan onboarding dosen & asisten"),
    ("universitas", 12, 2699000, "Akses penuh 1 tahun ajaran|Sertifikat kursus & spesialisasi tanpa batas|Analitik kurikulum & diskusi akademik|Hemat 25% untuk kontrak tahunan"),
    # 3. Bisnis
    ("bisnis", 1, 599000, "Pelatihan berbasis peran untuk tim engineering|Akses semua kursus Backend, AI, Cloud & Security|Sertifikat kompetensi karyawan|Pelacakan progres & skor kuis tim"),
    ("bisnis", 3, 1599000, "Pelatihan intensif tim teknologi 3 bulan|Akses seluruh jalur spesialisasi|Laporan kelulusan & skor kuis|Hemat 11% untuk paket tim"),
    ("bisnis", 6, 2999000, "Program upskilling tim 6 bulan penuh|Semua sertifikat kursus & spesialisasi|Analitik keterampilan & evaluasi modul|Dukungan prioritas untuk tim"),
    ("bisnis", 12, 5499000, "Program transformasi skill tim 1 tahun|Akses tanpa batas ke seluruh modul baru|Sertifikat terverifikasi untuk seluruh anggota|Hemat 24% untuk paket tahunan"),
    # 4. Pemerintah (Termahal)
    ("pemerintah", 1, 1299000, "Program kapasitas digital sektor publik|Akses seluruh kursus keamanan, data & cloud|Sertifikat teraudit dengan URL verifikasi|Kontrol akses & pelaporan terpusat"),
    ("pemerintah", 3, 3499000, "Pelatihan aparatur sipil & talenta digital 3 bulan|Sertifikat resmi terverifikasi publik|Evaluasi kelulusan berbasis kuis (min. 70)|Dukungan implementasi instansi"),
    ("pemerintah", 6, 6499000, "Program upskilling instansi 6 bulan|Semua jalur spesialisasi & sertifikasi|Laporan progres & nilai rata-rata peserta|Dukungan khusus sektor publik"),
    ("pemerintah", 12, 11999000, "Lisensi penuh program digital nasional 1 tahun|Akses seluruh kursus & pembaruan kurikulum|Verifikasi sertifikat instan untuk audit|Hemat 23% untuk kontrak tahunan"),
]


def build_questions_for_module(content: CourseContent):
    course_name = content.course_id.name
    category = content.course_id.category
    mod_name = content.name

    return [
        (
            f"Apa fokus utama yang dibahas pada modul '{mod_name}' dalam kursus {course_name}?",
            f"Penerapan konsep inti dan praktik terbaik pada {mod_name}",
            "Penggantian seluruh sistem operasi menjadi desktop GUI",
            "Penghapusan seluruh dokumentasi teknis proyek",
            "Penggunaan perangkat keras tanpa konfigurasi jaringan",
            None,
            "A",
        ),
        (
            f"Dalam konteks {category}, mengapa pemahaman fondasi pada '{mod_name}' penting sebelum masuk ke tahap produksi?",
            "Untuk memperbesar ukuran file aplikasi tanpa alasan",
            "Agar arsitektur sistem terstruktur, aman, dan mudah dipelihara",
            "Supaya kode tidak perlu diuji kembali",
            "Untuk menghindari penggunaan version control",
            None,
            "B",
        ),
        (
            f"Langkah awal yang tepat saat mengimplementasikan materi '{mod_name}' adalah...",
            "Langsung menghapus database produksi",
            "Mengabaikan spesifikasi kebutuhan sistem",
            "Merancang struktur komponen, alur data, dan batasan modul dengan jelas",
            "Menonaktifkan seluruh log aplikasi",
            "Menyalin kode acak tanpa validasi",
            "C",
        ),
        (
            f"Bagaimana cara memastikan kualitas implementasi setelah mempelajari '{mod_name}'?",
            "Tidak melakukan pengujian sama sekali",
            "Mengandalkan asumsi tanpa melihat metrik",
            "Menjalankan pengujian terstruktur, validasi output, dan evaluasi performa",
            "Menghapus error handling agar kode lebih pendek",
            None,
            "C",
        ),
        (
            f"Apa dampak jika prinsip pada modul '{mod_name}' diabaikan dalam pengembangan {category}?",
            "Sistem berisiko mengalami bottleneck, bug, atau celah keandalan",
            "Aplikasi otomatis menjadi 10x lebih cepat",
            "Kebutuhan memori langsung menjadi nol",
            "Seluruh API otomatis terdokumentasi sendiri",
            None,
            "A",
        ),
        (
            f"Manakah praktik terbaik yang sejalan dengan materi '{mod_name}'?",
            "Menyimpan kredensial rahasia langsung di kode sumber publik",
            "Memisahkan tanggung jawab modul secara modular dan terukur",
            "Menggabungkan seluruh logika bisnis ke dalam satu file besar",
            "Menjalankan query berulang tanpa batas di dalam loop",
            "Mematikan validasi input pengguna",
            "B",
        ),
        (
            f"Pada proyek berbasis {course_name}, kapan evaluasi hasil belajar dari '{mod_name}' sebaiknya dilakukan?",
            "Hanya setelah sistem mengalami kegagalan total",
            "Tidak pernah dilakukan selama pengembangan",
            "Secara berkala di setiap iterasi modul dan sebelum integrasi akhir",
            "Hanya saat server dimatikan",
            None,
            "C",
        ),
        (
            f"Indikator keberhasilan penerapan konsep '{mod_name}' di lingkungan nyata adalah...",
            "Meningkatnya jumlah error yang tidak tertangani",
            "Kode sulit dibaca oleh anggota tim lain",
            "Waktu respons lambat dan konsumsi resource tidak terkendali",
            "Sistem berjalan stabil, teruji, dan memenuhi standar performa serta keamanan",
            None,
            "D",
        ),
        (
            f"Jika ditemukan kendala teknis saat mempraktikkan '{mod_name}', pendekatan troubleshooting yang tepat adalah...",
            "Memeriksa log, mereproduksi masalah secara terisolasi, dan memverifikasi konfigurasi",
            "Mengubah seluruh baris kode secara acak",
            "Menghapus file migrasi dan database",
            "Mematikan fitur keamanan server",
            None,
            "A",
        ),
        (
            f"Apa manfaat utama menguasai kompetensi pada '{mod_name}' dalam ekosistem {category}?",
            "Menghindari kolaborasi tim",
            "Mampu merancang dan mengimplementasikan solusi yang scalable serta siap produksi",
            "Mengurangi kualitas pengujian perangkat lunak",
            "Membuat deployment menjadi manual sepenuhnya",
            "Menghilangkan kebutuhan arsitektur sistem",
            "B",
        ),
    ]


class Command(BaseCommand):
    help = "Seed 16 subscription plans and 10 multiple-choice quiz questions per CourseContent"

    def handle(self, *args, **options):
        plans_created = 0
        for tier, months, price, features in PLAN_DEFINITIONS:
            _, created = SubscriptionPlan.objects.update_or_create(
                tier=tier,
                duration_months=months,
                defaults={"price": price, "features": features},
            )
            if created:
                plans_created += 1

        modules = CourseContent.objects.select_related("course_id").all()
        modules_seeded = 0
        for mod in modules:
            existing_count = mod.questions.count()
            if existing_count >= 10:
                continue
            mod.questions.all().delete()
            q_objs = [
                QuizQuestion(
                    content=mod,
                    question_text=q_text,
                    option_a=opt_a,
                    option_b=opt_b,
                    option_c=opt_c,
                    option_d=opt_d,
                    option_e=opt_e,
                    correct_option=correct,
                )
                for q_text, opt_a, opt_b, opt_c, opt_d, opt_e, correct in build_questions_for_module(mod)
            ]
            QuizQuestion.objects.bulk_create(q_objs)
            modules_seeded += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {SubscriptionPlan.objects.count()} subscription plans (created {plans_created}) and quizzes for {modules_seeded} modules (total modules: {modules.count()})."
            )
        )
