const testButton = document.getElementById("test-email");
if (testButton) testButton.addEventListener("click", async () => {
  const message = document.getElementById("notification-message");
  testButton.disabled = true; message.textContent = "Sending test email...";
  try {
    const response = await fetch("/api/notifications/test", { method: "POST", credentials: "same-origin" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Test email failed.");
    message.textContent = data.message;
    setTimeout(() => location.reload(), 1200);
  } catch (error) { message.textContent = error.message; }
  finally { testButton.disabled = false; }
});
