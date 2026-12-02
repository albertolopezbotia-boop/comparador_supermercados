// Edición de la lista de la compra: quitar, cambiar de opción y cambiar unidades.
// Recalcula envases e importes con las mismas reglas que comparador/costes.py (coste_semana)
// a partir de los datos incrustados en #datos. Sin JS la lista se queda como se generó.
// Todo el texto se pone con textContent: nada de lo que viene del JSON se interpreta como HTML.
(function(){
  var nodo=document.getElementById('datos'),D;
  if(!nodo)return;
  try{D=JSON.parse(nodo.textContent)}catch(e){return}
  if(!D||!D.cestas||!D.productos)return;

  var PASO={ud:1,g:50,ml:100};
  var TOPE={ud:50,g:20000,ml:20000};  // máximo editable: 20 veces lo pedido o este mínimo
  function maximo(p){return Math.max(20*p.cantidad.valor,TOPE[p.cantidad.unidad]||50)}
  var prod={},opc={};
  D.productos.forEach(function(p){
    prod[p.id]=p;
    p.opciones.forEach(function(o){opc[o.id]=o});
  });
  var estado={};    // cesta -> {producto: {oid, qty, quitado, casa}}
  var marcados={};  // cesta -> {producto: true} (casillas tachadas)

  // --- Cálculo (espejo de costes.py) ------------------------------------------------------
  function redondear(x){return Number(Math.round(Number(x.toFixed(6)+'e2'))+'e-2')}
  function techo(x){return Math.ceil(Number(x.toFixed(9)))}

  function coste(o,p,qty){
    if(qty===p.cantidad.valor)return {envases:o.envases,importe:o.importe,cupon:!!o.cupon_aplicado,extra:o.cupon_extra||null};
    if(o.tipo==='casera'){
      if(o.lote){var l=Math.max(1,techo(qty/o.lote.rendimiento));return {envases:l,importe:redondear(l*o.lote.coste)}}
      var f=qty/p.cantidad.valor;
      return {envases:Math.max(1,techo(f*o.envases)),importe:redondear(o.importe*f)};
    }
    if(o.al_peso){
      if(p.cantidad.unidad!=='g')return {envases:1,importe:redondear(o.precio)};
      var ip=redondear(qty/1000*o.precio),cp=o.cupon;
      if(cp&&cp.tipo==='porcentaje')return {envases:1,importe:redondear(ip*(1-cp.valor/100)),cupon:true};
      return {envases:1,importe:ip};
    }
    var c=o.por_envase;
    if(c==null||!(c>0)||qty<=0)return {envases:1,importe:redondear(o.precio)};
    var n=Math.max(1,techo(qty/c)),precio=o.precio,of=o.oferta,env=n,imp=n*precio,activa=false;
    if(of){
      if(of.tipo==='descuento_unidad'){
        imp=of.descuento>precio?0:n*(precio-of.descuento);
        activa=of.descuento<=precio;
      }else if(of.tipo==='multiunidad'){
        var m=Math.max(n,of.unidades),semanas=m*c/qty;
        if(!(n<of.unidades&&semanas>o.vida_util_semanas)){
          env=m;imp=Math.floor(m/of.unidades)*of.pago*precio+(m%of.unidades)*precio;
          activa=true;
        }
      }
    }
    var cu=o.cupon,conCupon=false,extra=null;
    if(cu&&cu.tipo!=='importe_fijo'){
      // cupón manual sobre el precio que deja la oferta del estante (espejo de _aplicar_cupon)
      var grupo=cu.tipo==='nxm'||cu.tipo==='segunda_pct',
          min=Math.max(grupo?cu.unidades:1,Math.ceil(cu.minimo||0)),mm=env,base=imp,base0=imp,env0=env,ok=true;
      if(env<min){
        if(!grupo)ok=false;
        else if(min*c/qty>o.vida_util_semanas)ok=false;
        else{mm=min;base=importeDe(o,of,activa,mm)}
      }
      if(ok){
        var pu=base/mm,nuevo;
        if(cu.tipo==='porcentaje')nuevo=base*(1-cu.valor/100);
        else if(cu.tipo==='euros_unidad')nuevo=mm*Math.max(0,pu-cu.valor);
        else if(cu.tipo==='nxm')nuevo=base-Math.floor(mm/cu.unidades)*(cu.unidades-cu.pago)*pu;
        else nuevo=base-Math.floor(mm/2)*(cu.valor/100)*pu;
        nuevo=Math.max(0,nuevo);
        if(mm>env0){
          // compra de más: se compara con lo mismo sin cupón; se dice qué se paga hoy y qué se ahorra
          var ahorro=redondear(mm*base0/env0-nuevo);
          if(ahorro>0){env=mm;imp=nuevo;conCupon=true;extra={hoy:redondear(nuevo-base0),ahorro:ahorro}}
        }else if(redondear(base-nuevo)>0){env=mm;imp=nuevo;conCupon=true}
      }
    }
    return {envases:env,importe:redondear(imp),cupon:conCupon,extra:extra};
  }
  function importeDe(o,of,activa,k){
    var precio=o.precio;
    if(of&&activa){
      if(of.tipo==='multiunidad')return Math.floor(k/of.unidades)*of.pago*precio+(k%of.unidades)*precio;
      if(of.tipo==='descuento_unidad')return k*Math.max(0,precio-of.descuento);
    }
    return k*precio;
  }

  // Vales de cesta (importe_fijo): se restan del subtotal de su tienda si llega al mínimo.
  function vales(t,sub){
    var res=[],resto=sub;
    ((D.vales||{})[t]||[]).forEach(function(v){
      var r=redondear(resto);
      if(sub>0&&sub>=(v.minimo||0)&&r>0){
        var imp=redondear(Math.min(v.valor,r));
        res.push({importe:imp,texto:v.texto});resto=redondear(resto-imp);
      }
    });
    return res;
  }

  // --- Formato ------------------------------------------------------------------------------
  function euros(x){
    if(typeof x!=='number'||!isFinite(x)||Math.abs(x)>=1e12)return '—';
    var t=x.toFixed(2).split('.');
    return t[0].replace(/\B(?=(\d{3})+(?!\d))/g,'.')+','+t[1]+' €';
  }
  function numero(x){return String(Math.round(x*100)/100).replace('.',',')}
  function cap(t){return t.charAt(0).toUpperCase()+t.slice(1)}
  var ETIQUETA={tm7:'alternativa TM7',casera:'casero'};

  // --- Estado y almacenamiento --------------------------------------------------------------
  function clave(key){return 'comparador_edicion_'+D.fecha+'_'+key}
  function guardar(key){
    var e=estado[key];
    try{
      if(Object.keys(e).length)localStorage.setItem(clave(key),JSON.stringify(e));
      else localStorage.removeItem(clave(key));
    }catch(x){}
  }
  function claveTachados(key){return 'comparador_tachados_'+D.fecha+'_'+key}
  function leerTachados(key){
    var r={},crudo=null,d;
    try{crudo=localStorage.getItem(claveTachados(key))}catch(x){}
    if(!crudo)return r;
    try{d=JSON.parse(crudo)}catch(x){return r}
    if(!d||typeof d!=='object'||Array.isArray(d))return r;
    Object.keys(d).forEach(function(k){if(d[k]===true&&prod[k])r[k]=true});
    return r;
  }
  function guardarTachados(key){
    var m=marcados[key]||{},k=Object.keys(m).filter(function(i){return m[i]});
    try{
      if(k.length){var o={};k.forEach(function(i){o[i]=true});localStorage.setItem(claveTachados(key),JSON.stringify(o))}
      else localStorage.removeItem(claveTachados(key));
    }catch(x){}
  }
  function tachar(key,pid,valor){
    marcados[key]=marcados[key]||{};
    if(valor)marcados[key][pid]=true;else delete marcados[key][pid];
    guardarTachados(key);
  }
  function permitidas(key,p){
    var tiendas=(D.tiendas_cesta||{})[key.split(':')[0]]||[];
    return p.opciones.filter(function(o){return !o.solo_informativa&&tiendas.indexOf(o.tienda)>=0});
  }
  function leer(key){
    var crudo=null,datos,limpio={};
    try{crudo=localStorage.getItem(clave(key))}catch(x){}
    if(!crudo)return limpio;
    try{datos=JSON.parse(crudo)}catch(x){return limpio}
    if(!datos||typeof datos!=='object'||Array.isArray(datos))return limpio;
    D.cestas[key].forEach(function(b){
      var e=datos[b.producto],p=prod[b.producto],r={};
      if(!e||typeof e!=='object'||!p)return;
      if(e.quitado===true)r.quitado=true;
      if(typeof e.casa==='boolean'&&e.casa!==!!b.en_casa)r.casa=e.casa;
      if(typeof e.oid==='string'&&permitidas(key,p).some(function(o){return o.id===e.oid}))r.oid=e.oid;
      if(typeof e.qty==='number'&&isFinite(e.qty)&&e.qty>0)r.qty=Math.min(e.qty,maximo(p));
      if(Object.keys(r).length)limpio[b.producto]=r;
    });
    return limpio;
  }

  // --- Líneas ------------------------------------------------------------------------------
  function lineas(key){
    var vivas=[],quitadas=[],encasa=[];
    D.cestas[key].forEach(function(b){
      var p=prod[b.producto],e=estado[key][b.producto]||{};
      // «en casa»: por la lista (b.en_casa) o por «Ya lo tengo»; casa:false lo vuelve a añadir
      if(e.casa!==undefined?e.casa:!!b.en_casa){encasa.push(p);return}
      if(e.quitado){quitadas.push(p);return}
      var o=opc[e.oid||b.opcion],qty=e.qty!==undefined?e.qty:p.cantidad.valor;
      vivas.push({p:p,o:o,qty:qty,base:b.opcion,coste:coste(o,p,qty),
                  mod:o.id!==b.opcion||qty!==p.cantidad.valor});
    });
    return {vivas:vivas,quitadas:quitadas,encasa:encasa};
  }
  function editar(key,pid,cambio){
    var base=D.cestas[key].filter(function(b){return b.producto===pid})[0],p=prod[pid];
    if(!base||!p)return;
    var e=Object.assign({},estado[key][pid],cambio);
    if(e.oid===base.opcion)delete e.oid;
    if(e.qty!==undefined&&Math.abs(e.qty-p.cantidad.valor)<1e-9)delete e.qty;
    if(!e.quitado)delete e.quitado;
    if(e.casa===undefined||e.casa===!!base.en_casa)delete e.casa;
    if(Object.keys(e).length)estado[key][pid]=e;else delete estado[key][pid];
    guardar(key);
    pintar(key);
  }

  // --- Pintado ------------------------------------------------------------------------------
  function el(tag,atributos,texto){
    var n=document.createElement(tag);
    Object.keys(atributos||{}).forEach(function(k){n.setAttribute(k,atributos[k])});
    if(texto!==undefined)n.textContent=texto;
    return n;
  }
  function panel(key){
    var ps=document.querySelectorAll('#lista [data-cesta]');
    for(var i=0;i<ps.length;i++){if(ps[i].dataset.cesta===key)return ps[i]}
    return null;
  }
  function etiquetaOpcion(o,p,qty){
    var t=cap(o.tienda)+' · '+o.nombre;
    if(ETIQUETA[o.tipo])t+=' ('+ETIQUETA[o.tipo]+')';
    return t+' · '+euros(coste(o,p,qty).importe);
  }

  // Título y detalle del artículo sin repetir el formato (espejo de partes_articulo en generar.py).
  function partesArticulo(o){
    var nombre=(o.nombre||'').trim(),formato=(o.formato||'').trim();
    var n=formato.length;
    if(formato&&nombre.toLowerCase().slice(-n)===formato.toLowerCase()&&
       (nombre.length===n||!/[\p{L}\p{N}]/u.test(nombre.charAt(nombre.length-n-1)))){
      nombre=nombre.slice(0,nombre.length-formato.length).replace(/[ ,\-·]+$/,'')||(o.nombre||'').trim();
    }
    var titulo=[nombre,o.marca].filter(Boolean).join(' ');
    var ya=formato&&titulo.toLowerCase().indexOf(formato.toLowerCase())>=0;
    return {titulo:titulo,detalle:[titulo,ya?'':formato].filter(Boolean).join(' '),formato:formato};
  }
  function notaLinea(l){
    var p=l.p,o=l.o,nota='('+p.nombre;
    if(o.antiguo)nota+=', precio antiguo '+o.antiguo;
    if(o.tipo!=='normal')nota+=', hay que prepararlo';
    if(l.coste.cupon)nota+=', cupón manual';
    return nota;
  }
  function textoCupon(l){
    var ex=l.coste.extra;
    return ex?'compras '+l.coste.envases+', pagas '+(ex.hoy>=0?'+':'−')+euros(Math.abs(ex.hoy))+
      ' hoy, ahorras '+euros(ex.ahorro)+' a medio plazo':'';
  }
  // Texto de una línea de la lista: producto, formato, envases y notas de cupón.
  function etiquetaLinea(l,id){
    var p=l.p,o=l.o,etq=el('label',{'for':id});
    etq.appendChild(document.createTextNode(partesArticulo(o).detalle+' × '+l.coste.envases+' '));
    var nota='('+p.nombre;
    if(o.antiguo)nota+=', precio antiguo '+o.antiguo;
    if(o.tipo!=='normal')nota+=', hay que prepararlo';
    if(l.coste.cupon)nota+=', cupón manual';
    var ex=l.coste.extra;
    if(ex)nota+=': compras '+l.coste.envases+', pagas '+(ex.hoy>=0?'+':'−')+euros(Math.abs(ex.hoy))+
      ' hoy, ahorras '+euros(ex.ahorro)+' a medio plazo';
    etq.appendChild(el('small',{},nota+')'));
    return etq;
  }

  // Agrupa las líneas vivas por tienda: subtotal, vales y total (lo usan la lista y «Por tienda»).
  function grupos(key,vivas){
    var orden=(D.tiendas_cesta||{})[key.split(':')[0]]||[],res=[];
    orden.forEach(function(t){
      var ls=vivas.filter(function(l){return l.o.tienda===t});
      if(!ls.length)return;
      var sub=redondear(ls.reduce(function(s,l){return s+l.coste.importe},0));
      var vs=vales(t,sub);
      res.push({t:t,ls:ls,vs:vs,tot:redondear(vs.reduce(function(s,v){return s-v.importe},sub))});
    });
    return res;
  }

  function pintarLinea(key,l,idx){
    var p=l.p,o=l.o,paso=PASO[p.cantidad.unidad]||1;
    var li=el('li',{'data-producto':p.id,'data-opcion':o.id,'data-envases':l.coste.envases});
    if(l.mod)li.className='modificada';
    var id='e'+idx+'-'+key.replace(':','-');
    var chk=el('input',{type:'checkbox',id:id});
    chk.checked=!!(marcados[key]&&marcados[key][p.id]);
    chk.addEventListener('change',function(){tachar(key,p.id,chk.checked);pintarTienda(key)});
    var etq=etiquetaLinea(l,id);
    li.appendChild(chk);li.appendChild(etq);
    li.appendChild(el('span',{'class':'r nowrap'},euros(l.coste.importe)));

    var ed=el('div',{'class':'edic'});
    var menos=el('button',{type:'button','class':'paso','data-accion':'menos',
      'aria-label':'Menos '+p.nombre},'−');
    menos.disabled=l.qty-paso<=1e-9;
    ed.appendChild(menos);
    ed.appendChild(el('span',{'class':'cant nowrap','data-cantidad':''},
      numero(l.qty)+' '+p.cantidad.unidad));
    var mas=el('button',{type:'button','class':'paso','data-accion':'mas',
      'aria-label':'Más '+p.nombre},'+');
    mas.disabled=l.qty+paso>maximo(p)+1e-9;
    ed.appendChild(mas);
    var otras=permitidas(key,p);
    if(otras.length>1){
      var sel=el('select',{'data-accion':'cambiar','aria-label':'Cambiar la opción de '+p.nombre});
      otras.forEach(function(x){
        var op=el('option',{value:x.id},etiquetaOpcion(x,p,l.qty));
        if(x.id===o.id)op.selected=true;
        sel.appendChild(op);
      });
      ed.appendChild(sel);
    }
    ed.appendChild(el('button',{type:'button','class':'quitar','data-accion':'quitar',
      'aria-label':'Quitar '+p.nombre},'Quitar'));
    ed.appendChild(el('button',{type:'button','class':'quitar','data-accion':'casa',
      'aria-label':'Ya tengo '+p.nombre+' en casa'},'Ya lo tengo'));
    if(l.mod)ed.appendChild(el('span',{'class':'mod'},'modificado'));
    li.appendChild(ed);
    return li;
  }

  // La pestaña Cestas refleja el total de la lista editada de la cesta elegida.
  function pintarCestas(key,total,editada){
    var txt=euros(total),parte=key.split(':');
    document.querySelectorAll('.hero[data-cesta],.resumen[data-cesta]').forEach(function(n){
      if(n.dataset.cesta!==key)return;
      var esResumen=n.classList.contains('resumen');
      if(esResumen){
        if(!n.dataset.original)n.dataset.original=n.dataset.total;
        n.dataset.total=editada?txt:n.dataset.original;
        n.querySelector('.tot').textContent=n.dataset.total;
      }else{
        if(!n.dataset.original)n.dataset.original=n.querySelector('em').textContent;
        n.querySelector('em').textContent=editada?txt:n.dataset.original;
      }
      var sem=n.querySelector('[data-sem]');
      if(sem){  // la comparación semanal es de la lista original, no de la editada
        if(sem.dataset.original===undefined)sem.dataset.original=sem.textContent;
        sem.textContent=editada&&sem.dataset.original.charAt(0)!=='('
          ?sem.dataset.original+' (con la lista original)':sem.dataset.original;
      }
      var m=n.querySelector('[data-modificada]');
      if(m){
        m.hidden=!editada;
        if(esResumen)m.textContent='Con tus cambios en la lista (original: '+n.dataset.original+').';
      }
    });
    var sel=document.querySelector('.seg [data-clave][aria-pressed="true"]');
    if(sel&&sel.dataset.clave===parte[0]){
      var b=document.querySelector('.seg [data-modo="'+parte[1]+'"] .total-modo'),
          r=document.querySelectorAll('.resumen');
      for(var i=0;i<r.length;i++){if(r[i].dataset.cesta===key&&b)b.textContent=r[i].dataset.total}
    }
  }

  // --- Pestaña «Por tienda»: mismas líneas y cálculos, una columna por tienda, solo lectura -----
  function panelTienda(key){
    var ps=document.querySelectorAll('#portienda [data-cesta]');
    for(var i=0;i<ps.length;i++){if(ps[i].dataset.cesta===key)return ps[i]}
    return null;
  }
  function pintarTienda(key,r,gs){
    var pn=panelTienda(key);
    if(!pn)return;
    if(!r){r=lineas(key);gs=grupos(key,r.vivas)}
    var foco=document.activeElement,idFoco=foco&&pn.contains(foco)&&foco.id?foco.id:null;
    var cont=pn.querySelector('[data-tp-paneles]'),ofertas=cont.querySelector('[data-tp-ofertas]');
    cont.querySelectorAll('[data-tp-panel]:not([data-tp-ofertas])').forEach(function(x){cont.removeChild(x)});
    var casaT={};  // tienda -> productos en casa cuya opción es de esa tienda
    r.encasa.forEach(function(p){
      var b=D.cestas[key].filter(function(x){return x.producto===p.id})[0],e=estado[key][p.id]||{},
          o=opc[e.oid||(b&&b.opcion)];
      if(o)(casaT[o.tienda]=casaT[o.tienda]||[]).push(p);
    });
    var conPanel={};
    gs.forEach(function(g){
      conPanel[g.t]=true;
      var card=el('div',{'class':'card tp','data-tp-panel':g.t}),cab=el('div',{'class':'cab'});
      cab.appendChild(el('h3',{},cap(g.t)));
      cab.appendChild(el('span',{'class':'p nowrap','data-tp-subtotal':''},euros(g.tot)));
      card.appendChild(cab);
      var ul=el('ul',{'class':'chk'});
      g.ls.forEach(function(l){
        var id='pt'+l.p.id+'-'+key.replace(':','-'),li=el('li',{'data-tp-producto':l.p.id}),pa=partesArticulo(l.o);
        var chk=el('input',{type:'checkbox',id:id});
        chk.checked=!!(marcados[key]&&marcados[key][l.p.id]);
        chk.addEventListener('change',function(){tachar(key,l.p.id,chk.checked);pintar(key)});
        var lb=el('label',{'for':id}),n=l.coste.envases;
        lb.appendChild(el('span',{'class':'art'},pa.titulo));
        var nt=notaLinea(l).slice(1),extra=textoCupon(l);
        lb.appendChild(el('small',{},(pa.formato?pa.formato+' · ':'')+n+' ud'+(n===1?'':'s')+'. · '+nt));
        if(extra)lb.appendChild(el('small',{'class':'cup'},extra));
        li.appendChild(chk);li.appendChild(lb);
        li.appendChild(el('span',{'class':'r nowrap'},euros(l.coste.importe)));
        ul.appendChild(li);
      });
      card.appendChild(ul);
      g.vs.forEach(function(v){
        var pv=el('p',{'class':'vale','data-tp-vale':''},'Vale −'+euros(v.importe)+' ');
        pv.appendChild(el('small',{},'('+v.texto+')'));
        card.appendChild(pv);
      });
      var ct=casaT[g.t]||[],bc=el('div',{'class':'encasa','data-tp-encasa-tienda':''});
      bc.appendChild(el('h3',{},'Ya en casa'));
      bc.appendChild(el('p',{'class':'mut'},'No se compran ni suman en el subtotal.'));
      var uc=el('ul',{});ct.forEach(function(p){uc.appendChild(el('li',{},p.nombre))});
      bc.appendChild(uc);bc.hidden=ct.length===0;card.appendChild(bc);
      cont.insertBefore(card,ofertas);
    });
    var ec=pn.querySelector('[data-tp-encasa]'),ue=ec.querySelector('ul');
    while(ue.firstChild)ue.removeChild(ue.firstChild);
    var sin=r.encasa.filter(function(p){
      return !Object.keys(casaT).some(function(t){return conPanel[t]&&casaT[t].indexOf(p)>=0});
    });
    sin.forEach(function(p){ue.appendChild(el('li',{},p.nombre))});
    ec.hidden=sin.length===0;
    if(idFoco){var f=document.getElementById(idFoco);if(f)f.focus()}
  }

  // --- Pestaña «Comparativa»: una fila por producto, una columna por tienda ---------------------
  // Mismas cuentas que la lista (coste, cantidades, quitar, «ya lo tengo»); la tienda de la opción
  // elegida en la lista sustituye a la mejor opción de esa tienda. Espejo de _comparativa en generar.py.
  var TC=(D.comparativa&&D.comparativa.tiendas)||[],ORDEN='seccion',CLAVE_ORDEN='comparador_orden_comparativa';
  try{if(localStorage.getItem(CLAVE_ORDEN)==='nombre')ORDEN='nombre'}catch(x){}
  function cestaActual(){var r=document.querySelector('.resumen:not([hidden])');return r?r.dataset.cesta:null}
  function cantidadTexto(c,u){
    if(u==='g'&&c>=1000)return numero(c/1000)+' kg';
    if(u==='ml'&&c>=1000)return numero(c/1000)+' l';
    return numero(c)+' '+u;
  }
  function celdaComp(p,t,qty,e){
    var cands=p.opciones.filter(function(o){return o.tipo==='normal'&&o.tienda===t}),mejor=null;
    var fija=e.oid?cands.filter(function(o){return o.id===e.oid})[0]:null;
    cands.forEach(function(o){
      var c=coste(o,p,qty),pt=o.valoracion.puntuacion,k=pt==null?1:-pt;
      if(!mejor||c.importe<mejor.c.importe||(c.importe===mejor.c.importe&&k<mejor.k))mejor={o:o,c:c,k:k};
    });
    if(fija)mejor={o:fija,c:coste(fija,p,qty)};
    if(!mejor)return null;
    var pa=partesArticulo(mejor.o);
    return {o:mejor.o,c:mejor.c,titulo:pa.titulo,formato:pa.formato,punt:mejor.o.valoracion.puntuacion,barato:false,sano:false};
  }
  function marcarComp(celdas){
    var cs=Object.keys(celdas).map(function(t){return celdas[t]});
    if(cs.length>=2){
      var imp=cs.map(function(c){return redondear(c.c.importe)}),mn=Math.min.apply(null,imp),mx=Math.max.apply(null,imp);
      if(mx>mn)cs.forEach(function(c){c.barato=redondear(c.c.importe)===mn});
    }
    var pt=cs.map(function(c){return c.punt}).filter(function(x){return x!=null});
    if(pt.length>=2){
      var a=Math.max.apply(null,pt),b=Math.min.apply(null,pt);
      if(a>b)cs.forEach(function(c){c.sano=c.punt===a});
    }
  }
  function tdComp(t,c){
    if(!c)return el('td',{'data-comp-tienda':t,'class':'nodisp'},'no disponible');
    var td=el('td',{'data-comp-tienda':t,'class':(c.barato?'c-barato ':'')+(c.sano?'c-sano':'')});
    td.appendChild(el('span',{'class':'imp nowrap'},euros(c.c.importe)));
    if(c.barato)td.appendChild(el('span',{'class':'marca',role:'img','aria-label':'Más barato',title:'Más barato'},'€'));
    if(c.sano)td.appendChild(el('span',{'class':'marca sano',role:'img','aria-label':'Mejor valorado por ingredientes',
      title:'Mejor valorado por ingredientes'},'\u2764'));
    td.appendChild(el('small',{'class':'art'},c.titulo));
    var n=c.c.envases,bs=c.o.precio_base;
    td.appendChild(el('small',{},(c.formato?c.formato+' · ':'')+n+' ud'+(n===1?'':'s')+'.'+(bs?' · '+bs:'')));
    if(c.c.cupon){
      var ex=c.c.extra;
      td.appendChild(el('small',{'class':'cup'},'cupón manual'+(ex?': compras '+n+', pagas '+(ex.hoy>=0?'+':'−')+
        euros(Math.abs(ex.hoy))+' hoy, ahorras '+euros(ex.ahorro)+' a medio plazo':'')));
    }
    if(c.o.antiguo)td.appendChild(el('small',{'class':'viejo-t'},'precio antiguo '+c.o.antiguo));
    return td;
  }
  function trComp(f){
    var tr=el('tr',{'data-comp-producto':f.p.id}),th=el('th',{scope:'row'});
    th.appendChild(el('span',{'class':'nombre'},f.p.nombre));
    th.appendChild(el('small',{},cantidadTexto(f.qty,f.p.cantidad.unidad)));
    tr.appendChild(th);
    TC.forEach(function(t){tr.appendChild(tdComp(t.clave,f.celdas[t.clave]))});
    return tr;
  }
  function vaciar(n){while(n.firstChild)n.removeChild(n.firstChild)}
  function pintarComp(key){
    var tb=document.querySelector('#comparativa [data-comp-main]');
    if(!tb||!key||!estado[key])return;
    var tc=document.querySelector('#comparativa [data-comp-casa]'),tf=document.querySelector('#comparativa tfoot');
    var est=estado[key],filas=[],casa=[];
    D.productos.forEach(function(p){
      if(p.comprar===false)return;
      var e=est[p.id]||{},enCasa=e.casa!==undefined?e.casa:!!p.en_casa;
      if(!enCasa&&e.quitado)return;
      var qty=e.qty!==undefined?e.qty:p.cantidad.valor,celdas={};
      TC.forEach(function(t){var c=celdaComp(p,t.clave,qty,e);if(c)celdas[t.clave]=c});
      var f={p:p,qty:qty,celdas:celdas};
      if(enCasa)casa.push(f);else{marcarComp(celdas);filas.push(f)}
    });
    var n=TC.length+1,orden=filas.slice();
    vaciar(tb);
    if(ORDEN==='nombre'){
      orden.sort(function(a,b){return a.p.nombre.localeCompare(b.p.nombre,'es',{sensitivity:'base'})});
      orden.forEach(function(f){tb.appendChild(trComp(f))});
    }else{
      var secs=[],por={};
      orden.forEach(function(f){if(!por[f.p.seccion]){por[f.p.seccion]=[];secs.push(f.p.seccion)}por[f.p.seccion].push(f)});
      secs.forEach(function(s){
        var tr=el('tr',{'class':'sec','data-comp-seccion':s});
        tr.appendChild(el('th',{colspan:n,scope:'colgroup'},s));
        tb.appendChild(tr);
        por[s].forEach(function(f){tb.appendChild(trComp(f))});
      });
    }
    vaciar(tc);
    var cab=el('tr',{'class':'sec'});
    cab.appendChild(el('th',{colspan:n,scope:'colgroup'},'\u{1F3E0} Ya en casa (no suman en los totales)'));
    tc.appendChild(cab);
    casa.forEach(function(f){tc.appendChild(trComp(f))});
    tc.hidden=casa.length===0;
    // totales: solo tiendas comparables (con cesta); Lidl y similares son informativas
    var comp=TC.filter(function(t){return !t.informativa}).map(function(t){return t.clave});
    var comunes=filas.filter(function(f){return comp.length&&comp.every(function(t){return f.celdas[t]})});
    vaciar(tf);
    var r1=el('tr',{'data-comp-total':'tiene'}),r2=el('tr',{'data-comp-total':'comunes'});
    r1.appendChild(el('th',{scope:'row'},'Total de lo que tiene cada tienda'));
    r2.appendChild(el('th',{scope:'row'},comunes.length?'Solo lo que tienen todas ('+comunes.length+' producto'+
      (comunes.length===1?'':'s')+')':'Solo lo que tienen todas: ningún producto'));
    TC.forEach(function(t){
      var a=el('td',{'data-comp-tienda':t.clave}),b=el('td',{'data-comp-tienda':t.clave});
      if(t.informativa){
        a.appendChild(el('small',{},'no suma (solo ofertas)'));b.appendChild(el('small',{},'no suma (solo ofertas)'));
      }else{
        var tiene=filas.filter(function(f){return f.celdas[t.clave]}),falta=filas.length-tiene.length;
        a.appendChild(el('b',{'class':'nowrap'},euros(redondear(tiene.reduce(function(s,f){return s+f.celdas[t.clave].c.importe},0)))));
        a.appendChild(el('small',{},falta?'faltan '+falta:'no falta ninguno'));
        b.appendChild(el('b',{'class':'nowrap'},euros(redondear(comunes.reduce(function(s,f){return s+f.celdas[t.clave].c.importe},0)))));
      }
      r1.appendChild(a);r2.appendChild(b);
    });
    tf.appendChild(r1);tf.appendChild(r2);
    document.querySelectorAll('#comparativa [data-orden]').forEach(function(b){
      b.setAttribute('aria-pressed',b.dataset.orden===ORDEN);
    });
  }
  document.querySelectorAll('#comparativa [data-orden]').forEach(function(b){
    b.addEventListener('click',function(){
      ORDEN=b.dataset.orden==='nombre'?'nombre':'seccion';
      try{localStorage.setItem(CLAVE_ORDEN,ORDEN)}catch(x){}
      pintarComp(cestaActual());
    });
  });
  // al elegir otra cesta o abrir la pestaña se repinta con las ediciones de esa cesta
  document.querySelectorAll('.seg button,[data-elegir],.tabbar a[data-v="comparativa"]').forEach(function(b){
    b.addEventListener('click',function(){pintarComp(cestaActual())});
  });

  function pintar(key){
    var pn=panel(key);
    if(!pn)return;
    var foco=document.activeElement,recuperar=null;
    if(foco&&pn.contains(foco)&&foco.dataset&&foco.dataset.accion){
      var padre=foco.closest('li');
      if(padre)recuperar={pid:padre.dataset.producto,accion:foco.dataset.accion};
    }
    var r=lineas(key),gs=grupos(key,r.vivas);
    var cont=pn.querySelector('[data-lineas]');
    while(cont.firstChild)cont.removeChild(cont.firstChild);
    var totales=[],general=0,casa=[],idx=0;
    gs.forEach(function(g){
      var t=g.t,ls=g.ls,vs=g.vs,tot=g.tot;
      totales.push(tot);general+=tot;
      var card=el('div',{'class':'card','data-tienda':t});
      var cab=el('div',{'class':'cab'});
      cab.appendChild(el('h3',{},cap(t)));
      cab.appendChild(el('span',{'class':'p nowrap'},euros(tot)));
      card.appendChild(cab);
      var ul=el('ul',{'class':'chk'});
      ls.forEach(function(l){
        ul.appendChild(pintarLinea(key,l,idx++));
        if(l.o.tipo!=='normal'&&l.o.preparacion)casa.push(l.p.nombre+': '+l.o.preparacion);
      });
      card.appendChild(ul);
      vs.forEach(function(v){
        var pv=el('p',{'class':'vale','data-vale':''},'Vale −'+euros(v.importe)+' ');
        pv.appendChild(el('small',{},'('+v.texto+')'));
        card.appendChild(pv);
      });
      cont.appendChild(card);
    });
    general=redondear(general);
    pn.querySelector('[data-total-general]').textContent=euros(general);
    pn.querySelector('[data-total-texto]').textContent='Total'+
      (totales.length>1?' '+totales.map(euros).join(' + '):'');

    var lc=pn.querySelector('[data-casa-lista]');
    while(lc.firstChild)lc.removeChild(lc.firstChild);
    casa.forEach(function(t){lc.appendChild(el('li',{},t))});
    pn.querySelector('[data-casa]').hidden=casa.length===0;

    var q=pn.querySelector('[data-quitados]'),uq=q.querySelector('ul');
    while(uq.firstChild)uq.removeChild(uq.firstChild);
    r.quitadas.forEach(function(p){
      var li=el('li',{'data-quitado':p.id});
      li.appendChild(el('span',{},p.nombre));
      li.appendChild(el('button',{type:'button','data-accion':'reponer'},'Volver a poner'));
      uq.appendChild(li);
    });
    q.hidden=r.quitadas.length===0;

    var ec=pn.querySelector('[data-encasa]'),ue=ec.querySelector('ul');
    while(ue.firstChild)ue.removeChild(ue.firstChild);
    r.encasa.forEach(function(p){
      var li=el('li',{'data-casa-producto':p.id});
      li.appendChild(el('span',{},p.nombre));
      li.appendChild(el('button',{type:'button','data-accion':'anadir',
        'aria-label':'Volver a añadir '+p.nombre},'Volver a añadir'));
      ue.appendChild(li);
    });
    ec.hidden=r.encasa.length===0;
    var editada=Object.keys(estado[key]).length>0;
    pn.querySelector('[data-edicion]').hidden=!editada;
    pintarCestas(key,general,editada);
    pintarTienda(key,r,gs);
    if(key===cestaActual())pintarComp(key);

    if(recuperar){
      var lis=cont.querySelectorAll('li[data-producto]');
      for(var i=0;i<lis.length;i++){
        if(lis[i].dataset.producto===recuperar.pid){
          var b=lis[i].querySelector('[data-accion="'+recuperar.accion+'"]');
          if(b&&!b.disabled)b.focus();
          break;
        }
      }
    }
  }

  // --- Eventos ------------------------------------------------------------------------------
  function enlazar(key){
    var pn=panel(key);
    if(!pn)return;
    pn.addEventListener('click',function(ev){
      var b=ev.target.closest&&ev.target.closest('[data-accion]');
      if(!b||b.tagName==='SELECT'||!pn.contains(b))return;
      var li=b.closest('li');
      if(!li)return;
      var pid=Number(li.dataset.producto||li.dataset.quitado||li.dataset.casaProducto),p=prod[pid],accion=b.dataset.accion;
      var l=lineas(key).vivas.filter(function(x){return x.p.id===pid})[0];
      var paso=PASO[p.cantidad.unidad]||1;
      if(accion==='quitar')editar(key,pid,{quitado:true});
      else if(accion==='reponer')editar(key,pid,{quitado:false});
      else if(accion==='casa')editar(key,pid,{casa:true});
      else if(accion==='anadir')editar(key,pid,{casa:false});
      else if(l&&accion==='mas'&&l.qty+paso<=maximo(p)+1e-9)editar(key,pid,{qty:Math.round((l.qty+paso)*1e6)/1e6});
      else if(l&&accion==='menos'&&l.qty-paso>1e-9)editar(key,pid,{qty:Math.round((l.qty-paso)*1e6)/1e6});
    });
    pn.addEventListener('change',function(ev){
      var s=ev.target;
      if(!s.dataset||s.dataset.accion!=='cambiar')return;
      var li=s.closest('li');
      if(li&&opc[s.value])editar(key,Number(li.dataset.producto),{oid:s.value});
    });
    pn.querySelector('[data-deshacer]').addEventListener('click',function(){
      estado[key]={};guardar(key);pintar(key);
    });
  }

  Object.keys(D.cestas).forEach(function(key){
    estado[key]=leer(key);
    marcados[key]=leerTachados(key);
    enlazar(key);
    pintar(key);
  });
  pintarComp(cestaActual());
})();
