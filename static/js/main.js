(function () {
  const root = document.documentElement;
  const toggleBtn = document.getElementById("theme-toggle");
  const stored = localStorage.getItem("internhub-theme");

  if (stored) {
    root.setAttribute("data-theme", stored);
  }

  function updateLabel() {
    if (!toggleBtn) return;
    const isDark = root.getAttribute("data-theme") === "dark";
    toggleBtn.textContent = isDark ? "☀️ Light mode" : "🌙 Dark mode";
  }

  updateLabel();

  if (toggleBtn) {
    toggleBtn.addEventListener("click", function () {
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      localStorage.setItem("internhub-theme", next);
      updateLabel();
    });
  }
})();
