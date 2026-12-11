async function captureOwnerFace() {
  const status = document.getElementById("owner-capture-status"); status.textContent = "Connecting to webcam...";
  try {
    const response = await fetch("/api/camera/snapshot", { credentials: "same-origin" });
    if (!response.ok) { const data = await response.json().catch(() => ({})); throw new Error(data.detail || "Could not capture webcam image."); }
    const blob = await response.blob(); const file = new File([blob], "owner-webcam.jpg", { type: "image/jpeg" });
    const transfer = new DataTransfer(); transfer.items.add(file); document.getElementById("owner-photo").files = transfer.files;
    status.textContent = "Owner photograph captured. Review it before updating the owner face.";
  } catch (error) { status.textContent = error.message; }
}
const captureOwner = document.getElementById("capture-owner");
if (captureOwner) captureOwner.addEventListener("click", captureOwnerFace);
const ownerForm = document.getElementById("owner-form");
if (ownerForm) ownerForm.addEventListener("submit", async (event) => {
  event.preventDefault(); const message = document.getElementById("owner-message");
  if (!confirm("This will replace the current owner face embedding. Continue only if the selected image is the system owner.")) return;
  message.textContent = "Validating and updating owner face...";
  try {
    const response = await fetch("/api/owner", { method: "POST", body: new FormData(ownerForm), credentials: "same-origin" });
    const data = await response.json(); if (!response.ok) throw new Error(data.detail || "Owner update failed.");
    message.textContent = data.message; setTimeout(() => location.reload(), 1000);
  } catch (error) { message.textContent = error.message; }
});
