# SPEC.md

Спецификация поведения SIDE B «Год на повторе»: музыкальные итоги 2026 по профилям `aya`/`tim`.
Контракты типов (`Play`, `Hit`, `Signal`, `Echo`, `Fault`, `YearQuery`) заданы в `kit.py` и не меняются.

## A · Подсчёт статистики (`a_music.py`)

### A1 · `ChartQuery`
- Наследует `YearQuery`: `year` строго `2026` (int, не bool/str/float), лишние поля запрещены.
- Необязательный `exclude_day: date | None = None`; допустим только день 2026 года.
- Принимает ISO-дату `YYYY-MM-DD` и `date`, отклоняет timestamp, компактную запись и несуществующие даты.
- JSON Schema: `required == ["year"]`, свойства только `year` и `exclude_day`, `additionalProperties: false`.

### A2 · `clean(rows, year)`
- Не мутирует вход. Оставляет уникальные по `id` воспроизведения (один `id` — одна запись).
- Отбирает `seconds >= 30`, год даты старта в часовом поясе Алматы равен `year`.
- Граница года — по `Asia/Almaty`: `2025-12-31T19:00:00Z` уже 2026, `2026-12-31T18:59:59Z` ещё 2026.

### A3 · `chart(rows, query)`
- Берёт `clean` за год, затем исключает `exclude_day` у **всех** треков до агрегации.
- По треку: `plays` — число воспроизведений, `days` — число уникальных локальных дат,
  `peak_day` — дата максимума, `peak_plays` — число воспроизведений в этот день.
- Ничья по `plays` — побеждает меньший `track`; ничья по дневному максимуму — более ранняя дата.
- Нет данных после фильтрации — `Fault("NO_DATA")`. `title` берётся из записей трека.

### C1 · `match(rows, year, signal)`
- Только трек `signal.track` и воспроизведения, стартовавшие в `year` по Алматы.
- Пересечение интервалов `[at, at+seconds]` сигнала и одного воспроизведения; берётся лучший.
- Максимум `< 30` секунд или совпадений нет — `Fault("NO_MATCH")`; иначе `Echo(title, shared_seconds)`.

## B · MCP (`library.py`, `b_bridge.py`)

### B1 · `server(profile)` (`library.py`)
- `FastMCP` по `stdio` с профилем из `data/`; инструмент `top_track(query: ChartQuery) -> Hit`.
- Возвращает `chart` по валидированному запросу; никакого вывода в `stdout` (только `stderr`).

### B2 · `check(hello)` (`b_bridge.py`)
- `protocolVersion` в `{"2025-06-18", "2025-11-25"}` иначе `Fault("VERSION")`.
- Возможность `tools` должна быть заявлена: отсутствие (`None`) — `Fault("CAPABILITY")`, `{}` допустим.
- При отказе `list_tools`/`call_tool` не вызываются.

### B3 · `read_tool(session, name, args)`
- Порядок: `initialize` → `check` → `list_tools` → проверка каталога → `call_tool`.
- Имя только из белого списка `ALLOWED` (иначе `Fault("TOOL")`); инструмент обязан присутствовать.
- Входная схема: объект, `required` — список строк; `outputSchema` обязателен и совместим с моделью ответа.
- `isError=True` — `Fault("TOOL_ERROR")`. `structuredContent` валидируется строгой моделью `ALLOWED[name]`;
  отсутствие, лишние/неверные поля — `Fault("CONTRACT")`. Любой отказ контракта — до/вместо возврата данных.

### B4 · `channel(name, profile, token)` и `rpc(...)`
- `channel` — асинхронный контекст, отдающий пару потоков; закрытие внутри `async with`.
- `top_track`: дочерний `python library.py <profile>` по `stdio`, без токена.
- `signal`: HTTP `http://127.0.0.1:8765/mcp`, `Authorization: Bearer <token>`, `trust_env=False`.
- `rpc` — таймаут 8 с; `NotImplementedError` пробрасывается как есть; `Fault` сохраняет код.
- Классификация: `401→AUTH`, `403→SCOPE`, версия протокола→`VERSION`, контракт→`CONTRACT`,
  таймаут→`TIMEOUT`, прочее→`UNAVAILABLE`. Подробности только в `stderr`.

## C · Хост-агент (`c_agent.py`)

### C2 · `tools(ctx)`
- Всегда `chart` со схемой `ChartQuery`; `echo` со схемой `YearQuery` — только при `ctx.consent`.
- Каталог удалённого сервера не используется.

### C3 · `execute(call, ctx, invoke=rpc)`
- Неизвестное имя — `{"ok": False, "code": "UNKNOWN"}`; затем строгий разбор JSON и схемы — код `ARGS`.
- `echo` без согласия — `DENIED`; согласие не отменяет валидацию. Любой отказ — без вызова `invoke`.
- `chart` вызывает `top_track` с `{"query": ...}` (`exclude_none`), профилем `ctx.profile`, без токена.
- `echo` вызывает `signal` с `{"year": ...}`, токеном `ctx.token`, без профиля.
- Успех — `{"ok": True, "data": <model_dump(mode="json")>}`, `Fault` — `{"ok": False, "code": str(exc)}`.
- Исключения не выходят наружу; в ответе нет профиля, токена и сырых ошибок. Повтора при `SCOPE` нет.

### C4 · `run(model, ctx, invoke=rpc)`
- Строит `tools(ctx)`, ведёт историю `Step`; максимум 6 ходов, включая ошибочные.
- `model.next(tools, history) is None` — штатное завершение. Повтор `call.id` — `Fault("DUPLICATE_ID")`
  до исполнения. `Fault` модели пробрасывается.

## LLM-провайдер (`model.py`, `demo.py`)

- Переключатель `LLM_PROVIDER=local|cloud`; по умолчанию `local`. `.env` подхватывается
  автоматически, реальные переменные окружения имеют приоритет; образец — `.env.example`.
- `local` — Ollama через OpenAI-совместимый `/chat/completions`: по умолчанию
  `http://127.0.0.1:11434/v1`, модель `qwen3.5:4b`, таймаут 120 с, ключ необязателен.
  Настройки — `LOCAL_LLM_BASE_URL`, `LOCAL_LLM_MODEL`, `LOCAL_LLM_API_KEY`, `LOCAL_LLM_TIMEOUT`.
- `cloud` — только при явном `LLM_PROVIDER=cloud`; нужен `CLOUD_LLM_API_KEY` или запасной
  `OPENAI_API_KEY`, иначе `Fault("LLM_CONFIG")`. По умолчанию OpenAI API, `gpt-6-luna`, 30 с;
  настройки — `CLOUD_LLM_BASE_URL`, `CLOUD_LLM_MODEL`, `CLOUD_LLM_API_KEY`, `CLOUD_LLM_TIMEOUT`.
- Оба режима шлют один запрос с `reasoning_effort: none`, `parallel_tool_calls: false` и теми же
  кодами ошибок (`LLM_TIMEOUT`, `LLM_UNAVAILABLE`, `LLM_HTTP_<status>`, `MULTIPLE_CALLS`).
- `demo.py --live` проверяет конфигурацию до запуска; локальному режиму `OPENAI_API_KEY` не нужен.

## Сквозная приёмка

- `demo.py` с `Tape` и `--duet`: `chart` → `chart(exclude peak_day)` с доказательством изменения → `echo`.
- `check_radio.py`: без токена `AUTH`, `demo-muted` `SCOPE`, `demo-empty` `TOOL_ERROR`, `demo-duo` `OK`.
- Итоговый HTML экранирует `<`; файл `story-<profile>[-<code>].html` создаётся только после ответа радио.
