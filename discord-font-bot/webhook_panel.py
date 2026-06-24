import os
import json
import requests
from flask import Flask, render_template_string, request, jsonify

app = Flask(__name__)
app.secret_key = os.urandom(24).hex()

HTML = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Webhook Studio</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#1e1e2e;color:#cdd6f4;min-height:100vh}
.layout{display:flex;height:100vh;overflow:hidden}
/* ── Editor (left) ── */
.editor{flex:1;overflow-y:auto;padding:24px;border-right:1px solid #313244}
.editor h1{font-size:1.4rem;margin-bottom:4px;color:#fff}
.editor .sub{color:#6c7086;font-size:.85rem;margin-bottom:20px}
.form-group{margin-bottom:14px}
.form-group label{display:block;font-size:.78rem;font-weight:600;color:#a6adc8;margin-bottom:4px;text-transform:uppercase;letter-spacing:.5px}
input,textarea,select{width:100%;padding:9px 12px;border-radius:6px;border:1px solid #45475a;background:#313244;color:#cdd6f4;font-size:.9rem;outline:none;transition:border .15s}
input:focus,textarea:focus,select:focus{border-color:#89b4fa}
textarea{resize:vertical;min-height:60px;font-family:inherit}
.row{display:flex;gap:10px;flex-wrap:wrap}
.row .form-group{flex:1;min-width:120px}
.inline-check{display:flex;align-items:center;gap:6px;margin-top:4px}
.inline-check input{width:auto}
.inline-check label{text-transform:none;letter-spacing:0;font-size:.85rem;margin:0;color:#cdd6f4}
/* ── Embed card ── */
.embed-card{background:#313244;border-radius:8px;padding:16px;margin-bottom:12px;border:1px solid #45475a}
.embed-header{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;cursor:pointer}
.embed-header h3{font-size:.9rem;color:#89b4fa}
.embed-actions button{background:none;border:none;color:#6c7086;cursor:pointer;font-size:.85rem;padding:2px 6px;border-radius:4px}
.embed-actions button:hover{color:#f38ba8;background:#45475a}
.embed-body .row{gap:8px}
.embed-body .form-group{margin-bottom:10px}
.embed-body label{font-size:.72rem}
.embed-body input,.embed-body textarea{font-size:.85rem;padding:7px 10px}
.embed-body textarea{min-height:50px}
/* ── Fields editor ── */
.field-row{display:flex;gap:6px;align-items:center;margin-bottom:6px;background:#45475a;border-radius:6px;padding:6px 8px}
.field-row input{flex:1;font-size:.82rem;padding:5px 8px;background:#585b70;border-color:#585b70}
.field-row input[name$=_name]{flex:2}
.field-row input[name$=_value]{flex:3}
.field-row .inline-check{white-space:nowrap}
.field-row button{background:none;border:none;color:#6c7086;cursor:pointer;font-size:1rem;padding:2px 6px}
.field-row button:hover{color:#f38ba8}
.add-field{color:#89b4fa;background:none;border:1px dashed #45475a;border-radius:6px;padding:6px 12px;cursor:pointer;font-size:.82rem;width:100%;margin-top:4px}
.add-field:hover{background:#45475a}
/* ── Buttons ── */
.btn-row{display:flex;gap:10px;margin-top:16px}
.btn{flex:1;padding:10px;border:none;border-radius:6px;font-size:.9rem;font-weight:600;cursor:pointer;transition:background .15s}
.btn-primary{background:#89b4fa;color:#1e1e2e}
.btn-primary:hover{background:#b4d0fb}
.btn-success{background:#a6e3a1;color:#1e1e2e}
.btn-success:hover{background:#c5f0c2}
.btn-danger{background:#f38ba8;color:#1e1e2e}
.btn-danger:hover{background:#f6a9bf}
.btn-outline{background:transparent;color:#89b4fa;border:1px solid #89b4fa}
.btn-outline:hover{background:#313244}
/* ── Preview (right) ── */
.preview{
  width:480px;min-width:480px;background:#11111b;
  display:flex;flex-direction:column;position:sticky;top:0;height:100vh
}
.preview-header{
  padding:16px 20px;border-bottom:1px solid #313244;
  font-size:.8rem;text-transform:uppercase;letter-spacing:1px;color:#6c7086;font-weight:600
}
.preview-scroll{flex:1;overflow-y:auto;padding:20px}
.msg{display:flex;gap:14px;margin-bottom:20px;animation:fadeIn .2s}
@keyframes fadeIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:translateY(0)}}
.msg-avatar{width:40px;height:40px;border-radius:50%;background:#45475a;flex-shrink:0;overflow:hidden}
.msg-avatar img{width:100%;height:100%;object-fit:cover;border-radius:50%}
.msg-body{flex:1;min-width:0}
.msg-author{display:flex;align-items:center;gap:8px;margin-bottom:2px}
.msg-author .name{font-size:.95rem;font-weight:600;color:#fff}
.msg-author .bot-tag{font-size:.65rem;background:#89b4fa;color:#1e1e2e;padding:1px 6px;border-radius:4px;font-weight:600}
.msg-author .time{font-size:.7rem;color:#6c7086}
.msg-content{font-size:.9rem;line-height:1.5;white-space:pre-wrap;word-break:break-word}
.msg-content a{color:#89b4fa;text-decoration:none}
.msg-content a:hover{text-decoration:underline}
/* ── Embed preview ── */
.embed-preview{
  border-left:4px solid #89b4fa;border-radius:4px;background:#1e1e2e;
  padding:12px 16px;margin-top:8px;font-size:.88rem
}
.embed-preview .embed-author{font-size:.82rem;color:#89b4fa;margin-bottom:2px}
.embed-preview .embed-author img{width:18px;height:18px;border-radius:50%;vertical-align:middle;margin-right:6px}
.embed-preview .embed-title{font-size:1rem;font-weight:600;color:#89b4fa;margin-bottom:4px}
.embed-preview .embed-desc{color:#cdd6f4;line-height:1.5;white-space:pre-wrap}
.embed-preview .embed-fields{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}
.embed-preview .embed-field{flex:1;min-width:140px}
.embed-preview .embed-field.inline{flex:0 0 auto;width:auto;min-width:100px}
.embed-preview .embed-field .fname{font-size:.78rem;font-weight:600;color:#a6adc8;margin-bottom:2px}
.embed-preview .embed-field .fval{font-size:.85rem;color:#cdd6f4;white-space:pre-wrap}
.embed-preview .embed-thumb{float:right;max-width:80px;max-height:80px;border-radius:4px;margin-left:12px}
.embed-preview .embed-image{max-width:100%;max-height:300px;border-radius:4px;margin-top:8px;display:block}
.embed-preview .embed-footer{font-size:.72rem;color:#6c7086;margin-top:8px;display:flex;align-items:center;gap:6px}
.embed-preview .embed-footer img{width:16px;height:16px;border-radius:50%}
/* ── Scrollbar ── */
::-webkit-scrollbar{width:6px}
::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{background:#45475a;border-radius:3px}
/* ── File preview ── */
.file-attach{display:flex;align-items:center;gap:8px;background:#313244;border-radius:6px;padding:8px 12px;margin-top:6px;font-size:.82rem}
.file-attach .icon{font-size:1.2rem}
.file-attach .fname{color:#89b4fa}
.file-attach .fsize{color:#6c7086;margin-left:auto}
/* ── Responsive ── */
@media(max-width:900px){
  .layout{flex-direction:column;height:auto}
  .preview{width:100%;min-width:0;height:auto;position:static}
  .preview-scroll{max-height:500px}
}
</style>
</head>
<body>
<div class="layout">
  <!-- EDITOR -->
  <div class="editor">
    <h1>Webhook Studio</h1>
    <p class="sub">Editor de mensajes con embeds para Discord</p>

    <div id="alerts"></div>

    <div class="form-group">
      <label>Webhook URL</label>
      <input type="url" id="wh_url" placeholder="https://discord.com/api/webhooks/...">
    </div>

    <div class="row">
      <div class="form-group">
        <label>Nombre (opcional)</label>
        <input type="text" id="wh_username" placeholder="Mi Bot">
      </div>
      <div class="form-group">
        <label>Avatar URL (opcional)</label>
        <input type="url" id="wh_avatar" placeholder="https://.../avatar.png">
      </div>
    </div>

    <div class="form-group">
      <label>Contenido del mensaje</label>
      <textarea id="wh_content" rows="3" placeholder="Escribe el mensaje..."></textarea>
    </div>

    <div class="form-group">
      <label>Archivo adjunto (opcional)</label>
      <input type="file" id="wh_file">
      <div style="color:#6c7086;font-size:.75rem;margin-top:4px">Máx. 8 MB</div>
    </div>

    <hr style="border-color:#313244;margin:18px 0">

    <div id="embeds_container"></div>

    <button class="btn btn-outline" onclick="addEmbed()" style="margin-bottom:16px">+ Añadir Embed</button>

    <div class="btn-row">
      <button class="btn btn-success" onclick="sendWebhook()">Enviar Webhook</button>
      <button class="btn btn-danger" onclick="clearAll()">Limpiar Todo</button>
    </div>
  </div>

  <!-- PREVIEW -->
  <div class="preview">
    <div class="preview-header">Vista previa</div>
    <div class="preview-scroll" id="preview"></div>
  </div>
</div>

<script>
let embedCount = 0;

// ── Init ──
document.addEventListener('DOMContentLoaded', () => {
  addEmbed(1);
  ['wh_username','wh_avatar','wh_content','wh_url'].forEach(id => {
    document.getElementById(id).addEventListener('input', updatePreview);
  });
});

// ── Add Embed ──
function addEmbed(count) {
  const idx = embedCount;
  embedCount++;
  const n = count || 0;
  const expanded = n > 0 ? '' : 'style="display:none"';

  const html = `
    <div class="embed-card" data-embed="${idx}">
      <div class="embed-header" onclick="toggleEmbed(${idx})">
        <h3>Embed <span class="etitle">${n > 0 ? '— What\'s this about?' : ''}</span></h3>
        <div class="embed-actions">
          <button onclick="event.stopPropagation();duplicateEmbed(${idx})" title="Duplicar">⧉</button>
          <button onclick="event.stopPropagation();removeEmbed(${idx})" title="Eliminar">✕</button>
        </div>
      </div>
      <div class="embed-body" ${expanded}>
        <div class="row">
          <div class="form-group" style="flex:0 0 100px">
            <label>Color</label>
            <input type="color" id="ecolor_${idx}" value="#89b4fa" onchange="updatePreview()">
          </div>
        </div>
        <div class="form-group">
          <label>Título</label>
          <input type="text" id="etitle_${idx}" placeholder="Título del embed" oninput="updateEmbedTitle(${idx});updatePreview()">
        </div>
        <div class="form-group">
          <label>Descripción</label>
          <textarea id="edesc_${idx}" rows="3" placeholder="Descripción del embed..." oninput="updatePreview()"></textarea>
        </div>
        <div class="row">
          <div class="form-group">
            <label>Author nombre</label>
            <input type="text" id="eauthor_${idx}" placeholder="Nombre del autor" oninput="updatePreview()">
          </div>
          <div class="form-group">
            <label>Author icono URL</label>
            <input type="url" id="eauthor_icon_${idx}" placeholder="https://..." oninput="updatePreview()">
          </div>
        </div>
        <div class="row">
          <div class="form-group">
            <label>Thumbnail URL</label>
            <input type="url" id="ethumb_${idx}" placeholder="https://.../image.png" oninput="updatePreview()">
          </div>
          <div class="form-group">
            <label>Image URL</label>
            <input type="url" id="eimage_${idx}" placeholder="https://.../image.png" oninput="updatePreview()">
          </div>
        </div>
        <div class="row">
          <div class="form-group">
            <label>Footer texto</label>
            <input type="text" id="efooter_${idx}" placeholder="Texto del footer" oninput="updatePreview()">
          </div>
          <div class="form-group">
            <label>Footer icono URL</label>
            <input type="url" id="efooter_icon_${idx}" placeholder="https://..." oninput="updatePreview()">
          </div>
        </div>

        <!-- Fields -->
        <label style="font-size:.72rem;text-transform:uppercase;letter-spacing:.5px;color:#a6adc8;font-weight:600;margin-top:12px;display:block">Campos</label>
        <div id="efields_${idx}"></div>
        <button class="add-field" onclick="addField(${idx})">+ Añadir campo</button>
      </div>
    </div>
  `;
  document.getElementById('embeds_container').insertAdjacentHTML('beforeend', html);
  if (n > 0) {
    document.getElementById(`etitle_${idx}`).value = "What's this about?";
    document.getElementById(`edesc_${idx}`).value = "Discohook is a free tool that allows you to personalise your server...";
  }
  updatePreview();
}

function toggleEmbed(idx) {
  const body = document.querySelector(`[data-embed="${idx}"] .embed-body`);
  body.style.display = body.style.display === 'none' ? '' : 'none';
}

function updateEmbedTitle(idx) {
  const v = document.getElementById(`etitle_${idx}`).value;
  document.querySelector(`[data-embed="${idx}"] .etitle`).textContent = v ? `— ${v}` : '';
}

function removeEmbed(idx) {
  const el = document.querySelector(`[data-embed="${idx}"]`);
  if (el && document.querySelectorAll('.embed-card').length > 1) {
    el.remove();
    updatePreview();
  }
}

function duplicateEmbed(idx) {
  const src = document.querySelector(`[data-embed="${idx}"]`);
  const data = captureEmbed(idx);
  addEmbed();
  const nidx = embedCount - 1;
  applyEmbed(nidx, data);
  updatePreview();
}

function captureEmbed(idx) {
  return {
    title: document.getElementById(`etitle_${idx}`)?.value || '',
    desc: document.getElementById(`edesc_${idx}`)?.value || '',
    color: document.getElementById(`ecolor_${idx}`)?.value || '#89b4fa',
    author: document.getElementById(`eauthor_${idx}`)?.value || '',
    author_icon: document.getElementById(`eauthor_icon_${idx}`)?.value || '',
    thumb: document.getElementById(`ethumb_${idx}`)?.value || '',
    image: document.getElementById(`eimage_${idx}`)?.value || '',
    footer: document.getElementById(`efooter_${idx}`)?.value || '',
    footer_icon: document.getElementById(`efooter_icon_${idx}`)?.value || '',
    fields: getFields(idx)
  };
}

function applyEmbed(idx, data) {
  const set = (id, v) => { const el = document.getElementById(id); if (el) el.value = v; };
  set(`etitle_${idx}`, data.title);
  set(`edesc_${idx}`, data.desc);
  set(`ecolor_${idx}`, data.color);
  set(`eauthor_${idx}`, data.author);
  set(`eauthor_icon_${idx}`, data.author_icon);
  set(`ethumb_${idx}`, data.thumb);
  set(`eimage_${idx}`, data.image);
  set(`efooter_${idx}`, data.footer);
  set(`efooter_icon_${idx}`, data.footer_icon);
  updateEmbedTitle(idx);
  for (const f of data.fields) addField(idx, f.name, f.value, f.inline);
}

// ── Fields ──
function addField(idx, name = '', value = '', inline = false) {
  const container = document.getElementById(`efields_${idx}`);
  if (!container) return;
  const div = document.createElement('div');
  div.className = 'field-row';
  div.innerHTML = `
    <input name="${idx}_name" placeholder="Nombre" value="${escHtml(name)}">
    <input name="${idx}_value" placeholder="Valor" value="${escHtml(value)}">
    <label class="inline-check">
      <input type="checkbox" ${inline ? 'checked' : ''} onchange="updatePreview()"> inline
    </label>
    <button onclick="this.parentElement.remove();updatePreview()">✕</button>
  `;
  div.querySelectorAll('input').forEach(inp => inp.addEventListener('input', updatePreview));
  container.appendChild(div);
  updatePreview();
}

function getFields(idx) {
  const rows = document.querySelectorAll(`#efields_${idx} .field-row`);
  return Array.from(rows).map(r => ({
    name: r.querySelector('input')?.value || '',
    value: r.querySelectorAll('input')[1]?.value || '',
    inline: r.querySelector('[type=checkbox]')?.checked || false
  }));
}

function escHtml(s) {
  return String(s).replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

// ── Color converter ──
function hexToInt(hex) {
  const c = hex.replace('#','');
  return parseInt(c, 16);
}

// ── Build Embeds Data ──
function buildEmbedData() {
  const cards = document.querySelectorAll('.embed-card');
  const embeds = [];
  cards.forEach(card => {
    const idx = parseInt(card.dataset.embed);
    const title = document.getElementById(`etitle_${idx}`)?.value || '';
    const desc = document.getElementById(`edesc_${idx}`)?.value || '';
    const color = document.getElementById(`ecolor_${idx}`)?.value || '#89b4fa';
    const author = document.getElementById(`eauthor_${idx}`)?.value || '';
    const author_icon = document.getElementById(`eauthor_icon_${idx}`)?.value || '';
    const thumb = document.getElementById(`ethumb_${idx}`)?.value || '';
    const image = document.getElementById(`eimage_${idx}`)?.value || '';
    const footer = document.getElementById(`efooter_${idx}`)?.value || '';
    const footer_icon = document.getElementById(`efooter_icon_${idx}`)?.value || '';
    const fields = getFields(idx);

    if (!title && !desc && !author && fields.length === 0) return;

    const embed = {};
    if (title) embed.title = title;
    if (desc) embed.description = desc;
    if (color) embed.color = hexToInt(color);
    if (author) {
      embed.author = { name: author };
      if (author_icon) embed.author.icon_url = author_icon;
    }
    if (thumb) embed.thumbnail = { url: thumb };
    if (image) embed.image = { url: image };
    if (footer) {
      embed.footer = { text: footer };
      if (footer_icon) embed.footer.icon_url = footer_icon;
    }
    if (fields.length > 0) embed.fields = fields;
    embeds.push(embed);
  });
  return embeds;
}

// ── Send Webhook ──
async function sendWebhook() {
  const url = document.getElementById('wh_url').value.trim();
  if (!url) return showAlert('Introduce una URL de webhook.', 'error');

  const payload = { url, content: document.getElementById('wh_content').value };
  const username = document.getElementById('wh_username').value.trim();
  const avatar_url = document.getElementById('wh_avatar').value.trim();
  if (username) payload.username = username;
  if (avatar_url) payload.avatar_url = avatar_url;

  const embeds = buildEmbedData();
  if (embeds.length > 0) payload.embeds = embeds;

  showAlert('Enviando...', 'info');

  const formData = new FormData();
  formData.append('payload_json', JSON.stringify(payload));

  const file = document.getElementById('wh_file').files[0];
  if (file) {
    if (file.size > 8_000_000) return showAlert('El archivo excede 8 MB.', 'error');
    formData.append('file', file);
  }

  try {
    const resp = await fetch('/send', { method: 'POST', body: formData });
    const data = await resp.json();
    if (resp.ok) {
      showAlert('Webhook enviado correctamente.', 'success');
    } else {
      showAlert(`Error ${resp.status}: ${data.error || 'desconocido'}`, 'error');
    }
  } catch (e) {
    showAlert(`Error de conexión: ${e.message}`, 'error');
  }
}

function showAlert(msg, type) {
  const colors = { success: '#a6e3a1', error: '#f38ba8', info: '#89b4fa' };
  const bgColors = { success: '#1e3a2f', error: '#3a1e2e', info: '#1e2e3a' };
  const container = document.getElementById('alerts');
  const div = document.createElement('div');
  div.style.cssText = `padding:10px 14px;border-radius:6px;margin-bottom:12px;background:${bgColors[type]};border:1px solid ${colors[type]};color:${colors[type]};font-size:.85rem`;
  div.textContent = msg;
  container.appendChild(div);
  setTimeout(() => div.remove(), 5000);
}

function clearAll() {
  document.getElementById('wh_url').value = '';
  document.getElementById('wh_username').value = '';
  document.getElementById('wh_avatar').value = '';
  document.getElementById('wh_content').value = '';
  document.getElementById('wh_file').value = '';
  document.getElementById('embeds_container').innerHTML = '';
  embedCount = 0;
  document.getElementById('preview').innerHTML = '';
  document.getElementById('alerts').innerHTML = '';
  addEmbed();
}

// ── LIVE PREVIEW ──
function updatePreview() {
  const preview = document.getElementById('preview');
  preview.innerHTML = '';

  const username = document.getElementById('wh_username').value.trim() || 'Webhook';
  const avatar = document.getElementById('wh_avatar').value.trim() || '';
  const content = document.getElementById('wh_content').value;
  const file = document.getElementById('wh_file').files[0];

  // Message
  let html = '<div class="msg">';
  html += '<div class="msg-avatar">';
  if (avatar) {
    html += `<img src="${escHtml(avatar)}" onerror="this.style.display='none'" alt="">`;
  }
  html += '</div>';
  html += '<div class="msg-body">';
  html += '<div class="msg-author">';
  html += `<span class="name">${escHtml(username)}</span>`;
  html += '<span class="bot-tag">BOT</span>';
  html += '<span class="time">Now</span>';
  html += '</div>';

  if (content) {
    html += `<div class="msg-content">${escHtml(content)}</div>`;
  }

  // File attachment
  if (file) {
    const size = file.size > 1024*1024 ? (file.size/1024/1024).toFixed(1)+' MB' : (file.size/1024).toFixed(1)+' KB';
    if (file.type.startsWith('image/')) {
      const url = URL.createObjectURL(file);
      html += `<img src="${url}" style="max-width:400px;max-height:300px;border-radius:8px;margin-top:8px;display:block" alt="">`;
    } else {
      html += `<div class="file-attach"><span class="icon">📄</span><span class="fname">${escHtml(file.name)}</span><span class="fsize">${size}</span></div>`;
    }
  }

  // Embeds
  const cards = document.querySelectorAll('.embed-card');
  cards.forEach(card => {
    const idx = parseInt(card.dataset.embed);
    const title = document.getElementById(`etitle_${idx}`)?.value || '';
    const desc = document.getElementById(`edesc_${idx}`)?.value || '';
    const color = document.getElementById(`ecolor_${idx}`)?.value || '#89b4fa';
    const author = document.getElementById(`eauthor_${idx}`)?.value || '';
    const author_icon = document.getElementById(`eauthor_icon_${idx}`)?.value || '';
    const thumb = document.getElementById(`ethumb_${idx}`)?.value || '';
    const image = document.getElementById(`eimage_${idx}`)?.value || '';
    const footer = document.getElementById(`efooter_${idx}`)?.value || '';
    const footer_icon = document.getElementById(`efooter_icon_${idx}`)?.value || '';
    const fields = getFields(idx);

    if (!title && !desc && !author && fields.length === 0) return;

    html += `<div class="embed-preview" style="border-left-color:${color}">`;

    if (author) {
      html += '<div class="embed-author">';
      if (author_icon) html += `<img src="${escHtml(author_icon)}" onerror="this.style.display='none'" alt="">`;
      html += `${escHtml(author)}</div>`;
    }
    if (title) html += `<div class="embed-title">${escHtml(title)}</div>`;
    if (thumb) html += `<img class="embed-thumb" src="${escHtml(thumb)}" onerror="this.style.display='none'" alt="">`;
    if (desc) html += `<div class="embed-desc">${escHtml(desc)}</div>`;
    if (fields.length > 0) {
      html += '<div class="embed-fields">';
      fields.forEach(f => {
        html += `<div class="embed-field${f.inline ? ' inline' : ''}">`;
        if (f.name) html += `<div class="fname">${escHtml(f.name)}</div>`;
        if (f.value) html += `<div class="fval">${escHtml(f.value)}</div>`;
        html += '</div>';
      });
      html += '</div>';
    }
    if (image) html += `<img class="embed-image" src="${escHtml(image)}" onerror="this.style.display='none'" alt="">`;
    if (footer) {
      html += '<div class="embed-footer">';
      if (footer_icon) html += `<img src="${escHtml(footer_icon)}" onerror="this.style.display='none'" alt="">`;
      html += `${escHtml(footer)}</div>`;
    }
    html += '</div>';
  });

  html += '</div></div>';
  preview.innerHTML = html || '<div style="color:#6c7086;font-size:.85rem;text-align:center;padding:40px 0">El mensaje se verá aquí</div>';
}

// ── File input preview ──
document.getElementById('wh_file').addEventListener('change', updatePreview);
</script>
</body>
</html>"""


@app.route("/", methods=["GET"])
def index():
    return render_template_string(HTML)


@app.route("/send", methods=["POST"])
def send():
    payload_json = request.form.get("payload_json")
    if payload_json:
        try:
            payload = json.loads(payload_json)
        except json.JSONDecodeError as e:
            return jsonify({"error": f"JSON inválido: {e}"}), 400
    else:
        payload = request.get_json(silent=True)
        if not payload:
            return jsonify({"error": "No payload_json ni JSON body"}), 400

    url = payload.get("url", "")
    if not url:
        return jsonify({"error": "URL del webhook requerida"}), 400

    send_data = {}
    for key in ("content", "username", "avatar_url", "embeds"):
        if key in payload:
            send_data[key] = payload[key]

    files = {}
    uploaded = request.files.get("file")
    if uploaded and uploaded.filename:
        if len(uploaded.read()) > 8_000_000:
            return jsonify({"error": "Archivo excede 8 MB"}), 400
        uploaded.seek(0)
        files["file"] = (uploaded.filename, uploaded.stream, uploaded.content_type)

    try:
        if files:
            resp = requests.post(url, data={"payload_json": json.dumps(send_data)}, files=files, timeout=30)
        else:
            resp = requests.post(url, json=send_data, timeout=30)
        if resp.ok:
            return jsonify({"ok": True})
        else:
            return jsonify({"error": f"{resp.status_code}: {resp.text[:300]}"}), resp.status_code
    except requests.exceptions.RequestException as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    print("=" * 55)
    print("  Webhook Studio")
    print("  Panel estilo Discohook con editor visual + preview")
    print("  Abre: http://localhost:5050")
    print("  Cierra con Ctrl+C")
    print("=" * 55)
    app.run(host="0.0.0.0", port=5050, debug=False)
