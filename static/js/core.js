/**
 * DetectAI Core JavaScript - Updated for Wireframe Compliance
 * Core functionality and utility functions with enhanced error handling
 */

class DetektAIUtils {
  /**
   * Format file size in readable format
   * @param {number} bytes - Size in bytes
   * @returns {string} Formatted size
   */
  static formatFileSize(bytes) {
    if (bytes === 0) return "0 Bytes";
    if (typeof bytes !== "number" || isNaN(bytes)) return "Unknown size";

    const k = 1024;
    const sizes = ["Bytes", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));

    // Ensure we don't go beyond available size units
    const sizeIndex = Math.min(i, sizes.length - 1);
    const formattedSize = parseFloat(
      (bytes / Math.pow(k, sizeIndex)).toFixed(2)
    );

    return formattedSize + " " + sizes[sizeIndex];
  }

  /**
   * Show notification to user - Updated for wireframe structure
   * @param {string} message - Notification message
   * @param {string} type - Notification type (info, success, error, warning)
   * @param {number} duration - Duration in milliseconds (0 for permanent)
   */
  static showNotification(message, type = "info", duration = 5000) {
    console.log(`Showing notification: [${type.toUpperCase()}] ${message}`);

    // Remove existing notifications with the same message to prevent duplicates
    document.querySelectorAll(".notification").forEach((note) => {
      const noteMessage = note.querySelector(".notification-message");
      if (noteMessage && noteMessage.textContent === message) {
        note.remove();
      }
    });

    // Create notification element
    const notification = document.createElement("div");
    notification.className = `notification notification-${type}`;

    // Define icons and colors based on type
    let iconSvg, bgColor, borderColor, textColor;

    switch (type) {
      case "error":
        iconSvg = `<svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                   </svg>`;
        bgColor = "#fef2f2";
        borderColor = "#fca5a5";
        textColor = "#991b1b";
        break;
      case "success":
        iconSvg = `<svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"></path>
                    </svg>`;
        bgColor = "#dcfce7";
        borderColor = "#4ade80";
        textColor = "#15803d";
        break;
      case "warning":
        iconSvg = `<svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"></path>
                   </svg>`;
        bgColor = "#fffbeb";
        borderColor = "#fcd34d";
        textColor = "#92400e";
        break;
      default: // info
        iconSvg = `<svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"></path>
                   </svg>`;
        bgColor = "#eff6ff";
        borderColor = "#93c5fd";
        textColor = "#1e40af";
        break;
    }

    notification.innerHTML = `
            <div class="notification-content">
                <div class="notification-icon">${iconSvg}</div>
                <div class="notification-message">${message}</div>
                <button class="notification-close" onclick="this.parentElement.parentElement.remove()">
                    <svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                    </svg>
                </button>
            </div>
        `;

    // Apply dynamic styling
    notification.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            background: ${bgColor};
            border: 1px solid ${borderColor};
            border-radius: 8px;
            padding: 1rem;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.1);
            z-index: 10000;
            display: flex;
            align-items: center;
            gap: 1rem;
            max-width: 400px;
            min-width: 300px;
            animation: slideInRight 0.3s ease-out;
            font-family: 'Inter', sans-serif;
            color: ${textColor};
        `;

    // Add CSS animation if not already defined
    if (!document.querySelector("#notification-styles")) {
      const style = document.createElement("style");
      style.id = "notification-styles";
      style.textContent = `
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
                .notification-content {
                    display: flex;
                    align-items: center;
                    gap: 0.5rem;
                    flex: 1;
                }
                .notification-icon svg {
                    width: 20px;
                    height: 20px;
                }
                .notification-message {
                    font-size: 0.9rem;
                    line-height: 1.4;
                    font-weight: 500;
                }
                .notification-close {
                    background: none;
                    border: none;
                    cursor: pointer;
                    padding: 4px;
                    border-radius: 4px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    transition: background-color 0.2s ease;
                    opacity: 0.7;
                }
                .notification-close:hover {
                    background-color: rgba(0, 0, 0, 0.1);
                    opacity: 1;
                }
                .notification-close svg {
                    width: 16px;
                    height: 16px;
                }
            `;
      document.head.appendChild(style);
    }

    // Add to page
    document.body.appendChild(notification);

    // Auto remove after duration
    if (duration > 0) {
      setTimeout(() => {
        if (notification.parentNode) {
          notification.style.animation = "slideOutRight 0.3s ease-out";
          setTimeout(() => {
            if (notification.parentNode) {
              notification.remove();
            }
          }, 300);
        }
      }, duration);
    }

    console.log(
      `Notification displayed${
        duration > 0 ? ` for ${duration}ms` : " permanently"
      }`
    );
  }

  /**
   * Clear all notifications
   */
  static clearNotifications() {
    const notifications = document.querySelectorAll(".notification");
    console.log(`Clearing ${notifications.length} notifications`);

    notifications.forEach((notification) => {
      notification.style.animation = "slideOutRight 0.3s ease-out";
      setTimeout(() => {
        if (notification.parentNode) {
          notification.remove();
        }
      }, 300);
    });
  }

  /**
   * Prevent default event behaviors
   * @param {Event} e - The event to prevent defaults for
   */
  static preventDefaults(e) {
    if (e && typeof e.preventDefault === "function") {
      e.preventDefault();
    }
    if (e && typeof e.stopPropagation === "function") {
      e.stopPropagation();
    }
  }

  /**
   * Debounce function to limit function calls
   * @param {Function} func - Function to debounce
   * @param {number} wait - Wait time in milliseconds
   * @param {boolean} immediate - Execute immediately on first call
   * @returns {Function} Debounced function
   */
  static debounce(func, wait, immediate = false) {
    let timeout;
    return function executedFunction(...args) {
      const later = () => {
        timeout = null;
        if (!immediate) func(...args);
      };
      const callNow = immediate && !timeout;
      clearTimeout(timeout);
      timeout = setTimeout(later, wait);
      if (callNow) func(...args);
    };
  }

  /**
   * Scroll to element with smooth animation
   * @param {Element|string} target - Element or selector to scroll to
   * @param {Object} options - Scroll options
   */
  static scrollToElement(target, options = {}) {
    const element =
      typeof target === "string" ? document.querySelector(target) : target;

    if (!element) {
      console.warn(`Scroll target not found: ${target}`);
      return;
    }

    const defaultOptions = {
      behavior: "smooth",
      block: "start",
      inline: "nearest",
    };

    const scrollOptions = { ...defaultOptions, ...options };

    try {
      element.scrollIntoView(scrollOptions);
      console.log(`Scrolled to element:`, element);
    } catch (error) {
      console.error("Error scrolling to element:", error);
    }
  }

  /**
   * Validate if element exists in DOM
   * @param {string} selector - CSS selector
   * @returns {boolean} True if element exists
   */
  static elementExists(selector) {
    return document.querySelector(selector) !== null;
  }

  /**
   * Safe element query with error handling
   * @param {string} selector - CSS selector
   * @returns {Element|null} Element or null if not found
   */
  static safeQuerySelector(selector) {
    try {
      return document.querySelector(selector);
    } catch (error) {
      console.warn(`Invalid selector: ${selector}`, error);
      return null;
    }
  }

  /**
   * Check if current page is detection page
   * @returns {boolean} True if on detection page
   */
  static isDetectionPage() {
    return (
      this.elementExists("#drop-zone") && this.elementExists("#file-input")
    );
  }

  /**
   * Check if current page is about page
   * @returns {boolean} True if on about page
   */
  static isAboutPage() {
    return (
      this.elementExists(".developer-card") && this.elementExists(".tech-grid")
    );
  }

  /**
   * Check if current page is home page
   * @returns {boolean} True if on home page
   */
  static isHomePage() {
    return this.elementExists(".hero") && this.elementExists(".technology");
  }
}

/**
 * Initialize core functionality when DOM is loaded
 */
document.addEventListener("DOMContentLoaded", () => {
  console.log("DetectAI Core initialization started");

  try {
    // Initialize page-specific features
    initializePageFeatures();

    // Setup global keyboard shortcuts
    setupKeyboardShortcuts();

    // Setup mobile navigation
    setupMobileNavigation();

    // Check system performance
    checkSystemPerformance();

    // Setup error handlers
    setupErrorHandlers();

    console.log("DetectAI Core initialization completed successfully");
  } catch (error) {
    console.error("Error in core initialization:", error);
    DetektAIUtils.showNotification("Gagal menginisialisasi aplikasi", "error");
  }
});

/**
 * Initialize page-specific features
 */
function initializePageFeatures() {
  console.log("Initializing page-specific features...");

  // Detect current page and initialize accordingly
  if (DetektAIUtils.isDetectionPage()) {
    console.log("Detection page detected");
    initializeDetectionPageFeatures();
  } else if (DetektAIUtils.isAboutPage()) {
    console.log("About page detected");
    initializeAboutPageFeatures();
  } else if (DetektAIUtils.isHomePage()) {
    console.log("Home page detected");
    initializeHomePageFeatures();
  }

  // Initialize common features for all pages
  initializeCommonFeatures();
}

/**
 * Initialize detection page specific features
 */
function initializeDetectionPageFeatures() {
  // Verify required DOM elements
  const requiredElements = [
    "file-type-selector",
    "drop-zone",
    "file-input",
    "btn-upload",
    "file-preview",
    "btn-detect",
    "loading-section",
    "results-section",
  ];

  const missingElements = [];
  const presentElements = [];

  requiredElements.forEach((id) => {
    const element = document.getElementById(id);
    if (!element) {
      missingElements.push(id);
    } else {
      presentElements.push(id);
    }
  });

  console.log(`Present elements (${presentElements.length}):`, presentElements);

  if (missingElements.length > 0) {
    console.error(
      `Missing required DOM elements (${missingElements.length}):`,
      missingElements
    );
    DetektAIUtils.showNotification(
      "Beberapa komponen halaman tidak ditemukan. Silakan refresh halaman.",
      "error"
    );
  } else {
    console.log("All required DOM elements found for detection page");
  }

  // Add detection page specific event listeners
  setupDetectionPageListeners();
}

/**
 * Initialize about page specific features
 */
function initializeAboutPageFeatures() {
  console.log("Initializing about page features...");

  // Setup intersection observer for animations
  setupIntersectionObserver();

  // Setup developer card interactions
  setupDeveloperCardInteractions();
}

/**
 * Initialize home page specific features
 */
function initializeHomePageFeatures() {
  console.log("Initializing home page features...");

  // Setup hero section interactions
  setupHeroInteractions();

  // Setup intersection observer for animations
  setupIntersectionObserver();
}

/**
 * Initialize common features for all pages
 */
function initializeCommonFeatures() {
  // Setup smooth scrolling for anchor links
  setupSmoothScrolling();

  // Setup logo interactions
  setupLogoInteractions();

  // Preload critical resources
  preloadCriticalResources();
}

/**
 * Setup keyboard shortcuts
 */
function setupKeyboardShortcuts() {
  document.addEventListener("keydown", (e) => {
    // Escape key to close modals/menus/notifications
    if (e.key === "Escape") {
      handleEscapeKey();
    }

    // Ctrl+R or F5 - Show confirmation for page reload if processing
    if ((e.ctrlKey && e.key === "r") || e.key === "F5") {
      handlePageReload(e);
    }

    // Alt+H - Navigate to home
    if (e.altKey && e.key === "h") {
      e.preventDefault();
      window.location.href = "/";
    }

    // Alt+D - Navigate to detect
    if (e.altKey && e.key === "d") {
      e.preventDefault();
      window.location.href = "/detect";
    }

    // Alt+A - Navigate to about
    if (e.altKey && e.key === "a") {
      e.preventDefault();
      window.location.href = "/about";
    }
  });
}

/**
 * Handle escape key press
 */
function handleEscapeKey() {
  // Close mobile navigation
  const navMenu = document.getElementById("nav-menu");
  const mobileToggle = document.getElementById("mobile-toggle");

  if (navMenu && navMenu.classList.contains("active")) {
    navMenu.classList.remove("active");
    if (mobileToggle) mobileToggle.classList.remove("active");
  }

  // Close all notifications
  DetektAIUtils.clearNotifications();

  console.log("Escape key handled");
}

/**
 * Handle page reload confirmation
 */
function handlePageReload(e) {
  if (window.detectAI && window.detectAI.isProcessing) {
    e.preventDefault();
    const confirmed = confirm(
      "Proses deteksi sedang berjalan. Yakin ingin me-refresh halaman?"
    );
    if (confirmed) {
      window.location.reload();
    }
  }
}

/**
 * Setup mobile navigation
 */
function setupMobileNavigation() {
  const mobileToggle = document.getElementById("mobile-toggle");
  const navMenu = document.getElementById("nav-menu");

  if (mobileToggle && navMenu) {
    mobileToggle.addEventListener("click", (e) => {
      e.preventDefault();
      navMenu.classList.toggle("active");
      mobileToggle.classList.toggle("active");

      // Update aria attributes for accessibility
      const isExpanded = navMenu.classList.contains("active");
      mobileToggle.setAttribute("aria-expanded", isExpanded);
    });

    // Close menu when clicking outside
    document.addEventListener("click", (e) => {
      if (!mobileToggle.contains(e.target) && !navMenu.contains(e.target)) {
        navMenu.classList.remove("active");
        mobileToggle.classList.remove("active");
        mobileToggle.setAttribute("aria-expanded", "false");
      }
    });

    console.log("Mobile navigation setup completed");
  }
}

/**
 * Setup smooth scrolling for anchor links
 */
function setupSmoothScrolling() {
  document.querySelectorAll('a[href^="#"]').forEach((anchor) => {
    anchor.addEventListener("click", function (e) {
      e.preventDefault();
      const target = document.querySelector(this.getAttribute("href"));
      if (target) {
        target.scrollIntoView({
          behavior: "smooth",
          block: "start",
        });
      }
    });
  });
}

/**
 * Setup logo interactions
 */
function setupLogoInteractions() {
  const logos = document.querySelectorAll(".logo");

  logos.forEach((logo) => {
    logo.addEventListener("mouseenter", () => {
      const logoBox = logo.querySelector(".logo-box");
      if (logoBox) {
        logoBox.style.transform = "scale(1.05)";
      }
    });

    logo.addEventListener("mouseleave", () => {
      const logoBox = logo.querySelector(".logo-box");
      if (logoBox) {
        logoBox.style.transform = "scale(1)";
      }
    });
  });
}

/**
 * Setup intersection observer for animations
 */
function setupIntersectionObserver() {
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
      }
    });
  }, observerOptions);

  // Observe elements for animation
  document
    .querySelectorAll(".tech-card, .step-item, .detail-card, .developer-card")
    .forEach((el) => {
      observer.observe(el);
    });
}

/**
 * Setup detection page specific listeners
 */
function setupDetectionPageListeners() {
  // Add file drop prevention on body to avoid browser default behavior
  ["dragenter", "dragover", "dragleave", "drop"].forEach((eventName) => {
    document.body.addEventListener(
      eventName,
      DetektAIUtils.preventDefaults,
      false
    );
  });

  console.log("Detection page listeners setup completed");
}

/**
 * Setup developer card interactions
 */
function setupDeveloperCardInteractions() {
  const developerCard = document.querySelector(".developer-card");

  if (developerCard) {
    developerCard.addEventListener("mouseenter", () => {
      developerCard.style.transform = "translateY(-5px)";
    });

    developerCard.addEventListener("mouseleave", () => {
      developerCard.style.transform = "translateY(0)";
    });
  }
}

/**
 * Setup hero section interactions
 */
function setupHeroInteractions() {
  const heroActions = document.querySelector(".hero-actions");

  if (heroActions) {
    const buttons = heroActions.querySelectorAll(
      ".btn-primary, .btn-secondary"
    );

    buttons.forEach((button) => {
      button.addEventListener("mouseenter", () => {
        button.style.transform = "translateY(-3px) scale(1.05)";
      });

      button.addEventListener("mouseleave", () => {
        button.style.transform = "translateY(0) scale(1)";
      });
    });
  }
}

/**
 * Preload critical resources
 */
function preloadCriticalResources() {
  window.addEventListener("load", () => {
    // Preload critical images
    const criticalImages = [
      "/static/images/favicon.svg",
      "/static/images/andrymldni.png",
    ];

    criticalImages.forEach((src) => {
      const img = new Image();
      img.src = src;
      img.onload = () => console.log(`Preloaded: ${src}`);
      img.onerror = () => console.warn(`Failed to preload: ${src}`);
    });

    console.log("Critical resources preloading initiated");
  });
}

/**
 * Check system performance
 */
function checkSystemPerformance() {
  try {
    // Check memory usage if available
    if ("memory" in performance) {
      const memory = performance.memory;
      const memoryUsage = Math.round(memory.usedJSHeapSize / 1024 / 1024);

      if (memoryUsage > 100) {
        // 100MB threshold
        console.warn(`High memory usage detected: ${memoryUsage}MB`);
      }
    }

    // Check connection quality
    if ("connection" in navigator) {
      const connection = navigator.connection;
      if (
        connection.effectiveType === "slow-2g" ||
        connection.effectiveType === "2g"
      ) {
        console.warn("Slow connection detected");
        DetektAIUtils.showNotification(
          "Koneksi internet lambat terdeteksi. Proses mungkin lebih lama.",
          "warning"
        );
      }
    }
  } catch (error) {
    console.warn("Performance check failed:", error);
  }
}

/**
 * Setup global error handlers
 */
function setupErrorHandlers() {
  // Global error handler
  window.addEventListener("error", (event) => {
    console.error("Global error:", event.error);

    // Don't show notifications for script loading errors
    if (!event.filename || event.filename.includes(".js")) {
      return;
    }

    DetektAIUtils.showNotification("Terjadi kesalahan pada aplikasi", "error");
  });

  // Unhandled promise rejection handler
  window.addEventListener("unhandledrejection", (event) => {
    console.error("Unhandled promise rejection:", event.reason);

    // Prevent the default handling
    event.preventDefault();

    DetektAIUtils.showNotification("Terjadi kesalahan tak terduga", "error");
  });

  console.log("Global error handlers setup completed");
}

// Make DetektAIUtils globally available
window.DetektAIUtils = DetektAIUtils;
