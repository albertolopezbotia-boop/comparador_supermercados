// Vistas (pestañas), cesta elegida y filtros de productos. Sin JS se ven todas las vistas.
(function(){
  var CLAVE='comparador_cesta';
  var vistas=['cestas','productos','lista','portienda','comparativa','lidl'];

  function ir(v){
    if(vistas.indexOf(v)<0)v='cestas';
    vistas.forEach(function(n){document.getElementById(n).classList.toggle('activa',n===v)});
    document.querySelectorAll('.tabbar a').forEach(function(a){
      if(a.dataset.v===v)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
    });
    window.scrollTo(0,0);
  }
  document.querySelectorAll('.tabbar a').forEach(function(a){
    a.addEventListener('click',function(e){
      e.preventDefault();ir(a.dataset.v);
      try{history.replaceState(null,'','#'+a.dataset.v)}catch(x){}
    });
  });
  ir((location.hash||'').replace('#',''));

  // cesta elegida = tienda(s) + modo; decide el resumen, el titular y la lista
  var porClave=document.querySelectorAll('.seg [data-clave]');
  var porModo=document.querySelectorAll('.seg [data-modo]');
  function panel(key){
    var ps=document.querySelectorAll('.resumen');
    for(var i=0;i<ps.length;i++){if(ps[i].dataset.cesta===key)return ps[i]}
    return null;
  }
  function elegir(clave,modo,guardar){
    var key=clave+':'+modo;
    if(!panel(key))return false;
    document.querySelectorAll('[data-cesta]').forEach(function(p){p.hidden=p.dataset.cesta!==key});
    porClave.forEach(function(b){b.setAttribute('aria-pressed',b.dataset.clave===clave)});
    porModo.forEach(function(b){
      b.setAttribute('aria-pressed',b.dataset.modo===modo);
      var p=panel(clave+':'+b.dataset.modo),t=b.querySelector('.total-modo');
      if(p&&t)t.textContent=p.dataset.total;
    });
    document.querySelectorAll('.mini').forEach(function(m){
      if(m.dataset.key===key)m.setAttribute('aria-current','true');else m.removeAttribute('aria-current');
    });
    if(guardar){try{localStorage.setItem(CLAVE,key)}catch(x){}}
    return true;
  }
  porClave.forEach(function(b){b.addEventListener('click',function(){
    var m=document.querySelector('.seg [data-modo][aria-pressed="true"]');
    elegir(b.dataset.clave,m?m.dataset.modo:'saludable',true);
  })});
  porModo.forEach(function(b){b.addEventListener('click',function(){
    var c=document.querySelector('.seg [data-clave][aria-pressed="true"]');
    if(c)elegir(c.dataset.clave,b.dataset.modo,true);
  })});
  document.querySelectorAll('[data-elegir]').forEach(function(b){b.addEventListener('click',function(){
    var p=b.dataset.elegir.split(':');elegir(p[0],p[1],true);
  })});
  var inicial=document.querySelector('.resumen:not([hidden])');
  var guardada=null;
  try{guardada=localStorage.getItem(CLAVE)}catch(x){}
  var partes=(guardada||'').split(':');
  if(partes.length!==2||!elegir(partes[0],partes[1],false)){
    if(inicial){var k=inicial.dataset.cesta.split(':');elegir(k[0],k[1],false);}
  }

  // filtros de productos
  var chips=document.querySelectorAll('.chips button');
  chips.forEach(function(c){c.addEventListener('click',function(){
    var f=c.dataset.f,n=0;
    chips.forEach(function(o){o.setAttribute('aria-pressed',o===c)});
    document.querySelectorAll('.cmp[data-tags]').forEach(function(a){
      var ok=f==='todos'||(' '+a.dataset.tags+' ').indexOf(' '+f+' ')>=0;
      a.hidden=!ok;if(ok)n++;
    });
    document.getElementById('vacio').hidden=n>0;
  })});
})();
