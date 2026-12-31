// Runs before first paint so the saved theme never flashes.
(function () {
  var theme = "dark";
  try { theme = localStorage.getItem("lostudyla-theme") || "dark"; } catch (e) {}
  document.documentElement.dataset.theme = theme;
  try {
    var zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    if (zone) document.cookie = "tz=" + zone + "; path=/; max-age=31536000; SameSite=Lax" +
      (location.protocol === "https:" ? "; Secure" : "");
  } catch (e) {}
})();
