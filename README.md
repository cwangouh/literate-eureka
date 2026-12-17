# Сервис расчёта координат КА

## Запуск

Установите Docker и Docker Compose, затем из каталога проекта выполните:

```bash
docker compose up --build
```

Команда запускает приложение и PostgreSQL; миграции применяются автоматически.
API доступен на `http://localhost:8000`, интерактивная документация — на
`http://localhost:8000/docs`.

Также можно использовать `gmake`:

```bash
gmake up      # запуск приложения и PostgreSQL
gmake down    # остановка приложения
gmake ruff    # проверка Ruff
gmake mypy    # проверка типов
gmake pytest  # тесты с отдельной временной базой PostgreSQL
```

Для изменения настроек можно скопировать `.env.example` в `.env`. Docker Compose передаст содержимое файла приложению. Адрес встроенной БД внутри Compose — `db:5432`; если задаёте `DATABASE_URL` вручную, используйте его вместо `localhost`. Переменные `ORBIT_BATCH_SIZE` и `LOG_LEVEL` задаются в `.env` или передаются контейнеру явно. Для `DATABASE_URL` переменная оболочки имеет приоритет над `.env`.

## Примеры запросов

Оба примера используют данные МКС из каталога [CelesTrak](https://celestrak.org/NORAD/elements/). Времена указываются с часовым поясом, шаг — целое число секунд от 1 до 60. В ответе возвращаются моменты времени, широта и долгота в градусах и высота над эллипсоидом WGS84 в километрах.

### TLE

```bash
curl -X POST http://localhost:8000/coordinates \
  -H 'Content-Type: application/json' \
  -d '{
    "orbit": {
      "type": "tle",
      "name": "ISS (ZARYA)",
      "line1": "1 25544U 98067A   26349.38640789  .00005131  00000+0  98215-4 0  9997",
      "line2": "2 25544  51.6314 123.2927 0007080 131.1337 229.0264 15.49881569599848"
    },
    "start": "2026-12-15T09:16:00Z",
    "end": "2026-12-15T09:17:00Z",
    "step_seconds": 60
  }'
```

### JSON с полями OMM

```bash
curl -X POST http://localhost:8000/coordinates \
  -H 'Content-Type: application/json' \
  -d '{
    "orbit": {
      "type": "omm",
      "elements": {
        "OBJECT_NAME": "ISS (ZARYA)",
        "OBJECT_ID": "1998-067A",
        "EPOCH": "2026-12-15T09:16:25.641696",
        "MEAN_MOTION": 15.49881569,
        "ECCENTRICITY": 0.000708,
        "INCLINATION": 51.6314,
        "RA_OF_ASC_NODE": 123.2927,
        "ARG_OF_PERICENTER": 131.1337,
        "MEAN_ANOMALY": 229.0264,
        "EPHEMERIS_TYPE": 0,
        "CLASSIFICATION_TYPE": "U",
        "NORAD_CAT_ID": 25544,
        "ELEMENT_SET_NO": 999,
        "REV_AT_EPOCH": 59984,
        "BSTAR": 9.8215e-5,
        "MEAN_MOTION_DOT": 5.131e-5,
        "MEAN_MOTION_DDOT": 0
      }
    },
    "start": "2026-12-15T09:16:00Z",
    "end": "2026-12-15T09:17:00Z",
    "step_seconds": 60
  }'
```
