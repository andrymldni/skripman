"""
Konfigurasi untuk Aplikasi Flask DetectAI.

File ini bertanggung jawab untuk mengatur semua variabel dan path 
yang dibutuhkan oleh aplikasi, serta memuat model machine learning yang asli,
bukan model tiruan (dummy models) yang digunakan untuk pengujian.
"""

import os
import time
import threading
from pathlib import Path

class Config:
    """Konfigurasi utama untuk aplikasi deteksi konten judi berbasis Flask."""
    
    # Directories
    BASE_DIR = Path(__file__).parent
    UPLOAD_FOLDER = BASE_DIR / 'static' / 'uploads' # Tempat penyimpanan file unggahan pengguna
    RESULT_FOLDER = BASE_DIR / 'static' / 'results' # Ouput hasil deteksi
    MODEL_FOLDER = BASE_DIR / 'models'              # Direktori model deteksi, OCR, dan NLP
    LOG_FOLDER = BASE_DIR / 'logs'                  # Lokasi file log
    TEMP_FOLDER = BASE_DIR / 'temp'                 # Folder untuk file sementara
    
    # File constraints
    MAX_FILE_SIZE = 10 * 1024 * 1024  # Ukuran maksimum file: 10MB
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'mp4', 'avi', 'mov'}    # Ekstensi file yang diizinkan
    ALLOWED_MIMETYPES = {                                               # MIME type yang diperbolehkan
        'image/jpeg', 'image/png', 'image/jpg',
        'video/mp4', 'video/avi', 'video/quicktime'
    }
    
    # ==== Pengaturan pemrosesan ====
    MAX_VIDEO_DURATION = 180                    # Durasi maksimal video (detik)
    MAX_FRAMES_TO_PROCESS = 200                 # Batas maksimal frame video yang diproses
    PROCESSING_TIMEOUT = 600                    # Timeout proses (detik)
    
    # ==== Manajemen memori ====
    MEMORY_CLEANUP_THRESHOLD_MB = 4000          # Threshold pembersihan memori otomatis (MB)
    AUTO_CLEANUP_INTERVAL = 300                 # Interval pembersihan memori (detik)
    TEMP_FILE_RETENTION_HOURS = 2               # Waktu retensi file sementara (jam)
    
    # ==== Optimasi pemrosesan ====
    MAX_IMAGE_SIZE = (1280, 720)                # Ukuran maksimal gambar untuk deteksi
    OCR_OPTIMAL_SIZE = (384, 384)               # Resolusi optimal untuk input model TrOCR
    VIDEO_OUTPUT_MAX_SIZE = (1280, 720)         # Resolusi maksimal hasil video deteksi
    
    # ==== Rate limiting ====
    RATE_LIMIT_UPLOAD = "5 per minute"                  # Batas unggahan file
    RATE_LIMIT_DETECT = "3 per minute"                  # Batas permintaan deteksi
    RATE_LIMIT_DEFAULT = ["200 per day", "30 per hour"] # Batas default semua endpoint
    
    # ==== Pengaturan model ====
    DETECTION_THRESHOLD = 0.5       # Threshold deteksi objek (confidence)
    OCR_MAX_LENGTH = 64             # Panjang maksimum teks hasil OCR             
    PADDING_HORIZONTAL = 0.08       # Padding horizontal untuk cropping teks
    PADDING_VERTICAL = 0.05         # Padding vertikal untuk cropping teks
    
    # ==== Jalur model ====
    DETECTRON_CONFIG = MODEL_FOLDER / 'Base-RCNN-FPN.yaml'  # Konfigurasi model deteksi objek (Detectron2)
    DETECTRON_WEIGHTS = MODEL_FOLDER / 'model_final.pth'    # Bobot model deteksi objek
    OCR_MODEL_NAME = "hanjiphang/ocr_judol"                 # Nama model TrOCR di Hugging Face
    NLP_MODEL_NAME = "hanjiphang/nlp_judol"                 # Nama model klasifikasi NLP di Hugging Face
    
    # ==== Pengaturan runtime ====
    USE_DUMMY_MODELS = False                            # Gunakan model asli, bukan dummy
    ENABLE_MEMORY_MONITORING = True                     # Aktifkan monitoring penggunaan memori
    
    # ==== Pengaturan Flask ====
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')    # Kunci rahasia Flask
    DEBUG = False
    TESTING = False
    
    # ==== Logging ====
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')                     # Level logging default
    LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s' # Format log standar
    
    @classmethod
    def init_app(cls, app):
        """Inisialisasi Flask app dengan konfigurasi berbasis model nyata (real models only)"""
        
        # Pastikan seluruh direktori yang dibutuhkan tersedia
        for folder in [cls.UPLOAD_FOLDER, cls.RESULT_FOLDER, cls.LOG_FOLDER, 
                      cls.TEMP_FOLDER, cls.MODEL_FOLDER]:
            folder.mkdir(parents=True, exist_ok=True)
        
        # Set konfigurasi Flask
        app.config['MAX_CONTENT_LENGTH'] = cls.MAX_FILE_SIZE        # Batas ukuran file upload
        app.config['SECRET_KEY'] = cls.SECRET_KEY                   # Kunci rahasia aplikasi
        app.config['UPLOAD_FOLDER'] = str(cls.UPLOAD_FOLDER)        # Direktori upload
        app.config['RESULT_FOLDER'] = str(cls.RESULT_FOLDER)        # Direktori hasil deteksi
        app.config['TEMP_FOLDER'] = str(cls.TEMP_FOLDER)            # Direktori file sementara
        
        # Nonaktifkan dummy model, paksa penggunaan model nyata
        app.config['USE_DUMMY_MODELS'] = False
        app.config['ENABLE_MEMORY_MONITORING'] = cls.ENABLE_MEMORY_MONITORING
        
        # Override variabel environment untuk mencegah dummy model aktif
        os.environ['USE_DUMMY_MODELS'] = 'false'
        
        # Aktifkan monitoring memori jika diset
        if cls.ENABLE_MEMORY_MONITORING:
            cls._setup_memory_monitoring()
        
        # Logging informasi konfigurasi
        cls._setup_cleanup_scheduler()
        
        # Log konfigurasi
        from logging_config import get_logger
        logger = get_logger(__name__)
        logger.info("Configuration loaded - Real models only:")
        logger.info(f"  - Max file size: {cls.MAX_FILE_SIZE // (1024*1024)}MB")
        logger.info(f"  - Max frames: {cls.MAX_FRAMES_TO_PROCESS}")
        logger.info(f"  - Memory threshold: {cls.MEMORY_CLEANUP_THRESHOLD_MB}MB")
        logger.info("  - Dummy models: DISABLED")
    
    @classmethod
    def _setup_memory_monitoring(cls):
        """Memulai thread pemantauan memori secara periodik"""

        def memory_monitor():
            """Thread worker untuk memantau penggunaan memori dan CPU"""
            import time
            import psutil
            from logging_config import get_logger
            
            logger = get_logger(__name__)
            process = psutil.Process()
            
            while True:
                try:
                    memory_mb = process.memory_info().rss / 1024 / 1024
                    cpu_percent = process.cpu_percent()
                    
                    # Logging jika memori melebihi ambang batas
                    if memory_mb > cls.MEMORY_CLEANUP_THRESHOLD_MB:
                        logger.warning(f"High memory usage: {memory_mb:.1f}MB (threshold: {cls.MEMORY_CLEANUP_THRESHOLD_MB}MB)")
                    
                    # Jika melebihi 1.5x threshold, lakukan pembersihan darurat
                    if memory_mb > cls.MEMORY_CLEANUP_THRESHOLD_MB * 1.5:
                        logger.warning("Triggering emergency memory cleanup")
                        cls._perform_emergency_cleanup()
                    
                    time.sleep(30)  # Interval pemeriksaan setiap 30 detik
                    
                except Exception as e:
                    logger.error(f"Memory monitoring error: {e}")
                    time.sleep(60)  # Retry delay jika gagal
        
        monitor_thread = threading.Thread(target=memory_monitor, daemon=True)
        monitor_thread.start()
    
    @classmethod
    def _setup_cleanup_scheduler(cls):
        """Menyiapkan thread scheduler untuk melakukan pembersihan otomatis secara berkala"""
        def cleanup_worker():
            """Worker thread yang melakukan pembersihan secara otomatis sesuai interval"""
            import time
            while True:
                try:
                    time.sleep(cls.AUTO_CLEANUP_INTERVAL)
                    cls._perform_auto_cleanup()
                except Exception as e:
                    from logging_config import get_logger
                    logger = get_logger(__name__)
                    logger.error(f"Auto cleanup error: {e}")
        
        cleanup_thread = threading.Thread(target=cleanup_worker, daemon=True)
        cleanup_thread.start()
    
    @classmethod
    def _perform_auto_cleanup(cls):
        """Lakukan cleanup otomatis dengan monitoring memory"""
        try:
            from logging_config import get_logger, cleanup_memory
            import psutil
            
            logger = get_logger(__name__)
            process = psutil.Process()
            memory_mb = process.memory_info().rss / 1024 / 1024
            
            # Skip cleanup jika penggunaan memory rendah
            if memory_mb < cls.MEMORY_CLEANUP_THRESHOLD_MB * 0.7:
                return
            
            logger.info(f"Auto cleanup started (memory: {memory_mb:.1f}MB)")
            
            # Bersihkan file temporary lama
            current_time = time.time()
            retention_seconds = cls.TEMP_FILE_RETENTION_HOURS * 3600
            
            files_cleaned = 0
            
            # Bersihkan temp files
            if cls.TEMP_FOLDER.exists():
                for file_path in cls.TEMP_FOLDER.iterdir():
                    if file_path.is_file():
                        file_age = current_time - file_path.stat().st_mtime
                        if file_age > retention_seconds:
                            try:
                                file_path.unlink()
                                files_cleaned += 1
                            except Exception as e:
                                logger.warning(f"Failed to clean up {file_path}: {e}")
            
            # Bersihkan file upload lama
            upload_retention_seconds = 7200  # 2 jam
            if cls.UPLOAD_FOLDER.exists():
                for file_path in cls.UPLOAD_FOLDER.iterdir():
                    if file_path.is_file():
                        file_age = current_time - file_path.stat().st_mtime
                        if file_age > upload_retention_seconds:
                            try:
                                file_path.unlink()
                                files_cleaned += 1
                            except Exception as e:
                                logger.warning(f"Failed to clean up {file_path}: {e}")
            
            # Bersihkan file hasil lama
            if cls.RESULT_FOLDER.exists():
                for file_path in cls.RESULT_FOLDER.iterdir():
                    if file_path.is_file():
                        file_age = current_time - file_path.stat().st_mtime
                        if file_age > upload_retention_seconds:
                            try:
                                file_path.unlink()
                                files_cleaned += 1
                            except Exception as e:
                                logger.warning(f"Failed to clean up {file_path}: {e}")
            
            # Jalankan thread cleanup sebagai daemon
            cleanup_memory()
            
            memory_after = process.memory_info().rss / 1024 / 1024
            logger.info(f"Auto cleanup completed: {files_cleaned} files removed, "
                       f"memory: {memory_mb:.1f}MB -> {memory_after:.1f}MB")
            
        except Exception as e:
            from logging_config import get_logger
            logger = get_logger(__name__)
            logger.error(f"Auto cleanup failed: {e}")
    
    @classmethod
    def _perform_emergency_cleanup(cls):
        """Emergency cleanup untuk mencegah OOM"""
        try:
            from logging_config import get_logger, cleanup_memory
            logger = get_logger(__name__)
            
            logger.warning("Emergency memory cleanup triggered!")
            
            # Lakukan garbage collection untuk membebaskan memori di CPU
            import gc
            collected = gc.collect()
            
            # Bersihkan GPU cache jika tersedia
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                    torch.cuda.synchronize()
            except ImportError:
                # Abaikan jika torch tidak tersedia
                pass
            
            # Hapus semua file dan folder di TEMP_FOLDER
            import shutil
            if cls.TEMP_FOLDER.exists():
                for item in cls.TEMP_FOLDER.iterdir():
                    try:
                        if item.is_file():
                            item.unlink()           # Hapus file
                        elif item.is_dir():
                            shutil.rmtree(item)     # Hapus folder beserta isinya
                    except:
                        pass                        # Abaikan error individual agar cleanup tetap lanjut
            
            logger.warning(f"Emergency cleanup completed, {collected} objects collected")
            
        except Exception as e:
            from logging_config import get_logger
            logger = get_logger(__name__)
            logger.error(f"Emergency cleanup failed: {e}")