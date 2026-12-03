const token = new URLSearchParams(location.search).get("token");
bindForm("reset-form", async (v, msg) => {
  if (!token) throw new Error("This reset link is missing its token. Request a new one.");
  if (v.password.length < 8) throw new Error("Password must be at least 8 characters.");
  if (v.password !== v.confirm) throw new Error("Passwords don't match.");
  await api("/reset-password", "POST", { token, password: v.password });
  showMsg(msg, "Password updated. Redirecting to sign in…", true);
  setTimeout(() => (window.location.href = "login.html"), 1500);
});