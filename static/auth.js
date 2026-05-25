const byId = (id) => document.getElementById(id);

function setStatus(message, type = "") {
  const status = byId("status");
  status.textContent = message;
  status.className = `status ${type}`.trim();
}

function setAuthMode(mode) {
  byId("login-form").classList.toggle("hidden", mode !== "login");
  byId("signup-form").classList.toggle("hidden", mode !== "signup");
  byId("forgot-form").classList.toggle("hidden", mode !== "forgot");
  byId("show-login").classList.toggle("active-toggle", mode === "login");
  byId("show-signup").classList.toggle("active-toggle", mode === "signup");
  byId("reset-link-preview").textContent = "";
}

async function apiFetch(url, options = {}) {
  const response = await fetch(url, options);
  const payload = await response.json();
  return { response, payload };
}

async function submitAuth(event, endpoint) {
  event.preventDefault();
  const form = event.currentTarget;
  const formData = new FormData(form);
  setStatus(endpoint === "/api/login" ? "Signing in..." : "Creating account...", "pending");

  const { response, payload } = await apiFetch(endpoint, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      identifier: formData.get("identifier"),
      username: formData.get("username"),
      email: formData.get("email"),
      password: formData.get("password"),
    }),
  });

  if (!response.ok) {
    setStatus(payload.error || "Authentication failed.", "error");
    return;
  }

  setStatus(payload.message, "success");
  setTimeout(() => {
    window.location.href = "/dashboard";
  }, 500);
}

async function submitForgotPassword(event) {
  event.preventDefault();
  const formData = new FormData(event.currentTarget);
  setStatus("Generating reset link...", "pending");

  const { response, payload } = await apiFetch("/api/forgot-password", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      email: formData.get("email"),
    }),
  });

  if (!response.ok) {
    setStatus(payload.error || "Unable to generate reset link.", "error");
    return;
  }

  setStatus(payload.message, "success");
  if (payload.resetLink) {
    byId("reset-link-preview").innerHTML = `Demo reset link: <a href="${payload.resetLink}">${payload.resetLink}</a>`;
  } else {
    byId("reset-link-preview").textContent = "Reset link sent to the registered email address.";
  }
}

async function initialize() {
  setAuthMode("login");
  try {
    const { response } = await apiFetch("/api/me");
    if (response.ok) {
      window.location.href = "/dashboard";
      return;
    }
  } catch (error) {
    setStatus(`Unable to check session: ${error.message}`, "error");
  }

  setStatus("Login or create an account to open your personal D-ROCS workspace.", "pending");
}

byId("show-login").addEventListener("click", () => setAuthMode("login"));
byId("show-signup").addEventListener("click", () => setAuthMode("signup"));
byId("show-forgot").addEventListener("click", () => setAuthMode("forgot"));
byId("back-to-login").addEventListener("click", () => setAuthMode("login"));
byId("login-form").addEventListener("submit", (event) => {
  submitAuth(event, "/api/login").catch((error) => setStatus(error.message, "error"));
});
byId("signup-form").addEventListener("submit", (event) => {
  submitAuth(event, "/api/signup").catch((error) => setStatus(error.message, "error"));
});
byId("forgot-form").addEventListener("submit", (event) => {
  submitForgotPassword(event).catch((error) => setStatus(error.message, "error"));
});

document.querySelectorAll(".reveal-up").forEach((element) => {
  requestAnimationFrame(() => element.classList.add("is-visible"));
});

initialize();
