const observer = new IntersectionObserver(
  (entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("is-visible");
      }
    });
  },
  { threshold: 0.15 },
);

document.querySelectorAll(".reveal-up").forEach((element) => observer.observe(element));

document.querySelectorAll("[data-counter]").forEach((element) => {
  const target = Number(element.dataset.counter);
  const start = performance.now();
  const duration = 1400;

  const step = (now) => {
    const progress = Math.min((now - start) / duration, 1);
    const value = target * progress;
    element.textContent = target > 10 ? `${Math.round(value)}%` : `${value.toFixed(1)}x`;
    if (progress < 1) {
      requestAnimationFrame(step);
    }
  };

  requestAnimationFrame(step);
});

async function apiFetch(url, options = {}) {
  const response = await fetch(url, options);
  const contentType = response.headers.get("Content-Type") || "";
  const payload = contentType.includes("application/json") ? await response.json() : null;
  return { response, payload };
}

function renderLoggedInActions(user) {
  const topbar = document.getElementById("topbar-actions");
  const heroCta = document.getElementById("hero-cta");

  topbar.innerHTML = `
    <button class="theme-toggle" type="button" data-theme-toggle aria-label="Toggle theme">Theme</button>
    <span class="session-chip">Signed in as ${user.username}</span>
    <a class="primary-link" href="/dashboard">Open Workspace</a>
  `;

  heroCta.innerHTML = `
    <a class="primary-link big-link" href="/dashboard">Go to Dashboard</a>
  `;

  document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme") || "light";
      const next = current === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem("drocs-theme", next);
      document.querySelectorAll("[data-theme-toggle]").forEach((toggle) => {
        toggle.textContent = next === "dark" ? "Light Mode" : "Dark Mode";
      });
    });
  });
}

async function initializeLandingState() {
  try {
    const { response, payload } = await apiFetch("/api/me");
    if (response.ok && payload?.user) {
      renderLoggedInActions(payload.user);
    }
  } catch (error) {
    console.error("Landing session check failed:", error);
  }
}

initializeLandingState();
