/*
 * Piggi - comportamiento ligero de la interfaz.
 * La lógica de negocio vive en Python; aquí solo hay interacción visual.
 */
const Piggi = (() => {
  const $ = id => document.getElementById(id);
  const csrf = () => document.querySelector('meta[name="csrf-token"]').content;
  const esc = t => String(t ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  function iniciarGeneral() {
    document.querySelectorAll('[data-demo]').forEach(b => b.addEventListener('click', () => {
      $('login-correo').value = b.dataset.demo;
      $('login-clave').value = 'piggi123';
    }));
    const menu = $('btn-menu');
    if (menu) menu.addEventListener('click', () => document.querySelector('.menu').classList.toggle('abierto'));

    const campana = $('btn-notif');
    if (campana) {
      campana.addEventListener('click', e => {
        e.stopPropagation();
        const panel = $('panel-notif');
        panel.hidden = !panel.hidden;
        if (!panel.hidden && $('notif-cont')) {
          fetch('/notificaciones/leidas', { method: 'POST', headers: { 'X-CSRF-Token': csrf() } })
            .then(() => $('notif-cont').remove());
        }
      });
      document.addEventListener('click', e => {
        const panel = $('panel-notif');
        if (panel && !panel.contains(e.target)) panel.hidden = true;
      });
    }
    const toast = $('toast');
    if (toast) setTimeout(() => { toast.hidden = true; }, 3500);
  }

  function iniciarCalculoEnVivo(url) {
    const campos = ['h-fecha', 'h-inicio', 'h-fin'].map($);
    let temporizador;
    const actualizar = async () => {
      const cuerpo = { fecha: campos[0].value, hora_inicio: campos[1].value, hora_fin: campos[2].value };
      const r = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf() },
        body: JSON.stringify(cuerpo)
      });
      const datos = await r.json();
      $('h-avisos').innerHTML = [...datos.errores, ...datos.avisos].map(a => `<div class="aviso">${esc(a)}</div>`).join('');
      const c = datos.calculo;
      $('h-preview').innerHTML = c ? `
        <div class="muted">Hora ordinaria ${esc(c.valor_hora)}</div>
        <table style="margin:10px 0"><thead><tr><th>Tipo</th><th>Horas</th><th>Factor</th><th>Valor</th></tr></thead>
        <tbody>${c.detalle.map(d => `<tr><td>${esc(d.nombre)}</td><td>${esc(d.horas)}</td><td>${esc(d.factor)}</td><td>${esc(d.valor)}</td></tr>`).join('')}</tbody></table>
        <div>Total estimado: <span class="total">${esc(c.total)}</span></div>`
        : '<span class="muted">Ingresa el horario para ver el cálculo.</span>';
    };
    campos.forEach(c => c.addEventListener('input', () => { clearTimeout(temporizador); temporizador = setTimeout(actualizar, 250); }));
    actualizar();
  }

  function iniciarRevision(urlBase) {
    const modal = $('modal');
    document.querySelectorAll('[data-revisar]').forEach(b => b.addEventListener('click', () => {
      const aprobar = b.dataset.accion === 'aprobar';
      $('form-revision').action = urlBase.replace(/0$/, b.dataset.revisar);
      $('m-accion').value = b.dataset.accion;
      $('m-titulo').textContent = `${aprobar ? 'Aprobar' : 'Rechazar'} solicitud ${b.dataset.codigo}`;
      $('m-resumen').textContent = b.dataset.resumen;
      $('m-etiqueta').firstChild.textContent = `Comentario ${aprobar ? '(opcional)' : '(obligatorio)'}`;
      $('m-coment').value = '';
      $('m-coment').required = !aprobar;
      $('m-ok').textContent = aprobar ? 'Confirmar aprobación' : 'Confirmar rechazo';
      $('m-ok').className = `btn ${aprobar ? 'btn-exito' : 'btn-primario'}`;
      modal.hidden = false;
    }));
    $('m-cancelar').addEventListener('click', () => { modal.hidden = true; });
  }

  document.addEventListener('DOMContentLoaded', iniciarGeneral);
  return { iniciarCalculoEnVivo, iniciarRevision };
})();
