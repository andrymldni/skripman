"""
Modul untuk manajemen pemuatan model ML dengan pendekatan simple dan andal,
dilengkapi pengelolaan memori lanjutan untuk inference yang efisien.
"""

import threading
import time
import gc
import os
from typing import Optional, Dict, Any
from contextlib import contextmanager

from config import Config
from logging_config import get_logger, performance_monitor, log_memory_usage, cleanup_memory, create_performance_logger

logger = get_logger(__name__)


class ModelManager:
    """
    Singleton class untuk memuat dan mengelola model-model ML secara efisien.

    Mengimplementasikan pendekatan SIMPLE RELIABLE LOADING:
    - Memastikan model hanya dimuat sekali secara thread-safe
    - Optimasi penggunaan memori untuk inference
    - Dukungan untuk Detectron2 (objek deteksi), TrOCR (OCR), dan BERT/NLP (klasifikasi)
    """
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        """
        Inisialisasi ModelManager dan load model jika belum dilakukan.
        """
        if not hasattr(self, '_initialized') or not self._initialized:
            self._load_models()
            self._initialized = True
    
    def _load_models(self):
        """
        Memuat semua model dengan pendekatan efisien dan penanganan memori:
        - Detectron2 untuk object detection
        - TrOCR untuk optical character recognition
        - BERT-based classifier untuk teks klasifikasi
        
        Setelah setiap model berat dimuat, dilakukan pembersihan memori GPU dan CPU.
        """
        try:
            logger.info("Loading models with RELIABLE SIMPLE approach...")
            log_memory_usage(logger, "before model loading")
            
            # ===== STEP 1: Import library terkait model =====
            import torch
            from detectron2.config import get_cfg
            from detectron2.engine import DefaultPredictor
            from transformers import TrOCRProcessor, VisionEncoderDecoderModel
            from transformers import AutoTokenizer, AutoModelForSequenceClassification
            
            # ===== STEP 2: Setup device CPU atau GPU =====
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            logger.info(f"Using device: {self.device}")
            
            # ===== STEP 3: Load model object detection Detectron2 =====
            logger.info("Loading Detectron2 model...")
            cfg = get_cfg()
            
            if not Config.DETECTRON_CONFIG.exists():
                raise FileNotFoundError(f"Detectron2 config not found: {Config.DETECTRON_CONFIG}")
            
            cfg.merge_from_file(str(Config.DETECTRON_CONFIG))
            cfg.MODEL.ROI_HEADS.NUM_CLASSES = 1
            
            if not Config.DETECTRON_WEIGHTS.exists():
                raise FileNotFoundError(f"Detectron2 weights not found: {Config.DETECTRON_WEIGHTS}")
            
            cfg.MODEL.WEIGHTS = str(Config.DETECTRON_WEIGHTS)
            cfg.MODEL.ROI_HEADS.SCORE_THRESH_TEST = Config.DETECTION_THRESHOLD
            cfg.MODEL.DEVICE = self.device.type
            
            # Batasi alokasi GPU Detectron2 jika pakai CUDA
            if self.device.type == 'cuda':
                cfg.MODEL.DEVICE_CONFIG.GPU_MEM_USAGE = 0.7  # Batasi 70% penggunaan GPU
            
            self.predictor = DefaultPredictor(cfg)
            logger.info("✓ Detectron2 model loaded successfully")
            
            # MEMORY CLEANUP SETELAH MODEL BERAT LOADED
            cleanup_memory()
            
            # ===== STEP 4: Load model OCR TrOCR =====
            logger.info("Loading OCR model...")
            
            ocr_config = {}
            if torch.cuda.is_available():
                ocr_config = {
                    "low_cpu_mem_usage": True,
                    "device_map": "auto",
                    "max_memory": {0: "2GiB"} 
                }
            
            self.ocr_model = VisionEncoderDecoderModel.from_pretrained(
                Config.OCR_MODEL_NAME, **ocr_config
            ).to(self.device)
            
            self.ocr_processor = TrOCRProcessor.from_pretrained(Config.OCR_MODEL_NAME)
            logger.info("✓ OCR model loaded successfully")
            
            # MEMORY CLEANUP SETELAH OCR LOADED
            cleanup_memory()
            
            # ===== STEP 5: Load model NLP BERT Classifier =====
            logger.info("Loading NLP model...")
            nlp_config = {}
            if torch.cuda.is_available():
                nlp_config = {
                    "low_cpu_mem_usage": True,
                    "device_map": "auto",
                    "max_memory": {0: "1GiB"}
                }
            
            self.nlp_model = AutoModelForSequenceClassification.from_pretrained(
                Config.NLP_MODEL_NAME, **nlp_config
            ).to(self.device)
            
            self.nlp_tokenizer = AutoTokenizer.from_pretrained(Config.NLP_MODEL_NAME)
            logger.info("✓ NLP model loaded successfully")
            cleanup_memory()
            
            # ===== FINALIZATION =====
            logger.info("All models loaded successfully with RELIABLE SIMPLE approach!")
            log_memory_usage(logger, "after all models loaded")
            
            # Setup fitur tambahan (opsional, jika ada post-processing)
            self._setup_advanced_features()
            
        except Exception as e:
            logger.error(f"Error loading models with simple approach: {e}")
            raise ModelLoadError(f"Failed to load models: {e}")
    
    def _setup_advanced_features(self):
        """
        Menyiapkan fitur lanjutan setelah model berhasil dimuat.
        """
        try:
            logger.info("Menyiapkan fitur lanjutan...")

            # 1. Pengaturan manajemen memori
            self.memory_threshold_mb = 4000  # Batas maksimum memori: 4GB
            self._last_cleanup = time.time()
            self._cleanup_interval = 300  # Interval cleanup: 5 menit

            # 2. Optimisasi model untuk proses inference
            self._optimize_for_inference()

            # 3. Menjalankan thread latar belakang untuk cleanup berkala
            self._start_cleanup_thread()

            # 4. Pelacakan performa pemrosesan
            self._setup_performance_tracking()

            # 5. Pengaturan timeout operasi
            self._operation_timeout = 180  # Timeout maksimal per operasi: 3 menit

            logger.info("✓ Fitur lanjutan berhasil diinisialisasi")

        except Exception as e:
            logger.warning(f"Gagal menyiapkan fitur lanjutan (model tetap dapat digunakan): {e}")

    def _optimize_for_inference(self):
        """
        Melakukan optimisasi model untuk inference (evaluasi & penghematan memori).
        """
        try:
            if hasattr(self.ocr_model, 'eval'):
                self.ocr_model.eval()
            if hasattr(self.nlp_model, 'eval'):
                self.nlp_model.eval()
            
            # Nonaktifkan perhitungan gradien untuk menghemat memori
            import torch
            with torch.no_grad():
                torch.inference_mode(True)
                try:
                    for param in self.ocr_model.parameters():
                        param.requires_grad = False
                    for param in self.nlp_model.parameters():
                        param.requires_grad = False
                    logger.info("✓ Gradients disabled for inference")
                except Exception as e:
                    logger.warning(f"Could not disable gradients: {e}")
            
            # Optimisasi memori GPU jika tersedia
            if torch.cuda.is_available():
                try:
                    torch.cuda.set_per_process_memory_fraction(0.8)
                    torch.backends.cudnn.benchmark = True
                    torch.cuda.empty_cache()
                    logger.info("✓ GPU memory optimized")
                except Exception as e:
                    logger.warning(f"GPU optimization failed: {e}")
            
        except Exception as e:
            logger.warning(f"Model optimization failed (models still work): {e}")

    def _start_cleanup_thread(self):
        """
        Menjalankan thread latar belakang untuk melakukan cleanup memori secara berkala.
        """
        try:
            def cleanup_worker():
                """
                Fungsi worker yang dijalankan dalam thread.
                """
                while True:
                    try:
                        time.sleep(self._cleanup_interval)
                        current_time = time.time()
                        time_since_last_use = current_time - getattr(self, '_last_used', current_time)
                        
                        # Lakukan cleanup jika tidak digunakan selama 5 menit
                        if time_since_last_use > 300:
                            logger.info(f"Performing periodic cleanup (idle for {time_since_last_use:.1f}s)")
                            self._perform_memory_cleanup()
                            
                    except Exception as e:
                        logger.error(f"Cleanup worker error: {e}")
                        time.sleep(60)  # Tunggu lebih lama setelah error
            
            cleanup_thread = threading.Thread(target=cleanup_worker, daemon=True)
            cleanup_thread.start()
            logger.info("Background cleanup thread started")
        except Exception as e:
            logger.warning(f"Cleanup thread setup failed: {e}")
    
    def _setup_performance_tracking(self):
        """
        Menginisialisasi pelacakan performa inferensi model.
        """
        try:
            self._inference_count = 0
            self._total_inference_time = 0
            self._last_used = time.time()
            
            logger.info("Performance tracking initialized")
        except Exception as e:
            logger.warning(f"Performance tracking setup failed: {e}")

    def inference_with_timeout(self, operation_name, func, *args, **kwargs):
        """
        Menjalankan fungsi dengan batas waktu (timeout) tertentu.

        Args:
            operation_name (str): Nama operasi (untuk keperluan logging)
            func (callable): Fungsi yang akan dijalankan
            *args, **kwargs: Argumen untuk fungsi

        Returns:
            Hasil dari fungsi jika selesai tepat waktu

        Raises:
            TimeoutError: Jika waktu eksekusi melebihi batas
        """
        import concurrent.futures
        import functools
        
        logger.info(f"Running {operation_name} with timeout {self._operation_timeout}s")
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(func, *args, **kwargs)
            try:
                return future.result(timeout=self._operation_timeout)
            except concurrent.futures.TimeoutError:
                logger.error(f"{operation_name} timed out after {self._operation_timeout}s")
                # Force cleanup after timeout
                cleanup_memory()
                raise TimeoutError(f"{operation_name} operation timed out")

    def _perform_memory_cleanup(self):
        """
        Melakukan pembersihan memori (RAM & GPU).
        """
        try:
            import gc
            collected = gc.collect()
            
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                    
                    if hasattr(torch.cuda, 'ipc_collect'):
                        torch.cuda.ipc_collect()
            except Exception as cuda_error:
                logger.warning(f"CUDA cleanup error: {cuda_error}")
            
            self._last_cleanup = time.time()
            logger.info(f"Memory cleanup completed, collected {collected} objects")
            
            return collected
        except Exception as e:
            logger.error(f"Memory cleanup failed: {e}")
            return 0
    
    # ===== CONTEXT MANAGER UNTUK INFERENSI - FITUR LANJUTAN =====
    @contextmanager
    def inference_context(self, model_name: str = "unknown"):
        """
        Context manager untuk menjalankan inferensi secara efisien dengan manajemen memori.
        """
        start_time = time.time()
        self._last_used = time.time()
        
        # Cek penggunaan memori sebelum inferensi
        try:
            import psutil
            process = psutil.Process()
            memory_mb = process.memory_info().rss / 1024 / 1024
            
            if memory_mb > self.memory_threshold_mb:
                logger.info(f"Pre-inference cleanup triggered (mem: {memory_mb:.1f}MB)")
                self._perform_memory_cleanup()
        except Exception as e:
            logger.warning(f"Pre-inference memory check failed: {e}")
            pass
        
        try:
            yield # Jalankan proses inferensi
        except Exception as e:
            logger.error(f"Error during {model_name} inference: {e}")
            # Cleanup on error
            cleanup_memory()
            raise
        finally:
            # Tracking performa setelah inferensi
            duration = time.time() - start_time
            self._inference_count += 1
            self._total_inference_time += duration
            
            # Log untuk debugging
            logger.debug(f"{model_name} inference completed in {duration:.2f}s")
            
            # Cleanup tambahan jika inferensi berjalan lama
            if duration > 30:
                try:
                    logger.info(f"Long-running inference detected ({duration:.2f}s), performing cleanup")
                    import gc
                    gc.collect()
                    import torch
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                except Exception as cleanup_error:
                    logger.warning(f"Post-inference cleanup failed: {cleanup_error}")
    
    # ===== METODE KOMPATIBILITAS - TETAP SAMA SEPERTI VERSI SEBELUMNYA =====
    def is_ready(self) -> bool:
        """"
        Periksa apakah semua model telah dimuat dan siap digunakan.
        """
        try:
            return (hasattr(self, 'predictor') and 
                    hasattr(self, 'ocr_model') and 
                    hasattr(self, 'ocr_processor') and
                    hasattr(self, 'nlp_model') and 
                    hasattr(self, 'nlp_tokenizer'))
        except Exception as e:
            logger.error(f"is_ready check failed: {e}")
            return False
    
    def get_model_info(self) -> dict:
        """
        Mengembalikan informasi tentang model yang dimuat beserta statistik performa dan memori.
        """
        if not self.is_ready():
            return {"status": "not_ready"}

        memory_info = {}
        try:
            import psutil
            process = psutil.Process()
            memory_mb = process.memory_info().rss / 1024 / 1024
            memory_info = {
                "current_memory_mb": round(memory_mb, 1),
                "memory_threshold_mb": self.memory_threshold_mb
            }

            try:
                import torch
                if torch.cuda.is_available():
                    memory_info["gpu_memory_mb"] = round(torch.cuda.memory_allocated() / 1024 / 1024, 1)
                    memory_info["gpu_cached_mb"] = round(torch.cuda.memory_reserved() / 1024 / 1024, 1)
            except Exception as e:
                logger.warning(f"GPU memory info failed: {e}")
        except Exception as e:
            logger.warning(f"Memory info failed: {e}")
        
        avg_inference_time = 0
        if hasattr(self, '_inference_count') and self._inference_count > 0:
            avg_inference_time = self._total_inference_time / self._inference_count
        
        return {
            "status": "ready",
            "loading_method": "simple_reliable",
            "device": str(self.device),
            "models": {
                "detectron2": "loaded",
                "ocr": Config.OCR_MODEL_NAME,
                "nlp": Config.NLP_MODEL_NAME
            },
            "memory": memory_info,
            "performance": {
                "inference_count": getattr(self, '_inference_count', 0),
                "avg_inference_time_seconds": round(avg_inference_time, 2),
                "last_used": getattr(self, '_last_used', time.time())
            },
            "features": {
                "memory_optimization": True,
                "background_cleanup": True,
                "inference_context": True,
                "timeout_protection": True
            }
        }
    
    # ===== METODE LANJUTAN (ADVANCED METHODS) =====
    def force_cleanup(self):
        """
        Melakukan pembersihan memori secara paksa, termasuk GPU jika tersedia
        """
        logger.info("Force cleanup requested")
        self._perform_memory_cleanup()
        
        try:
            import torch
            if torch.cuda.is_available():
                # Jalankan garbage collection
                import gc
                gc.collect()
                
                # Kosongkan cache CUDA
                torch.cuda.empty_cache()
                
                # Jalankan IPC collect jika tersedia
                if hasattr(torch.cuda, 'ipc_collect'):
                    torch.cuda.ipc_collect()
                
                # Sinkronisasi GPU
                torch.cuda.synchronize()
                
                logger.info("GPU memory forcefully cleaned")
        except Exception as e:
            logger.warning(f"GPU force cleanup failed: {e}")
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """
        Mengambil statistik performa model dan penggunaan sumber daya saat ini
        """
        try:
            import psutil
            process = psutil.Process()
            
            stats = {
                "inference_count": getattr(self, '_inference_count', 0),
                "total_inference_time": round(getattr(self, '_total_inference_time', 0), 2),
                "avg_inference_time": 0,
                "memory_mb": round(process.memory_info().rss / 1024 / 1024, 1),
                "cpu_percent": round(process.cpu_percent(), 1),
                "last_used": getattr(self, '_last_used', time.time()),
                "uptime_minutes": round((time.time() - getattr(self, '_last_cleanup', time.time())) / 60, 1)
            }
            
            if getattr(self, '_inference_count', 0) > 0:
                stats["avg_inference_time"] = round(
                    getattr(self, '_total_inference_time', 0) / getattr(self, '_inference_count', 1), 
                    2
                )
            
            # Tambahkan info GPU jika tersedia
            try:
                import torch
                if torch.cuda.is_available():
                    stats["gpu_memory_mb"] = round(torch.cuda.memory_allocated() / 1024 / 1024, 1)
                    stats["gpu_cached_mb"] = round(torch.cuda.memory_reserved() / 1024 / 1024, 1)
                    stats["gpu_utilization"] = "N/A"  # Tidak ada API standar untuk utilization
            except Exception as e:
                logger.warning(f"GPU stats failed: {e}")
            
            return stats
            
        except Exception as e:
            logger.error(f"Performance stats error: {e}")
            return {"error": str(e)}
    
    def health_check(self) -> Dict[str, Any]:
        """
        Melakukan pengecekan kesehatan menyeluruh terhadap semua model
        """
        try:
            health_status = {
                "overall": "healthy",
                "models": {},
                "last_check": time.time()
            }
            
            # Cek model OCR
            try:
                import numpy as np
                # Create small test image for fast inference
                test_frame = np.zeros((100, 100, 3), dtype=np.uint8)
                with self.inference_context("detectron2_health_check"):
                    _ = self.predictor(test_frame)
                health_status["models"]["detectron2"] = "healthy"
            except Exception as e:
                error_msg = str(e)[:100]
                health_status["models"]["detectron2"] = f"failed: {error_msg}"
                health_status["overall"] = "degraded"
                logger.error(f"Detectron2 health check failed: {e}")
            
            # Cek model NLP
            try:
                from PIL import Image
                # Create small test image for fast inference
                test_image = Image.new('RGB', (100, 100), color='white')
                with self.inference_context("ocr_health_check"):
                    _ = self.ocr_processor(images=test_image, return_tensors="pt")
                health_status["models"]["ocr"] = "healthy"
            except Exception as e:
                error_msg = str(e)[:100]
                health_status["models"]["ocr"] = f"failed: {error_msg}"
                health_status["overall"] = "degraded"
                logger.error(f"OCR health check failed: {e}")
            
            # Test NLP
            try:
                with self.inference_context("nlp_health_check"):
                    _ = self.nlp_tokenizer("test", return_tensors="pt")
                health_status["models"]["nlp"] = "healthy"
            except Exception as e:
                error_msg = str(e)[:100]
                health_status["models"]["nlp"] = f"failed: {error_msg}"
                health_status["overall"] = "degraded"
                logger.error(f"NLP health check failed: {e}")
            
            # Tambahkan info memori sistem
            try:
                import psutil
                memory_info = psutil.virtual_memory()
                health_status["memory"] = {
                    "total_gb": round(memory_info.total / (1024**3), 1),
                    "available_gb": round(memory_info.available / (1024**3), 1),
                    "percent_used": memory_info.percent
                }
                
                if memory_info.percent > 90:
                    health_status["overall"] = "degraded"
                    health_status.setdefault("warnings", []).append("High memory usage")
            except Exception as e:
                logger.warning(f"Memory info failed in health check: {e}")
            
            return health_status
            
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                "overall": "critical",
                "error": str(e),
                "last_check": time.time()
            }

class ModelLoadError(Exception):
    """
    Exception khusus untuk error saat proses loading model
    """
    pass


def create_model_manager() -> ModelManager:
    """
    Factory function untuk membuat dan inisialisasi model manager
    """
    try:
        logger.info("Creating model manager with SIMPLE RELIABLE approach...")
        manager = ModelManager()
        if not manager.is_ready():
            raise ModelLoadError("Model manager initialization failed")
        logger.info("✓ Model manager created successfully!")
        return manager
    except Exception as e:
        logger.error(f"Failed to create model manager: {e}")
        raise