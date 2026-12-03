(function () {
  "use strict";
  var storageKey = "zhixu-theme";
  var cookieKey = "zhixu_theme";
  var modes = ["blue", "eye", "dark", "system"];

  function readCookie() {
    try {
      var prefix = cookieKey + "=";
      var item = document.cookie.split(";").map(function (part) { return part.trim(); })
        .find(function (part) { return part.indexOf(prefix) === 0; });
      return item ? decodeURIComponent(item.slice(prefix.length)) : "";
    } catch (_) {
      return "";
    }
  }

  function savePreference(mode) {
    try { localStorage.setItem(storageKey, mode); } catch (_) {}
    try {
      document.cookie = cookieKey + "=" + encodeURIComponent(mode) +
        "; Path=/; Max-Age=31536000; SameSite=Lax" +
        (location.protocol === "https:" ? "; Secure" : "");
    } catch (_) {}
  }

  function apply(value) {
    var mode = modes.indexOf(value) >= 0 ? value : "blue";
    var effective = mode === "system"
      ? (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "blue")
      : mode;
    document.documentElement.setAttribute("data-zhixu-theme", effective);
    document.documentElement.setAttribute("data-zhixu-theme-mode", mode);
    document.querySelectorAll("[data-zhixu-theme-choice]").forEach(function (item) {
      var selected = item.getAttribute("data-zhixu-theme-choice") === mode;
      item.classList.toggle("active", selected);
      item.setAttribute("aria-checked", selected ? "true" : "false");
    });
  }

  var preference = "";
  try { preference = localStorage.getItem(storageKey) || ""; } catch (_) {}
  if (modes.indexOf(preference) < 0) preference = readCookie();
  if (modes.indexOf(preference) < 0) preference = "blue";
  apply(preference);

  window.zhixuSetTheme = function (value) {
    if (modes.indexOf(value) < 0) return;
    savePreference(value);
    apply(value);
  };

  if (window.matchMedia) {
    var media = window.matchMedia("(prefers-color-scheme: dark)");
    var onMediaChange = function () {
      if (document.documentElement.getAttribute("data-zhixu-theme-mode") === "system") apply("system");
    };
    if (media.addEventListener) media.addEventListener("change", onMediaChange);
    else if (media.addListener) media.addListener(onMediaChange);
  }

  function restoreActiveNavigation() {
    var nav = document.querySelector(".sidebar-nav");
    if (!nav) return;
    var active = nav.querySelector("a.active");
    if (!active) return;
    var group = active.closest(".nav-group");
    var panel = group && group.querySelector(".collapse");
    if (panel && !panel.classList.contains("show")) {
      if (window.bootstrap && bootstrap.Collapse) bootstrap.Collapse.getOrCreateInstance(panel, { toggle: false }).show();
      else panel.classList.add("show");
    }
    requestAnimationFrame(function () {
      var navRect = nav.getBoundingClientRect();
      var activeRect = active.getBoundingClientRect();
      if (activeRect.top < navRect.top || activeRect.bottom > navRect.bottom) {
        nav.scrollTop += activeRect.top - navRect.top - Math.max(10, (navRect.height - activeRect.height) / 2);
      }
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", restoreActiveNavigation);
  else restoreActiveNavigation();
  window.addEventListener("pageshow", restoreActiveNavigation);
  document.addEventListener("shown.bs.collapse", restoreActiveNavigation);
})();
