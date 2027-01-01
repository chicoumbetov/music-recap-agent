# PLAN.md

Итерация 1: реализовать все TODO из `SPEC.md` (A1–A3, B1–B4, C1–C4) и пройти сквозную приёмку.
Правила и критерии готовности — в `AGENTS.md`; требования — только в `SPEC.md`, здесь не дублируются.
Формат шага: red-тест → реализация по разделу SPEC → green-гейт.

## Порядок и зависимости

Сначала A1, затем A2, затем A3; C1 выполняется после A2. Независимо от домена можно вести B2 → B3
на моках и C2. После A3 и B2–B3 делаются B1 и B4 (stdio/HTTP), затем C3, затем C4. C3 и C4 требуют
готовности A, B и C2. Завершает итерацию сквозная приёмка. Ветки A, B2–B3 и C2 можно вести
параллельно, но общие файлы не редактировать одновременно: `a_music.py` для A и C1, `b_bridge.py`
для B2–B4, `c_agent.py` для C2–C4.

## Фазы

### 0. Окружение и базовая линия (ветка `phase-0-baseline`)

- [x] Добавить `.env.example` и переключение `LLM_PROVIDER=local|cloud` по SPEC «LLM-провайдер».
- [x] Проверить локальный режим: `pytest tests/test_model_config.py -q` зелёный.
- [x] Убедиться, что `tests/test_ready.py` зелёный, а целевые тесты падают с `NotImplementedError`.
- [x] Зафиксировать список красных тестов, чтобы видеть прогресс.

### 1. Домен: A1 → A2 → A3 (`a_music.py`)

- [x] A1: гейт — `pytest tests/test_a.py -k "invalid or optional_day or schema" -q`.
- [x] A2: гейт — `pytest tests/test_a.py -k boundary -q`.
- [x] A3: гейт — `pytest tests/test_a.py -k "not boundary" -q` (включая `aya`, ничьи, исключение дня, `NO_DATA`).
- [x] Регресс: `pytest tests/test_ready.py tests/test_a.py -q`.

### 2. Сопоставление: C1 (`a_music.py`)

- [x] Реализовать после A2; гейт — `pytest tests/test_c.py -k "intersection or best_single_interval or match_uses_only_requested_year" -q`.

### 3. MCP-контракты: B2 → B3 (`b_bridge.py`, без реального транспорта)

- [x] B2: гейт — `pytest tests/test_b.py -k supported -q` (остальные проверки B2 закрываются на шаге B3).
- [x] B3: гейт — `pytest tests/test_b.py -k "not stdio" -q` (включая `stop_before_call[VERSION/CAPABILITY]`).
- [x] Прогонять только на моках из `tests/test_b.py`; реальные процессы на этом шаге не нужны.

### 4. Транспорт и локальный сервер: B1 + B4 (`library.py`, `b_bridge.py`)

- [x] B1 реализовать после A1–A3; B4 — после B2–B3.
- [x] Гейт stdio — `pytest tests/test_b.py -k stdio -q`.
- [x] Запустить `radio.py` отдельным терминалом, затем `check_radio.py`; ожидаемые коды — в SPEC «Сквозная приёмка».
- [x] Остановить `radio.py` после проверки.

### 5. Хост-агент: C2 → C3 → C4 (`c_agent.py`)

- [x] C2: гейт — `pytest tests/test_c.py -k public_tools -q`.
- [x] C3: гейт — `pytest tests/test_c.py -k "no_io or consent_does_not_bypass_validation or scope_not_retried" -q`.
- [x] C4: гейт — `pytest tests/test_c.py -k "replay or loop_budget or duplicate_id" -q` (требует шагов 1, 2, 4).

### 6. Сквозная приёмка и выпуск

- [x] `uv run pytest -q` — весь набор зелёный (stdio-тест проходит без запущенного радио).
- [x] С `radio.py`: `check_radio.py` даёт все ожидаемые коды; затем `demo.py --profile aya --duet`
      и `demo.py --profile tim --duet` с `Tape` создают `story-aya.html` и `story-tim.html`.
- [x] Написать `REPORT.md` по трём пунктам ТЗ; проверить отсутствие секретов и токенов в артефактах.
- [x] Оставить `story-aya.html` и `story-tim.html` как артефакты сдачи; лишние сценарные файлы удалить.
- [x] Финальный обзор диффа по `AGENTS.md` + сверка каждого пункта SPEC.

## Риски и реакция

- Расхождение теста и SPEC — остановить шаг, обновить SPEC (SDD), не ослаблять тест.
- Ошибка протокола/транспорта — сначала изолировать на моках (B2–B3), затем проверять реальный процесс.
- `TOOL_ERROR` в `top_track` или `structuredContent` — проверить схему инструмента и сериализацию ответа.
- Зависание stdio/HTTP — проверить закрытие контекстов, таймаут и `stderr`; не оставлять процессы.
