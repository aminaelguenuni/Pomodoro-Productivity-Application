// Small fetch wrapper shared by every page
async function api(path, method = "GET", body) {
  const res = await fetch("/api" + path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    credentials: "same-origin",
    body: body ? JSON.stringify(body) : undefined,
  });
  let data = {};
  try { data = await res.json(); } catch (_) {}
  if (!res.ok) { const e = new Error(data.error || "Something went wrong. Try again."); e.status = res.status; throw e; }
  return data;
}

function showMsg(el, text, ok = false) {
  el.textContent = text;
  el.classList.toggle("ok", ok);
}

// Wire up a form: runs handler(values, msgEl, form), shows errors in #msg, disables the button while busy
function bindForm(formId, handler) {
  const form = document.getElementById(formId);
  const msg = document.getElementById("msg");
  const btn = form.querySelector("button[type=submit]");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    showMsg(msg, "");
    btn.disabled = true;
    try { await handler(Object.fromEntries(new FormData(form)), msg, form); }
    catch (err) { showMsg(msg, err.message); }
    finally { btn.disabled = false; }
  });
}
