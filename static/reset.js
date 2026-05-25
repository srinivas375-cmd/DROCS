const byId = (id) => document.getElementById(id);

function setStatus(message, type = "") {
  const status = byId("status");
  status.textContent = message;
  status.className = `status ${type}`.trim();
}

async function apiFetch(url, options = {}) {
  const response = await fetch(url, options);
  const payload = await response.json();
  return { response, payload };
}

async function submitReset(event) {
  event.preventDefault();
  const formData = new FormData(event.currentTarget);
  const token = new URLSearchParams(window.location.search).get("token");
  if (!token) {
    setStatus("Reset token is missing from the URL.", "error");
    return;
  }

  setStatus("Resetting password...", "pending");
  const { response, payload } = await apiFetch("/api/reset-password", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      token,
      password: formData.get("password"),
    }),
  });

  if (!response.ok) {
    setStatus(payload.error || "Unable to reset password.", "error");
    return;
  }

  setStatus(payload.message, "success");
  setTimeout(() => {
    window.location.href = "/auth";
  }, 900);
}

document.querySelectorAll(".reveal-up").forEach((element) => {
  requestAnimationFrame(() => element.classList.add("is-visible"));
});

byId("reset-form").addEventListener("submit", (event) => {
  submitReset(event).catch((error) => setStatus(error.message, "error"));
});
