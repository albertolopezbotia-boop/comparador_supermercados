(function () {
  "use strict";
  var datos = JSON.parse(document.getElementById("datos").textContent);
  var CLAVE_CESTA = "comparador_movil_cesta";
  var selector = document.querySelector("[data-selector]");

  function leer(clave) {
    try { return window.localStorage.getItem(clave); } catch (e) { return null; }
  }
  function escribir(clave, valor) {
    try { window.localStorage.setItem(clave, valor); } catch (e) { /* sin almacenamiento: no se recuerda */ }
  }
  function quitar(clave) {
    try { window.localStorage.removeItem(clave); } catch (e) { /* nada */ }
  }
  function claveMarcas(cesta) { return "comparador_movil_" + datos.fecha + "_" + cesta; }
  function euros(x) {
    var t = (Math.round(x * 100) / 100).toFixed(2).replace(".", ",");
    return t.replace(/\B(?=(\d{3})+(?!\d))/g, ".") + " €";
  }
  function panelActivo() { return document.querySelector("[data-cesta]:not([hidden])"); }

  function marcadas(cesta) {
    try {
      var v = JSON.parse(leer(claveMarcas(cesta)) || "[]");
      return Array.isArray(v) ? v.map(String) : [];
    } catch (e) { return []; }
  }

  function repintar(panel) {
    var hechas = marcadas(panel.getAttribute("data-cesta"));
    panel.querySelectorAll("li[data-pid]").forEach(function (li) {
      var hecha = hechas.indexOf(li.getAttribute("data-pid")) >= 0;
      li.classList.toggle("hecha", hecha);
      li.querySelector("input").checked = hecha;
    });
    panel.querySelectorAll("ul").forEach(function (ul) {
      var lis = Array.prototype.slice.call(ul.querySelectorAll("li[data-pid]"));
      lis.sort(function (a, b) {
        var ha = a.classList.contains("hecha") ? 1 : 0, hb = b.classList.contains("hecha") ? 1 : 0;
        return ha - hb || Number(a.getAttribute("data-orden")) - Number(b.getAttribute("data-orden"));
      });
      lis.forEach(function (li) { ul.appendChild(li); });
    });
    panel.querySelectorAll("[data-tienda]").forEach(function (t) {
      var carro = 0, pendiente = 0;
      t.querySelectorAll("li[data-pid]").forEach(function (li) {
        var imp = Number(li.getAttribute("data-importe"));
        if (li.classList.contains("hecha")) carro += imp; else pendiente += imp;
      });
      t.querySelector("[data-en-carro]").textContent = euros(carro);
      var vale = 0;
      t.querySelectorAll("[data-vale]").forEach(function (v) { vale += Number(v.getAttribute("data-vale")); });
      pendiente = Math.max(0, Math.round((pendiente - vale) * 100) / 100);
      t.querySelector("[data-pendiente]").textContent = euros(pendiente);
    });
  }

  function mostrar(clave) {
    document.querySelectorAll("[data-cesta]").forEach(function (p) {
      p.hidden = p.getAttribute("data-cesta") !== clave;
    });
    repintar(panelActivo());
  }

  document.addEventListener("change", function (e) {
    var input = e.target;
    var li = input.closest && input.closest("li[data-pid]");
    if (!li) return;
    var panel = li.closest("[data-cesta]");
    var cesta = panel.getAttribute("data-cesta");
    var pid = li.getAttribute("data-pid");
    var hechas = marcadas(cesta).filter(function (x) { return x !== pid; });
    if (input.checked) hechas.push(pid);
    escribir(claveMarcas(cesta), JSON.stringify(hechas));
    repintar(panel);
  });

  selector.addEventListener("change", function () {
    escribir(CLAVE_CESTA, selector.value);
    mostrar(selector.value);
    reponerBoton();
  });

  var botonDesmarcar = document.querySelector("[data-desmarcar]");
  var textoDesmarcar = botonDesmarcar.textContent;
  var temporizador = null;
  function reponerBoton() {
    clearTimeout(temporizador);
    temporizador = null;
    botonDesmarcar.textContent = textoDesmarcar;
  }
  botonDesmarcar.addEventListener("click", function () {
    if (temporizador === null) {
      botonDesmarcar.textContent = "¿Seguro? Toca otra vez";
      temporizador = setTimeout(reponerBoton, 3000);
      return;
    }
    reponerBoton();
    var panel = panelActivo();
    quitar(claveMarcas(panel.getAttribute("data-cesta")));
    repintar(panel);
  });

  var guardada = leer(CLAVE_CESTA);
  var inicial = datos.cestas.indexOf(guardada) >= 0 ? guardada : datos.defecto;
  selector.value = inicial;
  mostrar(inicial);
})();
