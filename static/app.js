const formatBytes = (value) => {
  if (!value) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const exponent = Math.min(Math.floor(Math.log(value) / Math.log(1024)), units.length - 1);
  const size = value / 1024 ** exponent;
  return `${size.toFixed(size >= 10 || exponent === 0 ? 0 : 2)} ${units[exponent]}`;
};

const byId = (id) => document.getElementById(id);
const detailPlaceholder =
  "Select a file from the table to inspect chunk reuse, reference counts, and redundancy metadata.";

let selectedFileId = null;
let cloudConfig = null;
let cloudObjects = [];

function setStatus(message, type = "") {
  const status = byId("status");
  status.textContent = message;
  status.className = `status ${type}`.trim();
}

async function apiFetch(url, options = {}) {
  const response = await fetch(url, options);
  const contentType = response.headers.get("Content-Type") || "";
  const payload = contentType.includes("application/json") ? await response.json() : null;
  return { response, payload };
}

async function loadStats() {
  const { response, payload } = await apiFetch("/api/stats");
  if (!response.ok) {
    throw new Error(payload?.error || "Unable to load stats.");
  }

  byId("file-count").textContent = payload.fileCount;
  byId("logical-size").textContent = formatBytes(payload.logicalBytes);
  byId("physical-size").textContent = formatBytes(payload.physicalBytes);
  byId("saved-size").textContent = formatBytes(payload.savedBytes);
  byId("dedup-ratio").textContent = `${payload.dedupRatio.toFixed(2)}x`;
  byId("avg-redundancy").textContent = payload.averageRedundancyLevel.toFixed(2);
}

function createRow(file) {
  const row = document.createElement("tr");
  row.innerHTML = `
    <td><button type="button" class="row-link" data-detail-id="${file.id}">${file.name}</button></td>
    <td>${formatBytes(file.size)}</td>
    <td>${file.chunkCount}</td>
    <td>${file.duplicateChunkCount}</td>
    <td><span class="badge importance-${file.importance}">${file.importance}</span></td>
    <td>${file.redundancyLevel}</td>
    <td>${file.accessCount}</td>
    <td class="actions-cell">
      <a class="download-link" href="/download?id=${file.id}">Download</a>
      <button type="button" class="danger-button" data-delete-id="${file.id}" data-file-name="${file.name}">Delete</button>
    </td>
  `;
  return row;
}

function renderChunkList(chunks) {
  if (!chunks.length) {
    return `<p class="detail-empty">This file has no chunks to display.</p>`;
  }

  return `
    <div class="chunk-grid">
      ${chunks
        .map(
          (chunk) => `
            <article class="chunk-card ${chunk.isShared ? "chunk-shared" : ""}">
              <p class="chunk-index">Chunk ${chunk.index + 1}</p>
              <code>${chunk.digest.slice(0, 16)}...</code>
              <p>${formatBytes(chunk.size)}</p>
              <p>References: ${chunk.referenceCount}</p>
              <p>${chunk.isShared ? "Shared chunk" : "Unique chunk"}</p>
            </article>
          `,
        )
        .join("")}
    </div>
  `;
}

function renderFileDetail(file) {
  const detail = byId("file-detail");
  const sourceMarkup = file.cloudSource
    ? `
      <div class="detail-meta cloud-source-meta">
        <p><strong>Imported From:</strong> ${file.cloudSource.provider}</p>
        <p><strong>Location:</strong> ${file.cloudSource.container || "N/A"}</p>
        <p><strong>Remote Key:</strong> ${file.cloudSource.key}</p>
        <p><strong>Imported At:</strong> ${new Date(file.cloudSource.importedAt).toLocaleString()}</p>
      </div>
    `
    : "";
  detail.className = "detail-content";
  detail.innerHTML = `
    <div class="detail-summary">
      <article class="detail-stat">
        <p>Selected File</p>
        <h4>${file.name}</h4>
      </article>
      <article class="detail-stat">
        <p>Reused Bytes</p>
        <h4>${formatBytes(file.reusedBytes)}</h4>
      </article>
      <article class="detail-stat">
        <p>Uploaded</p>
        <h4>${new Date(file.uploadedAt).toLocaleString()}</h4>
      </article>
      <article class="detail-stat">
        <p>Last Access</p>
        <h4>${file.lastAccessedAt ? new Date(file.lastAccessedAt).toLocaleString() : "Not yet accessed"}</h4>
      </article>
    </div>
    <div class="detail-meta">
      <p><strong>Importance:</strong> ${file.importance}</p>
      <p><strong>Redundancy Level:</strong> ${file.redundancyLevel}</p>
      <p><strong>Chunks:</strong> ${file.chunkCount}</p>
      <p><strong>Duplicate Chunks:</strong> ${file.duplicateChunkCount}</p>
    </div>
    ${sourceMarkup}
    ${renderChunkList(file.chunks)}
  `;
}

async function loadFileDetail(fileId) {
  const { response, payload } = await apiFetch(`/api/files/${fileId}`);
  if (!response.ok) {
    throw new Error(payload?.error || "Unable to load file detail.");
  }
  selectedFileId = fileId;
  renderFileDetail(payload.file);
}

async function loadFiles() {
  const { response, payload } = await apiFetch("/api/files");
  if (!response.ok) {
    throw new Error(payload?.error || "Unable to load files.");
  }

  const body = byId("files-table");
  body.innerHTML = "";

  if (!payload.files.length) {
    body.innerHTML =
      '<tr><td colspan="8" class="empty">No files uploaded yet. Add a file to see deduplication in action.</td></tr>';
    selectedFileId = null;
    byId("file-detail").className = "detail-empty";
    byId("file-detail").textContent = detailPlaceholder;
    return;
  }

  payload.files.forEach((file) => body.appendChild(createRow(file)));

  if (selectedFileId && payload.files.some((file) => file.id === selectedFileId)) {
    await loadFileDetail(selectedFileId);
    return;
  }

  await loadFileDetail(payload.files[0].id);
}

async function refreshDashboard() {
  await Promise.all([loadStats(), loadFiles()]);
}

function setCloudStatus(message, type = "") {
  const node = byId("cloud-status");
  node.textContent = message;
  node.className = `status ${type}`.trim();
}

function renderCloudObjects(objects) {
  const container = byId("cloud-objects");
  cloudObjects = objects;
  if (!objects.length) {
    container.className = "cloud-empty";
    container.textContent = "No matching cloud files were found in this bucket or prefix.";
    return;
  }

  container.className = "cloud-grid";
  container.innerHTML = objects
    .map(
      (object) => `
        <article class="cloud-object-card">
          <label class="cloud-select-row">
            <input type="checkbox" class="cloud-object-checkbox" data-object-key="${object.key}">
            <span>Select</span>
          </label>
          <p class="chunk-index">${object.key}</p>
          ${object.displayName ? `<p><strong>Name:</strong> ${object.displayName}</p>` : ""}
          <p>${formatBytes(object.size)}</p>
          <p>${object.lastModified ? new Date(object.lastModified).toLocaleString() : "Unknown time"}</p>
          <button
            type="button"
            class="secondary-button cloud-import-button"
            data-object-key="${object.key}"
          >
            Import into D-ROCS
          </button>
        </article>
      `,
    )
      .join("");
}

function getCloudProviderPayload(formData) {
  const provider = String(formData.get("provider") || "").trim();
  const prefixValue = String(formData.get("prefix") || "").trim();
  const base = { provider };

  if (provider === "aws-s3") {
    return {
      ...base,
      region: String(formData.get("region") || "").trim(),
      bucket: String(formData.get("bucket") || "").trim(),
      prefix: prefixValue,
      accessKeyId: String(formData.get("accessKeyId") || "").trim(),
      secretAccessKey: String(formData.get("secretAccessKey") || "").trim(),
      sessionToken: String(formData.get("sessionToken") || "").trim(),
    };
  }

  if (provider === "azure-blob") {
    return {
      ...base,
      container: String(formData.get("bucket") || "").trim(),
      prefix: prefixValue,
      connectionString: String(formData.get("sessionToken") || "").trim(),
      accountName: String(formData.get("accessKeyId") || "").trim(),
      accountKey: String(formData.get("secretAccessKey") || "").trim(),
    };
  }

  if (provider === "google-gcs") {
    return {
      ...base,
      bucket: String(formData.get("bucket") || "").trim(),
      prefix: prefixValue,
      serviceAccountJson: String(formData.get("serviceAccountJson") || "").trim(),
    };
  }

  if (provider === "google-drive") {
    return {
      ...base,
      folderId: prefixValue,
      accessToken: String(formData.get("sessionToken") || "").trim(),
    };
  }

  return base;
}

async function handleCloudBrowse(event) {
  event.preventDefault();
  const formData = new FormData(event.currentTarget);
  cloudConfig = getCloudProviderPayload(formData);

  setCloudStatus(`Connecting to ${cloudConfig.provider} and listing files...`, "pending");
  const { response, payload } = await apiFetch("/api/cloud/list", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(cloudConfig),
  });

  if (!response.ok) {
    setCloudStatus(payload?.error || "Unable to browse cloud files.", "error");
    byId("cloud-summary").textContent = "Cloud listing failed.";
    renderCloudObjects([]);
    return;
  }

  byId("cloud-summary").textContent = `Loaded ${payload.objects.length} object(s) from ${payload.provider}.`;
  setCloudStatus("Cloud files loaded successfully.", "success");
  renderCloudObjects(payload.objects);
}

async function importCloudItems(items) {
  if (!cloudConfig) {
    setCloudStatus("Connect to a cloud provider first.", "error");
    return;
  }
  if (!items.length) {
    setCloudStatus("Select at least one cloud object to import.", "error");
    return;
  }

  const importance = byId("upload-form").querySelector('select[name="importance"]').value;
  setCloudStatus(`Importing ${items.length} file(s) from ${cloudConfig.provider}...`, "pending");

  const { response, payload } = await apiFetch("/api/cloud/import", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      ...cloudConfig,
      items,
      importance,
    }),
  });

  if (!response.ok) {
    setCloudStatus(payload?.error || "Cloud import failed.", "error");
    return;
  }

  const importedCount = payload.imported?.length || 0;
  const errorCount = payload.errors?.length || 0;
  setCloudStatus(`Imported ${importedCount} file(s). ${errorCount ? `${errorCount} failed.` : ""}`.trim(), errorCount ? "pending" : "success");
  setStatus(`Cloud import complete. Imported ${importedCount} file(s).`, "success");
  if (importedCount) {
    selectedFileId = payload.imported[0].id;
  }
  await refreshDashboard();
}

async function handleCloudObjectClick(event) {
  const button = event.target.closest("[data-object-key]");
  if (!button) {
    return;
  }
  const objectKey = button.dataset.objectKey;
  const item = cloudObjects.find((entry) => entry.key === objectKey);
  if (!item) {
    setCloudStatus("Selected cloud object could not be found.", "error");
    return;
  }
  await importCloudItems([item]);
}

function handleCloudSelectAll() {
  document.querySelectorAll(".cloud-object-checkbox").forEach((checkbox) => {
    checkbox.checked = true;
  });
}

async function handleImportSelected() {
  const selectedKeys = Array.from(document.querySelectorAll(".cloud-object-checkbox:checked")).map(
    (checkbox) => checkbox.dataset.objectKey,
  );
  const items = cloudObjects.filter((entry) => selectedKeys.includes(entry.key));
  await importCloudItems(items);
}

async function handleUpload(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  setStatus("Uploading and chunking file...", "pending");

  const { response, payload } = await apiFetch("/api/upload", {
    method: "POST",
    body: data,
  });

  if (!response.ok) {
    setStatus(payload?.error || "Upload failed.", "error");
    return;
  }

  setStatus(`Stored ${payload.file.name} across ${payload.file.chunkCount} chunks.`, "success");
  form.reset();
  selectedFileId = payload.file.id;
  await refreshDashboard();
}

async function handleLogout() {
  const { response, payload } = await apiFetch("/api/logout", {
    method: "POST",
  });
  if (!response.ok) {
    setStatus(payload?.error || "Logout failed.", "error");
    return;
  }

  window.location.href = "/auth";
}

async function handleTableClick(event) {
  const detailButton = event.target.closest("[data-detail-id]");
  if (detailButton) {
    await loadFileDetail(Number(detailButton.dataset.detailId));
    return;
  }

  const deleteButton = event.target.closest("[data-delete-id]");
  if (!deleteButton) {
    return;
  }

  const fileId = Number(deleteButton.dataset.deleteId);
  const fileName = deleteButton.dataset.fileName || "this file";
  if (!window.confirm(`Delete ${fileName}? Shared chunks used by other files will be kept.`)) {
    return;
  }

  setStatus(`Deleting ${fileName}...`, "pending");
  const { response, payload } = await apiFetch(`/api/files/${fileId}`, {
    method: "DELETE",
  });

  if (!response.ok) {
    setStatus(payload?.error || "Delete failed.", "error");
    return;
  }

  if (selectedFileId === fileId) {
    selectedFileId = null;
  }
  setStatus(
    `Deleted ${payload.file.name}. Reclaimed ${formatBytes(payload.file.reclaimedBytes)} from orphaned chunks.`,
    "success",
  );
  await refreshDashboard();
}

async function initializeApp() {
  const { response, payload } = await apiFetch("/api/me");
  if (!response.ok) {
    window.location.href = "/auth";
    return;
  }

  byId("current-user").textContent = payload.user.username;
  await refreshDashboard();
  setStatus(`Welcome back, ${payload.user.username}.`, "success");
}

document.querySelectorAll(".reveal-up").forEach((element) => {
  requestAnimationFrame(() => element.classList.add("is-visible"));
});

byId("logout-button").addEventListener("click", () => {
  handleLogout().catch((error) => setStatus(error.message, "error"));
});
byId("upload-form").addEventListener("submit", (event) => {
  handleUpload(event).catch((error) => setStatus(error.message, "error"));
});
byId("cloud-form").addEventListener("submit", (event) => {
  handleCloudBrowse(event).catch((error) => setCloudStatus(error.message, "error"));
});
byId("cloud-select-all").addEventListener("click", handleCloudSelectAll);
byId("cloud-import-selected").addEventListener("click", () => {
  handleImportSelected().catch((error) => setCloudStatus(error.message, "error"));
});
byId("refresh-button").addEventListener("click", () => {
  refreshDashboard().catch((error) => setStatus(error.message, "error"));
});
byId("files-table").addEventListener("click", (event) => {
  handleTableClick(event).catch((error) => setStatus(error.message, "error"));
});
byId("cloud-objects").addEventListener("click", (event) => {
  handleCloudObjectClick(event).catch((error) => setCloudStatus(error.message, "error"));
});

initializeApp().catch((error) => setStatus(`Dashboard load failed: ${error.message}`, "error"));
