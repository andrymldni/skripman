"""
Modul pemrosesan gambar dan video.

Menggabungkan logika asli dari versi sebelumnya dengan context-aware 
model inference untuk efisiensi memori selama pemrosesan.
"""

import os
import time
import threading
import gc
from typing import Optional, Tuple, Dict, Any, List
from pathlib import Path

import cv2
import torch
import numpy as np
from PIL import Image

from config import Config
from logging_config import get_logger, performance_monitor, log_memory_usage, cleanup_memory, create_performance_logger
from models import ModelManager

logger = get_logger(__name__)


class ImageProcessor:
    """
    Utility class untuk pemrosesan gambar.
    """
    
    @staticmethod
    def resize_if_needed(image, max_width: int = 800, max_height: int = 600):
        """Resize image sambil mempertahankan aspect ratio"""
        height, width = image.shape[:2]
        
        if width > max_width or height > max_height:
            ratio = min(max_width / width, max_height / height)
            new_width = int(width * ratio)
            new_height = int(height * ratio)
            return cv2.resize(image, (new_width, new_height))
        return image
    
    @staticmethod
    def enhance_for_ocr(image):
        """
        Preprocessing gambar untuk meningkatkan akurasi OCR.
        
        Tahapan:
        - Resize ke ukuran optimal jika terlalu besar.
        - Konversi ke grayscale.
        - CLAHE untuk peningkatan kontras lokal.
        - Gaussian blur untuk reduksi noise ringan.
        - Penajaman menggunakan kernel kustom.
        - Konversi kembali ke RGB untuk kompatibilitas model.
        """
        h, w = image.shape[:2]
        if w > 400 or h > 300:
            scale = min(400/w, 300/h)
            image = cv2.resize(image, (int(w*scale), int(h*scale)))
        
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(4, 4))
        enhanced = clahe.apply(gray)
        blur = cv2.GaussianBlur(enhanced, (3, 3), 0)
        
        # Kernel penajaman yang disesuaikan
        kernel = np.array([
            [-0.5, -0.5, -0.5], 
            [-0.5,  5.0, -0.5], 
            [-0.5, -0.5, -0.5]
        ])
        sharpened = cv2.filter2D(blur, -1, kernel)
        
        return cv2.cvtColor(sharpened, cv2.COLOR_GRAY2RGB)


# ===== TEXT RENDERING WITH BACKGROUND FOR READABILITY =====
def draw_detection_text(
    image, 
    text, 
    position, 
    font_scale=0.7, 
    thickness=2, 
    text_color=(255, 255, 255), 
    bg_color=(0, 0, 0), 
    padding=5, 
    with_shadow=True
):
    """
    Gambar teks pada gambar dengan latar belakang solid agar lebih mudah dibaca.

    Args:
        image (np.ndarray): Gambar target (OpenCV format).
        text (str): Teks yang ingin ditampilkan.
        position (Tuple[int, int]): Koordinat kiri-bawah teks (x, y).
        font_scale (float): Ukuran font.
        thickness (int): Ketebalan font.
        text_color (Tuple[int, int, int]): Warna teks dalam format BGR.
        bg_color (Tuple[int, int, int]): Warna latar belakang teks.
        padding (int): Jarak antara teks dan tepi latar belakang.
        with_shadow (bool): Tambahkan bayangan hitam di belakang teks.

    Returns:
        int: Y-coordinate bagian atas teks, berguna untuk meletakkan teks berikutnya.
    """
    font = cv2.FONT_HERSHEY_SIMPLEX
    
    # Hitung ukuran teks dan baseline-nya
    (text_width, text_height), baseline = cv2.getTextSize(text, font, font_scale, thickness)
    
    x, y = position
    bg_x1, bg_y1 = x - padding, y - text_height - padding
    bg_x2, bg_y2 = x + text_width + padding, y + padding
    
    # Gambar latar belakang teks (solid)
    cv2.rectangle(image, (bg_x1, bg_y1), (bg_x2, bg_y2), bg_color, cv2.FILLED)
    
    # Tambahkan garis tepi halus pada background
    cv2.rectangle(image, (bg_x1, bg_y1), (bg_x2, bg_y2), (128, 128, 128), 1)
    
    # Tambahkan shadow jika diperlukan
    if with_shadow:
        cv2.putText(image, text, (x+1, y-1), font, font_scale, (0, 0, 0), thickness)
    
    # Tampilkan teks utama
    cv2.putText(image, text, (x, y), font, font_scale, text_color, thickness)
    
    return bg_y1


def is_significant_frame(prev_frame, curr_frame, threshold=0.7):
    """
    Membandingkan dua frame berdasarkan histogram warna untuk mendeteksi perubahan signifikan.

    Args:
        prev_frame (np.ndarray): Frame sebelumnya (BGR).
        curr_frame (np.ndarray): Frame saat ini (BGR).
        threshold (float): Ambang batas korelasi histogram (default 0.7).

    Returns:
        bool: True jika perbedaan frame signifikan (di bawah threshold).
    """
    # Downscale untuk percepat perbandingan histogram
    h, w = prev_frame.shape[:2]
    if w > 320 or h > 240:
        scale = min(320/w, 240/h)
        prev_small = cv2.resize(prev_frame, (int(w*scale), int(h*scale)))
        curr_small = cv2.resize(curr_frame, (int(w*scale), int(h*scale)))
    else:
        prev_small = prev_frame
        curr_small = curr_frame

    # Hitung histogram warna 3 channel (RGB) dengan 6 bin per channel
    prev_hist = cv2.calcHist([prev_small], [0, 1, 2], None, [6, 6, 6],
                            [0, 256, 0, 256, 0, 256])
    curr_hist = cv2.calcHist([curr_small], [0, 1, 2], None, [6, 6, 6],
                            [0, 256, 0, 256, 0, 256])
    
    # Bandingkan histogram menggunakan metode korelasi
    similarity = cv2.compareHist(prev_hist, curr_hist, cv2.HISTCMP_CORREL)
    return similarity < threshold


def enhance_frame_for_watermark_detection(frame):
    """
    Meningkatkan visibilitas frame untuk deteksi watermark dengan peningkatan kontras.

    Args:
        frame (np.ndarray): Gambar/frame input dalam format BGR.

    Returns:
        np.ndarray: Gambar yang telah ditingkatkan (BGR).
    """
    # Konversi dari BGR ke LAB (lebih sensitif terhadap pencahayaan)
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    
    # Pisahkan channel L (lightness), A, dan B
    l, a, b = cv2.split(lab)
    
    # Tingkatkan kontras pada channel L menggunakan CLAHE
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    cl = clahe.apply(l)
    
    # Gabungkan kembali channel setelah peningkatan
    limg = cv2.merge((cl, a, b))
    
    # Konversi kembali ke BGR untuk keperluan pemrosesan lanjutan
    enhanced = cv2.cvtColor(limg, cv2.COLOR_LAB2BGR)
    
    return enhanced


def process_frame(model_manager, frame, display_frame=None, save_result=False, 
                return_frame=False, return_crop=False, collect_results=False, 
                results_buffer=None, prefer_speed=False):
    """
    Proses utama untuk satu frame:
    - Deteksi watermark menggunakan Detectron2
    - Ekstraksi teks dengan OCR (TrOCR)
    - Klasifikasi isi teks dengan NLP (BERT)
    - Hasil dikembalikan dengan opsional crop dan anotasi
    
    Menggunakan context manager untuk efisiensi memori.
    """
    if display_frame is None:
        display_frame = frame.copy()
    
    # Resize jika preferensi kecepatan dan ukuran besar
    if prefer_speed and (frame.shape[1] > 1280 or frame.shape[0] > 720):
        scale = min(1280 / frame.shape[1], 720 / frame.shape[0])
        inference_frame = cv2.resize(frame, (int(frame.shape[1] * scale), int(frame.shape[0] * scale)))
        scaling_applied = True
    else:
        inference_frame = frame
        scaling_applied = False
    
    # Tingkatkan kualitas frame untuk deteksi jika tidak prioritas kecepatan
    nhanced_frame = inference_frame if prefer_speed else enhance_frame_for_watermark_detection(inference_frame)
    
    # ==== DETEKSI WATERMARK DENGAN DETECTRON2 ====
    with model_manager.inference_context("detectron2"):
        with torch.no_grad():
            outputs = model_manager.predictor(enhanced_frame)
            instances = outputs["instances"].to("cpu")
            boxes = instances.pred_boxes.tensor.numpy()

    crop_img = None # Inisialisasi crop kosong
    
    # Hitung skala koordinat agar cocok dengan display_frame
    disp_h, disp_w = display_frame.shape[:2]
    orig_h, orig_w = frame.shape[:2]
    scale_x = disp_w / orig_w
    scale_y = disp_h / orig_h

    if len(boxes) > 0:
        # Ambil box pertama (deteksi paling signifikan)
        x1, y1, x2, y2 = boxes[0].astype(int)

        # Konversi kembali skala koordinat jika resize dilakukan
        if scaling_applied:
            scale_factor = min(1280 / frame.shape[1], 720 / frame.shape[0])
            x1 = int(x1 / scale_factor)
            y1 = int(y1 / scale_factor)
            x2 = int(x2 / scale_factor)
            y2 = int(y2 / scale_factor)
        
        # Tambahkan padding ke bounding box
        box_width = x2 - x1
        box_height = y2 - y1
        padding_x = int(box_width * Config.PADDING_HORIZONTAL)
        padding_y = int(box_height * Config.PADDING_VERTICAL)
        
        x1_padded = max(0, x1 - padding_x)
        y1_padded = max(0, y1 - padding_y)
        x2_padded = min(frame.shape[1], x2 + padding_x)
        y2_padded = min(frame.shape[0], y2 + padding_y)
        
        crop_img = frame[y1_padded:y2_padded, x1_padded:x2_padded]
        
        if crop_img.size > 0:
            # ==== PREPROCESSING UNTUK OCR ====
            enhanced_crop = ImageProcessor.enhance_for_ocr(crop_img)
            pil_crop = Image.fromarray(cv2.cvtColor(crop_img, cv2.COLOR_BGR2RGB))
            pil_enhanced = Image.fromarray(enhanced_crop)
            
            if save_result:
                crop_save_path = os.path.join(Config.RESULT_FOLDER, "cropped.jpg")
                pil_crop.save(crop_save_path)

            # Konversi koordinat bounding box ke skala display
            disp_x1, disp_y1 = int(x1_padded * scale_x), int(y1_padded * scale_y)
            disp_x2, disp_y2 = int(x2_padded * scale_x), int(y2_padded * scale_y)

            # ===== OCR INFERENCE dengan CONTEXT =====
            with model_manager.inference_context("ocr"):
                pixel_values = model_manager.ocr_processor(images=pil_enhanced, return_tensors="pt").pixel_values.to(model_manager.device)
                with torch.no_grad():
                    max_ocr_length = 20 if prefer_speed else 30
                    generated_ids = model_manager.ocr_model.generate(pixel_values, max_length=max_ocr_length)
                ocr_text = model_manager.ocr_processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
                
                # Hapus tensor dari memori
                del pixel_values, generated_ids

            # ==== LOGIKA PENGULANGAN (RETRY) JIKA HASIL OCR BURUK ====
            if (not ocr_text or len(ocr_text.strip()) < 2) and not prefer_speed:
                _, binary = cv2.threshold(cv2.cvtColor(crop_img, cv2.COLOR_BGR2GRAY), 127, 255, cv2.THRESH_BINARY)
                binary_rgb = cv2.cvtColor(binary, cv2.COLOR_GRAY2RGB)
                pil_binary = Image.fromarray(binary_rgb)
                
                with model_manager.inference_context("ocr_retry"):
                    pixel_values = model_manager.ocr_processor(images=pil_binary, return_tensors="pt").pixel_values.to(model_manager.device)
                    with torch.no_grad():
                        generated_ids = model_manager.ocr_model.generate(pixel_values, max_length=max_ocr_length)
                    ocr_text = model_manager.ocr_processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
                    del pixel_values, generated_ids

            # ==== KLASIFIKASI TEKS MENGGUNAKAN NLP ====
            if ocr_text and len(ocr_text.strip()) > 0:
                with model_manager.inference_context("nlp"):
                    inputs = model_manager.nlp_tokenizer(ocr_text, return_tensors="pt", truncation=True, padding=True).to(model_manager.device)
                    with torch.no_grad():
                        output = model_manager.nlp_model(**inputs)
                    probs = torch.nn.functional.softmax(output.logits, dim=1)
                    pred = torch.argmax(probs).item()
                    conf_nlp = probs[0][pred].item()
                    
                    # Hapus tensor dari memori
                    del inputs, output, probs

                label_nlp = {0: "Bukan", 1: "Judi"}[pred]
                color = (0, 255, 0) if label_nlp == "Bukan" else (0, 0, 255)
                
                # ==== MENYIMPAN HASIL (OPSIONAL) ====
                if collect_results and results_buffer is not None:
                    results_buffer.append((ocr_text, label_nlp, conf_nlp))

                # ==== PENAMBAHAN ANOTASI PADA FRAME ====
                frame_with_annotation = display_frame.copy()
                cv2.rectangle(frame_with_annotation, (disp_x1, disp_y1), (disp_x2, disp_y2), color, 2)
                
                # Warna latar teks berdasarkan hasil klasifikasi
                text_bg_color = (0, 0, 160) if label_nlp == "Judi" else (0, 100, 0)  # Merah tua atau hijau tua
                text_color = (255, 255, 255)  # Putih
                
                # Posisi awal teks
                text_x = disp_x1 + 5
                text_y = disp_y1 - 10
                
                # Gambar label dengan latar belakang berwarna
                y_pos = draw_detection_text(
                    frame_with_annotation, 
                    f"{label_nlp}: {ocr_text}", 
                    (text_x, text_y), 
                    font_scale=0.6, 
                    thickness=2, 
                    text_color=text_color,
                    bg_color=text_bg_color,
                    padding=5
                )
                
                # Gambar skor kepercayaan di atas label
                draw_detection_text(
                    frame_with_annotation, 
                    f"Conf: {conf_nlp:.2f}", 
                    (text_x, y_pos - 5),
                    font_scale=0.6, 
                    thickness=2,
                    text_color=text_color,
                    bg_color=text_bg_color,
                    padding=5
                )

                if save_result:
                    result_frame_path = os.path.join(Config.RESULT_FOLDER, "result_frame.jpg")
                    cv2.imwrite(result_frame_path, frame_with_annotation)

                # ==== LOGIKA RETURN UTAMA ====
                if return_frame:
                    result = (
                        f"\"{ocr_text}\" merupakan kata yang mengandung promosi judi online." if label_nlp == "Judi"
                        else f"\"{ocr_text}\" bukan merupakan promosi judi online.",
                        True,
                        conf_nlp,
                        frame_with_annotation
                    )
                    if return_crop:
                        result = result + (crop_img,)
                    return result

                if label_nlp == "Judi":
                    return f"\"{ocr_text}\" merupakan kata yang mengandung promosi judi online.", True
                else:
                    return f"\"{ocr_text}\" bukan merupakan promosi judi online.", True
            else:
                # ==== PENANGANAN KASUS TEKS TIDAK TERBACA ====
                if return_frame:
                    result = ("Watermark terdeteksi tetapi teks tidak terbaca.", False, 0, display_frame)
                    if return_crop:
                        result = result + (crop_img,)
                    return result
                return "Watermark terdeteksi tetapi teks tidak terbaca.", True
        else:
            if return_frame:
                result = ("Deteksi watermark tidak valid.", False, 0, display_frame)
                if return_crop:
                    result = result + (None,)
                return result
            return "Deteksi watermark tidak valid.", False

    # ==== KASUS TIDAK ADA DETEKSI ====
    if return_frame:
        result = ("Tidak ada watermark terdeteksi.", False, 0, display_frame)
        if return_crop:
            result = result + (None,)
        return result

    return "Tidak ada watermark terdeteksi.", False


def apply_majority_voting(ocr_results):
    """
    Fungsi majority voting untuk menentukan kesimpulan akhir dari hasil OCR multi-frame.
    """
    # Jika tidak ada hasil OCR sama sekali
    if not ocr_results:
        return "Tidak ada watermark terdeteksi."
    
    # Filter hasil yang memiliki teks terbaca dan panjangnya lebih dari 1 karakter
    filtered_results = [(text, label, conf) for text, label, conf in ocr_results if text and len(text.strip()) > 1]
    
    if not filtered_results:
        return "Tidak ada watermark terdeteksi yang dapat dibaca dengan jelas."
    
    def normalize_text(text):
        # Normalisasi teks: hilangkan karakter non-alfanumerik dan ubah menjadi huruf kecil
        return ''.join(c.lower() for c in text if c.isalnum())
    
    text_groups = {} # Menyimpan klaster teks hasil normalisasi
    
    # Kelompokkan hasil berdasarkan teks yang telah dinormalisasi
    for text, label, conf in filtered_results:
        norm_text = normalize_text(text)
        if not norm_text:
            continue # Lewati jika teks hasil normalisasi kosong
            
        found_match = False
        for key in list(text_groups.keys()):
            if norm_text == key:
                # Tambahkan data ke kelompok yang sudah ada
                text_groups[key]['count'] += 1
                if label == "Judi":
                    text_groups[key]['judi_count'] += 1
                    # Simpan confidence tertinggi untuk label "Judi"
                    text_groups[key]['conf'] = max(text_groups[key]['conf'], conf)
                text_groups[key]['texts'].append(text)
                found_match = True
                break
                
        if not found_match:
            # Buat kelompok baru jika belum ada yang cocok
            text_groups[norm_text] = {
                'texts': [text],
                'count': 1,
                'judi_count': 1 if label == "Judi" else 0,
                'conf': conf if label == "Judi" else 0
            }
    
    # Ubah dictionary menjadi list klaster, lalu urutkan berdasarkan jumlah kemunculan, jumlah label "Judi", dan confidence
    clusters = list(text_groups.values())
    clusters.sort(key=lambda x: (x['count'], x['judi_count'], x['conf']), reverse=True)
    
    if clusters:
        best_cluster = clusters[0]
        # Ambil teks paling sering muncul dari klaster terbaik
        most_common_text = max(set(best_cluster['texts']), key=best_cluster['texts'].count)
        
        # Tentukan apakah mayoritas label pada klaster adalah "Judi"
        is_gambling = best_cluster['judi_count'] > best_cluster['count'] / 2
        
        if is_gambling:
            return f"\"{most_common_text}\" merupakan kata yang mengandung promosi judi online. (Terdeteksi di {best_cluster['count']} frame dengan tingkat keyakinan {best_cluster['conf']:.2f})"
        else:
            return f"\"{most_common_text}\" bukan merupakan promosi judi online. (Terdeteksi di {best_cluster['count']} frame)"
    
    # Jika tidak ada klaster yang konsisten
    return "Tidak ada watermark terdeteksi yang konsisten."


class ImageProcessingService:
    """
    Layanan untuk pemrosesan gambar tunggal dengan optimasi penggunaan memori.
    """
    
    def __init__(self, model_manager: ModelManager):
        self.model_manager = model_manager
    
    @performance_monitor("process_image")
    def process_image(self, image_path: str, result_folder: str) -> str:
        """
        Memproses satu gambar menggunakan model, dengan penanganan memori secara eksplisit.
        """
        try:
            # Bersihkan memori sebelum proses
            gc.collect()
            
            # Baca gambar dari path
            frame = cv2.imread(image_path)
            if frame is None:
                raise ValueError("Cannot read image file")
            
            # Resize jika diperlukan untuk ditampilkan
            display_frame = ImageProcessor.resize_if_needed(frame)

            # Proses deteksi pada frame
            detection_text, result_saved = process_frame(
                self.model_manager, frame, display_frame=display_frame, save_result=True
            )
            
            # Bersihkan memori setelah proses
            gc.collect()
            
            return detection_text
            
        except Exception as e:
            logger.error(f"Image processing error: {e}")
            # Bersihkan memori saat error
            gc.collect()
            return f"Error processing image: {str(e)}"
    
    def process_image_with_retry(self, image_path: str, result_folder: str, max_retries: int = 2) -> str:
        """
        Memproses gambar dengan mekanisme retry jika terjadi kegagalan, terutama karena masalah memori.
        """
        
        for attempt in range(max_retries + 1):
            try:
                if attempt > 0:
                    logger.info(f"Retrying image processing (attempt {attempt + 1}/{max_retries + 1})")
                    # Bersihkan memori sebelum mencoba ulang
                    cleanup_memory()
                    time.sleep(2)  # Tunggu sebentar sebelum retry
                
                return self.process_image(image_path, result_folder)
                
            except Exception as e:
                logger.error(f"Image processing attempt {attempt + 1} failed: {e}")
                
                if attempt == max_retries:
                    # Jika sudah mencapai jumlah retry maksimum
                    return f"Processing failed after {max_retries + 1} attempts: {str(e)}"
                
                # Cek apakah error berkaitan dengan memori
                if "CUDA out of memory" in str(e) or "memory" in str(e).lower():
                    logger.info("Terdeteksi error terkait memori, melakukan pembersihan agresif")
                    cleanup_memory()
                    # Bersihkan cache GPU jika tersedia
                    try:
                        import torch
                        if torch.cuda.is_available():
                            torch.cuda.empty_cache()
                            torch.cuda.ipc_collect()
                    except:
                        pass
                
        return "Pemrosesan gagal: Jumlah maksimum retry telah terlampaui"


class VideoProcessingService:
    """
    Layanan untuk memproses video dengan optimasi memori dan performa.
    """
    
    def __init__(self, model_manager: ModelManager):
        self.model_manager = model_manager
        self._processing_lock = threading.Lock()
    
    @performance_monitor("process_video")
    def process_video(self, video_path: str, result_folder: str) -> str:
        """
        Memproses video dengan manajemen memori dan penguncian thread.
        """
        with self._processing_lock:
            # Bersihkan memori sebelum proses
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            try:
                return self._process_video_internal(video_path, result_folder)
            finally:
                # Bersihkan memori setelah proses
                gc.collect()
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
    
    def _process_video_internal(self, video_path: str, result_folder: str) -> str:
        """
        Proses utama untuk membaca dan menganalisis frame video satu per satu.
        """
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            logger.error(f"Gagal membuka video: {video_path}")
            return "Error: Tidak dapat membuka video."
        
        try:
            # ===== Ekstraksi metadata video =====
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

            if fps == 0:
                logger.error("FPS tidak valid.")
                return "Error: FPS video tidak valid."

            duration = total_frames / fps
            logger.info(f"Video info: {width}x{height}, {fps}fps, {duration:.1f}s, {total_frames} frames")
            
            # ===== Hitung interval frame yang akan diproses =====
            if duration <= 5:
                frame_interval = max(1, int(fps / 2))
            elif duration <= 15:
                frame_interval = max(2, int(fps))
            elif duration <= 60:
                frame_interval = max(3, int(fps * 2))
            else:
                frame_interval = max(5, int(fps * 3))

            if total_frames > 10000:
                frame_interval *= 2

            max_frames_to_process = Config.MAX_FRAMES_TO_PROCESS  # ORIGINAL VALUE
            logger.info(f"Using frame interval: {frame_interval} (analyzing ~{total_frames/frame_interval:.1f} frames)")
            
            # ===== Penyesuaian resolusi output (maksimal 1280x720) =====
            if width > 1280 or height > 720:
                target_width = min(width, 1280)
                ratio = target_width / width
                target_height = int(height * ratio)
                output_dims = (target_width, target_height)
                resize_output = True
            else:
                output_dims = (width, height)
                resize_output = False
            
            # ===== Inisialisasi VideoWriter dengan codec yang kompatibel =====
            result_video_path = os.path.join(result_folder, "result_video.mp4")
            codecs_to_try = [
                cv2.VideoWriter_fourcc(*'avc1'),  # H.264 utama
                cv2.VideoWriter_fourcc(*'H264'),  # Alternatif H.264
                cv2.VideoWriter_fourcc(*'mp4v'),  # MPEG-4
                cv2.VideoWriter_fourcc(*'XVID'),  # XVID
                cv2.VideoWriter_fourcc(*'MJPG'),  # Motion JPEG
                cv2.VideoWriter_fourcc('M', 'J', 'P', 'G'),  # Motion JPEG
                0x7634706d  # Representasi numerik mp4v
            ]
            
            out = None
            for codec_index, fourcc in enumerate(codecs_to_try):
                try:
                    logger.info(f"Trying video codec #{codec_index+1}")
                    out = cv2.VideoWriter(result_video_path, fourcc, fps, output_dims)
                    if out.isOpened():
                        logger.info(f"Successfully initialized VideoWriter with codec #{codec_index+1}")
                        break
                    else:
                        out.release()
                        out = None
                except Exception as e:
                    logger.warning(f"Codec #{codec_index+1} failed: {e}")
                    if out:
                        out.release()
                    out = None

            if out is None:
                logger.error("Gagal menginisialisasi VideoWriter dengan semua codec.")
                try:
                    logger.info("Trying fallback with default codec (0)")
                    out = cv2.VideoWriter(result_video_path, 0, fps, output_dims)
                    if not out.isOpened():
                        out.release()
                        out = None
                        return "Error: Gagal menyimpan hasil video."
                except Exception as e:
                    logger.error(f"Default codec failed: {e}")
                    return "Error: Gagal menyimpan hasil video."

            # ===== Inisialisasi variabel untuk deteksi =====
            best_confidence = 0
            best_frame = None
            best_crop = None
            ocr_results = []
            last_detection = None
            frames_since_detection = 0
            hold_frames = int(fps * 1)
            frame_id = 0
            prev_frame = None
            processed_frames = 0
            scene_threshold = 0.8

            # ===== Loop pemrosesan frame =====
            while cap.isOpened() and processed_frames < max_frames_to_process:
                ret, frame = cap.read()
                if not ret:
                    break

                # Resize jika diperlukan
                display_frame = cv2.resize(frame, output_dims) if resize_output else frame.copy()
                annotated_frame = display_frame.copy()
                process_this_frame = False

                # ===== Logika pemilihan frame yang akan diproses =====
                if frame_id % frame_interval == 0:
                    process_this_frame = True
                elif prev_frame is not None and frame_id % max(20, frame_interval // 2) == 0:
                    if is_significant_frame(prev_frame, frame, threshold=scene_threshold):
                        process_this_frame = True

                if process_this_frame:
                    prev_frame = frame.copy()
                    processed_frames += 1
                    try:
                        detection_result = process_frame(
                            self.model_manager,
                            frame,
                            display_frame=display_frame,
                            return_frame=True,
                            return_crop=True,
                            collect_results=True,
                            results_buffer=ocr_results,
                            prefer_speed=False
                        )
                        if len(detection_result) >= 5:
                            text, has_detection, conf, annotated, cropped_area = detection_result
                            if has_detection and cropped_area is not None:
                                annotated_frame = annotated
                                if conf > best_confidence:
                                    best_confidence = conf
                                    best_frame = annotated.copy()
                                    best_crop = cropped_area.copy()
                                last_detection = {
                                    'frame': annotated_frame,
                                    'text': text,
                                    'conf': conf
                                }
                                frames_since_detection = 0
                    except Exception as e:
                        logger.error(f"Error processing frame {frame_id}: {e}")
                elif last_detection and frames_since_detection < hold_frames:
                    frames_since_detection += 1

                out.write(annotated_frame)
                frame_id += 1

                # ===== Pembersihan memori tiap 100 frame =====
                if frame_id % 100 == 0:
                    progress = (frame_id / total_frames) * 100
                    logger.info(f"Processing progress: {progress:.1f}% complete")
                    gc.collect()
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()

                # ===== Terminasi awal jika deteksi kuat ditemukan =====
                if len(ocr_results) > 10 and best_confidence > 0.9:
                    logger.info("Early termination: found strong detection")
                    break

            out.release()

            # ===== Voting hasil OCR dari seluruh frame =====
            final_result = apply_majority_voting(ocr_results)

            # ===== Simpan frame hasil terbaik =====
            result_frame_path = os.path.join(result_folder, "result_frame.jpg")
            if best_frame is not None:
                cv2.imwrite(result_frame_path, best_frame)
                if best_crop is not None:
                    crop_path = os.path.join(result_folder, "cropped.jpg")
                    pil_crop = Image.fromarray(cv2.cvtColor(best_crop, cv2.COLOR_BGR2RGB))
                    pil_crop.save(crop_path)
            else:
                # ===== Fallback jika tidak ada frame terbaik =====
                blank_frame = np.zeros((output_dims[1], output_dims[0], 3), dtype=np.uint8)
                if ocr_results:
                    ocr_results.sort(key=lambda x: x[2], reverse=True)
                    best_text, _, conf = ocr_results[0]
                    logger.info(f"Backup best OCR: {best_text} (conf: {conf:.2f})")
                    cv2.putText(blank_frame, best_text, (50, output_dims[1] // 2),
                                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                else:
                    cv2.putText(blank_frame, "Tidak ada watermark terdeteksi", (output_dims[0]//4, output_dims[1]//2),
                                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 1)
                cv2.imwrite(result_frame_path, blank_frame)

            return final_result
            
        finally:
            cap.release()
            # Pembersihan memori di akhir proses
            cleanup_memory()