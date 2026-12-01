// Ordenar opciones por precio o valoracion ("sin datos" siempre al final)
(function(){
  var btns=document.querySelectorAll('.sortbar button');
  function ordenar(k){
    document.querySelectorAll('ul.ops').forEach(function(ul){
      var items=[].slice.call(ul.children);
      items.sort(function(a,b){
        var pa=+a.dataset.precio,pb=+b.dataset.precio,va=+a.dataset.val,vb=+b.dataset.val;
        if(k==='precio')return pa-pb;
        if(va<0&&vb>=0)return 1; if(vb<0&&va>=0)return -1;
        return (vb-va)||(pa-pb);
      });
      items.forEach(function(li){ul.appendChild(li)});
    });
    btns.forEach(function(b){b.setAttribute('aria-pressed',b.dataset.orden===k)});
  }
  btns.forEach(function(b){b.addEventListener('click',function(){ordenar(b.dataset.orden)})});
  ordenar('precio');
  // Elegir que cesta genera la lista de la compra
  var sel=document.getElementById('sel-lista');
  if(sel){sel.addEventListener('change',function(){
    document.querySelectorAll('[data-cesta]').forEach(function(e){e.hidden=e.dataset.cesta!==sel.value});
  });}
})();
