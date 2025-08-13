"""
Sistem Logging Terpusat untuk DetectAI

Fungsi:
- Menyediakan logging terstruktur (structured logging)
- Menyimpan log ke dalam file terpisah berdasarkan jenisnya (app, error, processor, dll.)
- Mendukung pembersihan otomatis (auto-cleanup) untuk mengelola ukuran file log
"""

import logging
import logging.handlers
import json
import time
import traceback
import psutil
import threading
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any
from functools import wraps


class MemoryTracker:
    """
    Utility class untuk memantau penggunaan memori CPU dan GPU.
    """
    
    @staticmethod
    def get_memory_usage() -> Dict[str, float]:
        """
        Mengembalikan statistik penggunaan memori sistem saat ini (dalam MB).
        
        Output mencakup:
        - rss_mb: Resident Set Size (memori fisik yang digunakan proses)
        - vms_mb: Virtual Memory Size (memori virtual)
        - percent: Persentase memori yang digunakan proses
        - available_mb: Total memori sistem yang masih tersedia
        """
        process = psutil.Process()
        memory_info = process.memory_info()
        
        return {
            'rss_mb': memory_info.rss / 1024 / 1024,
            'vms_mb': memory_info.vms / 1024 / 1024,
            'percent': process.memory_percent(),
            'available_mb': psutil.virtual_memory().available / 1024 / 1024
        }
    
    @staticmethod
    def get_gpu_memory() -> Optional[Dict[str, float]]:
        """
        Mengembalikan statistik penggunaan memori GPU (jika tersedia).
        
        Output mencakup:
        - allocated_mb: Memori GPU yang sedang digunakan
        - cached_mb: Memori GPU yang dicadangkan/cached
        - max_allocated_mb: Memori maksimum yang pernah dialokasikan

        Jika PyTorch tidak tersedia atau CUDA tidak aktif, akan mengembalikan None.
        """
        try:
            import torch
            if torch.cuda.is_available():
                return {
                    'allocated_mb': torch.cuda.memory_allocated() / 1024 / 1024,
                    'cached_mb': torch.cuda.memory_reserved() / 1024 / 1024,
                    'max_allocated_mb': torch.cuda.max_memory_allocated() / 1024 / 1024
                }
        except ImportError:
            pass
        return None


class StructuredFormatter(logging.Formatter):
    """
    Formatter khusus untuk menghasilkan structured log dalam format JSON.

    Fitur:
    - Menyertakan informasi waktu, level log, modul, fungsi, dan baris
    - Menyisipkan data thread, memori, dan GPU (untuk level WARNING ke atas)
    - Mendukung log exception dan tambahan field khusus (extra_fields)
    """
    
    def format(self, record):
        # Struktur log dasar
        log_entry = {
            'timestamp': datetime.utcnow().isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno,
        }
        
        # Tambahkan informasi thread untuk debugging detail (level DEBUG ke atas)
        if record.levelno >= logging.DEBUG:
            log_entry['thread'] = {
                'id': threading.current_thread().ident,
                'name': threading.current_thread().name
            }
        
        # Tambahkan statistik memori untuk level WARNING dan ERROR
        if record.levelno >= logging.WARNING:
            try:
                log_entry['memory'] = MemoryTracker.get_memory_usage()
                gpu_memory = MemoryTracker.get_gpu_memory()
                if gpu_memory:
                    log_entry['gpu_memory'] = gpu_memory
            except Exception:
                pass  # Jangan biarkan error pada pelacakan memori merusak logging
        
        # Tambahkan informasi exception jika tersedia
        if record.exc_info:
            log_entry['exception'] = {
                'type': record.exc_info[0].__name__,
                'message': str(record.exc_info[1]),
                'traceback': traceback.format_exception(*record.exc_info)
            }
        
        # Tambahkan field tambahan jika diberikan melalui extra_fields
        if hasattr(record, 'extra_fields'):
            log_entry.update(record.extra_fields)
        
        return json.dumps(log_entry, ensure_ascii=False, indent=None)


class SimpleFormatter(logging.Formatter):
    """
    Formatter sederhana untuk konsol dengan tampilan log yang mudah dibaca.
    
    Format:
    - Tanggal & waktu, nama logger (maks 20 karakter), level log, dan pesan
    - Jika nama logger terlalu panjang, akan dipotong untuk menjaga kerapian
    """
    
    def __init__(self):
        super().__init__(
            fmt='%(asctime)s - %(name)-20s - %(levelname)-8s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
    
    def format(self, record):
        # Truncate logger name untuk readability
        if len(record.name) > 20:
            record.name = record.name[-17:] + "..."
        
        return super().format(record)


class PerformanceLogger:
    """
    Context manager untuk melakukan logging performa suatu operasi.

    Fitur:
    - Mencatat waktu mulai dan selesai dari suatu proses
    - Mengukur durasi eksekusi (dalam detik)
    - Melacak perubahan penggunaan memori (RSS dan VMS)
    - Mencatat status keberhasilan atau kegagalan operasi ke dalam log terstruktur
    """ 
    def __init__(self, logger: logging.Logger, operation: str, **context):
        """
        Inisialisasi PerformanceLogger.

        Parameter:
        - logger (Logger): objek logger yang akan digunakan
        - operation (str): nama atau label operasi yang sedang dicatat
        - context (dict): informasi tambahan (opsional) yang disertakan dalam log
        """
        self.logger = logger
        self.operation = operation
        self.context = context
        self.start_time = None
        self.start_memory = None
    
    def __enter__(self):
        """
        Mulai pencatatan performa saat memasuki blok context.
        """
        self.start_time = time.time()
        self.start_memory = MemoryTracker.get_memory_usage()
        
        self.logger.info(
            f"Starting {self.operation}",
            extra={'extra_fields': {
                'operation': self.operation,
                'phase': 'start',
                'memory_start': self.start_memory,
                **self.context
            }}
        )
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """
        Selesai mencatat saat keluar dari blok context.
        Mencatat waktu total, perubahan memori, dan status (berhasil/gagal).
        """
        end_time = time.time()
        end_memory = MemoryTracker.get_memory_usage()
        duration = end_time - self.start_time
        
        memory_delta = {
            'rss_delta_mb': end_memory['rss_mb'] - self.start_memory['rss_mb'],
            'vms_delta_mb': end_memory['vms_mb'] - self.start_memory['vms_mb']
        }
        
        level = logging.ERROR if exc_type else logging.INFO
        status = 'failed' if exc_type else 'completed'
        
        self.logger.log(
            level,
            f"{self.operation} {status} in {duration:.2f}s",
            extra={'extra_fields': {
                'operation': self.operation,
                'phase': 'end',
                'duration_seconds': duration,
                'memory_start': self.start_memory,
                'memory_end': end_memory,
                'memory_delta': memory_delta,
                'status': status,
                **self.context
            }}
        )


def performance_monitor(operation_name: str = None):
    """"
    Dekorator untuk memantau performa fungsi secara otomatis.

    Parameter:
    - operation_name (str, optional): Nama operasi yang akan dicatat dalam log.
    Jika tidak diberikan, akan menggunakan nama modul dan fungsi secara default.

    Fungsi ini akan mencatat:
    - Waktu mulai dan selesai
    - Durasi eksekusi
    - Informasi memori sebelum dan sesudah
    - Status (berhasil/gagal)
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            logger = logging.getLogger(func.__module__)
            op_name = operation_name or f"{func.__module__}.{func.__name__}"
            
            with PerformanceLogger(logger, op_name, 
                                function=func.__name__, 
                                args_count=len(args),
                                kwargs_keys=list(kwargs.keys())):
                return func(*args, **kwargs)
        return wrapper
    return decorator


def create_performance_logger(operation: str, **context):
    """
    Membuat instance PerformanceLogger secara manual.

    Parameter:
    - operation (str): Nama operasi yang akan dicatat.
    - context (dict): Informasi tambahan yang ingin dilampirkan dalam log.
    """
    logger = get_logger()
    return PerformanceLogger(logger, operation, **context)


def clear_old_logs():
    """
    Menghapus semua file log lama untuk memberikan kondisi bersih saat startup
    """
    try:
        from config import Config
        
        log_files_cleared = 0
        
        if Config.LOG_FOLDER.exists():
            # Tentukan pola file log yang akan dibersihkan
            log_patterns = ['*.log', '*.log.*']
            log_files = []
            
            for pattern in log_patterns:
                log_files.extend(Config.LOG_FOLDER.glob(pattern))
            
            for log_file in log_files:
                try:
                    log_file.unlink()
                    log_files_cleared += 1
                    print(f"Cleared: {log_file.name}")
                except Exception as e:
                    print(f"Could not clear {log_file.name}: {e}")
        
        if log_files_cleared > 0:
            print(f"Startup: Cleared {log_files_cleared} old log files")
        else:
            print("No old log files to clear")
            
        return log_files_cleared
    
    except Exception as e:
        print(f"Error clearing old logs: {e}")
        return 0


def setup_logging():
    """
    Mengatur sistem logging terpusat dengan format terstruktur dan file terpisah.

    Sistem ini mencakup:
    - Log ke console (format sederhana untuk keterbacaan)
    - Log aplikasi umum (app.log)
    - Log khusus error (error.log)
    - Log untuk proses pendeteksian dan pemrosesan (processor.log)
    - Log debug lengkap untuk pengembangan (debug.log)
    - Auto-rotasi file log untuk efisiensi penyimpanan
    - Filter dan pengaturan level log untuk mengurangi noise
    """
    from config import Config
    
    # Bersihkan file log lama saat startup
    clear_old_logs()
    
    # Pastikan direktori log tersedia
    Config.LOG_FOLDER.mkdir(parents=True, exist_ok=True)
    
    # Hapus semua handler logging sebelumnya (jika ada)
    root_logger = logging.getLogger()
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Siapkan format log
    structured_formatter = StructuredFormatter()    # JSON formatted log
    simple_formatter = SimpleFormatter()            # Untuk tampilan console
    
    # === 1. CONSOLE HANDLER ===
    # Untuk tampilan terminal - sederhana dan mudah dibaca
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(simple_formatter)
    
    # === 2. APP.LOG ===
    # Log umum aplikasi (informasi, warning, dll.)
    app_handler = logging.handlers.RotatingFileHandler(
        Config.LOG_FOLDER / 'app.log',
        maxBytes=20*1024*1024,  # 20MB
        backupCount=5,
        encoding='utf-8'
    )
    app_handler.setLevel(logging.INFO)
    app_handler.setFormatter(structured_formatter)
    
    # === 3. ERROR.LOG ===
    # Khusus untuk mencatat error level WARNING ke atas
    error_handler = logging.handlers.RotatingFileHandler(
        Config.LOG_FOLDER / 'error.log',
        maxBytes=10*1024*1024,  # 10MB
        backupCount=3,
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(structured_formatter)
    
    # === 4. PROCESSOR.LOG ===
    # Log khusus proses deteksi dan pemrosesan model
    processor_handler = logging.handlers.RotatingFileHandler(
        Config.LOG_FOLDER / 'processor.log',
        maxBytes=15*1024*1024,  # 15MB
        backupCount=3,
        encoding='utf-8'
    )
    processor_handler.setLevel(logging.DEBUG)
    processor_handler.setFormatter(structured_formatter)
    
    # Filter agar hanya log yang relevan dengan pemrosesan yang dicatat
    class ProcessorFilter(logging.Filter):
        def filter(self, record):
            return 'processor' in record.name.lower() or \
                   record.name in ['models', 'utils'] or \
                   'process' in record.getMessage().lower()
    
    processor_handler.addFilter(ProcessorFilter())
    
    # === 5. DEBUG.LOG ===
    # Log lengkap untuk kebutuhan debugging saat development
    debug_handler = logging.handlers.RotatingFileHandler(
        Config.LOG_FOLDER / 'debug.log',
        maxBytes=10*1024*1024,  # 10MB
        backupCount=2,
        encoding='utf-8'
    )
    debug_handler.setLevel(logging.DEBUG)
    debug_handler.setFormatter(structured_formatter)
    
    # Tambahkan semua handler ke root logger
    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(console_handler)
    root_logger.addHandler(app_handler)
    root_logger.addHandler(error_handler)
    root_logger.addHandler(processor_handler)
    root_logger.addHandler(debug_handler)
    
    # === MINIMALKAN NOISE dari library eksternal ===
    external_loggers = [
        'urllib3', 'requests', 'PIL', 'matplotlib', 'transformers', 
        'torch', 'detectron2', 'cv2', 'werkzeug', 'flask.app'
    ]
    
    for logger_name in external_loggers:
        logging.getLogger(logger_name).setLevel(logging.WARNING)
    
    # === SET LEVEL SPESIFIK UNTUK MODUL DALAMAN ===
    logging.getLogger('app').setLevel(logging.INFO)
    logging.getLogger('models').setLevel(logging.INFO)
    logging.getLogger('processors').setLevel(logging.DEBUG)
    logging.getLogger('utils').setLevel(logging.INFO)
    logging.getLogger('config').setLevel(logging.INFO)
    
    # === LOG INISIALISASI SISTEM ===
    logger = logging.getLogger(__name__)
    logger.info("="*60)
    logger.info("LOGGING SYSTEM INITIALIZED - IMPROVED VERSION")
    logger.info("="*60)
    logger.info("Log files created:")
    logger.info("app.log     - General application logs")
    logger.info("error.log   - Error logs only")
    logger.info("processor.log - Processing & model logs")
    logger.info("debug.log   - Debug information")
    logger.info("="*60)
    
    # === LOG INFORMASI SISTEM (opsional) ===
    try:
        memory_info = MemoryTracker.get_memory_usage()
        gpu_info = MemoryTracker.get_gpu_memory()
        
        system_info = {
            'memory': memory_info,
            'cpu_count': psutil.cpu_count(),
            'real_models_only': True,
            'log_files': ['app.log', 'error.log', 'processor.log', 'debug.log']
        }
        
        if gpu_info:
            system_info['gpu'] = gpu_info
        
        logger.info("System information logged", extra={'extra_fields': system_info})
        
    except Exception as e:
        logger.warning(f"Could not log system information: {e}")


def get_logger(name: str = None) -> logging.Logger:
    """
    Mengembalikan instance logger dengan konfigurasi terpusat.

    Jika `name` tidak diberikan, maka akan menggunakan nama modul yang memanggil fungsi ini.
    Cocok digunakan sebagai logger default di setiap modul.
    """
    if name is None:
        import inspect
        frame = inspect.currentframe().f_back
        name = frame.f_globals.get('__name__', 'unknown')
    
    return logging.getLogger(name)


def get_processor_logger() -> logging.Logger:
    """
    Mengembalikan logger khusus untuk proses pemrosesan file atau model.
    Digunakan untuk mencatat aktivitas seperti deteksi, ekstraksi, atau analisis file.
    """
    return logging.getLogger('processors')


def get_model_logger() -> logging.Logger:
    """
    Mengembalikan logger khusus untuk aktivitas model AI.
    Cocok untuk mencatat loading model, inferensi, validasi, dll.
    """
    return logging.getLogger('models')


def log_memory_usage(logger: logging.Logger, context: str = ""):
    """
    Mencatat penggunaan memori saat ini (RAM dan GPU) ke dalam log.

    Parameter:
    - logger: instance logger yang akan mencatat log.
    - context: deskripsi atau nama tahapan yang sedang berjalan (opsional).
    """
    try:
        memory_info = MemoryTracker.get_memory_usage()
        gpu_info = MemoryTracker.get_gpu_memory()
        
        log_data = {
            'context': context,
            'memory': memory_info
        }
        
        if gpu_info:
            log_data['gpu_memory'] = gpu_info
        
        logger.info(f"Memory usage - {context}", extra={'extra_fields': log_data})
        
    except Exception as e:
        logger.warning(f"Could not log memory usage: {e}")


def cleanup_memory():
    """
    Melakukan pembersihan memori secara manual, termasuk:
    - Garbage collection
    - Pembersihan cache CUDA (jika tersedia)
    - Logging hasil pembersihan dan kondisi memori setelahnya

    Fungsi ini berguna untuk mencegah Out-Of-Memory (OOM) dalam proses inferensi AI.
    """
    import gc
    
    # Paksa garbage collection
    collected = gc.collect()
    
    # Bersihkan cache CUDA jika tersedia
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.synchronize()
    except ImportError:
        pass
    
    logger = get_logger(__name__)
    memory_info = MemoryTracker.get_memory_usage()
    
    logger.info(
        f"Memory cleanup completed, collected {collected} objects",
        extra={'extra_fields': {
            'garbage_collected': collected,
            'memory_after_cleanup': memory_info
        }}
    )
    
    return collected


def log_startup_banner():
    """Log banner saat startup dengan informasi sistem"""
    logger = get_logger('app')
    
    banner = r"""
    ╔══════════════════════════════════════════════════════════════╗
    ║                                                              ║
    ║                   ██████╗ ███████╗████████╗                  ║
    ║                  ██╔═══██╗██╔════╝╚══██╔══╝                  ║
    ║                  ██║   ██║█████╗     ██║                     ║
    ║                  ██║   ██║██╔══╝     ██║                     ║
    ║                  ╚██████╔╝███████╗   ██║                     ║
    ║                   ╚═════╝ ╚══════╝   ╚═╝                     ║
    ║                                                              ║
    ║               DETECTAI - Gambling Detection System           ║
    ║                  Logging System Initialized                  ║
    ╚══════════════════════════════════════════════════════════════╝
    """
    
    for line in banner.strip().split('\n'):
        logger.info(line)
    
    # Waktu startup
    startup_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    logger.info(f"🕒 System startup at: {startup_time}")
    
    # Informasi memori
    try:
        memory_info = MemoryTracker.get_memory_usage()
        logger.info(f"💾 Initial memory usage: {memory_info['rss_mb']:.1f}MB")
        
        gpu_info = MemoryTracker.get_gpu_memory()
        if gpu_info:
            logger.info(f"🖥️  GPU memory: {gpu_info['allocated_mb']:.1f}MB allocated")
        else:
            logger.info("🖥️  GPU: Not available")
            
    except Exception as e:
        logger.warning(f"⚠️  Could not retrieve memory info: {e}")


def setup_log_rotation():
    """
    Setup rotasi log otomatis untuk mencegah masalah penggunaan disk
    """
    try:
        from config import Config
        import threading
        import time
        
        def log_rotator():
            """
            Worker background untuk mengecek ukuran file log
            """
            while True:
                try:
                    # Cek setiap 1 jam
                    time.sleep(3600)
                    
                    # Check ukuran log files
                    log_files = list(Config.LOG_FOLDER.glob('*.log'))
                    
                    for log_file in log_files:
                        if log_file.exists():
                            size_mb = log_file.stat().st_size / (1024 * 1024)
                            
                            # Log jika file besar
                            if size_mb > 10:  # 10MB threshold
                                logger = get_logger('app')
                                logger.warning(f"Large log file detected: {log_file.name} ({size_mb:.1f}MB)")
                
                except Exception as e:
                    logger.error(f"Log rotator error: {e}")
                    time.sleep(120)  # Hindari spam log jika error
        
        rotator_thread = threading.Thread(target=log_rotator, daemon=True)
        rotator_thread.start()
        
    except Exception:
        logger = get_logger('app')
        logger.error(f"⚠️  Gagal memulai log rotator: {e}")


# Initialize logging saat module di-import
setup_logging()
setup_log_rotation()

# Cetak banner startup dan info sistem
log_startup_banner()