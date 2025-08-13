/**
 * DetectAI Detection JavaScript - Enhanced for Better Wireframe Compliance
 * Handles detection page functionality with proper error handling and UI updates
 */

class DetectAIDetection extends DetectAIDetectionUI {
  constructor() {
    super();
    this.abortController = null;
    this.requestTimeout = null;
    this.animationFrameId = null;
    this.processingSteps = [
      {
        key: "upload",
        title: "Mengunggah file...",
        description: "Mengirim file ke server",
      },
      {
        key: "detect",
        title: "Mendeteksi objek...",
        description: "Mencari area watermark dengan Detectron2",
      },
      {
        key: "ocr",
        title: "Melakukan OCR...",
        description: "Mengekstrak teks dengan TrOCR",
      },
      {
        key: "nlp",
        title: "Menganalisis teks...",
        description: "Klasifikasi dengan model NLP",
      },
      {
        key: "complete",
        title: "Proses selesai!",
        description: "Hasil deteksi siap ditampilkan",
      },
    ];

    // Initialize immediately
    this.setupDetectionEvents();

    // Make globally available for debugging
    window.detectAI = this;
  }

  setupDetectionEvents() {
    console.log("Setting up detection events...");

    if (this.btnDetect) {
      console.log("Detect button found, adding event listener");

      this.btnDetect.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();

        console.log("Detect button clicked");
        console.log(
          "File status:",
          this.uploadedFile ? "File selected" : "No file"
        );
        console.log(
          "Processing status:",
          this.isProcessing ? "In progress" : "Ready"
        );

        if (this.uploadedFile && !this.isProcessing) {
          console.log("Starting detection process");
          this.startDetection();
        } else {
          if (!this.uploadedFile) {
            console.log("No file selected");
            this.showNotification("Harap pilih file terlebih dahulu", "error");
          } else if (this.isProcessing) {
            console.log("Process already running");
            this.showNotification(
              "Proses deteksi sedang berjalan, harap tunggu",
              "info"
            );
          }
        }
      });

      console.log("Event listener successfully attached");
    } else {
      console.error("Detect button not found!");
      this.showNotification(
        "Terjadi kesalahan: tombol deteksi tidak ditemukan",
        "error"
      );
    }
  }

  async startDetection() {
    console.log("Starting detection process...");

    // Validate file before proceeding
    if (!this.uploadedFile) {
      console.error("No file to process");
      this.showNotification(
        "Tidak ada file yang dipilih untuk diproses",
        "error"
      );
      return;
    }

    // Validate file size
    const maxSize = 50 * 1024 * 1024; // 50MB
    if (this.uploadedFile.size > maxSize) {
      console.error("File too large:", this.uploadedFile.size);
      this.showNotification("File terlalu besar. Maksimal 30MB.", "error");
      return;
    }

    // Check if file type matches current selection
    const isImage = this.uploadedFile.type.startsWith("image/");
    const isVideo = this.uploadedFile.type.startsWith("video/");

    if (
      (this.currentFileType === "image" && !isImage) ||
      (this.currentFileType === "video" && !isVideo)
    ) {
      console.error("File type mismatch");
      this.showNotification("Tipe file tidak sesuai dengan pilihan", "error");
      return;
    }

    this.isProcessing = true;
    this.showLoading();

    try {
      // Cancel any existing requests
      if (this.abortController) {
        console.log("Aborting previous request");
        this.abortController.abort();
      }

      // Clear existing timeouts
      if (this.requestTimeout) {
        clearTimeout(this.requestTimeout);
      }

      // Setup new abort controller
      this.abortController = new AbortController();
      const signal = this.abortController.signal;

      // Setup timeout (10 minutes for video, 5 minutes for image)
      const timeoutDuration =
        this.currentFileType === "video" ? 10 * 60 * 1000 : 5 * 60 * 1000;
      this.requestTimeout = setTimeout(() => {
        console.log("Request timeout triggered");
        if (this.abortController) {
          this.abortController.abort();
        }
      }, timeoutDuration);

      // Step 1: Upload file
      console.log("Step 1: Upload file");
      this.updateLoadingStep(0);

      const formData = new FormData();
      formData.append("file", this.uploadedFile);

      console.log("Sending file for upload...");
      console.log("File name:", this.uploadedFile.name);
      console.log("File size:", this.formatFileSize(this.uploadedFile.size));
      console.log("File type:", this.uploadedFile.type);

      const uploadResponse = await this.fetchWithRetry("/upload", {
        method: "POST",
        body: formData,
        signal: signal,
      });

      console.log("Upload response status:", uploadResponse.status);

      if (!uploadResponse.ok) {
        let errorMessage = `Upload gagal dengan status: ${uploadResponse.status}`;
        try {
          const uploadData = await uploadResponse.json();
          errorMessage = uploadData.error || errorMessage;
          console.error("Upload error data:", uploadData);
        } catch (e) {
          console.error("Cannot parse error response:", e);
        }
        throw new Error(errorMessage);
      }

      const uploadData = await uploadResponse.json();
      console.log("File uploaded successfully:", uploadData);

      // Step 2-4: Detection process
      console.log("Step 2-4: Starting detection process");
      this.updateLoadingStep(1);

      // Add a small delay to show the step transition
      await this.delay(500);
      this.updateLoadingStep(2);

      await this.delay(500);
      this.updateLoadingStep(3);

      console.log("Starting detection for file:", uploadData.filename);
      const detectResponse = await this.fetchWithRetry("/detect_file", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          filename: uploadData.filename,
        }),
        signal: signal,
      });

      console.log("Detection response status:", detectResponse.status);

      if (!detectResponse.ok) {
        let errorMessage = `Deteksi gagal dengan status: ${detectResponse.status}`;
        try {
          const errorData = await detectResponse.json();
          errorMessage = errorData.error || errorMessage;
          console.error("Detection error data:", errorData);
        } catch (e) {
          console.error("Cannot parse error response:", e);
        }
        throw new Error(errorMessage);
      }

      const detectData = await detectResponse.json();
      console.log("Detection successful:", detectData);

      // Step 5: Complete
      console.log("Step 5: Process complete");
      this.updateLoadingStep(4);
      this.updateProgress(100);

      // Clear timeout as request completed successfully
      if (this.requestTimeout) {
        clearTimeout(this.requestTimeout);
        this.requestTimeout = null;
      }

      // Wait a moment before showing results
      await this.delay(1000);
      this.hideLoading();
      this.showResults(detectData);
    } catch (error) {
      console.error("Error in detection process:", error);

      // Clear timeout
      if (this.requestTimeout) {
        clearTimeout(this.requestTimeout);
        this.requestTimeout = null;
      }

      this.hideLoading();

      let errorMessage = error.message;

      if (error.name === "AbortError") {
        errorMessage =
          "Permintaan dibatalkan karena timeout. Server mungkin sibuk, silakan coba lagi nanti.";
      } else if (
        errorMessage.includes("Failed to fetch") ||
        errorMessage.includes("NetworkError")
      ) {
        errorMessage =
          "Tidak dapat terhubung ke server. Periksa koneksi internet Anda.";
      } else if (errorMessage.includes("413")) {
        errorMessage = "File terlalu besar. Maksimal 50MB.";
      } else if (errorMessage.includes("415")) {
        errorMessage = "Format file tidak didukung.";
      } else if (errorMessage.includes("500")) {
        errorMessage =
          "Terjadi kesalahan pada server. Silakan coba lagi nanti.";
      } else if (errorMessage.includes("503")) {
        errorMessage =
          "Server sedang sibuk. Silakan coba lagi dalam beberapa menit.";
      }

      this.showNotification("Error: " + errorMessage, "error", 8000);
    } finally {
      this.isProcessing = false;
      console.log("Detection process finished");
    }
  }

  // Helper method for fetch with retry
  async fetchWithRetry(url, options, maxRetries = 1) {
    for (let attempt = 0; attempt <= maxRetries; attempt++) {
      try {
        if (attempt > 0) {
          console.log(`Retry attempt ${attempt} for ${url}`);
          await this.delay(1000 * attempt); // Exponential backoff
        }

        const response = await fetch(url, options);
        return response;
      } catch (error) {
        if (attempt === maxRetries) {
          throw error;
        }
        console.warn(`Attempt ${attempt + 1} failed:`, error.message);
      }
    }
  }

  // Helper method for delays
  delay(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  // [PERBAIKAN] Fungsi showLoading yang diperbarui
  showLoading() {
    console.log("Showing loading...");

    if (!this.loadingSection) {
      console.error("Loading section not found");
      this.showNotification(
        "Terjadi kesalahan: komponen loading tidak ditemukan",
        "error"
      );
      return;
    }

    // Hide other sections
    if (this.resultsSection) this.resultsSection.style.display = "none";
    if (this.filePreview) this.filePreview.style.opacity = "0.6";

    // Show loading section
    this.loadingSection.style.display = "block";

    // Initialize loading state
    this.currentStep = 0;
    this.updateProgress(0);
    this.updateLoadingStep(0);

    // Pastikan animasi spinner berjalan dengan me-resetnya
    const spinnerRing = document.querySelector(".spinner-ring");
    if (spinnerRing) {
      spinnerRing.style.animation = "none";
      // Force reflow untuk memastikan browser melihat perubahan
      void spinnerRing.offsetWidth;
      // Restart animasi
      spinnerRing.style.animation = "spin 1s linear infinite";
    }

    // Start progress animation
    this.startProgressAnimation();

    // Scroll to loading section
    setTimeout(() => {
      this.loadingSection.scrollIntoView({
        behavior: "smooth",
        block: "center",
      });
    }, 100);

    console.log("Loading section displayed");
  }

  hideLoading() {
    console.log("Hiding loading...");

    if (!this.loadingSection) return;

    this.loadingSection.style.display = "none";
    this.stopProgressAnimation();

    // Restore file preview opacity
    if (this.filePreview) {
      this.filePreview.style.opacity = "1";
    }

    console.log("Loading section hidden");
  }

  // [PERBAIKAN] Fungsi startProgressAnimation yang lebih baik
  startProgressAnimation() {
    // Stop existing animation
    this.stopProgressAnimation();

    let progress = 0;
    console.log(
      "Starting progress animation, estimated time:",
      this.estimatedTime,
      "seconds"
    );

    // Pastikan animasi spinner berjalan dengan me-reset dan me-restart animasi
    const spinnerRing = document.querySelector(".spinner-ring");
    if (spinnerRing) {
      spinnerRing.style.animation = "none";
      // Force reflow
      void spinnerRing.offsetWidth;
      spinnerRing.style.animation = "spin 1s linear infinite";
    }

    // Gunakan requestAnimationFrame untuk animasi yang lebih lancar
    let lastTimestamp = 0;
    const animate = (timestamp) => {
      if (!lastTimestamp) lastTimestamp = timestamp;
      const elapsed = timestamp - lastTimestamp;

      if (elapsed > 50) {
        // Update setiap ~50ms
        lastTimestamp = timestamp;

        // Tingkatkan progress dengan kecepatan berbeda berdasarkan fase
        if (progress < 30) {
          progress += 0.5; // Awal lebih cepat
        } else if (progress < 60) {
          progress += 0.3; // Tengah medium
        } else if (progress < 90) {
          progress += 0.1; // Akhir lambat
        }

        // Jangan melebihi 95% sampai proses selesai
        if (progress >= 95) {
          progress = 95;
        }

        this.updateProgress(progress);

        // Auto-advance steps berdasarkan progress
        const expectedStep = Math.floor(
          progress / (100 / this.processingSteps.length)
        );
        if (
          expectedStep > this.currentStep &&
          expectedStep < this.processingSteps.length - 1
        ) {
          this.updateLoadingStep(expectedStep);
        }
      }

      // Lanjutkan animasi jika masih dalam mode loading
      if (this.isProcessing && progress < 95) {
        this.animationFrameId = requestAnimationFrame(animate);
      }
    };

    // Mulai animasi
    this.animationFrameId = requestAnimationFrame(animate);
  }

  // [PERBAIKAN] Fungsi stopProgressAnimation yang diperbarui
  stopProgressAnimation() {
    if (this.progressInterval) {
      clearInterval(this.progressInterval);
      this.progressInterval = null;
    }

    // Tambahkan pembersihan untuk requestAnimationFrame
    if (this.animationFrameId) {
      cancelAnimationFrame(this.animationFrameId);
      this.animationFrameId = null;
    }

    console.log("Progress animation stopped");
  }

  // [PERBAIKAN] Fungsi updateProgress yang lebih mulus
  updateProgress(percentage) {
    const progressFill = document.getElementById("progress-fill");
    const progressPercentage = document.getElementById("progress-percentage");

    if (progressFill) {
      // Tambahkan transition untuk pergerakan yang lebih mulus (jika belum ada di CSS)
      progressFill.style.transition = "width 0.3s ease-out";
      progressFill.style.width = `${Math.min(percentage, 100)}%`;
    }

    if (progressPercentage) {
      progressPercentage.textContent = `${Math.round(
        Math.min(percentage, 100)
      )}%`;
    }
  }

  updateLoadingStep(stepIndex) {
    if (stepIndex >= this.processingSteps.length) return;

    this.currentStep = stepIndex;
    const step = this.processingSteps[stepIndex];

    console.log(
      `Loading step ${stepIndex + 1}/${this.processingSteps.length}: ${
        step.title
      }`
    );

    // Update loading text
    const loadingTitle = document.getElementById("loading-title");
    const loadingDescription = document.getElementById("loading-description");

    if (loadingTitle) loadingTitle.textContent = step.title;
    if (loadingDescription) loadingDescription.textContent = step.description;

    // Update step indicators
    const stepItems = document.querySelectorAll(".loading-steps .step-item");
    stepItems.forEach((item, index) => {
      item.classList.remove("active", "completed");

      if (index < stepIndex) {
        item.classList.add("completed");
      } else if (index === stepIndex) {
        item.classList.add("active");
      }
    });

    // Update progress for manual step changes
    const expectedProgress =
      ((stepIndex + 1) / this.processingSteps.length) * 95;
    this.updateProgress(expectedProgress);
  }

  showResults(data) {
    console.log("Showing results:", data);

    // Show results section
    if (!this.resultsSection) {
      console.error("Results section not found");
      this.showNotification(
        "Terjadi kesalahan: bagian hasil tidak ditemukan",
        "error"
      );
      return;
    }

    this.resultsSection.style.display = "block";

    // Determine if gambling content detected
    const isGambling = this.determineGamblingStatus(data.detection_text);

    console.log("Gambling detected:", isGambling);
    console.log("Detection text:", data.detection_text);

    // Update detection status
    const detectionStatus = document.getElementById("detection-status");
    if (detectionStatus) {
      detectionStatus.className = `detection-status ${
        isGambling ? "" : "safe"
      }`;
      detectionStatus.textContent = isGambling
        ? "Iklan Judi Terdeteksi"
        : "Tidak Ada Iklan Judi";
    }

    // Update result media
    this.updateResultMedia(data);

    // Update detection details
    this.updateDetectionDetails(data, isGambling);

    // Setup action buttons
    this.setupActionButtons(data);

    // Scroll to results
    setTimeout(() => {
      this.resultsSection.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    }, 100);

    // Add fade-in animation
    this.resultsSection.classList.add("fade-in");

    console.log("Results displayed successfully");
  }

  determineGamblingStatus(detectionText) {
    if (!detectionText) return false;

    const lowerText = detectionText.toLowerCase();
    const gamblingKeywords = [
      "judi",
      "judol",
      "mengandung promosi judi",
      "iklan judi",
      "gambling",
      "casino",
      "bet",
      "taruhan",
    ];

    return gamblingKeywords.some((keyword) => lowerText.includes(keyword));
  }

  updateResultMedia(data) {
    const resultImage = document.getElementById("result-image");
    const resultVideo = document.getElementById("result-video");
    const mediaPlaceholder = document.querySelector(".media-placeholder");

    // Hide placeholder
    if (mediaPlaceholder) {
      mediaPlaceholder.style.display = "none";
    }

    // Add timestamp to prevent caching
    const timestamp = Date.now();

    if (data.type === "image" && resultImage && data.result_path) {
      resultImage.src = data.result_path + "?t=" + timestamp;
      resultImage.style.display = "block";
      resultImage.onerror = () => {
        console.error("Failed to load result image");
        this.showImageError(resultImage, mediaPlaceholder);
      };
      if (resultVideo) resultVideo.style.display = "none";
      console.log("Displaying image result:", data.result_path);
    } else if (data.type === "video" && resultVideo && data.result_path) {
      console.log("Attempting to display video result:", data.result_path);

      resultVideo.src = data.result_path + "?t=" + timestamp;
      resultVideo.style.display = "block";
      resultVideo.controls = true;
      resultVideo.preload = "metadata";

      resultVideo.onloadeddata = () => {
        console.log("Video loaded successfully");
      };

      resultVideo.onerror = (e) => {
        console.error("Video loading error:", e);
        console.error(
          "Video error code:",
          resultVideo.error ? resultVideo.error.code : "unknown"
        );
        this.showVideoError(resultVideo, mediaPlaceholder);
      };

      if (resultImage) resultImage.style.display = "none";
      console.log("Video source set to:", resultVideo.src);
    } else {
      console.error("Cannot display result - Missing data:", {
        type: data.type,
        hasImage: !!resultImage,
        hasVideo: !!resultVideo,
        path: data.result_path,
      });

      if (mediaPlaceholder) {
        mediaPlaceholder.style.display = "flex";
      }
    }
  }

  showImageError(imageElement, placeholder) {
    imageElement.style.display = "none";
    if (placeholder) {
      placeholder.style.display = "flex";
      placeholder.innerHTML = `
        <div class="placeholder-icon">
          <svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"></path>
          </svg>
        </div>
        <p>Gagal memuat gambar hasil</p>
      `;
    }
  }

  showVideoError(videoElement, placeholder) {
    videoElement.style.display = "none";
    if (placeholder) {
      placeholder.style.display = "flex";
      placeholder.innerHTML = `
        <div class="placeholder-icon">
          <svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"></path>
          </svg>
        </div>
        <p>Gagal memuat video hasil</p>
      `;
    }
  }

  updateDetectionDetails(data, isGambling) {
    const ocrText = document.getElementById("ocr-text");
    const processingTime = document.getElementById("processing-time");
    const detectionTimestamp = document.getElementById("detection-timestamp");

    // Update OCR text
    if (ocrText && data.detection_text) {
      // Extract OCR text from detection_text
      const ocrMatch = data.detection_text.match(/"([^"]+)"/);
      const extractedText = ocrMatch ? ocrMatch[1] : data.detection_text;
      ocrText.textContent = extractedText;
      console.log("OCR text:", extractedText);
    } else if (ocrText) {
      ocrText.textContent = "Tidak ada teks terdeteksi";
    }

    // Update processing time
    if (processingTime) {
      processingTime.textContent = data.processing_time
        ? data.processing_time + " detik"
        : "Tidak diketahui";
    }

    // Update timestamp
    if (detectionTimestamp) {
      const now = new Date();
      detectionTimestamp.textContent = now.toLocaleDateString("id-ID", {
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      });
    }
  }

  setupActionButtons(data) {
    // Setup download button
    const btnDownload = document.getElementById("btn-download");
    if (btnDownload && data.result_path) {
      console.log("Setting up download button");

      // Remove existing listeners by cloning
      const newBtnDownload = btnDownload.cloneNode(true);
      btnDownload.parentNode.replaceChild(newBtnDownload, btnDownload);

      newBtnDownload.addEventListener("click", (e) => {
        e.preventDefault();
        console.log("Download button clicked");

        const downloadPath =
          data.type === "image"
            ? "/download_result_image"
            : "/download_result_video";
        const downloadName =
          data.type === "image" ? "hasil_deteksi.jpg" : "hasil_deteksi.mp4";

        console.log("Download path:", downloadPath);

        try {
          const link = document.createElement("a");
          link.href = downloadPath;
          link.download = downloadName;
          link.style.display = "none";
          document.body.appendChild(link);
          link.click();
          document.body.removeChild(link);

          this.showNotification("Download dimulai...", "success", 3000);
        } catch (error) {
          console.error("Download error:", error);
          this.showNotification("Gagal mendownload file", "error");
        }
      });
    }

    // Setup reset button
    const btnReset = document.getElementById("btn-reset");
    if (btnReset) {
      console.log("Setting up reset button");

      // Remove existing listeners by cloning
      const newBtnReset = btnReset.cloneNode(true);
      btnReset.parentNode.replaceChild(newBtnReset, btnReset);

      newBtnReset.addEventListener("click", (e) => {
        e.preventDefault();
        console.log("Reset button clicked");
        this.resetAll();
      });
    }
  }

  resetAll() {
    console.log("Resetting everything...");

    // Cancel any ongoing requests
    if (this.abortController) {
      console.log("Canceling ongoing requests");
      this.abortController.abort();
      this.abortController = null;
    }

    // Clear timeouts
    if (this.requestTimeout) {
      clearTimeout(this.requestTimeout);
      this.requestTimeout = null;
    }

    // Stop progress animation
    this.stopProgressAnimation();

    // Reset state
    this.uploadedFile = null;
    this.isProcessing = false;
    this.currentStep = 0;

    // Reset file input
    if (this.fileInput) {
      this.fileInput.value = "";
    }

    // Hide sections
    this.hideFilePreview();
    this.hideLoading();
    if (this.resultsSection) {
      this.resultsSection.style.display = "none";
      this.resultsSection.classList.remove("fade-in");
    }

    // Reset media elements
    const resultVideo = document.getElementById("result-video");
    const resultImage = document.getElementById("result-image");
    const mediaPlaceholder = document.querySelector(".media-placeholder");

    if (resultVideo) {
      resultVideo.src = "";
      resultVideo.style.display = "none";
    }

    if (resultImage) {
      resultImage.src = "";
      resultImage.style.display = "none";
    }

    if (mediaPlaceholder) {
      mediaPlaceholder.style.display = "flex";
      mediaPlaceholder.innerHTML = `
        <div class="placeholder-icon">
          <svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
          </svg>
        </div>
      `;
    }

    // Remove dragover class
    if (this.dropZone) {
      this.dropZone.classList.remove("dragover");
    }

    // Reset file type to image
    this.switchFileType("image");

    // Scroll to top
    window.scrollTo({ top: 0, behavior: "smooth" });

    this.showNotification("Reset berhasil", "success", 2000);

    console.log("Reset complete");
  }

  showNotification(message, type = "info", duration = 5000) {
    // Use the parent class method
    DetektAIUtils.showNotification(message, type, duration);
  }
}

// [PERBAIKAN] Kode ini ditambahkan di akhir file
document.addEventListener("DOMContentLoaded", () => {
  console.log("DOM Content Loaded - Detection module");

  // Tambahkan style inline untuk memastikan animasi spinner selalu siap
  const style = document.createElement("style");
  style.textContent = `
    @keyframes spin {
      0% { transform: rotate(0deg); }
      100% { transform: rotate(360deg); }
    }
    
    .spinner-ring {
      animation: spin 1s linear infinite !important;
      will-change: transform;
    }
    
    .progress-fill {
      transition: width 0.3s ease-out;
      will-change: width;
    }
    
    .loading-steps .step-item.active {
      transition: all 0.3s ease;
      animation: pulse-step 2s infinite;
    }
    
    @keyframes pulse-step {
      0%, 100% { opacity: 1; transform: scale(1.05); }
      50% { opacity: 0.9; transform: scale(1.08); }
    }
  `;
  document.head.appendChild(style);

  if (document.getElementById("drop-zone")) {
    console.log("Detection page detected, initializing DetectAI...");

    try {
      // Check if DetectAIDetectionUI is available
      if (typeof DetectAIDetectionUI === "undefined") {
        console.error(
          "DetectAIDetectionUI not found. Make sure ui.js is loaded first."
        );
        return;
      }

      window.detectAI = new DetectAIDetection();
      console.log("DetectAI initialized successfully");
    } catch (error) {
      console.error("Error initializing DetectAI:", error);
      DetektAIUtils.showNotification(
        "Gagal menginisialisasi sistem deteksi",
        "error"
      );
    }
  } else {
    console.log("Not a detection page, skipping DetectAI initialization");
  }
});
