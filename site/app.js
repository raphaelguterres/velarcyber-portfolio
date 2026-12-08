(() => {
  "use strict";

  const year = document.getElementById("year");
  if (year) year.textContent = new Date().getFullYear();

  const button = document.querySelector(".menu-button");
  const menu = document.getElementById("navlinks");
  if (button && menu) {
    const label = button.querySelector("span");
    const setMenuOpen = (open) => {
      menu.classList.toggle("open", open);
      button.setAttribute("aria-expanded", String(open));
      label.textContent = open ? "Fechar menu" : "Menu";
    };

    button.addEventListener("click", () => setMenuOpen(!menu.classList.contains("open")));
    button.closest(".header").addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || !menu.classList.contains("open")) return;
      setMenuOpen(false);
      button.focus();
    });

    menu.addEventListener("click", (event) => {
      const link = event.target.closest('a[href^="#"]');
      if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;

      setMenuOpen(false);
      const target = document.getElementById(link.hash.slice(1));
      if (!target) return;
      target.setAttribute("tabindex", "-1");
      target.focus({ preventScroll: true });
    });

    document.body.classList.add("has-menu");
  }

  if (!matchMedia("(min-width: 761px) and (prefers-reduced-motion: no-preference)").matches
      || !document.getElementById("velar-3d-canvas") || !window.WebGLRenderingContext) return;

  const three = document.createElement("script");
  three.src = "/assets/vendor/three-r128.min.js";
  three.addEventListener("load", () => {
    const artwork = document.createElement("script");
    artwork.src = "/velar-3d.js?v=20261208";
    document.head.append(artwork);
  }, { once: true });
  document.head.append(three);
})();
