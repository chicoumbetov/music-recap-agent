"""Веб-демо SIDE B для бесплатного Render: агентный цикл на Tape и MCP-транспорты."""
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
SCENARIO_NOTES = {
    'SCOPE': 'Нет права на дуэт',
    'SKIPPED': 'Дуэт выключен',
    'AUTH': 'Нет доступа к радио',
    'TOOL_ERROR': 'Ошибка инструмента',
    'UNAVAILABLE': 'Радио недоступно',
}
JUMP_TO_DUET = ('<script>document.getElementById("next").click();'
                'document.querySelector(".row button").click();'
                'document.getElementById("next").click();</script>')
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
<title>Музыкальные итоги 2026</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#111016;color:#f9f4e9;font:16px/1.5 system-ui,sans-serif}
main{width:min(760px,100%);margin:0 auto;padding:46px 18px 56px}
h1{font:700 clamp(40px,8vw,72px)/.96 system-ui;letter-spacing:-.055em;margin:0 0 14px}
.sub{font-size:clamp(18px,3vw,24px);font-weight:600;margin:0 0 6px}
.lead{color:#c9c3d4;max-width:60ch;margin:0}
.panel{background:#1b1922;border:1px solid #35313f;border-radius:18px;padding:20px;margin:22px 0}
h2{font-size:18px;margin:0 0 12px}
.choices{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}
.scenario{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px}
form{margin:0}
button{cursor:pointer;border:0;font-family:inherit;text-align:left;width:100%}
.primary{background:#f9f4e9;color:#14121c;padding:18px;font-size:18px;font-weight:700;border-radius:14px;transition:.15s}
.primary:hover{background:#dcff60;transform:translateY(-2px)}
.primary small{display:block;font-size:13px;font-weight:500;color:#55505f;margin-top:5px}
.secondary{background:#26232f;border:1px solid #393442;color:#f9f4e9;padding:13px 14px;font-size:14px;font-weight:600;border-radius:12px}
.secondary:hover{border-color:#dcff60;color:#dcff60}
.hint{font-size:13px;color:#9c96a8;margin:18px 0 0}
.foot{margin-top:18px;font-size:13px}.foot a{color:#dcff60}
</style>
<main>
<h1>Музыкальные итоги 2026</h1>
<p class="sub">для вымышленных слушателей Аи и Тима</p>
<p class="lead">Соберите личную историю из четырёх карточек: хит года, ставка, пересчёт без одного дня и дуэт.</p>

<div class="panel">
<h2>Чья история?</h2>
<div class="choices">
<form method="post" action="/run">
<input type="hidden" name="consent" value="yes"><input type="hidden" name="token" value="demo-duo">
<button class="primary" name="profile" value="aya">Ая →<small>полная история с дуэтом</small></button>
</form>
<form method="post" action="/run">
<input type="hidden" name="consent" value="yes"><input type="hidden" name="token" value="demo-duo">
<button class="primary" name="profile" value="tim">Тим →<small>история без совпадения в дуэте</small></button>
</form>
</div>
</div>

<div class="panel">
<h2>Другие ситуации</h2>
<div class="scenario">
<form method="post" action="/run">
<input type="hidden" name="consent" value="yes"><input type="hidden" name="token" value="demo-muted">
<button class="secondary" name="profile" value="tim">Нет права на дуэт</button>
</form>
<form method="post" action="/run">
<input type="hidden" name="token" value="demo-duo">
<button class="secondary" name="profile" value="aya">Без согласия на дуэт</button>
</form>
<form method="post" action="/run">
<input type="hidden" name="consent" value="yes"><input type="hidden" name="token" value="">
<button class="secondary" name="profile" value="aya">Нет доступа к радио</button>
</form>
<form method="post" action="/run">
<input type="hidden" name="consent" value="yes"><input type="hidden" name="token" value="demo-empty">
<button class="secondary" name="profile" value="aya">Ошибка инструмента</button>
</form>
</div>
</div>

<p class="hint">Без ключей и внешнего ИИ: шаги сценария задаёт встроенный симулятор, а расчёты и обращения к радио выполняет настоящий код. Это занимает несколько секунд.</p>
<p class="foot"><a href="/report">Отчёт о проекте</a></p>
</main></html>"""

TOP_CSS = """<style>
body{padding-top:58px!important}
.sideb-top{position:fixed;inset:0 0 auto 0;z-index:50;display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 14px;background:rgba(17,16,22,.95);border-bottom:1px solid #2c2835;backdrop-filter:blur(8px)}
.sideb-top a{background:#f9f4e9;color:#14121c;text-decoration:none;font:700 13px/1 system-ui,sans-serif;padding:10px 14px;border-radius:999px;white-space:nowrap}
.sideb-top a:hover{background:#dcff60}
.sideb-top span{color:#c9c3d4;font:600 11px/1.3 system-ui,sans-serif;text-align:right}
@media(max-width:630px){body{padding-top:64px!important}.sideb-top span{font-size:10px}}
</style>"""


def _with_topbar(page: str, href: str, note: str | None = None) -> str:
    label = f'<span>{html.escape(note)}</span>' if note else ''
    bar = (f'{TOP_CSS}<div class="sideb-top">'
           f'<a href="{html.escape(href, quote=True)}">← Новая история</a>{label}</div>')
    return page.replace('<main>', bar + '<main>', 1)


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
                        '<p><a style="color:#dcff60" href="/">← Новая история</a></p></body>')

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
                note = 'Ая' if parts[1] == 'aya' else 'Тим'
                page = _with_topbar(_story(parts[1]), '/', note)
                self._send(200, page)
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
                '<meta charset="utf-8"><body style="background:#111016;color:#f9f4e9;'
                'font:18px system-ui;padding:30px"><p>История остановлена: '
                f'<b>{message}</b></p><p><a style="color:#dcff60" href="/">'
                '← Новая история</a></p></body>',
            )
            return
        echo_step = next((s for s in reversed(history) if s.call.name == 'echo'), None)
        code = 'SKIPPED' if echo_step is None else (None if echo_step.result['ok'] else echo_step.result['code'])
        if code in SCENARIO_NOTES:
            page = _with_topbar(page, '/', f'{SCENARIO_NOTES[code]} · карточка 4')
            page = page.replace('</html>', JUMP_TO_DUET + '</html>', 1)
        else:
            page = _with_topbar(page, '/', 'Ая' if profile == 'aya' else 'Тим')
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
