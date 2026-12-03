bindForm("login-form", async (v) => {
  await api("/login", "POST", v);
  window.location.href = "profile.html";
});
// Already signed in? Skip the form.
api("/me").then(() => (window.location.href = "profile.html")).catch(() => {});
