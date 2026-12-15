# Satellite coordinates

Прототип сервиса расчёта координат КА. Сейчас подготовлена инфраструктура. Endpoint расчёта и тесты будут добавлены на следующих этапах.

## Запуск

Требуются Docker и Docker Compose. Выполните `docker compose up --build`.

## Локальная установка

Требуется uv. Выполните:

```bash
uv python install 3.12.3
uv sync --locked --extra dev
```
