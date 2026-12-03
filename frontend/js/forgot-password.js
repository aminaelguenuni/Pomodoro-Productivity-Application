bindForm("forgot-form", async (v, msg, form) => {
  await api("/forgot-password", "POST", v);
  showMsg(msg, "If that email has an account, a reset link is on its way.", true);
  form.reset();
});
