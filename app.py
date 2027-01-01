"""Веб-демо SIDE B для Hugging Face Space: Tape-агент, MCP-транспорты и карточки истории."""
import asyncio
import html
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from c_agent import Context, run
from demo import render
from kit import Fault, ROOT
from model import Tape

HOST = '0.0.0.0'
PORT = int(os.getenv('PORT', '7860'))
RADIO_PORT = 8765
TOKENS = ('', 'demo-duo', 'demo-muted', 'demo-empty')
STORIES = {'aya': 'story-aya.html', 'tim': 'story-tim.html'}
_LOCK = threading.Lock()


def _radio_running() -> bool:
    with socket.socket() as sock:
        sock.settimeout(0.2)
        return sock.connect_ex(('127.0.0.1', RADIO_PORT)) == 0


def _start_radio() -> subprocess.Popen | None:
    if _radio_running():
        return None
    proc = subprocess.Popen([sys.executable, str(ROOT / 'radio.py')], cwd=ROOT)
    for _ in range(100):
        if _radio_running():
            return proc
        if proc.poll() is not None:
            break
        time.sleep(0.1)
    proc.terminate()
    raise RuntimeError('radio.py не запустилось')


PAGE = """<!doctype html>
<html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SIDE B · Год на повторе</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#111016;color:#f9f4e9;font:16px/1.45 system-ui,sans-serif}
main{width:min(980px,100%);margin:0 auto;padding:28px 18px 48px}
h1{font:700 clamp(34px,6vw,64px)/.98 system-ui;letter-spacing:-.05em;margin:10px 0}
h2{font-size:20px;margin:28px 0 10px}.lead{color:#c9c3d4;max-width:72ch}
.badge{display:inline-block;background:#dcff60;color:#14121c;border-radius:999px;padding:5px 10px;font:700 11px/1.3 ui-monospace,monospace;letter-spacing:.08em}
.panel{background:#1b1922;border:1px solid #35313f;border-radius:16px;padding:18px;margin:14px 0}
.flow{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px;margin-top:10px}
.flow div{background:#26232f;border-radius:12px;padding:12px}.flow b{color:#dcff60}
form{display:grid;gap:14px}fieldset{border:1px solid #3a3545;border-radius:12px;padding:10px 12px;display:flex;flex-wrap:wrap;gap:14px}
label{display:flex;gap:7px;align-items:center;flex-wrap:wrap}select,input[type=radio],input[type=checkbox]{accent-color:#dcff60}
select{background:#111016;color:#f9f4e9;border:1px solid #4b4658;border-radius:8px;padding:7px 9px}
button{cursor:pointer;border:0;border-radius:999px;padding:10px 15px;font-weight:700;background:#f9f4e9;color:#14121c}
button:hover{background:#dcff60}.quick{display:flex;flex-wrap:wrap;gap:8px}
.quick button{background:#2a2635;color:#f9f4e9;font-size:13px;padding:8px 12px}.quick button:hover{background:#dcff60;color:#14121c}
.links a{color:#dcff60;margin-right:14px}code{font-family:ui-monospace,monospace;color:#c7acff}
</style>
<main>
<span class="badge">SIDE B · ДЕМО НА TAPE · БЕЗ ОБЛАЧНОЙ МОДЕЛИ</span>
<h1>Год на повторе</h1>
<p class="lead">Этот Space запускает настоящий агентный цикл проекта: модель-симулятор <code>Tape</code>
просит инструменты, приложение проверяет аргументы до I/O, MCP-клиент вызывает локальный сервер
<code>library.py</code> по stdio и радио <code>radio.py</code> по Streamable HTTP, а результат
превращается в четыре карточки.</p>

<div class="panel">
<h2 style="margin-top:0">Путь запроса</h2>
<div class="flow">
<div><b>1 · Tape / model.py</b><br>выбирает следующий tool call по истории</div>
<div><b>2 · c_agent.py</b><br>валидирует JSON и аргументы, решает, что доступно</div>
<div><b>3 · b_bridge.py</b><br>MCP-клиент: handshake, каталог, схемы, ответ</div>
<div><b>4 · library.py / radio.py</b><br>stdio: чарт · HTTP: сигнал дуэта</div>
</div>
</div>

<div class="panel">
<form method="post" action="/run">
<fieldset><legend>Слушатель</legend>
<label><input type="radio" name="profile" value="aya" checked> Ая</label>
<label><input type="radio" name="profile" value="tim"> Тим</label>
</fieldset>
<fieldset><legend>Дуэт и доступ</legend>
<label><input type="checkbox" name="consent" value="yes" checked> Согласие на дуэт (<code>--duet</code>)</label>
<label>Токен:
<select name="token">
<option value="demo-duo">demo-duo — доступ есть (OK)</option>
<option value="demo-muted">demo-muted — нет права (SCOPE)</option>
<option value="demo-empty">demo-empty — ошибка инструмента (TOOL_ERROR)</option>
<option value="">без токена — отказ (AUTH)</option>
</select></label>
</fieldset>
<div class="quick">
<button type="button" onclick="preset('aya',true,'demo-duo')">Ая · дуэт OK</button>
<button type="button" onclick="preset('tim',true,'demo-duo')">Тим · NO_MATCH</button>
<button type="button" onclick="preset('tim',true,'demo-muted')">Нет права · SCOPE</button>
<button type="button" onclick="preset('aya',false,'demo-duo')">Нет согласия · SKIPPED</button>
<button type="button" onclick="preset('aya',true,'')">Без токена · AUTH</button>
<button type="button" onclick="preset('aya',true,'demo-empty')">Ошибка инструмента · TOOL_ERROR</button>
</div>
<button type="submit">Собрать историю →</button>
</form>
</div>

<div class="panel links">
<h2 style="margin-top:0">Готовые истории</h2>
<a href="/stories/aya">Ая · story-aya.html</a>
<a href="/stories/tim">Тим · story-tim.html</a>
<a href="/report">REPORT.md</a>
</div>
<script>
function preset(profile, consent, token){
  document.querySelector('input[name=profile][value="'+profile+'"]').checked = true;
  document.querySelector('input[name=consent]').checked = consent;
  document.querySelector('select[name=token]').value = token;
}
</script>
</main></html>"""


def _story(name: str) -> str:
    path = ROOT / STORIES[name]
    if not path.is_file():
        raise FileNotFoundError(name)
    return path.read_text(encoding='utf-8')


class Handler(BaseHTTPRequestHandler):
    server_version = 'SideB/1.0'

    def log_message(self, fmt: str, *args) -> None:
        pass

    def _send(self, status: int, body: str, content_type: str = 'text/html; charset=utf-8') -> None:
        data = body.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def _not_found(self) -> None:
        self._send(404, '<meta charset="utf-8"><body style="background:#111016;color:#f9f4e9;'
                        'font:18px system-ui;padding:30px"><p>Страница не найдена.</p>'
                        '<p><a style="color:#dcff60" href="/">← На главную</a></p></body>')

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == '/':
            self._send(200, PAGE)
            return
        if path == '/healthz':
            body = json.dumps({'ok': True, 'radio': _radio_running()})
            self._send(200, body, 'application/json; charset=utf-8')
            return
        if path == '/report':
            report = ROOT / 'REPORT.md'
            if not report.is_file():
                self._not_found()
                return
            self._send(200, report.read_text(encoding='utf-8'), 'text/plain; charset=utf-8')
            return
        parts = path.strip('/').split('/')
        if len(parts) == 2 and parts[0] == 'stories' and parts[1] in STORIES:
            try:
                self._send(200, _story(parts[1]))
            except FileNotFoundError:
                self._not_found()
            return
        self._not_found()

    def do_POST(self) -> None:
        if urlparse(self.path).path != '/run':
            self._not_found()
            return
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            length = 0
        if length < 0 or length > 10_000:
            self._send(413, '<meta charset="utf-8"><p>Слишком большой запрос.</p>')
            return
        raw = self.rfile.read(length).decode('utf-8', 'replace')
        form = parse_qs(raw, keep_blank_values=True)
        profile = form.get('profile', ['aya'])[0]
        consent = form.get('consent', [''])[0] == 'yes'
        token = form.get('token', [''])[0]
        if profile not in ('aya', 'tim'):
            self._send(400, '<meta charset="utf-8"><p>Неизвестный профиль.</p>')
            return
        if token not in TOKENS:
            token = ''
        ctx = Context(profile=profile, consent=consent, token=token or None)
        try:
            with _LOCK:
                history = asyncio.run(run(Tape(), ctx))
                page = render(history, profile).read_text(encoding='utf-8')
        except Fault as exc:
            message = html.escape(str(exc))
            self._send(
                422,
                f'<meta charset="utf-8"><body style="background:#111016;color:#f9f4e9;'
                f'font:18px system-ui;padding:30px"><p>История остановлена: <b>{message}</b></p>'
                f'<p><a style="color:#dcff60" href="/">← Назад</a></p></body>',
            )
            return
        back = ('<a href="/" style="position:fixed;left:14px;bottom:14px;z-index:9;background:#14121c;'
                'color:#f9f4e9;padding:9px 13px;border-radius:999px;font:700 13px system-ui;'
                'text-decoration:none">← Новая история</a>')
        page = page.replace('</body>', back + '</body>', 1) if '</body>' in page else page + back
        self._send(200, page)


def main() -> None:
    radio = _start_radio()
    workdir = tempfile.mkdtemp(prefix='side-b-')
    old = os.getcwd()
    os.chdir(workdir)
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    server.daemon_threads = True

    def stop(*_args) -> None:
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    print(f'Space: http://{HOST}:{PORT}', flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        os.chdir(old)
        shutil.rmtree(workdir, ignore_errors=True)
        if radio is not None:
            radio.terminate()
            try:
                radio.wait(timeout=5)
            except subprocess.TimeoutExpired:
                radio.kill()


if __name__ == '__main__':
    main()
