/**
 * DetectAI UI JavaScript - Professional Version
 * Enhanced UI interactions with better performance and smoother animations
 */

class DetectAIUI {
  constructor() {
    this.scrollTimer = null;
    this.setupMobileMenu();
    this.setupSmoothScrolling();
    this.setupAnimations();
    this.setupScrollEffects();
    this.setupKeyboardNavigation();
    this.setupPageSpecificFeatures();

    console.log("DetectAI UI initialized successfully");
  }

  setupMobileMenu() {
    const mobileToggle = document.getElementById("mobile-toggle");
    const navMenu = document.getElementById("nav-menu");

    if (mobileToggle && navMenu) {
      mobileToggle.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();

        const isActive = navMenu.classList.contains("active");

        if (isActive) {
          this.closeMobileMenu(navMenu, mobileToggle);
        } else {
          this.openMobileMenu(navMenu, mobileToggle);
        }

        console.log("Mobile menu toggled:", !isActive ? "opened" : "closed");
      });

      // Close menu when clicking outside
      document.addEventListener("click", (e) => {
        if (!mobileToggle.contains(e.target) && !navMenu.contains(e.target)) {
          this.closeMobileMenu(navMenu, mobileToggle);
        }
      });

      // Close menu when pressing escape
      document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && navMenu.classList.contains("active")) {
          this.closeMobileMenu(navMenu, mobileToggle);
        }
      });

      // Close menu when clicking nav links
      navMenu.addEventListener("click", (e) => {
        if (e.target.classList.contains("nav-link")) {
          setTimeout(() => {
            this.closeMobileMenu(navMenu, mobileToggle);
          }, 200);
        }
      });

      console.log("Mobile menu setup completed");
    }
  }

  openMobileMenu(navMenu, mobileToggle) {
    navMenu.classList.add("active");
    mobileToggle.classList.add("active");
    mobileToggle.setAttribute("aria-expanded", "true");
    document.body.style.overflow = "hidden";
  }

  closeMobileMenu(navMenu, mobileToggle) {
    navMenu.classList.remove("active");
    mobileToggle.classList.remove("active");
    mobileToggle.setAttribute("aria-expanded", "false");
    document.body.style.overflow = "";
  }

  setupSmoothScrolling() {
    // Smooth scroll for anchor links
    document.querySelectorAll('a[href^="#"]').forEach((anchor) => {
      anchor.addEventListener("click", function (e) {
        e.preventDefault();
        const target = document.querySelector(this.getAttribute("href"));
        if (target) {
          const headerHeight =
            document.querySelector(".header")?.offsetHeight || 0;
          const targetPosition = target.offsetTop - headerHeight - 20;

          window.scrollTo({
            top: targetPosition,
            behavior: "smooth",
          });

          console.log("Smooth scrolled to:", this.getAttribute("href"));
        }
      });
    });
  }

  setupAnimations() {
    // Enhanced Intersection Observer for fade-in animations
    const observerOptions = {
      threshold: 0.1,
      rootMargin: "0px 0px -50px 0px",
    };

    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("fade-in");

          // Add stagger effect for multiple elements
          const siblings = Array.from(entry.target.parentElement.children);
          const index = siblings.indexOf(entry.target);
          entry.target.style.animationDelay = `${index * 100}ms`;

          // Unobserve after animation to improve performance
          setTimeout(() => {
            observer.unobserve(entry.target);
          }, 1000);
        }
      });
    }, observerOptions);

    // Observe elements for animation
    const elementsToObserve = [
      ".tech-card",
      ".step-item",
      ".detail-card",
      ".developer-card",
      ".type-option",
      ".workflow-steps",
      ".section-header",
    ];

    elementsToObserve.forEach((selector) => {
      document.querySelectorAll(selector).forEach((el) => {
        observer.observe(el);
      });
    });

    console.log("Animation observers setup completed");
  }

  setupScrollEffects() {
    let isScrolling = false;
    let scrollTimer = null;

    const updateHeader = () => {
      const header = document.querySelector(".header");
      if (!header) return;

      const scrollY = window.scrollY;

      // Use requestAnimationFrame for smooth performance
      if (!isScrolling) {
        requestAnimationFrame(() => {
          if (scrollY > 50) {
            header.classList.add("scrolled");
          } else {
            header.classList.remove("scrolled");
          }
          isScrolling = false;
        });
        isScrolling = true;
      }
    };

    // Throttled scroll event
    window.addEventListener(
      "scroll",
      () => {
        if (scrollTimer) {
          clearTimeout(scrollTimer);
        }

        updateHeader();

        // Reset scroll flag after a delay
        scrollTimer = setTimeout(() => {
          isScrolling = false;
        }, 50);
      },
      { passive: true }
    );

    // Initial check
    updateHeader();

    console.log("Scroll effects setup completed");
  }

  setupKeyboardNavigation() {
    // Enhanced keyboard navigation
    document.addEventListener("keydown", (e) => {
      // Navigate with keyboard shortcuts
      if (e.altKey && !e.ctrlKey && !e.shiftKey) {
        switch (e.key.toLowerCase()) {
          case "h":
            e.preventDefault();
            this.navigateToPage("/");
            break;
          case "d":
            e.preventDefault();
            this.navigateToPage("/detect");
            break;
          case "a":
            e.preventDefault();
            this.navigateToPage("/about");
            break;
        }
      }
    });
  }

  navigateToPage(url) {
    // Add smooth transition effect
    document.body.style.opacity = "0.9";
    document.body.style.transition = "opacity 0.2s ease";

    setTimeout(() => {
      window.location.href = url;
    }, 200);
  }

  setupPageSpecificFeatures() {
    // Setup page-specific enhancements
    if (document.querySelector(".hero")) {
      this.setupHeroEnhancements();
    }

    if (document.querySelector(".tech-grid")) {
      this.setupTechGridEnhancements();
    }

    if (document.querySelector(".workflow-steps")) {
      this.setupWorkflowEnhancements();
    }

    if (document.querySelector(".developer-card")) {
      this.setupDeveloperCardEnhancements();
    }
  }

  setupHeroEnhancements() {
    const heroActions = document.querySelector(".hero-actions");

    if (heroActions) {
      const buttons = heroActions.querySelectorAll(
        ".btn-primary, .btn-secondary"
      );

      buttons.forEach((button) => {
        button.addEventListener("mouseenter", () => {
          button.style.transform = "translateY(-3px) scale(1.02)";
        });

        button.addEventListener("mouseleave", () => {
          button.style.transform = "translateY(0) scale(1)";
        });

        button.addEventListener("focus", () => {
          button.style.transform = "translateY(-2px)";
        });

        button.addEventListener("blur", () => {
          button.style.transform = "translateY(0)";
        });
      });
    }
  }

  setupTechGridEnhancements() {
    const techCards = document.querySelectorAll(".tech-card");

    techCards.forEach((card, index) => {
      card.addEventListener("mouseenter", () => {
        card.style.transform = "translateY(-8px)";
        card.style.boxShadow = "0 15px 35px rgba(0, 0, 0, 0.15)";
      });

      card.addEventListener("mouseleave", () => {
        card.style.transform = "translateY(0)";
        card.style.boxShadow = "0 4px 15px rgba(0, 0, 0, 0.1)";
      });

      // Stagger animation delay
      card.style.animationDelay = `${index * 150}ms`;
    });
  }

  setupWorkflowEnhancements() {
    const stepItems = document.querySelectorAll(".step-item");

    stepItems.forEach((step, index) => {
      step.addEventListener("mouseenter", () => {
        const stepNumber = step.querySelector(".step-number");
        if (stepNumber) {
          stepNumber.style.transform = "scale(1.1)";
          stepNumber.style.boxShadow = "0 6px 20px rgba(59, 130, 246, 0.4)";
        }
      });

      step.addEventListener("mouseleave", () => {
        const stepNumber = step.querySelector(".step-number");
        if (stepNumber) {
          stepNumber.style.transform = "scale(1)";
          stepNumber.style.boxShadow = "0 2px 10px rgba(0, 0, 0, 0.1)";
        }
      });
    });
  }

  setupDeveloperCardEnhancements() {
    const developerCard = document.querySelector(".developer-card");

    if (developerCard) {
      developerCard.addEventListener("mouseenter", () => {
        developerCard.style.transform = "translateY(-8px)";
        developerCard.style.boxShadow = "0 15px 40px rgba(0, 0, 0, 0.15)";
      });

      developerCard.addEventListener("mouseleave", () => {
        developerCard.style.transform = "translateY(0)";
        developerCard.style.boxShadow = "0 4px 15px rgba(0, 0, 0, 0.1)";
      });
    }
  }
}

/**
 * DetectAI Detection UI Class - Enhanced Version
 * Handles detection page functionality with improved error handling and user feedback
 */
class DetectAIDetectionUI {
  constructor() {
    this.uploadedFile = null;
    this.isProcessing = false;
    this.currentFileType = "image";
    this.progressInterval = null;
    this.currentStep = 0;
    this.estimatedTime = 40; // Default for images

    // Initialize detection page if elements exist
    if (document.getElementById("drop-zone")) {
      this.initDetectionPage();
    }
  }

  initDetectionPage() {
    console.log("Initializing detection page UI");

    // Get all elements
    this.fileTypeSelector = document.getElementById("file-type-selector");
    this.dropZone = document.getElementById("drop-zone");
    this.fileInput = document.getElementById("file-input");
    this.btnUpload = document.getElementById("btn-upload");
    this.filePreview = document.getElementById("file-preview");
    this.btnDetect = document.getElementById("btn-detect");
    this.btnChange = document.getElementById("btn-change");
    this.loadingSection = document.getElementById("loading-section");
    this.resultsSection = document.getElementById("results-section");
    this.btnReset = document.getElementById("btn-reset");

    // Verify critical elements exist
    const requiredElements = [
      { element: this.dropZone, name: "Drop zone" },
      { element: this.fileInput, name: "File input" },
      { element: this.btnDetect, name: "Detect button" },
    ];

    const missingElements = requiredElements.filter((req) => !req.element);

    if (missingElements.length > 0) {
      console.error(
        "Missing required elements:",
        missingElements.map((el) => el.name)
      );
      this.showNotification(
        "Beberapa komponen halaman tidak ditemukan",
        "error"
      );
      return;
    }

    console.log("All critical elements found, setting up components");

    // Setup components
    this.setupFileTypeSelector();
    this.setupDragAndDrop();
    this.setupFileInput();
    this.setupButtons();
    this.setupAccessibility();
  }

  setupFileTypeSelector() {
    if (!this.fileTypeSelector) return;

    const typeOptions = this.fileTypeSelector.querySelectorAll(".type-option");

    typeOptions.forEach((option) => {
      option.addEventListener("click", (e) => {
        e.preventDefault();

        // Remove active class from all options
        typeOptions.forEach((opt) => opt.classList.remove("active"));

        // Add active class to clicked option
        option.classList.add("active");

        // Update current file type
        const newType = option.dataset.type;
        console.log("File type changed to:", newType);

        this.switchFileType(newType);
      });

      // Add keyboard support
      option.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          option.click();
        }
      });

      // Make focusable
      option.setAttribute("tabindex", "0");
      option.setAttribute("role", "button");
    });

    console.log("File type selector setup completed");
  }

  switchFileType(type) {
    this.currentFileType = type;

    // Update file input accept attribute
    if (this.fileInput) {
      this.fileInput.accept = type === "image" ? "image/*" : "video/*";
    }

    // Update UI text
    const allowedFormats = document.getElementById("allowed-formats");
    const timeRemaining = document.getElementById("time-remaining");

    if (type === "image") {
      if (allowedFormats) allowedFormats.textContent = "JPG, PNG, JPEG";
      if (timeRemaining) timeRemaining.textContent = "30-40 detik";
      this.estimatedTime = 40;
    } else {
      if (allowedFormats) allowedFormats.textContent = "MP4, AVI, MOV";
      if (timeRemaining) timeRemaining.textContent = "2-4 menit";
      this.estimatedTime = 180;
    }

    // Reset file selection if type changed
    if (this.uploadedFile) {
      const isImage = this.uploadedFile.type.startsWith("image/");
      const isVideo = this.uploadedFile.type.startsWith("video/");

      if ((type === "image" && !isImage) || (type === "video" && !isVideo)) {
        this.resetFileSelection();
      }
    }

    console.log(
      `Switched to ${type} mode (estimated time: ${this.estimatedTime}s)`
    );
  }

  setupDragAndDrop() {
    if (!this.dropZone) return;

    // Prevent default drag behaviors
    const events = ["dragenter", "dragover", "dragleave", "drop"];
    events.forEach((eventName) => {
      this.dropZone.addEventListener(eventName, this.preventDefaults, false);
      document.body.addEventListener(eventName, this.preventDefaults, false);
    });

    // Highlight drop area with improved visual feedback
    ["dragenter", "dragover"].forEach((eventName) => {
      this.dropZone.addEventListener(
        eventName,
        () => {
          this.dropZone.classList.add("dragover");
          this.dropZone.style.borderColor = "#3b82f6";
          this.dropZone.style.backgroundColor = "#eff6ff";
        },
        false
      );
    });

    ["dragleave", "drop"].forEach((eventName) => {
      this.dropZone.addEventListener(
        eventName,
        () => {
          this.dropZone.classList.remove("dragover");
          this.dropZone.style.borderColor = "";
          this.dropZone.style.backgroundColor = "";
        },
        false
      );
    });

    // Handle dropped files
    this.dropZone.addEventListener("drop", (e) => {
      console.log("File dropped");
      const files = e.dataTransfer.files;
      if (files.length > 0) {
        this.handleFileSelect(files[0]);
      }
    });

    // Handle click on drop zone to trigger file input
    this.dropZone.addEventListener("click", (e) => {
      // Prevent triggering if clicking on the upload button itself
      if (!e.target.closest(".btn-upload") && !this.isProcessing) {
        console.log("Drop zone clicked, opening file dialog");
        if (this.fileInput) {
          this.fileInput.click();
        }
      }
    });

    // Add keyboard support for drop zone
    this.dropZone.addEventListener("keydown", (e) => {
      if ((e.key === "Enter" || e.key === " ") && !this.isProcessing) {
        e.preventDefault();
        if (this.fileInput) {
          this.fileInput.click();
        }
      }
    });

    this.dropZone.setAttribute("tabindex", "0");
    this.dropZone.setAttribute("role", "button");
    this.dropZone.setAttribute("aria-label", "Klik atau drag file ke area ini");

    console.log("Drag and drop setup completed");
  }

  setupFileInput() {
    if (!this.fileInput) {
      console.error("File input not found in setupFileInput!");
      return;
    }

    // Setup upload button click
    if (this.btnUpload) {
      this.btnUpload.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        console.log("Upload button clicked");
        if (this.fileInput && !this.isProcessing) {
          this.fileInput.click();
        }
      });
    }

    // Setup file input change event
    this.fileInput.addEventListener("change", (e) => {
      console.log("File input changed");
      const file = e.target.files[0];
      if (file) {
        console.log(
          "File selected:",
          file.name,
          file.type,
          this.formatFileSize(file.size)
        );
        this.handleFileSelect(file);
      } else {
        console.log("No file selected");
      }
    });

    console.log("File input setup completed");
  }

  setupButtons() {
    // Setup change file button
    if (this.btnChange) {
      this.btnChange.addEventListener("click", (e) => {
        e.preventDefault();
        console.log("Change button clicked");
        if (this.fileInput && !this.isProcessing) {
          this.fileInput.click();
        }
      });
    }

    // Setup reset button
    if (this.btnReset) {
      this.btnReset.addEventListener("click", (e) => {
        e.preventDefault();
        console.log("Reset button clicked from UI class");
        this.resetAll();
      });
    }

    console.log("Buttons setup completed");
  }

  setupAccessibility() {
    // Add ARIA labels and roles for better accessibility
    if (this.fileInput) {
      this.fileInput.setAttribute("aria-describedby", "file-info");
    }

    if (this.btnDetect) {
      this.btnDetect.setAttribute("aria-describedby", "detect-status");
    }

    // Add live region for status updates
    const statusRegion = document.createElement("div");
    statusRegion.id = "status-region";
    statusRegion.setAttribute("aria-live", "polite");
    statusRegion.setAttribute("aria-atomic", "true");
    statusRegion.style.position = "absolute";
    statusRegion.style.left = "-10000px";
    statusRegion.style.width = "1px";
    statusRegion.style.height = "1px";
    statusRegion.style.overflow = "hidden";
    document.body.appendChild(statusRegion);

    this.statusRegion = statusRegion;

    console.log("Accessibility features setup completed");
  }

  handleFileSelect(file) {
    console.log("Handling file selection:", file.name, file.type, file.size);

    // Validate file
    if (!this.validateFile(file)) {
      console.log("File validation failed");
      return;
    }

    console.log("File validation passed");
    this.uploadedFile = file;
    this.showFilePreview(file);

    // Update status for screen readers
    if (this.statusRegion) {
      this.statusRegion.textContent = `File ${file.name} berhasil dipilih`;
    }
  }

  validateFile(file) {
    const validImageTypes = ["image/jpeg", "image/png", "image/jpg"];
    const validVideoTypes = [
      "video/mp4",
      "video/avi",
      "video/quicktime",
      "video/x-msvideo",
    ];
    const maxSize = 50 * 1024 * 1024; // 50MB

    console.log("Validating file:");
    console.log("- Type:", file.type);
    console.log("- Size:", this.formatFileSize(file.size));
    console.log("- Current selection:", this.currentFileType);

    // Check file size first
    if (file.size > maxSize) {
      this.showNotification(
        "Ukuran file terlalu besar. Maksimal 50MB.",
        "error"
      );
      return false;
    }

    // Check file type based on current selection
    if (
      this.currentFileType === "image" &&
      !validImageTypes.includes(file.type)
    ) {
      this.showNotification(
        "Format file tidak didukung. Pilih gambar JPG, PNG, atau JPEG.",
        "error"
      );
      return false;
    }

    if (
      this.currentFileType === "video" &&
      !validVideoTypes.includes(file.type)
    ) {
      this.showNotification(
        "Format file tidak didukung. Pilih video MP4, AVI, atau MOV.",
        "error"
      );
      return false;
    }

    // Auto-detect file type if different from selection
    const isImage = validImageTypes.includes(file.type);
    const isVideo = validVideoTypes.includes(file.type);

    if (isImage && this.currentFileType === "video") {
      console.log("Auto-switching to image mode");
      this.switchToFileType("image");
    } else if (isVideo && this.currentFileType === "image") {
      console.log("Auto-switching to video mode");
      this.switchToFileType("video");
    }

    console.log("File validation successful");
    return true;
  }

  switchToFileType(type) {
    console.log("Auto-switching file type to:", type);

    if (!this.fileTypeSelector) return;

    const typeOptions = this.fileTypeSelector.querySelectorAll(".type-option");
    typeOptions.forEach((option) => {
      option.classList.toggle("active", option.dataset.type === type);
    });

    this.switchFileType(type);
  }

  showFilePreview(file) {
    console.log("Showing file preview for:", file.name);

    if (!this.filePreview) {
      console.error("File preview element not found");
      return;
    }

    const previewImage = document.getElementById("preview-image");
    const previewVideo = document.getElementById("preview-video");
    const fileName = document.getElementById("file-name");
    const fileSize = document.getElementById("file-size");
    const fileType = document.getElementById("file-type");

    // Show file info
    if (fileName) fileName.textContent = file.name;
    if (fileSize) fileSize.textContent = this.formatFileSize(file.size);
    if (fileType)
      fileType.textContent = file.type.startsWith("image/")
        ? "Gambar"
        : "Video";

    // Show preview
    if (file.type.startsWith("image/")) {
      const reader = new FileReader();
      reader.onload = (e) => {
        if (previewImage) {
          previewImage.src = e.target.result;
          previewImage.style.display = "block";
          previewImage.alt = `Preview of ${file.name}`;
        }
        if (previewVideo) {
          previewVideo.style.display = "none";
        }
      };
      reader.onerror = () => {
        console.error("Failed to read image file");
        this.showNotification("Gagal membaca file gambar", "error");
      };
      reader.readAsDataURL(file);
    } else if (file.type.startsWith("video/")) {
      const reader = new FileReader();
      reader.onload = (e) => {
        if (previewVideo) {
          previewVideo.src = e.target.result;
          previewVideo.style.display = "block";
          previewVideo.setAttribute("aria-label", `Preview of ${file.name}`);
        }
        if (previewImage) {
          previewImage.style.display = "none";
        }
      };
      reader.onerror = () => {
        console.error("Failed to read video file");
        this.showNotification("Gagal membaca file video", "error");
      };
      reader.readAsDataURL(file);
    }

    this.showFilePreviewSection();
    console.log("File preview displayed");
  }

  showFilePreviewSection() {
    if (!this.filePreview) return;

    this.filePreview.style.display = "block";

    // Scroll to preview with smooth behavior
    setTimeout(() => {
      this.filePreview.scrollIntoView({
        behavior: "smooth",
        block: "center",
      });
    }, 100);

    console.log("File preview section shown");
  }

  hideFilePreview() {
    if (!this.filePreview) return;

    this.filePreview.style.display = "none";
    console.log("File preview hidden");
  }

  resetFileSelection() {
    this.uploadedFile = null;
    if (this.fileInput) this.fileInput.value = "";
    this.hideFilePreview();

    if (this.statusRegion) {
      this.statusRegion.textContent = "File selection cleared";
    }
  }

  formatFileSize(bytes) {
    if (bytes === 0) return "0 Bytes";
    if (typeof bytes !== "number" || isNaN(bytes)) return "Unknown size";

    const k = 1024;
    const sizes = ["Bytes", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));

    const sizeIndex = Math.min(i, sizes.length - 1);
    const formattedSize = parseFloat(
      (bytes / Math.pow(k, sizeIndex)).toFixed(2)
    );

    return formattedSize + " " + sizes[sizeIndex];
  }

  showNotification(message, type = "info", duration = 5000) {
    // Use the global utility function
    if (
      typeof DetektAIUtils !== "undefined" &&
      DetektAIUtils.showNotification
    ) {
      DetektAIUtils.showNotification(message, type, duration);
    } else {
      // Fallback to simple alert if utility not available
      console.warn("DetektAIUtils not available, using alert fallback");
      alert(message);
    }

    // Update status region for screen readers
    if (this.statusRegion) {
      this.statusRegion.textContent = message;
    }
  }

  preventDefaults(e) {
    e.preventDefault();
    e.stopPropagation();
  }

  // Method to be overridden by child class
  resetAll() {
    console.log("Resetting UI (base method)...");

    // Reset state
    this.uploadedFile = null;
    this.isProcessing = false;
    this.currentStep = 0;

    // Reset file input
    if (this.fileInput) {
      this.fileInput.value = "";
    }

    // Hide preview
    this.hideFilePreview();

    // Remove dragover class
    if (this.dropZone) {
      this.dropZone.classList.remove("dragover");
    }

    // Reset file type to image
    this.switchFileType("image");

    // Update status
    if (this.statusRegion) {
      this.statusRegion.textContent = "Interface reset";
    }

    console.log("UI reset complete (base method)");
  }
}

// Initialize UI components when DOM is ready
document.addEventListener("DOMContentLoaded", () => {
  console.log("DOM Content Loaded - Initializing Professional UI");

  try {
    // Always initialize basic UI
    new DetectAIUI();
    console.log("Professional UI initialization complete");

    // Add enhanced notification styles if not already present
    if (!document.getElementById("ui-styles")) {
      const style = document.createElement("style");
      style.id = "ui-styles";
      style.textContent = `
                /* Enhanced notification animations */
                @keyframes slideInRight {
                    from {
                        transform: translateX(100%);
                        opacity: 0;
                    }
                    to {
                        transform: translateX(0);
                        opacity: 1;
                    }
                }
                
                @keyframes slideOutRight {
                    from {
                        transform: translateX(0);
                        opacity: 1;
                    }
                    to {
                        transform: translateX(100%);
                        opacity: 0;
                    }
                }
                
                /* Enhanced hover states */
                .type-option:hover {
                    transform: translateY(-2px);
                    box-shadow: 0 4px 15px rgba(59, 130, 246, 0.1);
                }

                .drop-zone:hover {
                    transform: translateY(-2px);
                    box-shadow: 0 8px 25px rgba(59, 130, 246, 0.15);
                }

                /* Improved focus styles */
                .type-option:focus,
                .drop-zone:focus,
                .btn-upload:focus,
                .btn-detect:focus {
                    outline: 2px solid #3b82f6;
                    outline-offset: 2px;
                    box-shadow: 0 0 0 4px rgba(59, 130, 246, 0.1);
                }

                /* Smooth transitions for all interactive elements */
                .tech-card,
                .type-option,
                .drop-zone,
                .btn-primary,
                .btn-secondary,
                .btn-detect,
                .developer-card {
                    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
                }
            `;
      document.head.appendChild(style);
    }

    console.log("Enhanced UI styles applied");
  } catch (error) {
    console.error("Error initializing Professional UI:", error);

    // Show error notification if possible
    if (typeof DetektAIUtils !== "undefined") {
      DetektAIUtils.showNotification(
        "Gagal menginisialisasi antarmuka",
        "error"
      );
    }
  }

  console.log("Professional UI initialization completed successfully");
});
