// Tombol salin perintah & penjaga checklist G5.
document.addEventListener("click", async (ev) => {
  const b = ev.target.closest("[data-salin]");
  if (!b) return;
  const teks = b.dataset.salin;
  try {
    await navigator.clipboard.writeText(teks);
  } catch (e) {
    const t = document.createElement("textarea");
    t.value = teks; document.body.appendChild(t); t.select();
    document.execCommand("copy"); t.remove();
  }
  b.textContent = "Tersalin ✓";
  setTimeout(() => (b.textContent = "Salin"), 1500);
});

document.addEventListener("htmx:confirm", (ev) => {
  const el = ev.detail.elt;
  if (!el.dataset || !el.dataset.butuhCek) return;
  const semua = document.querySelectorAll(".cek-g5");
  const belum = [...semua].filter((c) => !c.checked).length;
  if (belum) {
    ev.preventDefault();
    const t = document.getElementById("hasil-tolak");
    if (t) t.innerHTML = '<div class="flash bad">Centang semua checklist dulu (' + belum + " belum).</div>";
  }
});
