// Entry point bundled by Vite into static/main.js
import "bootstrap";

function initThemeToggler() {
  const toggleButton = document.getElementById("id-theme-toggler");
  const sunIcon = document.getElementById("id-theme-toggler-sun");
  const moonIcon = document.getElementById("id-theme-toggler-moon");
  if (!toggleButton || !sunIcon || !moonIcon) return;

  const body = document.body;
  const applyTheme = (theme) => {
    body.setAttribute("data-bs-theme", theme);
    try {
      localStorage.setItem("theme", theme);
    } catch (_) {
      // Ignore storage quota/privacy-mode errors
    }
    sunIcon.style.display = theme === "dark" ? "none" : "inline";
    moonIcon.style.display = theme === "dark" ? "inline" : "none";
  };

  let savedTheme = "light";
  try {
    savedTheme = localStorage.getItem("theme") || "light";
  } catch (_) {
    savedTheme = "light";
  }
  applyTheme(savedTheme);

  toggleButton.addEventListener("click", () => {
    const next = body.getAttribute("data-bs-theme") === "dark" ? "light" : "dark";
    applyTheme(next);
  });
}

function initAutoSubmitSelects() {
  document.querySelectorAll('select[data-auto-submit="true"]').forEach((select) => {
    select.addEventListener("change", () => {
      if (select.form) select.form.submit();
    });
  });
}

function initToasts() {
  const toasts = document.querySelectorAll(".toast_v2");
  if (!toasts.length) return;

  const icons = {
    success: "fa-circle-check",
    error: "fa-circle-exclamation",
    warning: "fa-triangle-exclamation",
    info: "fa-circle-info",
    debug: "fa-bug",
  };

  const dismissToast = (toast) => {
    if (!toast) return;
    toast.classList.remove("show");
    setTimeout(() => toast.remove(), 300);
  };

  toasts.forEach((toast) => {
    const tags = toast.dataset.tags || "info";
    const iconClass = icons[tags] || icons.info;
    const iconEl = toast.querySelector(".toast-icon");
    const closeBtn = toast.querySelector(".toast-close");
    const progressEl = toast.querySelector(".toast-progress");

    if (iconEl) iconEl.className = `toast-icon fas ${iconClass}`;
    setTimeout(() => toast.classList.add("show"), 50);
    if (progressEl) progressEl.style.animation = "progress 5000ms linear forwards";
    if (closeBtn) closeBtn.addEventListener("click", () => dismissToast(toast));
    setTimeout(() => dismissToast(toast), 5000);
  });
}

function init2FACodeInputs() {
  const inputs = document.querySelectorAll(".code-input");
  const hiddenInput = document.getElementById("id_2fa_code_merged");
  if (!inputs.length || !hiddenInput) return;

  const updateHiddenInput = () => {
    hiddenInput.value = Array.from(inputs)
      .map((i) => i.value)
      .join("");
  };

  inputs.forEach((input, index) => {
    input.addEventListener("input", (e) => {
      if (
        e.inputType !== "deleteContentBackward" &&
        input.value.length === 1 &&
        index < inputs.length - 1
      ) {
        inputs[index + 1].focus();
      }
      updateHiddenInput();
    });

    input.addEventListener("keydown", (e) => {
      if (e.key === "Backspace" && input.value === "" && index > 0) {
        inputs[index - 1].focus();
      }
    });

    input.addEventListener("paste", (e) => {
      e.preventDefault();
      const pasted = (e.clipboardData || window.clipboardData).getData("text");
      const digits = pasted.replace(/\D/g, "").split("").slice(0, inputs.length);
      inputs.forEach((inp, i) => {
        inp.value = digits[i] || "";
      });
      if (digits.length === inputs.length) {
        inputs[inputs.length - 1].focus();
      } else {
        inputs[digits.length]?.focus();
      }
      updateHiddenInput();
    });
  });
}

function init2FAToggle() {
  const input2fa = document.getElementById("id_2fa_input");
  const label2fa = document.getElementById("id_2fa_input_label");
  if (!input2fa || !label2fa) return;

  const url = input2fa.dataset.toggleUrl;
  const csrfEl = document.querySelector("[name=csrfmiddlewaretoken]");
  if (!url || !csrfEl) return;

  let isProcessing = false;
  input2fa.addEventListener("change", () => {
    if (isProcessing) return;
    isProcessing = true;

    fetch(url, {
      method: "POST",
      headers: {
        "X-CSRFToken": csrfEl.value,
        "Content-Type": "application/json",
        "X-Requested-With": "MadeWithFetch",
      },
      mode: "same-origin",
    })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data) => {
        if (data.success) {
          label2fa.textContent = data.enabled_2fa ? "2FA is enabled" : "2FA is disabled";
        }
      })
      .catch((err) => {
        console.error("AJAX error:", err);
        input2fa.checked = !input2fa.checked;
      })
      .finally(() => {
        isProcessing = false;
      });
  });
}

function initPasswordVisibilityToggles() {
  ["id_new_password1", "id_new_password2"].forEach((id) => {
    const input = document.getElementById(id);
    if (!input) return;

    const wrapper = document.createElement("div");
    wrapper.className = "position-relative";
    input.parentNode.insertBefore(wrapper, input);
    wrapper.appendChild(input);

    const toggleBtn = document.createElement("button");
    toggleBtn.type = "button";
    toggleBtn.className = "btn btn-link position-absolute top-50 end-0 translate-middle-y text-muted px-2";
    toggleBtn.setAttribute("aria-label", "Toggle password visibility");
    toggleBtn.innerHTML = '<i class="fa-solid fa-eye"></i>';

    toggleBtn.addEventListener("click", () => {
      const showing = input.type === "password";
      input.type = showing ? "text" : "password";
      toggleBtn.innerHTML = showing
        ? '<i class="fa-solid fa-eye-slash"></i>'
        : '<i class="fa-solid fa-eye"></i>';
    });

    wrapper.appendChild(toggleBtn);
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initThemeToggler();
  initAutoSubmitSelects();
  initToasts();
  init2FACodeInputs();
  init2FAToggle();
  initPasswordVisibilityToggles();
});
