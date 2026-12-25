# -*- coding: utf-8 -*-
"""HTML 页面渲染（目录列表、上传结果），统一视觉样式与交互。"""

import html
import os
import posixpath
from urllib.parse import quote, urlsplit

_CSS = """
:root{
  --bg:#f3f5fb;--surface:#fff;--surface-2:#f8fafc;--border:#e4e9f2;--border-strong:#cbd5e1;
  --text:#0f172a;--muted:#64748b;--primary:#4f46e5;--primary-hover:#4338ca;--primary-soft:#eef2ff;
  --success:#059669;--success-soft:#ecfdf5;--danger:#e11d48;--danger-soft:#fff1f2;
  --shadow:0 1px 2px rgba(15,23,42,.05),0 10px 28px rgba(15,23,42,.045);
  --radius:14px;--accent:#6366f1;
}
@media (prefers-color-scheme:dark){
  :root{--bg:#0b1120;--surface:#131c2e;--surface-2:#1a2438;--border:#26344d;--border-strong:#3b4c6b;
  --text:#e8eef8;--muted:#94a3b8;--primary:#818cf8;--primary-hover:#a5b4fc;--primary-soft:#1e2647;
  --success:#34d399;--success-soft:#0b2b26;--danger:#fb7185;--danger-soft:#3b1523;
  --shadow:0 1px 2px rgba(0,0,0,.3),0 12px 30px rgba(0,0,0,.25);}
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);
  font:14px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
  -webkit-font-smoothing:antialiased}
a{color:var(--primary);text-decoration:none}
a:hover{text-decoration:underline}
.appbar{background:linear-gradient(120deg,#4338ca 0%,#6366f1 55%,#818cf8 100%);color:#fff;
  padding:20px 0 56px;box-shadow:0 6px 24px rgba(79,70,229,.18)}
.appbar-inner{max-width:1200px;margin:0 auto;padding:0 24px;display:flex;align-items:center;
  justify-content:space-between;gap:16px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:12px}
.brand-icon{width:40px;height:40px;border-radius:11px;background:rgba(255,255,255,.18);
  display:flex;align-items:center;justify-content:center;flex:none}
.brand-icon svg{width:22px;height:22px;fill:#fff}
.brand h1{margin:0;font-size:19px;font-weight:650;letter-spacing:.2px}
.brand p{margin:2px 0 0;font-size:12px;opacity:.85}
.appbar-badge{background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.25);
  border-radius:999px;padding:5px 12px;font-size:12px;white-space:nowrap}
.wrap{max-width:1200px;margin:-38px auto 0;padding:0 24px 48px;position:relative}
.card{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);
  box-shadow:var(--shadow);margin-bottom:18px;overflow:hidden}
.workspace{display:grid;grid-template-columns:340px minmax(0,1fr);gap:18px;
  align-items:start;margin-bottom:18px}
.workspace .card{margin-bottom:0}
.upload-panel{position:sticky;top:16px}
.list-panel{min-width:0}
.upload-panel .card-head,.upload-panel .card-body{padding:12px 16px}
.upload-panel .chip{font-size:11px;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.upload-panel .mode-switch{display:flex;width:100%}
.upload-panel .mode-switch label{flex:1;justify-content:center;padding:6px 8px;font-size:12px}
.upload-panel .dropzone{padding:18px 10px;margin-top:12px}
.upload-panel .dropzone svg{width:26px;height:26px}
.upload-panel .upload-bar{display:block;margin-top:12px}
.upload-panel .hint{margin:0 0 10px;display:block}
.upload-panel .btn.primary{width:100%}
.list-panel .card-head{padding:12px 16px}
.card-head{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;
  padding:14px 18px;border-bottom:1px solid var(--border)}
.card-head h2{margin:0;font-size:15px;font-weight:650;display:flex;align-items:center;gap:8px}
.card-head h2 svg{width:17px;height:17px;fill:var(--primary)}
.card-body{padding:16px 18px}
.breadcrumb{display:flex;align-items:center;flex-wrap:wrap;gap:4px;min-width:0;word-break:break-all}
.breadcrumb a{padding:3px 7px;border-radius:7px;color:var(--text)}
.breadcrumb a:hover{background:var(--primary-soft);text-decoration:none;color:var(--primary)}
.breadcrumb .sep{color:var(--muted);user-select:none}
.breadcrumb .current{color:var(--primary);font-weight:600;padding:3px 7px}
.toolbar{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;padding:7px 13px;
  border:1px solid var(--border-strong);border-radius:9px;background:var(--surface);color:var(--text);
  font:inherit;font-size:13px;font-weight:500;cursor:pointer;white-space:nowrap;
  transition:background .15s,border-color .15s,transform .1s,box-shadow .15s}
.btn:hover{background:var(--surface-2);border-color:var(--primary);text-decoration:none;color:var(--text)}
.btn:active{transform:translateY(1px)}
.btn svg{width:15px;height:15px;fill:currentColor;flex:none}
.btn.primary{background:var(--primary);border-color:var(--primary);color:#fff;
  box-shadow:0 3px 10px rgba(79,70,229,.22)}
.btn.primary:hover{background:var(--primary-hover);border-color:var(--primary-hover);color:#fff}
.btn.primary:disabled{opacity:.5;cursor:not-allowed;box-shadow:none}
.btn.ghost{border-color:transparent;background:transparent;color:var(--muted)}
.btn.danger{background:var(--danger-soft);border-color:transparent;color:var(--danger)}
.btn.danger:hover{background:var(--danger);color:#fff;border-color:var(--danger)}
.btn.sm{padding:5px 8px;font-size:12px;border-radius:8px}
.chip{display:inline-flex;align-items:center;gap:5px;padding:3px 9px;border-radius:999px;
  background:var(--primary-soft);color:var(--primary);font-size:12px;font-weight:550}
.chip.muted{background:var(--surface-2);color:var(--muted);border:1px solid var(--border)}
.mode-switch{display:inline-flex;background:var(--surface-2);border:1px solid var(--border);
  padding:3px;border-radius:10px;gap:3px}
.mode-switch input{position:absolute;opacity:0;pointer-events:none}
.mode-switch label{display:inline-flex;align-items:center;gap:6px;padding:6px 13px;border-radius:8px;
  font-size:13px;cursor:pointer;color:var(--muted);transition:all .15s;white-space:nowrap}
.mode-switch input:checked+label{background:var(--surface);color:var(--primary);font-weight:600;
  box-shadow:0 1px 4px rgba(15,23,42,.1)}
.mode-switch label svg{width:15px;height:15px;fill:currentColor}
.dropzone{border:2px dashed var(--border-strong);border-radius:12px;background:var(--surface-2);
  padding:24px 16px;text-align:center;cursor:pointer;transition:border-color .15s,background .15s;
  margin-top:14px}
.dropzone:hover,.dropzone.drag-over{border-color:var(--primary);background:var(--primary-soft)}
.dropzone svg{width:30px;height:30px;fill:var(--primary);opacity:.9}
.dropzone .dz-title{font-weight:600;margin:8px 0 2px}
.dropzone .dz-sub{font-size:12px;color:var(--muted)}
#file-input{display:none}
.upload-bar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-top:14px}
.file-preview{display:none;margin-top:12px;max-height:150px;overflow:auto;border:1px solid var(--border);
  border-radius:9px;background:var(--surface-2);padding:6px 10px;font-size:12px}
.file-preview.show{display:block}
.file-preview ul{list-style:none;margin:4px 0 0;padding:0}
.file-preview li{padding:3px 0;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hint{color:var(--muted);font-size:12px;margin:10px 0 0}
.search-box{display:flex;align-items:center;gap:6px;border:1px solid var(--border-strong);
  border-radius:9px;padding:5px 10px;background:var(--surface-2)}
.search-box svg{width:14px;height:14px;fill:var(--muted)}
.search-box input{border:none;outline:none;background:transparent;color:var(--text);font:inherit;font-size:13px;width:170px}
.table-wrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:9px 11px;text-align:left;border-bottom:1px solid var(--border);white-space:nowrap}
th{background:var(--surface-2);color:var(--muted);font-weight:600;font-size:12px;
  text-transform:uppercase;letter-spacing:.3px;user-select:none}
th.sortable{cursor:pointer}
th.sortable:hover{color:var(--primary)}
th.sorted::after{content:" ▲";color:var(--primary);font-size:10px}
th.sorted.desc::after{content:" ▼"}
tbody tr:last-child td{border-bottom:none}
tbody tr:hover{background:var(--primary-soft)}
.name-cell{display:flex;align-items:center;gap:9px;min-width:150px}
.file-icon{width:18px;height:18px;flex:none}
.file-icon.dir{fill:#f59e0b}
.file-icon.file{fill:var(--primary)}
.file-icon.archive{fill:#ec4899}
.file-icon.image{fill:#10b981}
.file-icon.code{fill:#0ea5e9}
.name-link{font-weight:550;color:var(--text);overflow:hidden;text-overflow:ellipsis;max-width:280px;display:inline-block}
.name-link:hover{color:var(--primary)}
.type-badge{display:inline-block;padding:2px 8px;border-radius:6px;font-size:11px;
  background:var(--surface-2);border:1px solid var(--border);color:var(--muted)}
.type-badge.dir{background:#fffbeb;border-color:#fde68a;color:#b45309}
@media (prefers-color-scheme:dark){.type-badge.dir{background:#3b2a0b;border-color:#6b4b12;color:#fbbf24}}
td.size,td.mtime{color:var(--muted);font-variant-numeric:tabular-nums}
td.op{text-align:right}
.op-group{display:inline-flex;gap:6px;justify-content:flex-end}
.empty-state{text-align:center;padding:42px 16px;color:var(--muted)}
.empty-state svg{width:44px;height:44px;fill:var(--border-strong);margin-bottom:8px}
footer{max-width:1200px;margin:0 auto;padding:0 24px 32px;color:var(--muted);font-size:12px;
  display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
.modal-backdrop{position:fixed;inset:0;background:rgba(15,23,42,.48);display:none;
  align-items:center;justify-content:center;z-index:99;padding:16px}
.modal-backdrop.show{display:flex}
.modal{background:var(--surface);border:1px solid var(--border);border-radius:14px;
  box-shadow:0 20px 60px rgba(0,0,0,.25);max-width:400px;width:100%;padding:22px}
.modal h3{margin:0 0 8px;font-size:16px;display:flex;align-items:center;gap:8px}
.modal h3 svg{width:20px;height:20px;fill:var(--danger)}
.modal p{margin:0 0 18px;color:var(--muted);word-break:break-all}
.modal-actions{display:flex;justify-content:flex-end;gap:8px}
.result-card{max-width:760px;margin:32px auto;padding:28px}
.result-head{display:flex;align-items:center;gap:12px;margin-bottom:16px}
.result-icon{width:44px;height:44px;border-radius:12px;display:flex;align-items:center;justify-content:center;flex:none}
.result-icon svg{width:24px;height:24px;fill:#fff}
.result-icon.ok{background:var(--success)}
.result-icon.fail{background:var(--danger)}
.result-head h2{margin:0;font-size:18px}
.result-head p{margin:2px 0 0;color:var(--muted);font-size:13px}
.result-list{background:var(--surface-2);border:1px solid var(--border);border-radius:10px;
  padding:10px 14px;margin:14px 0 20px;list-style:none;max-height:320px;overflow:auto}
.result-list li{padding:6px 0;border-bottom:1px solid var(--border);font-size:13px;word-break:break-all}
.result-list li:last-child{border-bottom:none}
@media (max-width:980px){
  .workspace{grid-template-columns:1fr}
  .upload-panel{position:static}
  .upload-panel .mode-switch{display:inline-flex;width:auto}
  .upload-panel .mode-switch label{padding:6px 13px;font-size:13px}
  .upload-panel .upload-bar{display:flex;align-items:center;justify-content:space-between}
  .upload-panel .hint{margin:10px 0 0}
  .upload-panel .btn.primary{width:auto}
}
@media (max-width:720px){
  .appbar{padding:16px 0 48px}.wrap{padding:0 12px 36px}.card-head,.card-body{padding:12px}
  .search-box input{width:110px}.name-link{max-width:200px}
  .upload-panel .upload-bar{display:block}
  .upload-panel .btn.primary{width:100%}
}
"""

_ICON_PATHS = {
    "brand": '<path d="M3 6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6zm9 5.5 2.8 3.3-2.8 3.4-2.8-3.4L12 11.5z"/>',
    "folder": '<path d="M3 6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6z"/>',
    "file": '<path d="M6 2h8l4 4v16H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zm7 1.5V7h3.5L13 3.5z"/>',
    "archive": '<path d="M4 3h16v3H4V3zm1 4h14v13a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V7zm6 4v2h2v-2h-2z"/>',
    "image": '<path d="M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zm2 12h12l-4-5-3 3.5L9 12l-3 4z"/>',
    "code": '<path d="M9.4 7 4.7 12l4.7 5 1.4-1.4L7.5 12l3.3-3.6L9.4 7zm5.2 0-1.4 1.4 3.3 3.6-3.3 3.6 1.4 1.4 4.7-5-4.7-5z"/>',
    "upload": '<path d="M12 3 6 9h4v7h4V9h4l-6-6zm-7 15h14v2H5v-2z"/>',
    "download": '<path d="M12 16 6 10h4V3h4v7h4l-6 6zm-7 2h14v2H5v-2z"/>',
    "refresh": '<path d="M17.6 6.4A8 8 0 1 0 20 12h-2a6 6 0 1 1-1.8-4.2L14 10h6V4l-2.4 2.4z"/>',
    "tree": '<path d="M4 3h8v2H6v14h6v2H4V3zm10 5h6v2h-4v4h4v2h-6V8z"/>',
    "trash": '<path d="M6 7h12l-1 14H7L6 7zm3-4h6l1 2H8l1-2z"/>',
    "search": '<path d="M10 3a7 7 0 1 0 4.2 12.6l4.1 4.1 1.4-1.4-4.1-4.1A7 7 0 0 0 10 3zm0 2a5 5 0 1 1 0 10 5 5 0 0 1 0-10z"/>',
    "up": '<path d="M12 4 5 11h4v9h6v-9h4l-7-7z"/>',
    "warning": '<path d="M12 2 1 21h22L12 2zm-1 7h2v6h-2V9zm0 8h2v2h-2v-2z"/>',
    "check": '<path d="M9 16.2 4.8 12l-1.4 1.4L9 19 21 7l-1.4-1.4L9 16.2z"/>',
    "close": '<path d="M18.3 5.7 12 12l6.3 6.3-1.4 1.4L10.6 13.4 4.3 19.7 2.9 18.3 9.2 12 2.9 5.7l1.4-1.4 6.3 6.3 6.3-6.3 1.4 1.4z"/>',
}


def _icon(name, cls=""):
    attr = ' class="%s"' % cls if cls else ""
    return '<svg viewBox="0 0 24 24" aria-hidden="true"%s>%s</svg>' % (attr, _ICON_PATHS.get(name, _ICON_PATHS["file"]))


def _esc(value):
    return html.escape(str(value), quote=True)


def _file_icon(name, is_dir):
    if is_dir:
        return _icon("folder", "file-icon dir")
    ext = os.path.splitext(name)[1].lower()
    if ext in (".zip", ".rar", ".7z", ".tar", ".gz", ".bz2"):
        return _icon("archive", "file-icon archive")
    if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".ico"):
        return _icon("image", "file-icon image")
    if ext in (".py", ".js", ".ts", ".html", ".css", ".json", ".yml", ".yaml", ".sh", ".c", ".cpp", ".h", ".java", ".go"):
        return _icon("code", "file-icon code")
    return _icon("file", "file-icon file")


def _breadcrumbs(display_path):
    parts = [p for p in display_path.split("/") if p]
    items = []
    prefix = ""
    for part in parts:
        prefix += "/" + part
        is_last = part == parts[-1]
        content = '<span class="current">%s</span>' % _esc(part) if is_last else (
            '<a href="%s/">%s</a>' % (quote(prefix, safe="/"), _esc(part))
        )
        items.append('<span class="sep">/</span>' + content)
    return '<a href="/">首页</a>' + "".join(items)


def safe_back_url(referer, fallback="/"):
    """校验 Referer，仅允许站内相对路径或 http(s) 地址作为返回链接。"""
    if not referer:
        return fallback
    try:
        parsed = urlsplit(referer)
    except ValueError:
        return fallback
    if parsed.scheme and parsed.scheme not in ("http", "https"):
        return fallback
    if parsed.scheme and not parsed.netloc:
        return fallback
    return referer


_APP_JS = """
(function(){
  var hostEl = document.getElementById('access-host');
  if(hostEl) hostEl.textContent = location.host;
  var form = document.getElementById('upload-form');
  var input = document.getElementById('file-input');
  var dropzone = document.getElementById('dropzone');
  var preview = document.getElementById('file-preview');
  var previewList = document.getElementById('preview-list');
  var previewInfo = document.getElementById('preview-info');
  var submitBtn = document.getElementById('upload-submit');
  var currentPath = document.getElementById('current-path').getAttribute('data-path');

  function fmtSize(n){
    if(n < 1024) return n + ' B';
    var u=['K','M','G','T'],i=-1;
    do{n/=1024;i++;}while(n>=1024 && i<u.length-1);
    return n.toFixed(2) + u[i];
  }
  function refreshPreview(){
    var files = input.files || [];
    previewList.innerHTML = '';
    if(!files.length){preview.classList.remove('show');submitBtn.disabled=true;return;}
    var total=0;
    for(var i=0;i<files.length;i++){
      var f=files[i];total += f.size;
      var li=document.createElement('li');
      li.textContent = (f.webkitRelativePath || f.name) + '  (' + fmtSize(f.size) + ')';
      previewList.appendChild(li);
    }
    previewInfo.textContent = '已选择 ' + files.length + ' 个文件，合计 ' + fmtSize(total);
    preview.classList.add('show');
    submitBtn.disabled = false;
  }
  function syncInput(){
    var old = document.getElementById('file-input');
    var checked = form.querySelector('input[name="upload_mode"]:checked');
    var isDir = checked && checked.value === 'dir';
    var next = document.createElement('input');
    next.type='file'; next.name='file'; next.multiple=true; next.id='file-input';
    if(isDir) next.setAttribute('webkitdirectory','');
    old.parentNode.replaceChild(next, old);
    input = next;
    input.addEventListener('change', refreshPreview);
    dropzone.querySelector('.dz-title').textContent = isDir ? '拖拽文件夹到此处，或点击选择文件夹' : '拖拽文件到此处，或点击选择文件';
    refreshPreview();
  }
  var radios = form.querySelectorAll('input[name="upload_mode"]');
  for(var i=0;i<radios.length;i++) radios[i].addEventListener('change', syncInput);
  input.addEventListener('change', refreshPreview);
  dropzone.addEventListener('click', function(){ input.click(); });
  ['dragenter','dragover'].forEach(function(ev){
    dropzone.addEventListener(ev, function(e){ e.preventDefault(); dropzone.classList.add('drag-over'); });
  });
  ['dragleave','drop'].forEach(function(ev){
    dropzone.addEventListener(ev, function(e){ e.preventDefault(); dropzone.classList.remove('drag-over'); });
  });
  dropzone.addEventListener('drop', function(e){
    var dt = e.dataTransfer;
    if(!dt || !dt.files || !dt.files.length) return;
    try{
      input.files = dt.files;
      refreshPreview();
    }catch(err){
      alert('当前浏览器不支持拖拽赋值，请点击选择文件。');
    }
  });
  dropzone.addEventListener('keydown', function(e){
    if(e.key === 'Enter' || e.key === ' '){ e.preventDefault(); input.click(); }
  });
  form.addEventListener('submit', function(){
    submitBtn.disabled = true;
    submitBtn.textContent = '上传中…';
  });

  // 表格排序与搜索
  var table = document.getElementById('file-table');
  var tbody = table ? table.tBodies[0] : null;
  function sizeToBytes(s){
    var m = /^([\\d.]+)\\s*([KMGTPEZY]?)B?$/i.exec(s || '0');
    if(!m) return 0;
    var units='KMGTPEZY', idx=units.indexOf((m[2]||'').toUpperCase());
    return parseFloat(m[1]) * (idx < 0 ? 1 : Math.pow(1024, idx+1));
  }
  if(table && tbody){
    var headers = table.tHead.rows[0].cells;
    for(var c=0;c<headers.length-1;c++){
      headers[c].classList.add('sortable');
      headers[c].addEventListener('click', function(){
        var idx = this.cellIndex;
        var desc = this.classList.contains('sorted') && !this.classList.contains('desc');
        for(var j=0;j<headers.length;j++) headers[j].classList.remove('sorted','desc');
        this.classList.add('sorted'); if(desc) this.classList.add('desc');
        var keys = ['name','type','size','mtime'];
        var rows = Array.prototype.slice.call(tbody.rows).filter(function(r){return r.dataset.name !== undefined;});
        rows.sort(function(a,b){
          var va = idx===2 ? sizeToBytes(a.cells[idx].textContent) : a.getAttribute('data-sort-' + keys[idx]);
          var vb = idx===2 ? sizeToBytes(b.cells[idx].textContent) : b.getAttribute('data-sort-' + keys[idx]);
          var cmp = (idx===2) ? (va-vb) : String(va).localeCompare(String(vb), 'zh-CN', {numeric:true, sensitivity:'base'});
          return desc ? -cmp : cmp;
        });
        rows.forEach(function(r){ tbody.appendChild(r); });
      });
    }
    var search = document.getElementById('search-input');
    if(search){
      search.addEventListener('input', function(){
        var q = search.value.trim().toLowerCase();
        Array.prototype.slice.call(tbody.rows).forEach(function(r){
          if(r.dataset.name === undefined) return;
          r.style.display = (r.dataset.name.toLowerCase().indexOf(q) >= 0) ? '' : 'none';
        });
      });
    }
  }

  // 自定义删除确认弹窗
  var modal = document.getElementById('confirm-modal');
  if(modal){
    var targetLink = null;
    document.querySelectorAll('[data-delete]').forEach(function(link){
      link.addEventListener('click', function(e){
        e.preventDefault();
        targetLink = link;
        document.getElementById('modal-name').textContent = link.getAttribute('data-delete');
        modal.classList.add('show');
      });
    });
    document.getElementById('modal-cancel').addEventListener('click', function(){ modal.classList.remove('show'); });
    modal.addEventListener('click', function(e){ if(e.target === modal) modal.classList.remove('show'); });
    document.addEventListener('keydown', function(e){ if(e.key === 'Escape') modal.classList.remove('show'); });
    document.getElementById('modal-ok').addEventListener('click', function(){
      if(targetLink) window.location.href = targetLink.getAttribute('href');
    });
  }
})();
"""


def render_directory_listing(display_path, entries, tree_file="dirtree.txt"):
    """渲染目录列表页，返回 UTF-8 编码的 HTML 字节串。"""
    title = "Directory listing for %s" % display_path
    display_path = display_path if display_path.endswith("/") else display_path + "/"
    current_rel = display_path.lstrip("/")
    download_dir_url = "/download/" + quote(current_rel, safe="/") if current_rel else ""
    parent = posixpath.dirname(display_path.rstrip("/")) or "/"
    if not parent.startswith("/"):
        parent = "/" + parent
    up_href = quote(parent.rstrip("/") + "/", safe="/") if current_rel else ""

    out = [
        '<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>%s</title>\n<style>%s</style>\n</head>\n<body>" % (_esc(title), _CSS),
        '<div class="appbar"><div class="appbar-inner">',
        '<div class="brand"><div class="brand-icon">%s</div><div>'
        '<h1>HTTP 文件共享</h1><p>上传 · 下载 · 目录管理</p></div></div>' % _icon("brand"),
        '<span class="appbar-badge">%s</span>' % _esc(title),
        "</div></div>",
        '<div class="wrap">',
        '<section class="card"><div class="card-head">',
        '<div class="breadcrumb" id="current-path" data-path="%s">%s</div>' % (_esc(display_path), _breadcrumbs(display_path)),
        '<div class="toolbar">',
        ('<a class="btn sm" href="%s">%s 上级目录</a>' % (_esc(up_href), _icon("up"))) if current_rel else "",
        ('<a class="btn sm" href="%s">%s 打包下载本目录</a>' % (_esc(download_dir_url), _icon("download"))) if current_rel else "",
        '<a class="btn sm" href="/%s">%s 下载目录树</a>' % (quote(tree_file, safe="/"), _icon("tree")),
        '<a class="btn sm" href="%s">%s 刷新</a>' % (quote(display_path, safe="/"), _icon("refresh")),
        "</div></div></section>",
        '<div class="workspace">',
        '<section class="card upload-panel"><div class="card-head">',
        '<h2>%s 上传 / Upload</h2>' % _icon("upload"),
        '<span class="chip">上传至 %s</span>' % _esc(display_path),
        "</div><div class=\"card-body\">",
        '<form id="upload-form" enctype="multipart/form-data" method="post">',
        '<div class="mode-switch">',
        '<input type="radio" id="mode-files" name="upload_mode" value="files" checked><label for="mode-files">%s 上传文件</label>' % _icon("file"),
        '<input type="radio" id="mode-dir" name="upload_mode" value="dir"><label for="mode-dir">%s 上传文件夹（含子目录）</label>' % _icon("folder"),
        "</div>",
        '<input id="file-input" name="file" type="file" multiple>',
        '<div class="dropzone" id="dropzone" role="button" tabindex="0">',
        _icon("upload"),
        '<div class="dz-title">拖拽文件到此处，或点击选择文件</div>',
        '<div class="dz-sub">支持多选；切换为文件夹模式可保留多级目录结构</div>',
        "</div>",
        '<div class="file-preview" id="file-preview"><div id="preview-info"></div><ul id="preview-list"></ul></div>',
        '<div class="upload-bar"><span class="hint">文件将上传到当前目录 <strong>%s</strong>；同名文件自动追加 "_"，不会覆盖。</span>'
        '<button type="submit" id="upload-submit" class="btn primary" disabled>%s 开始上传</button></div>' % (_esc(display_path), _icon("upload")),
        "</form></div></section>",
        '<section class="card list-panel"><div class="card-head">',
        '<h2>%s 文件列表 <span class="chip muted">%d 项</span></h2>' % (_icon("folder"), len(entries)),
        '<label class="search-box">%s <input id="search-input" type="search" placeholder="筛选当前目录…"></label>' % _icon("search"),
        '</div><div class="table-wrap"><table id="file-table"><thead><tr>',
        "<th>path</th><th>type</th><th>size</th><th>modify time</th><th>operation</th>",
        "</tr></thead><tbody>",
    ]

    if not entries:
        out.append(
            '<tr><td colspan="5"><div class="empty-state">%s<div>当前目录为空，可在左侧拖拽或选择文件上传</div></div></td></tr>'
            % _icon("folder")
        )
    for entry in entries:
        name = entry["name"]
        rel = entry["relative_path"]
        is_dir = entry["is_dir"]
        url_path = "/" + quote(rel, safe="/") + ("/" if is_dir else "")
        download_url = "/download/" + quote(rel, safe="/")
        delete_url = "/delete/" + quote(rel, safe="/")
        dl_label = "打包下载" if is_dir else "下载"
        out.append(
            '<tr data-name="%s" data-sort-name="%s" data-sort-type="%s" data-sort-size="%s" data-sort-mtime="%s">'
            '<td><div class="name-cell">%s<a class="name-link" href="%s" title="%s">%s</a></div></td>'
            '<td><span class="type-badge %s">%s</span></td>'
            '<td class="size">%s</td>'
            '<td class="mtime">%s</td>'
            '<td class="op"><div class="op-group">'
            '<a class="btn sm" href="%s" download>%s %s</a>'
            '<a class="btn sm danger" href="%s" data-delete="%s">%s 删除</a>'
            "</div></td></tr>" % (
                _esc(name),
                _esc(name),
                _esc(entry["entry_type"]),
                _esc(entry["size"]),
                _esc(entry["mtime"]),
                _file_icon(name, is_dir),
                _esc(url_path),
                _esc(name),
                _esc(name + "/" if is_dir else name),
                _esc(entry["entry_type"]),
                _esc(entry["entry_type"]),
                _esc(entry["size"]),
                _esc(entry["mtime"]),
                _esc(download_url),
                _icon("download"),
                dl_label,
                _esc(delete_url),
                _esc(name),
                _icon("trash"),
            )
        )

    out.extend([
        "</tbody></table></div></section></div></div>",
        '<div class="modal-backdrop" id="confirm-modal"><div class="modal">',
        '<h3>%s 确认删除</h3>' % _icon("warning"),
        '<p>确定要删除 <strong id="modal-name"></strong> 吗？此操作不可恢复。</p>',
        '<div class="modal-actions"><button type="button" class="btn" id="modal-cancel">取消</button>'
        '<button type="button" class="btn danger" id="modal-ok">确认删除</button></div>',
        "</div></div>",
        "<footer><span>提示：点击名称可预览或打开目录；使用「下载」按钮强制下载文件，目录可打包为 ZIP。</span>"
        "<span>当前访问：<strong id=\"access-host\"></strong> · HTTP_SERVER 局域网共享</span></footer>",
        "<script>%s</script></body></html>\n" % _APP_JS,
    ])
    return "".join(out).encode("utf-8")


def render_upload_result(success, messages, back_url="/"):
    """渲染统一样式的上传结果页，兼容旧版页面标题与关键文案。"""
    status = "Success:" if success else "Failed:"
    ok_count = sum(1 for msg in messages if msg.endswith("upload success!"))
    rows = "".join("<li>%s</li>" % _esc(msg) for msg in messages)
    page = (
        '<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>Upload Result Page</title>\n<style>%s</style>\n</head>\n<body>"
        '<div class="appbar"><div class="appbar-inner">'
        '<div class="brand"><div class="brand-icon">%s</div><div>'
        '<h1>HTTP 文件共享</h1><p>上传结果</p></div></div></div></div>'
        '<div class="wrap"><section class="card result-card">'
        '<div class="result-head"><div class="result-icon %s">%s</div><div>'
        "<h2>Upload Result Page</h2><p><strong>%s</strong> %d 个文件上传成功，共 %d 条记录</p>"
        "</div></div><hr>"
        "<ul class=\"result-list\">%s</ul>"
        '<a class="btn primary" href="%s">%s back</a>'
        "</section></div></body></html>\n"
    ) % (
        _CSS,
        _icon("brand"),
        "ok" if success else "fail",
        _icon("check" if success else "close"),
        status,
        ok_count,
        len(messages),
        rows,
        _esc(safe_back_url(back_url)),
        _icon("up"),
    )
    return page.encode("utf-8")
