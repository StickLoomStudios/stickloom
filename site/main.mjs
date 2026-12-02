const text = document.querySelector("#request");
const status = document.querySelector("#copy-status");

document.querySelector("#copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(text.value);
    status.textContent = "Prompt copied.";
  } catch {
    text.focus();
    text.select();
    status.textContent = "Prompt selected. Use your copy shortcut.";
  }
});
