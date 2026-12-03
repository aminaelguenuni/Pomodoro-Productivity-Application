bindForm("register-form", async (v) => {
  if (v.password.length < 8) throw new Error("Password must be at least 8 characters.");
  await api("/register", "POST", v);
  window.location.href = "profile.html";
});