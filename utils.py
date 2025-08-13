"""
Fungsi utilitas untuk validasi file, manajemen sumber daya, dan operasi umum.
Dirancang dengan efisiensi memori dan siap digunakan di produksi, mendukung model-model nyata.
"""
import os
import time
import hashlib
import threading
import mimetypes
from pathlib import Path
from contextlib import contextmanager
from typing import Optional, Tuple, Dict, Any
from werkzeug.utils import secure_filename
import tempfile
import shutil

from config import Config
from logging_config import get_logger, performance_monitor, log_memory_usage, cleanup_memory

logger = get_logger(__name__)


class FileValidator:
    """
    Utilitas untuk validasi file dengan pemeriksaan keamanan.
    """
    
    @staticmethod
    def is_allowed_file(filename: str) -> bool:
        """
        Memvalidasi mimetype file untuk memastikan kesesuaian dengan tipe yang diperbolehkan.
        
        Args:
            file: Objek file yang akan divalidasi.
            
        Returns:
            bool: True jika mimetype file valid, False jika tidak.
        """
        return ('.' in filename and 
                filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS)
    
    @staticmethod
    def validate_mimetype(file) -> bool:
        """
        Memvalidasi mimetype file untuk memastikan kesesuaian dengan tipe yang diperbolehkan.
        
        Args:
            file: Objek file yang akan divalidasi.
            
        Returns:
            bool: True jika mimetype file valid, False jika tidak.
        """
        if hasattr(file, 'content_type'):
            return file.content_type in Config.ALLOWED_MIMETYPES
        
        # Fallback ke mimetypes module
        mime_type, _ = mimetypes.guess_type(file.filename)
        return mime_type in Config.ALLOWED_MIMETYPES
    
    @staticmethod
    @performance_monitor("validate_file_content")
    def validate_file_content(filepath: str) -> bool:
        """
        Memvalidasi konten file dengan cara efisien menggunakan magic numbers untuk pemeriksaan tipe file.
        
        Args:
            filepath: Path ke file yang akan divalidasi.
            
        Returns:
            bool: True jika konten file valid berdasarkan signature, False jika tidak.
        """
        try:
            # Memeriksa apakah file kosong
            file_size = os.path.getsize(filepath)
            if file_size == 0:
                return False
            
            # Membaca header file untuk validasi magic number - hanya 32 byte pertama
            with open(filepath, 'rb') as f:
                header = f.read(32)
                
            # Daftar signature untuk file yang diperbolehkan
            file_signatures = {
                # JPEG
                b'\xff\xd8\xff': True,
                # PNG
                b'\x89PNG\r\n\x1a\n': True,
            }
            
            # Memeriksa apakah header file sesuai dengan signature yang dikenal
            for signature, is_valid in file_signatures.items():
                if header.startswith(signature):
                    return is_valid
            
            # Memeriksa untuk file video
            if b'ftyp' in header:  # MP4
                return True
            if header.startswith(b'RIFF') and b'AVI ' in header:  # AVI
                return True
            if b'ftypqt' in header:  # MOV
                return True
                
            logger.warning(f"Unknown file signature: {header[:8].hex()}")
            return False
            
        except Exception as e:
            logger.error(f"File validation error: {e}")
            return False


class FileManager:
    """
    Operasi file yang efisien dalam penggunaan memori dengan pembersihan yang tepat.
    """
    
    def __init__(self):
        """
        Inisialisasi objek FileManager
        """
        self._lock = threading.RLock()
        self._temp_files = set()
    
    @performance_monitor("clear_directory")
    def clear_directory(self, directory: str, max_retries: int = 3) -> bool:
        """
        Membersihkan direktori dengan efisiensi memori dan logika percobaan ulang (retry).
        
        Args:
            directory: Path direktori yang akan dibersihkan
            max_retries: Jumlah maksimal percobaan ulang jika gagal
            
        Returns:
            bool: True jika direktori berhasil dibersihkan, False jika gagal setelah retry
        """
        with self._lock:
            try:
                # Pastikan direktori ada sebelum mencoba membersihkan
                if not os.path.exists(directory):
                    return True
                
                for attempt in range(max_retries):
                    cleared = True
                    
                    # Proses file dalam batch untuk mencegah kelebihan penggunaan memori
                    batch_size = 10
                    files_to_remove = []
                    
                    try:
                        for filename in os.listdir(directory):
                            filepath = os.path.join(directory, filename)
                            if os.path.isfile(filepath):
                                files_to_remove.append(filepath)
                                
                                # Proses file dalam batch untuk menghindari penggunaan memori berlebihan
                                if len(files_to_remove) >= batch_size:
                                    if not self._remove_file_batch(files_to_remove):
                                        cleared = False
                                    files_to_remove.clear()
                        
                        # Hapus file yang tersisa setelah batch
                        if files_to_remove:
                            if not self._remove_file_batch(files_to_remove):
                                cleared = False
                        
                        if cleared:
                            logger.info(f"Successfully cleared directory: {directory}")
                            return True
                            
                    except OSError as e:
                        logger.warning(f"Directory listing error on attempt {attempt + 1}: {e}")
                        cleared = False
                    
                    if not cleared:
                        time.sleep(0.5)  # Tunggu sebelum mencoba lagi (retry)
                
                logger.error(f"Failed to clear directory after {max_retries} attempts: {directory}")
                return False
                
            except Exception as e:
                logger.error(f"Error clearing directory {directory}: {e}")
                return False
    
    def _remove_file_batch(self, file_paths: list) -> bool:
        """
        Menghapus batch file untuk mengurangi penggunaan memori.
        
        Args:
            file_paths: Daftar path file yang akan dihapus
            
        Returns:
            bool: True jika semua file berhasil dihapus, False jika ada yang gagal
        """
        success = True
        for filepath in file_paths:
            try:
                time.sleep(0.01)  # Delay kecil untuk mencegah beban sistem berlebihan
                os.remove(filepath)
                logger.debug(f"Removed file: {filepath}")
            except (PermissionError, OSError, FileNotFoundError) as e:
                logger.warning(f"Cannot remove {filepath}: {e}")
                success = False
        return success
    
    @performance_monitor("save_upload")
    def save_upload(self, file, upload_dir: str) -> Optional[str]:
        """
        Mengunggah file dengan efisiensi memori menggunakan streaming.
        
        Args:
            file: Objek file yang akan diunggah
            upload_dir: Direktori tujuan untuk menyimpan file
            
        Returns:
            Optional[str]: Nama file yang berhasil disimpan, atau None jika gagal
        """
        try:
            # Generate nama file yang aman
            original_name = secure_filename(file.filename)
            if not original_name:
                raise ValueError("Invalid filename")
                
            timestamp = int(time.time())
            name_hash = hashlib.md5(original_name.encode()).hexdigest()[:8]
            
            name, ext = os.path.splitext(original_name)
            secure_name = f"{name}_{timestamp}_{name_hash}{ext}"
            
            # Pastikan direktori tujuan ada
            os.makedirs(upload_dir, exist_ok=True)
            
            filepath = os.path.join(upload_dir, secure_name)
            
            # Simpan file dengan metode streaming untuk mengurangi penggunaan memori
            self._save_file_streaming(file, filepath)
            
            # Validasi file yang telah disimpan
            if not FileValidator.validate_file_content(filepath):
                os.remove(filepath)
                raise ValueError("Invalid file content detected")
            
            logger.info(f"File saved successfully: {secure_name}")
            return secure_name
            
        except Exception as e:
            logger.error(f"Error saving file: {e}")
            return None
    
    def _save_file_streaming(self, file, filepath: str, chunk_size: int = 8192):
        """
        Menyimpan file menggunakan metode streaming untuk mengurangi penggunaan memori.
        
        Args:
            file: Objek file yang akan disimpan
            filepath: Path tujuan untuk file yang disimpan
            chunk_size: Ukuran potongan (chunk) untuk streaming
        """
        with open(filepath, 'wb') as f:
            while True:
                chunk = file.read(chunk_size)
                if not chunk:
                    break
                f.write(chunk)
    
    @performance_monitor("get_file_info")
    def get_file_info(self, filepath: str) -> Dict[str, Any]:
        """
        Mendapatkan informasi file dengan efisiensi memori.
        
        Args:
            filepath: Path ke file yang ingin diambil informasinya
            
        Returns:
            Dict[str, Any]: Informasi terkait file seperti nama, tipe, ukuran, dll.
        """
        try:
            if not os.path.exists(filepath):
                return {}
            
            stat = os.stat(filepath)
            name = os.path.basename(filepath)
            ext = os.path.splitext(name)[1].lower()
            
            file_type = "video" if ext in [".mp4", ".avi", ".mov", ".mkv"] else "image"
            file_size = round(stat.st_size / (1024 * 1024), 2)  # MB
            
            return {
                'filename': name,
                'type': file_type,
                'size': file_size,
                'created': stat.st_ctime,
                'modified': stat.st_mtime,
                'extension': ext
            }
            
        except Exception as e:
            logger.error(f"Error getting file info for {filepath}: {e}")
            return {}
    
    @contextmanager
    def temporary_file(self, suffix: str = "", prefix: str = "detectai_"):
        """
        Context manager untuk membuat file sementara (temporary file) 
        dengan pembersihan otomatis setelah digunakan.

        Args:
            suffix (str): Sufiks nama file (misal: '.jpg', '.txt')
            prefix (str): Prefiks nama file (misal: 'detectai_')

        Yields:
            str: Path lengkap ke file sementara yang dibuat
        """
        temp_file = None
        try:
            fd, temp_file = tempfile.mkstemp(suffix=suffix, prefix=prefix, dir=Config.TEMP_FOLDER)
            os.close(fd)  # Close file descriptor
            
            self._temp_files.add(temp_file)
            logger.debug(f"Created temporary file: {temp_file}")
            
            yield temp_file
            
        finally:
            if temp_file and os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                    self._temp_files.discard(temp_file)
                    logger.debug(f"Cleaned up temporary file: {temp_file}")
                except Exception as e:
                    logger.warning(f"Failed to cleanup temporary file {temp_file}: {e}")
    
    def cleanup_temp_files(self):
        """
        Membersihkan semua file sementara yang telah dilacak sebelumnya.

        Digunakan sebagai metode eksplisit untuk menghapus file yang
        belum dibersihkan otomatis.
        """
        for temp_file in list(self._temp_files):
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
                    logger.debug(f"Cleaned up temp file: {temp_file}")
            except Exception as e:
                logger.warning(f"Failed to cleanup {temp_file}: {e}")
            finally:
                self._temp_files.discard(temp_file)
    
    def __del__(self):
        """
        Destructor untuk memastikan semua file sementara dibersihkan
        saat objek dihancurkan (garbage collected).
        """
        try:
            self.cleanup_temp_files()
        except:
            pass


class ResourceManager:
    """
    Manajer resource yang ditingkatkan dengan pemantauan penggunaan memori untuk model nyata
    """
    
    @staticmethod
    @contextmanager
    def video_capture(video_path: str):
        """
        Context manager untuk membuka file video secara aman dengan pemantauan memori.
        
        Args:
            video_path (str): Path ke file video
            
        Yields:
            cv2.VideoCapture: Objek VideoCapture yang sudah dibuka
        """
        import cv2
        cap = None
        try:
            logger.debug(f"Opening video: {video_path}")
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                raise ValueError(f"Cannot open video: {video_path}")
            yield cap
        finally:
            if cap is not None:
                cap.release()
                logger.debug(f"Released VideoCapture for {video_path}")
    
    @staticmethod
    @contextmanager
    def memory_monitor(operation_name: str, threshold_mb: int = 2000):
        """
        Context manager untuk memantau penggunaan memori selama eksekusi operasi.

        Jika penggunaan memori melebihi ambang batas, akan menampilkan peringatan dan
        menjalankan proses pembersihan memori.

        Args:
            operation_name (str): Nama operasi yang dimonitor (untuk logging)
            threshold_mb (int): Ambang batas perubahan memori dalam MB
        """
        from logging_config import MemoryTracker, log_memory_usage, cleanup_memory
        
        start_memory = MemoryTracker.get_memory_usage()
        log_memory_usage(logger, f"start {operation_name}")
        
        try:
            yield
        finally:
            end_memory = MemoryTracker.get_memory_usage()
            memory_delta = end_memory['rss_mb'] - start_memory['rss_mb']
            
            log_memory_usage(logger, f"end {operation_name}")
            
            if memory_delta > threshold_mb:
                logger.warning(f"High memory usage in {operation_name}: +{memory_delta:.1f}MB")
            
            # Force cleanup jika penggunaan memory terlalu tinggi untuk real models
            if end_memory['rss_mb'] > Config.MEMORY_CLEANUP_THRESHOLD_MB:
                logger.info("Triggering memory cleanup due to high usage")
                cleanup_memory()


class TextSimilarity:
    """
    Utilitas untuk menghitung kesamaan teks, digunakan dalam proses majority voting
    """
    
    @staticmethod
    def normalize_text(text: str) -> str:
        """
        Normalisasi teks dengan menghapus karakter non-alfanumerik dan menjadikannya huruf kecil.

        Args:
            text (str): Teks yang akan dinormalisasi

        Returns:
            str: Hasil teks yang telah dinormalisasi
        """
        return ''.join(c.lower() for c in text if c.isalnum())
    
    @staticmethod
    def levenshtein_distance(s1: str, s2: str) -> int:
        """
        Menghitung jarak Levenshtein (jumlah minimum operasi edit) antara dua string.

        Args:
            s1 (str): String pertama
            s2 (str): String kedua

        Returns:
            int: Nilai jarak Levenshtein antara dua string
        """
        if len(s1) < len(s2):
            return TextSimilarity.levenshtein_distance(s2, s1)
        
        if len(s2) == 0:
            return len(s1)
        
        previous_row = list(range(len(s2) + 1))
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row
        
        return previous_row[-1]
    
    @staticmethod
    def similarity(s1: str, s2: str) -> float:
        """
        Menghitung skor kesamaan antara dua string dengan skala 0 hingga 1.
        Skor 1 berarti identik, skor mendekati 0 berarti sangat berbeda.

        Args:
            s1 (str): String pertama  
            s2 (str): String kedua

        Returns:
            float: Nilai skor kemiripan (0.0 - 1.0)
        """
        if not s1 or not s2:
            return 0.0
        
        distance = TextSimilarity.levenshtein_distance(s1, s2)
        max_len = max(len(s1), len(s2))
        
        return 1 - (distance / max_len) if max_len > 0 else 0.0


class ModelResourceMonitor:
    """
    Monitor penggunaan resource (CPU, memori, GPU) khusus untuk inference model nyata.
    """
    
    @staticmethod
    @contextmanager
    def model_inference_monitor(model_name: str):
        """
        Context manager untuk memantau performa dan penggunaan resource selama inference model.

        Melaporkan durasi, penggunaan memori, serta penggunaan GPU jika tersedia.
        Secara otomatis akan memicu proses pembersihan memori jika lonjakan penggunaan terdeteksi.

        Args:
            model_name (str): Nama model yang sedang dijalankan

        Yields:
            None
        """
        from logging_config import MemoryTracker
        
        start_time = time.time()
        start_memory = MemoryTracker.get_memory_usage()
        start_gpu = MemoryTracker.get_gpu_memory()
        
        logger.debug(f"Starting {model_name} inference")
        
        try:
            yield
        finally:
            end_time = time.time()
            end_memory = MemoryTracker.get_memory_usage()
            end_gpu = MemoryTracker.get_gpu_memory()
            
            duration = end_time - start_time
            memory_delta = end_memory['rss_mb'] - start_memory['rss_mb']
            
            log_data = {
                'model': model_name,
                'duration_seconds': duration,
                'memory_delta_mb': memory_delta,
                'memory_start': start_memory,
                'memory_end': end_memory
            }
            
            if start_gpu and end_gpu:
                gpu_delta = end_gpu['allocated_mb'] - start_gpu['allocated_mb']
                log_data['gpu_delta_mb'] = gpu_delta
                log_data['gpu_start'] = start_gpu
                log_data['gpu_end'] = end_gpu
            
            logger.info(
                f"{model_name} inference completed in {duration:.2f}s",
                extra={'extra_fields': log_data}
            )
            
            # Pembersihan memori jika penggunaan melebihi ambang batas
            if memory_delta > 500:
                logger.info(f"High memory delta for {model_name}, triggering cleanup")
                cleanup_memory()


def validate_model_files():
    """
    Validasi kelengkapan file model untuk inference produksi.

    Memastikan bahwa file konfigurasi dan bobot model seperti Detectron2 serta
    direktori model telah tersedia di sistem.

    Raises:
        FileNotFoundError: Jika salah satu file atau direktori model tidak ditemukan

    Returns:
        bool: True jika semua file model telah tervalidasi
    """
    from pathlib import Path
    
    # Check file Detectron2
    if not Config.DETECTRON_CONFIG.exists():
        raise FileNotFoundError(f"Detectron config not found: {Config.DETECTRON_CONFIG}")
    
    if not Config.DETECTRON_WEIGHTS.exists():
        raise FileNotFoundError(f"Detectron weights not found: {Config.DETECTRON_WEIGHTS}")
    
    # Check direktori model
    if not Config.MODEL_FOLDER.exists():
        raise FileNotFoundError(f"Model directory not found: {Config.MODEL_FOLDER}")
    
    logger.info("All model files validated successfully")
    return True


def check_system_requirements():
    """
    Memeriksa kesesuaian sistem sebelum menjalankan model berukuran besar (real models).

    Pemeriksaan mencakup:
    - Total memori yang tersedia
    - Ketersediaan GPU
    - Jumlah core CPU

    Returns:
        Dict[str, Any]: Informasi detail tentang kondisi sistem saat ini
    """
    import psutil
    from logging_config import MemoryTracker
    
    # Check available memory
    memory_info = MemoryTracker.get_memory_usage()
    available_gb = memory_info['available_mb'] / 1024
    
    if available_gb < 8:  # Minimum 8GB untuk real models
        logger.warning(f"Low available memory: {available_gb:.1f}GB (recommended: 8GB+)")
    
    # Check GPU availability
    gpu_info = MemoryTracker.get_gpu_memory()
    if gpu_info:
        gpu_gb = gpu_info['allocated_mb'] / 1024
        logger.info(f"GPU detected with {gpu_gb:.1f}GB available")
    else:
        logger.warning("No GPU detected - models will run on CPU (slower)")
    
    # Check CPU cores
    cpu_count = psutil.cpu_count()
    if cpu_count < 4:
        logger.warning(f"Low CPU core count: {cpu_count} (recommended: 4+)")
    
    logger.info("System requirements check completed")
    return {
        'memory_gb': available_gb,
        'gpu_available': gpu_info is not None,
        'cpu_cores': cpu_count
    }