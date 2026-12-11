async function captureFace(inputId, statusId) {
  const status = document.getElementById(statusId);
  status.textContent = "Connecting to webcam...";
  try {
    const response = await fetch("/api/camera/snapshot", { credentials: "same-origin" });
    if (!response.ok) { const data = await response.json().catch(() => ({})); throw new Error(data.detail || "Could not capture webcam image."); }
    const blob = await response.blob();
    const file = new File([blob], "webcam-face.jpg", { type: "image/jpeg" });
    const transfer = new DataTransfer(); transfer.items.add(file);
    document.getElementById(inputId).files = transfer.files;
    status.textContent = "Webcam photograph captured. Review it, then submit the form.";
  } catch (error) { status.textContent = error.message; }
}
const personForm = document.getElementById("person-form");
if (personForm) personForm.addEventListener("submit", async (event) => {
  event.preventDefault(); const message = document.getElementById("people-message"); message.textContent = "Registering face...";
  try {
    const response = await fetch("/api/users", { method: "POST", body: new FormData(personForm), credentials: "same-origin" });
    const data = await response.json(); if (!response.ok) throw new Error(data.detail || "Registration failed.");
    message.textContent = data.message; personForm.reset(); setTimeout(() => location.reload(), 900);
  } catch (error) { message.textContent = error.message; }
});
const capturePerson = document.getElementById("capture-person");
if (capturePerson) capturePerson.addEventListener("click", () => captureFace("person-photo", "person-capture-status"));

document.querySelectorAll(".replace-person").forEach(button => button.addEventListener("click", () => {
  const input = document.querySelector(`.replace-photo-input[data-user-id="${button.dataset.userId}"]`); input.click();
}));
document.querySelectorAll(".replace-photo-input").forEach(input => input.addEventListener("change", async () => {
  if (!input.files.length) return;
  const data = new FormData(); data.append("name", input.dataset.userName); data.append("photo", input.files[0]);
  try {
    const response = await fetch(`/api/users/${input.dataset.userId}`, { method: "PUT", body: data, credentials: "same-origin" });
    const result = await response.json(); if (!response.ok) throw new Error(result.detail || "Update failed.");
    alert(result.message); location.reload();
  } catch (error) { alert(error.message); }
}));
document.querySelectorAll(".delete-action").forEach(button => button.addEventListener("click", async () => {
  if (!confirm(`Remove ${button.dataset.userName} from the authorised registry?`)) return;
  try {
    const response = await fetch(`/api/users/${button.dataset.userId}`, { method: "DELETE", credentials: "same-origin" });
    const data = await response.json(); if (!response.ok) throw new Error(data.detail || "Could not remove this person."); location.reload();
  } catch (error) { alert(error.message); }
}));
