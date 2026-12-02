/* Robix Technologies · SIMDRIVE: interacción de la landing */
(function () {
  "use strict";

  var doc = document.documentElement;
  doc.classList.remove("no-js");

  /* ---------------------------------------------------- Idioma (ES / EN) */
  var DICT = window.I18N || { es: {}, en: {} };
  var STORE_KEY = "robix-lang";
  var current = "es";

  // Guarda el español original del HTML para poder volver a él.
  document.querySelectorAll("[data-i18n]").forEach(function (el) {
    var key = el.getAttribute("data-i18n");
    if (!(key in DICT.es)) DICT.es[key] = el.innerHTML.trim();
  });
  document.querySelectorAll("[data-i18n-attr]").forEach(function (el) {
    el.getAttribute("data-i18n-attr").split(";").forEach(function (pair) {
      var p = pair.split(":");
      if (!(p[1] in DICT.es)) DICT.es[p[1]] = el.getAttribute(p[0]) || "";
    });
  });

  function t(key) {
    return (DICT[current] && DICT[current][key]) || DICT.es[key] || "";
  }

  function setLang(lang) {
    if (!DICT[lang]) lang = "es";
    current = lang;
    doc.lang = lang;
    document.querySelectorAll("[data-i18n]").forEach(function (el) {
      var v = t(el.getAttribute("data-i18n"));
      if (v) el.innerHTML = v;
    });
    document.querySelectorAll("[data-i18n-attr]").forEach(function (el) {
      el.getAttribute("data-i18n-attr").split(";").forEach(function (pair) {
        var p = pair.split(":");
        el.setAttribute(p[0], t(p[1]));
      });
    });
    document.querySelectorAll(".lang-switch button").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-lang") === lang));
    });
    var status = document.getElementById("form-status");
    if (status && status.dataset.key) status.textContent = t(status.dataset.key);
    try { localStorage.setItem(STORE_KEY, lang); } catch (e) { /* almacenamiento no disponible */ }
  }

  var saved = null;
  try { saved = localStorage.getItem(STORE_KEY); } catch (e) { /* */ }
  var initial = saved || ((navigator.language || "es").toLowerCase().indexOf("es") === 0 ? "es" : "en");
  if (initial !== "es") setLang(initial);

  document.querySelectorAll(".lang-switch button").forEach(function (b) {
    b.addEventListener("click", function () { setLang(b.getAttribute("data-lang")); });
  });

  /* ---------------------------------------------------- Cabecera y menú móvil */
  var header = document.querySelector(".site-header");
  var toggle = document.querySelector(".nav-toggle");
  var links = document.getElementById("nav-links");

  function onScroll() { header.classList.toggle("scrolled", window.scrollY > 20); }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  function closeMenu() {
    links.classList.remove("open");
    toggle.setAttribute("aria-expanded", "false");
  }
  toggle.addEventListener("click", function () {
    var open = links.classList.toggle("open");
    toggle.setAttribute("aria-expanded", String(open));
  });
  links.querySelectorAll("a").forEach(function (a) { a.addEventListener("click", closeMenu); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeMenu(); });

  /* ---------------------------------------------------- Enlace activo según la sección */
  var navMap = {};
  links.querySelectorAll('a[href^="#"]:not(.btn)').forEach(function (a) { navMap[a.getAttribute("href").slice(1)] = a; });

  if ("IntersectionObserver" in window) {
    var spy = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting) return;
        Object.keys(navMap).forEach(function (id) { navMap[id].classList.toggle("active", id === en.target.id); });
      });
    }, { rootMargin: "-45% 0px -50% 0px" });
    document.querySelectorAll("main section[id]").forEach(function (s) { spy.observe(s); });

    /* ------------------------------------------------ Aparición al hacer scroll */
    var reveal = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add("in"); reveal.unobserve(en.target); }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -40px 0px" });
    document.querySelectorAll(".reveal").forEach(function (el, i) {
      el.style.transitionDelay = (i % 4) * 70 + "ms";
      reveal.observe(el);
    });
  } else {
    document.querySelectorAll(".reveal").forEach(function (el) { el.classList.add("in"); });
  }

  /* ---------------------------------------------------- Repetir la animación del logo */
  var stage = document.querySelector(".logo-stage");
  var logo = document.getElementById("hero-logo");
  if (stage && logo) {
    // La animación espera a que el logo entre en pantalla (está al final de la página).
    if ("IntersectionObserver" in window) {
      var seen = new IntersectionObserver(function (entries) {
        if (entries[0].isIntersecting) { logo.classList.add("play"); seen.disconnect(); }
      }, { threshold: 0.5 });
      seen.observe(logo);
    } else {
      logo.classList.add("play");
    }
    stage.addEventListener("click", function () {
      logo.classList.add("play");
      // Sustituir el SVG por un clon reinicia sus animaciones CSS.
      var svg = logo.querySelector("svg");
      if (svg) logo.replaceChild(svg.cloneNode(true), svg);
    });
  }

  /* ---------------------------------------------------- Pestañas "Para quién" */
  var tabs = Array.prototype.slice.call(document.querySelectorAll('[role="tab"]'));
  function selectTab(tab, focus) {
    tabs.forEach(function (t) {
      var on = t === tab;
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
      document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
    });
    if (focus) tab.focus();
  }
  tabs.forEach(function (tab, i) {
    tab.addEventListener("click", function () { selectTab(tab); });
    tab.addEventListener("keydown", function (e) {
      var k = e.key, n = tabs.length, j = null;
      if (k === "ArrowRight") j = (i + 1) % n;
      else if (k === "ArrowLeft") j = (i - 1 + n) % n;
      else if (k === "Home") j = 0;
      else if (k === "End") j = n - 1;
      if (j !== null) { e.preventDefault(); selectTab(tabs[j], true); }
    });
  });

  /* ---------------------------------------------------- Preguntas: solo una abierta a la vez */
  var faqs = document.querySelectorAll(".faq details");
  faqs.forEach(function (d) {
    d.addEventListener("toggle", function () {
      if (d.open) faqs.forEach(function (o) { if (o !== d) o.open = false; });
    });
  });

  /* ---------------------------------------------------- Formulario (aún sin envío real) */
  var form = document.getElementById("contact-form");
  var status = document.getElementById("form-status");
  if (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var ok = true;
      ["name", "email"].forEach(function (n) {
        var f = form.elements[n];
        var valid = f.value.trim() !== "" && (n !== "email" || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.value.trim()));
        f.classList.toggle("invalid", !valid);
        if (!valid) ok = false;
      });
      status.dataset.key = ok ? "form.ok" : "form.err";
      status.textContent = t(status.dataset.key);
      status.classList.toggle("err", !ok);
      if (ok) form.reset();
    });
  }

  /* ---------------------------------------------------- Año del pie */
  var y = document.getElementById("year");
  if (y) y.textContent = new Date().getFullYear();
})();
