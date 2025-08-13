"""
Aplikasi Flask untuk Deteksi Konten Judi
"""

import os
import time
import threading
from flask import Flask, render_template, request, jsonify, send_file, send_from_directory
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

# Impor konfigurasi aplikasi
from config import Config

# Impor utilitas untuk validasi file, manajemen file, dan manajemen sumber daya
from utils import FileValidator, FileManager, ResourceManager

# Impor sistem logging terbaru
from logging_config import (
    get_logger, get_processor_logger, get_model_logger,
    performance_monitor, log_memory_usage, cleanup_memory, 
    create_performance_logger, clear_old_logs
)
from models import create_model_manager, ModelLoadError, ModelManager
from processors import ImageProcessingService, VideoProcessingService

# Inisialisasi sistem logging terpusat dengan logger khusus untuk aplikasi, pemrosesan, dan model
logger = get_logger('app')
processor_logger = get_processor_logger()
model_logger = get_model_logger()


def create_app(config_name=None):
    """
    Factory function untuk membuat dan mengonfigurasi instance Flask app.
    Menggunakan pendekatan pemuatan model yang andal serta sistem logging yang ditingkatkan.
    """
    
    logger.info(f"Creating Flask app with config: {config_name}")
    
    # Membuat instance Flask
    app = Flask(__name__)
    Config.init_app(app)
    
    # Inisialisasi rate limiter
    disable_rate_limit = getattr(Config, 'DISABLE_RATE_LIMIT', False)
    # Jika rate limit dinonaktifkan (misalnya untuk pengembangan), gunakan batas yang sangat tinggi
    if disable_rate_limit:
        logger.info("Rate limiting disabled for development")
        limiter = Limiter(
            key_func=get_remote_address,
            default_limits=["1000 per second"],
            storage_uri="memory://"
        )
    else:
        # Gunakan konfigurasi rate limit dari app_config atau fallback default
        limiter = Limiter(
            key_func=get_remote_address,
            default_limits=Config.RATE_LIMIT_DEFAULT,
            storage_uri=getattr(Config, 'RATELIMIT_STORAGE_URL', 'memory://')
        )

    # Integrasikan rate limiter ke aplikasi
    limiter.init_app(app)
    
    # Inisialisasi manajemen file
    file_manager = FileManager()
    
    # Preload model saat aplikasi startup menggunakan pendekatan yang andal dan logging terstruktur
    global model_manager, image_service, video_service
    model_manager = None
    image_service = None
    video_service = None
    
    model_logger.info("=" * 60)
    model_logger.info("PRELOADING MODELS WITH SIMPLE RELIABLE APPROACH...")
    model_logger.info("=" * 60)
    
    try:
        # Pemuatan model awal disertai pelacakan performa
        with create_performance_logger("startup_simple_reliable_loading"):
            model_logger.info("Creating model manager with simple reliable loading...")
            model_manager = create_model_manager()  # Membuat dan mengelola semua model ML
            
            model_logger.info("Initializing processing services...")
            image_service = ImageProcessingService(model_manager)
            video_service = VideoProcessingService(model_manager)
            
        model_logger.info("=" * 60)
        model_logger.info("SUCCESS: All models loaded with SIMPLE RELIABLE approach!")
        model_logger.info("=" * 60)
        
        # Log model information
        model_info = model_manager.get_model_info()
        model_logger.info("Model information:", extra={'extra_fields': model_info})
        
    except Exception as e:
        model_logger.error("=" * 60)
        model_logger.error("CRITICAL ERROR: Failed to load models with simple approach!")
        model_logger.error(f"Error: {e}", exc_info=True)
        model_logger.error("=" * 60)
        model_logger.error("Application cannot start without models. Exiting...")
        raise RuntimeError(f"Cannot start application: Model loading failed: {e}")
    
    def get_models():
        """
        Mengembalikan instance model yang telah dimuat saat startup.

        Fungsi ini digunakan untuk mengakses model_manager, image_service, dan video_service 
        yang telah dipreload saat inisialisasi aplikasi. Jika model belum dimuat, 
        fungsi akan menghentikan eksekusi dengan RuntimeError.

        Returns:
            Tuple: (model_manager, image_service, video_service)

        Raises:
            RuntimeError: Jika model belum dimuat (seharusnya tidak terjadi setelah startup).
        """
        global model_manager, image_service, video_service
        
        if model_manager is None or image_service is None or video_service is None:
            raise RuntimeError("Models not preloaded - this should not happen!")
        
        return model_manager, image_service, video_service
    
    # ==================== ERROR HANDLERS ====================
    
    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(e):
        """
        Handler untuk error saat pengguna mengunggah file yang melebihi batas ukuran maksimum.
        Mengembalikan respons JSON dengan status HTTP 413 (Payload Too Large).
        """
        logger.warning(f"File too large error: {e}")
        return jsonify({
            'error': f'File too large. Maximum size is {Config.MAX_FILE_SIZE // (1024*1024)}MB.'
        }), 413
    
    @app.errorhandler(429)
    def handle_rate_limit(e):
        """
        Handler untuk error ketika pengguna melebihi batas permintaan (rate limit).
        Mengembalikan respons JSON dengan status HTTP 429 (Too Many Requests).
        """
        client_ip = get_remote_address()
        logger.warning(f"Rate limit exceeded for {client_ip}: {e}")
        return jsonify({
            'error': 'Rate limit exceeded. Please try again later.',
            'retry_after': getattr(e, 'retry_after', 60)
        }), 429
    
    @app.errorhandler(Exception)
    def handle_general_error(e):
        """
        Handler umum untuk semua jenis error yang tidak tertangani secara spesifik.
        Melakukan pencatatan error lengkap dan percobaan pembersihan memori.
        Mengembalikan respons JSON dengan status HTTP 500 (Internal Server Error).
        """
        logger.error(f"Unexpected error: {e}", exc_info=True)

        # Upaya pembersihan memori saat terjadi error tidak terduga
        try:
            cleanup_memory()
        except Exception as cleanup_error:
            logger.error(f"Cleanup error: {cleanup_error}")
        
        return jsonify({
            'error': 'Internal server error. Please try again later.',
            'timestamp': int(time.time())
        }), 500
    
    # ==================== UTILITY ROUTES ====================
    
    @app.route('/health')
    @performance_monitor("health_check")
    def health_check():
        """
        Endpoint untuk memeriksa status kesehatan aplikasi secara keseluruhan.

        Mengevaluasi:
        - Status pemuatan model (preloaded & siap digunakan)
        - Penggunaan memori (RAM dan GPU jika tersedia)
        - Konfigurasi logging dan fitur yang diaktifkan

        Returns:
            JSON response berisi status aplikasi, info model, memori, dan konfigurasi logging.
            Status akan menjadi 'degraded' jika model belum siap atau memori terlalu tinggi.
        """
        try:
            # Check model readiness
            models_ready = False
            model_info = {"status": "not_loaded"}
            
            try:
                global model_manager
                if model_manager and model_manager.is_ready():
                    models_ready = True
                    model_info = model_manager.get_model_info()
                    model_info["loading_method"] = "simple_reliable"
                else:
                    model_info = {"status": "not_ready", "loading_method": "simple_reliable"}
            except Exception as e:
                model_logger.warning(f"Model health check failed: {e}")
                model_info = {"status": "error", "error": str(e), "loading_method": "simple_reliable"}
            
            # System metrics
            from logging_config import MemoryTracker
            memory_info = MemoryTracker.get_memory_usage()
            gpu_info = MemoryTracker.get_gpu_memory()
            
            health_status = {
                'status': 'healthy',
                'timestamp': int(time.time()),
                'version': '1.1.0',
                'config': config_name,
                'models': model_info,
                'memory': {
                    'rss_mb': memory_info['rss_mb'],
                    'available_mb': memory_info['available_mb'],
                    'percent': memory_info['percent']
                },
                'logging': {
                    'files': ['app.log', 'error.log', 'processor.log', 'debug.log'],
                    'auto_cleanup': True,
                    'structured_format': True
                },
                'features': {
                    'simple_reliable_loading': True,
                    'improved_logging': True,
                    'log_file_separation': True,
                    'auto_log_cleanup': True,
                    'performance_monitoring': True,
                    'memory_management': True
                }
            }
            
            if gpu_info:
                health_status['gpu'] = gpu_info
            
            # Determine overall health
            if not models_ready:
                health_status['status'] = 'degraded'
                health_status['warnings'] = ['Models not ready']
            
            if memory_info['percent'] > 90:
                health_status['status'] = 'degraded'
                health_status.setdefault('warnings', []).append('High memory usage')
            
            # Log health check result
            logger.info("Health check completed", extra={'extra_fields': {
                'status': health_status['status'],
                'models_ready': models_ready,
                'memory_mb': memory_info['rss_mb']
            }})
            
            return jsonify(health_status)
            
        except Exception as e:
            logger.error(f"Health check failed: {e}", exc_info=True)
            return jsonify({
                'status': 'unhealthy',
                'error': str(e),
                'timestamp': int(time.time())
            }), 500
    
    @app.route('/logs/status', methods=['GET'])
    @performance_monitor("log_status")
    def log_status():
        """
        Endpoint untuk memeriksa status file log aplikasi.

        Mengecek apakah file log tersedia, ukuran masing-masing file, dan waktu modifikasi/kreasi.
        Memberikan gambaran total ukuran log dan konfigurasi logging yang aktif.

        Returns:
            JSON response berisi informasi masing-masing file log dan total ukurannya.
        """
        try:
            from pathlib import Path
            
            log_status = {
                'timestamp': int(time.time()),
                'log_folder': str(Config.LOG_FOLDER),
                'files': {},
                'total_size_mb': 0
            }
            
            log_files = ['app.log', 'error.log', 'processor.log', 'debug.log']
            
            for log_file in log_files:
                file_path = Config.LOG_FOLDER / log_file
                if file_path.exists():
                    stat = file_path.stat()
                    size_mb = stat.st_size / (1024 * 1024)
                    
                    log_status['files'][log_file] = {
                        'exists': True,
                        'size_mb': round(size_mb, 2),
                        'created': stat.st_ctime,
                        'modified': stat.st_mtime
                    }
                    log_status['total_size_mb'] += size_mb
                else:
                    log_status['files'][log_file] = {
                        'exists': False,
                        'size_mb': 0
                    }
            
            log_status['total_size_mb'] = round(log_status['total_size_mb'], 2)
            
            # Info konfigurasi logging
            log_status['config'] = {
                'structured_logging': True,
                'auto_cleanup_on_restart': True,
                'separate_files': True,
                'rotation_enabled': True
            }
            
            return jsonify(log_status)
            
        except Exception as e:
            logger.error(f"Log status error: {e}")
            return jsonify({
                'error': str(e),
                'timestamp': int(time.time())
            }), 500
    
    @app.route('/logs/clear', methods=['POST'])
    @performance_monitor("clear_logs")
    def clear_logs_endpoint():
        """
        Endpoint untuk membersihkan file log secara manual.

        Menghapus log yang sudah lama berdasarkan kebijakan internal
        (misalnya: ukuran, waktu, atau rotasi log).

        Returns:
            JSON response berisi jumlah file log yang berhasil dibersihkan.
        """
        try:
            cleared_count = clear_old_logs()
            
            logger.info(f"Manual log clearing completed: {cleared_count} files cleared")
            
            return jsonify({
                'status': 'success',
                'files_cleared': cleared_count,
                'timestamp': int(time.time())
            })
            
        except Exception as e:
            logger.error(f"Manual log clearing error: {e}")
            return jsonify({
                'status': 'error',
                'error': str(e),
                'timestamp': int(time.time())
            }), 500
    
    # ==================== MAIN ROUTES ====================
    
    @app.route('/')
    def home():
        logger.info("Home page accessed")
        return render_template('home.html')
    
    @app.route('/about')
    def about():
        logger.info("About page accessed")
        return render_template('about.html')
    
    @app.route('/detect')
    def detect():
        logger.info("Detect page accessed")
        return render_template('detect.html')
    
    # ==================== API ROUTES ====================
    
    @app.route('/upload', methods=['POST'])
    @limiter.limit(Config.RATE_LIMIT_UPLOAD)
    @performance_monitor("file_upload")
    def upload():
        """
        Endpoint untuk menangani unggahan file.

        Validasi:
        - Cek keberadaan dan nama file
        - Cek ekstensi dan MIME type
        - Bersihkan direktori hasil sebelumnya
        - Simpan file secara aman

        Returns:
            JSON: Informasi file yang berhasil diunggah (nama, tipe, ukuran, timestamp)
        """
        try:
            # Validasi keberadaan file dalam permintaan
            if 'file' not in request.files:
                logger.warning("Upload attempt without file")
                return jsonify({'error': 'No file uploaded'}), 400
            
            file = request.files['file']
            if not file or file.filename == '':
                logger.warning("Upload attempt with empty file")
                return jsonify({'error': 'Empty file'}), 400
            
            # Catat percobaan unggahan
            logger.info(f"File upload attempt: {file.filename}")
            
            # Validasi tipe file dalam MIME type
            if not FileValidator.is_allowed_file(file.filename):
                logger.warning(f"Invalid file type attempted: {file.filename}")
                return jsonify({
                    'error': f'File type not allowed. Supported: {", ".join(Config.ALLOWED_EXTENSIONS)}'
                }), 400
            
            if not FileValidator.validate_mimetype(file):
                logger.warning(f"Invalid MIME type for file: {file.filename}")
                return jsonify({'error': 'Invalid file format'}), 400
            
            # Bersihkan direktori hasil sebelumnya
            with ResourceManager.memory_monitor("clear_results"):
                if not file_manager.clear_directory(str(Config.RESULT_FOLDER)):
                    logger.warning("Failed to clear result directory")
            
            # Simpan file dengan pengukuran performa
            with create_performance_logger("save_upload_file", filename=file.filename):
                filename = file_manager.save_upload(file, str(Config.UPLOAD_FOLDER))
                if not filename:
                    logger.error("Failed to save uploaded file")
                    return jsonify({'error': 'Failed to save file'}), 500
            
            # Ambil informasi file
            file_path = Config.UPLOAD_FOLDER / filename
            file_info = file_manager.get_file_info(str(file_path))
            
            logger.info(f"File uploaded successfully: {filename} ({file_info.get('size', 0):.1f}MB)")
            
            return jsonify({
                'filename': filename,
                'type': file_info.get('type', 'unknown'),
                'size': file_info.get('size', 0),
                'extension': file_info.get('extension', ''),
                'timestamp': int(time.time())
            })
            
        except Exception as e:
            logger.error(f"Upload error: {e}", exc_info=True)
            return jsonify({
                'error': 'Upload failed. Please try again.',
                'timestamp': int(time.time())
            }), 500
    
    @app.route('/detect_file', methods=['POST'])
    @limiter.limit(Config.RATE_LIMIT_DETECT)
    @performance_monitor("file_detection")
    def detect_file():
        """
        Endpoint untuk mendeteksi konten pada file yang telah diunggah.

        Proses:
        - Validasi nama file
        - Ambil model yang telah dimuat sebelumnya
        - Lakukan deteksi berdasarkan tipe file (gambar/video)
        - Gunakan retry logic untuk error yang bisa dipulihkan (mis. error CUDA/memori)

        Returns:
            JSON: Hasil deteksi, waktu proses, dan jalur hasil file.
        """
        start_time = time.time()
        
        try:
            # Validasi permintaan JSON
            data = request.get_json()
            if not data or 'filename' not in data:
                logger.warning("Detection request without filename")
                return jsonify({'error': 'No filename provided'}), 400
            
            filename = data['filename']
            file_path = Config.UPLOAD_FOLDER / filename
            
            if not file_path.exists():
                logger.error(f"File not found for detection: {filename}")
                return jsonify({'error': 'File not found'}), 404
            
            # Catat model dimulai
            processor_logger.info(f"Starting detection for file: {filename}")
            
            # Ambil model yang telah dimuat
            try:
                model_manager_instance, image_service_instance, video_service_instance = get_models()
                processor_logger.info("Using preloaded models with simple reliable loading")
            except Exception as e:
                model_logger.error(f"Preloaded models not available: {e}")
                return jsonify({
                    'error': 'AI models are not available. Server may be starting up.',
                    'timestamp': int(time.time())
                }), 503
            
            # Catat penggunaan memori sebelum memproses
            log_memory_usage(processor_logger, f"before processing {filename}")
            
            # Memproses file dengan logika coba lagi
            file_info = file_manager.get_file_info(str(file_path))
            file_type = file_info.get('type', 'unknown')
            
            processor_logger.info(f"Processing {file_type} file: {filename}")
            
            # Retry logic untuk kestabilan
            max_retries = 1
            
            for attempt in range(max_retries + 1):
                try:
                    if attempt > 0:
                        processor_logger.info(f"Retrying detection for {filename} (attempt {attempt + 1})")
                        cleanup_memory()
                        time.sleep(1)
                    
                    with ResourceManager.memory_monitor(f"process_{file_type}", threshold_mb=1000):
                        if file_type == 'image':
                            with create_performance_logger("image_detection", filename=filename):
                                detection_text = image_service_instance.process_image(
                                    str(file_path), str(Config.RESULT_FOLDER)
                                )
                            
                            result_data = {
                                'result_path': "/static/results/result_frame.jpg",
                                'crop_path': "/static/results/cropped.jpg"
                            }
                            
                        elif file_type == 'video':
                            with create_performance_logger("video_detection", filename=filename):
                                detection_text = video_service_instance.process_video(
                                    str(file_path), str(Config.RESULT_FOLDER)
                                )
                            
                            result_data = {
                                'result_path': "/static/results/result_video.mp4",
                                'frame_path': "/static/results/result_frame.jpg"
                            }
                            
                        else:
                            processor_logger.error(f"Unsupported file type: {file_type}")
                            return jsonify({
                                'error': f'Unsupported file type: {file_type}',
                                'timestamp': int(time.time())
                            }), 400
                    break # Sukses, keluar dari loop
                    
                except Exception as e:
                    processor_logger.error(f"Detection attempt {attempt + 1} failed: {e}")
                    
                    if attempt == max_retries:
                        # Upaya terakhir gagal
                        return jsonify({
                            'error': f"Detection failed after {max_retries + 1} attempts: {str(e)}",
                            'timestamp': int(time.time())
                        }), 500
                    
                    # Periksa apakah kesalahan tersebut dapat dipulihkan
                    if "memory" in str(e).lower() or "CUDA" in str(e):
                        processor_logger.info("Memory/CUDA error detected, performing cleanup before retry")
                        cleanup_memory()
                        try:
                            import torch
                            if torch.cuda.is_available():
                                torch.cuda.empty_cache()
                                torch.cuda.ipc_collect()
                        except:
                            pass
            
            processing_time = time.time() - start_time
            
            # Mencatat penggunaan memori setelah pemrosesan
            log_memory_usage(processor_logger, f"after processing {filename}")
            
            # Mempersiapkan tanggapan 
            response_data = {
                'detection_text': detection_text,
                'type': file_type,
                'processing_time': f"{processing_time:.2f}",
                'timestamp': int(time.time()),
                'filename': filename,
                'models_preloaded': True,
                'loading_method': 'simple_reliable'
            }
            response_data.update(result_data)
            
            processor_logger.info(f"Detection completed for {filename} in {processing_time:.2f}s - Result: {detection_text[:100]}...")
            
            # Trigger cleanup untuk proses yang lama
            if processing_time > 120:  # 2 minutes
                threading.Thread(target=cleanup_memory, daemon=True).start()
            
            return jsonify(response_data)
            
        except Exception as e:
            processor_logger.error(f"Detection error: {e}", exc_info=True)
            
            # Pembersihan paksa pada kesalahan
            try:
                cleanup_memory()
            except Exception as cleanup_error:
                processor_logger.error(f"Cleanup error: {cleanup_error}")
            
            return jsonify({
                'error': f"Detection failed: {str(e)}",
                'timestamp': int(time.time())
            }), 500
    
    @app.route('/batch_detect', methods=['POST'])
    @limiter.limit("1 per 5 minutes")  # More restrictive for batch
    @performance_monitor("batch_detection")
    def batch_detect():
        """
        Endpoint untuk mendeteksi banyak file sekaligus (batch detection).

        Batasan:
        - Maksimal 5 file per permintaan
        - File harus sudah diunggah sebelumnya

        Proses:
        - Lakukan deteksi satu per satu dengan logging dan cleanup memori

        Returns:
            JSON: Hasil deteksi masing-masing file, total sukses/gagal.
        """
        try:
            data = request.get_json()
            filenames = data.get('filenames', [])
            
            if not filenames or len(filenames) > 5:  # Limit batch size
                logger.warning(f"Invalid batch size: {len(filenames)}")
                return jsonify({'error': 'Invalid batch size (max 5 files)'}), 400
            
            processor_logger.info(f"Starting batch detection for {len(filenames)} files")
            
            # Ambil model yang telah dimuat
            try:
                model_manager_instance, image_service_instance, video_service_instance = get_models()
            except Exception as e:
                # Jika model tidak tersedia, kembalikan error service unavailable
                return jsonify({
                    'error': 'Models not available',
                    'timestamp': int(time.time())
                }), 503
            
            results = []
            
            for i, filename in enumerate(filenames):
                processor_logger.info(f"Processing batch file {i+1}/{len(filenames)}: {filename}")
                
                try:
                    file_path = Config.UPLOAD_FOLDER / filename
                    if not file_path.exists():
                        results.append({'filename': filename, 'error': 'File not found', 'status': 'failed'})
                        continue # Lanjut ke file berikutnya
                    
                    file_info = file_manager.get_file_info(str(file_path))
                    file_type = file_info.get('type', 'unknown')
                    
                    # Proses file dengan pemantauan memori
                    start_time = time.time()
                    
                    if file_type == 'image':
                        detection_text = image_service_instance.process_image_with_retry(
                            str(file_path), str(Config.RESULT_FOLDER)
                        )
                    else:
                        detection_text = video_service_instance.process_video(
                            str(file_path), str(Config.RESULT_FOLDER)
                        )
                    
                    processing_time = time.time() - start_time
                    
                    results.append({
                        'filename': filename,
                        'detection_text': detection_text,
                        'type': file_type,
                        'processing_time': f"{processing_time:.2f}",
                        'status': 'success'
                    })
                    
                    processor_logger.info(f"Batch file {filename} completed in {processing_time:.2f}s")
                    
                    # Lakukan pembersihan memori di antara pemrosesan file
                    cleanup_memory()
                    
                except Exception as e:
                    # Tangani error per file agar proses batch tidak berhenti total
                    processor_logger.error(f"Batch processing error for {filename}: {e}")
                    results.append({
                        'filename': filename,
                        'error': str(e),
                        'status': 'failed'
                    })
            
            successful_count = len([r for r in results if r.get('status') == 'success'])
            
            processor_logger.info(f"Batch detection completed: {successful_count}/{len(filenames)} successful")
            
            return jsonify({
                'batch_results': results,
                'total_files': len(filenames),
                'successful': successful_count,
                'failed': len(filenames) - successful_count,
                'timestamp': int(time.time())
            })
            
        except Exception as e:
            # Tangani error level atas jika terjadi masalah pada proses batch secara keseluruhan
            processor_logger.error(f"Batch detection error: {e}", exc_info=True)
            return jsonify({
                'error': 'Batch processing failed',
                'details': str(e),
                'timestamp': int(time.time())
            }), 500
    
    # ==================== DOWNLOAD ROUTES ====================
    
    @app.route('/download')
    @performance_monitor("download_crop")
    def download_crop():
        """Mengunduh gambar hasil potongan"""
        try:
            # Tentukan path lengkap ke file yang akan diunduh
            crop_path = Config.RESULT_FOLDER / 'cropped.jpg'

            # Periksa apakah file tersebut ada
            if crop_path.exists():
                logger.info("Cropped image download initiated")
                return send_file(str(crop_path), as_attachment=True, download_name="cropped_detection.jpg")
            logger.warning("Cropped image not found for download")
            return jsonify({'error': 'Cropped image not found'}), 404
        except Exception as e:
            logger.error(f"Download crop error: {e}")
            return jsonify({'error': 'Download failed'}), 500
    
    @app.route('/download_result_video')
    @performance_monitor("download_result_video")
    def download_result_video():
        """Mengunduh video hasil deteksi"""
        try:
            video_path = Config.RESULT_FOLDER / 'result_video.mp4'
            if video_path.exists():
                logger.info("Result video download initiated")
                return send_file(
                    str(video_path), 
                    mimetype='video/mp4', 
                    as_attachment=True,
                    download_name='hasil_deteksi_video.mp4', 
                    conditional=True
                )
            logger.warning("Result video not found for download")
            return jsonify({'error': 'Result video not found'}), 404
        except Exception as e:
            logger.error(f"Download video error: {e}")
            return jsonify({'error': 'Download failed'}), 500
    
    @app.route('/download_result_image')
    @performance_monitor("download_result_image")
    def download_result_image():
        """Mengunduh gambar hasil deteksi"""
        try:
            image_path = Config.RESULT_FOLDER / 'result_frame.jpg'
            if image_path.exists():
                logger.info("Result image download initiated")
                return send_file(
                    str(image_path), 
                    mimetype='image/jpeg', 
                    as_attachment=True,
                    download_name='hasil_deteksi_gambar.jpg'
                )
            logger.warning("Result image not found for download")
            return jsonify({'error': 'Result image not found'}), 404
        except Exception as e:
            logger.error(f"Download image error: {e}")
            return jsonify({'error': 'Download failed'}), 500
    
    # ==================== STATIC FILE SERVING ====================
    
    @app.route('/static/uploads/<path:filename>')
    def serve_upload(filename):
        """Menyajikan file yang diunggah dengan pemeriksaan keamanan"""
        try:
            # Keamanan: pastikan nama file aman
            safe_filename = secure_filename(filename)
            
            file_path = Config.UPLOAD_FOLDER / safe_filename
            if not file_path.exists():
                return jsonify({'error': 'File not found'}), 404
                
            return send_from_directory(str(Config.UPLOAD_FOLDER), safe_filename)
        except Exception as e:
            logger.error(f"Serve upload error: {e}")
            return jsonify({'error': 'File access failed'}), 500
    
    @app.route('/static/results/<path:filename>')
    def serve_result(filename):
        """Menyajikan file hasil dengan pemeriksaan keamanan dan tipe MIME yang benar"""
        try:
            # Keamanan: pastikan nama file aman
            safe_filename = secure_filename(filename)
            
            file_path = Config.RESULT_FOLDER / safe_filename
            if not file_path.exists():
                logger.error(f"Result file not found: {safe_filename}")
                return jsonify({'error': 'Result not found'}), 404
            
            # Atur tipe MIME yang benar berdasarkan ekstensi file
            mime_type = None
            if safe_filename.endswith('.mp4'):
                mime_type = 'video/mp4'
                logger.info(f"Serving MP4 video: {safe_filename} with MIME type: {mime_type}")
            elif safe_filename.endswith('.jpg') or safe_filename.endswith('.jpeg'):
                mime_type = 'image/jpeg'
            elif safe_filename.endswith('.png'):
                mime_type = 'image/png'
            
            # Log serving attempt
            logger.info(f"Serving result file: {safe_filename}, MIME: {mime_type}")
            
            # Sajikan dengan tipe MIME yang sudah ditentukan
            if mime_type:
                return send_from_directory(
                    str(Config.RESULT_FOLDER), 
                    safe_filename,
                    mimetype=mime_type
                )
            else:
                return send_from_directory(str(Config.RESULT_FOLDER), safe_filename)
        except Exception as e:
            logger.error(f"Serve result error for {filename}: {e}")
            return jsonify({'error': 'File access failed'}), 500
    
    # ==================== CLEANUP ROUTES ====================
    
    @app.route('/cleanup', methods=['POST'])
    @limiter.limit("2 per minute")
    def manual_cleanup():
        """Endpoint untuk pembersihan manual oleh administrator"""
        try:
            with create_performance_logger("manual_cleanup"):
                # Bersihkan memori utama (RAM)
                cleanup_memory()
                
                # Bersihkan file-file sementara
                file_manager.cleanup_temp_files()
                
                # Paksa pembersihan model jika diperlukan
                if model_manager:
                    model_manager.force_cleanup()
            
            logger.info("Manual cleanup completed successfully")
            
            return jsonify({
                'status': 'success',
                'message': 'Cleanup completed',
                'timestamp': int(time.time())
            })
            
        except Exception as e:
            logger.error(f"Manual cleanup error: {e}")
            return jsonify({
                'status': 'error',
                'error': str(e),
                'timestamp': int(time.time())
            }), 500
    
    # ==================== SHUTDOWN HANDLER ====================
    
    @app.teardown_appcontext
    def cleanup_context(exception):
        """Membersihkan konteks aplikasi secara otomatis setelah setiap permintaan selesai."""
        if exception:
            logger.error(f"App context error: {exception}")
            try:
                cleanup_memory()
            except Exception as cleanup_error:
                logger.error(f"Context cleanup error: {cleanup_error}")
    
    return app


# ==================== APPLICATION ENTRY POINT ====================

def main():
    """Titik masuk aplikasi utama dengan pencatatan yang lebih baik"""
    try:
        # Dapatkan konfigurasi dari lingkungan
        config_name = os.environ.get('FLASK_CONFIG', 'development')
        
        logger.info(f"Starting DetectAI application in {config_name} mode")
        
        # Membuat dan mengonfigurasi aplikasi
        app = create_app(config_name)
        
        # Jalankan konfigurasi
        host = os.environ.get('FLASK_HOST', '0.0.0.0')
        port = int(os.environ.get('FLASK_PORT', 5000))
        debug = config_name == 'development'
        
        # Mencatat informasi sistem
        from logging_config import MemoryTracker
        memory_info = MemoryTracker.get_memory_usage()
        gpu_info = MemoryTracker.get_gpu_memory()
        
        logger.info(f"System resources - Memory: {memory_info['rss_mb']:.1f}MB, "
                    f"Available: {memory_info['available_mb']:.1f}MB")
        
        if gpu_info:
            logger.info(f"GPU Memory - Allocated: {gpu_info['allocated_mb']:.1f}MB, "
                        f"Cached: {gpu_info['cached_mb']:.1f}MB")
        
        logger.info(f"Server starting on http://{host}:{port}")
        logger.info("Logging system active with files:")
        logger.info("  📋 app.log     - General application logs")
        logger.info("  ❌ error.log   - Error logs only") 
        logger.info("  ⚙️  processor.log - Processing & model logs")
        logger.info("  🐛 debug.log   - Debug information")
        
        if config_name == 'production':
            logger.info("Production mode detected. Recommended setup:")
            logger.info(f"  gunicorn --bind {host}:{port} --workers 2 --threads 2 "
                        f"--timeout 900 --max-requests 1000 --max-requests-jitter 100 "
                        f"--preload 'app:create_app()'")
            logger.info("  Use nginx as reverse proxy with appropriate timeout settings")
        
        # Mulai aplikasi Flask
        app.run(
            host=host, 
            port=port, 
            debug=debug, 
            threaded=True,
            use_reloader=debug,
            processes=1
        )
        
    except Exception as e:
        logger.error(f"Application startup failed: {e}", exc_info=True)
        raise


if __name__ == '__main__':
    main()