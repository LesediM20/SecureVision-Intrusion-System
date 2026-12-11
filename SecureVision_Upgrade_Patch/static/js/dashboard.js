async function sendAction(endpoint) {
  const message = document.getElementById("message");
  if (message) message.textContent = "Processing request...";
  try {
    const response = await fetch(endpoint, { method: "POST", credentials: "same-origin" });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(body.detail || body.message || "Request failed.");
    if (message) message.textContent = body.message || "Command completed.";
    await updateStatus();
  } catch (error) {
    if (message) message.textContent = error.message;
  }
}

async function updateStatus() {
  try {
    const response = await fetch("/api/dashboard", { credentials: "same-origin" });
    if (!response.ok) throw new Error("Could not retrieve status.");
    const data = await response.json();
    const setText = (id, value) => { const el = document.getElementById(id); if (el) el.textContent = value; };
    setText("monitor-status", data.status.monitoring);
    setText("camera-status", data.status.camera.status + (data.status.camera.error ? " — " + data.status.camera.error : ""));
    setText("recognition-status", data.status.camera.recognition || "NO FACE");
    setText("alarm-status", data.status.alarm.status);
    setText("people-count", data.stats.authorised_people);
    setText("incident-count", data.stats.incidents);
    setText("today-count", data.stats.incidents_today);
    setText("pending-count", data.stats.pending_notifications);
    const activity = document.getElementById("recent-activity");
    if (activity && data.activity) {
      activity.replaceChildren();
      if (!data.activity.length) activity.textContent = "No activity recorded yet.";
      data.activity.forEach(item => {
        const row = document.createElement("div"); row.className = "activity-row";
        const dot = document.createElement("span"); dot.className = "activity-dot";
        const content = document.createElement("div");
        const title = document.createElement("strong"); title.textContent = item.message;
        const meta = document.createElement("small"); meta.textContent = `${item.category} · ${item.timestamp}`;
        content.append(title, meta); row.append(dot, content); activity.append(row);
      });
    }
  } catch (error) { console.error(error); }
}

const menuButton = document.getElementById("menu-toggle");
if (menuButton) menuButton.addEventListener("click", () => {
  const sidebar = document.getElementById("sidebar");
  const layout = document.querySelector(".dashboard-layout");
  if (window.matchMedia("(max-width: 760px)").matches) {
    const open = sidebar.classList.toggle("sidebar-open");
    menuButton.setAttribute("aria-expanded", String(open));
  } else {
    const collapsed = layout.classList.toggle("sidebar-collapsed");
    menuButton.setAttribute("aria-expanded", String(!collapsed));
  }
});

updateStatus();
setInterval(updateStatus, 3000);
