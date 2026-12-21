# Speech Diarization – софтверски систем

Upload на аудио/видео (FLAC, MP3, WAV, MP4) → подготовка на аудио → diarization (PyAnnote)
→ speech-to-text (vezilka-ai модели) → препознавање говорници низ видеа (TitaNet) → резиме (LiteLLM).

## Стартување (Windows, PyCharm Terminal)

| # | Команда | Што прави |
|---|---|---|
| 1 | `copy .env.example .env` | Креира .env со поставки |
| 2 | `pip install -r requirements.txt` | Ги инсталира пакетите |
| 3 | `docker compose up -d` | Стартува PostgreSQL, Redis, MinIO |
| 4 | `uvicorn backend.app.main:app --reload` | Стартува backend на http://localhost:8000 |
| 5 | (нов терминал) `streamlit run frontend/app.py` | Стартува frontend на http://localhost:8501 |

## Проверки

| Адреса | Што треба да се види |
|---|---|
| http://localhost:8000/health | `{"status": "ok", ...}` |
| http://localhost:8000/docs | Swagger документација |
| http://localhost:9001 | MinIO конзола (minioadmin / minioadmin123) |
| http://localhost:8501 | Streamlit: „Backend работи“ |

## Структура

```
backend/app/
  main.py        FastAPI старт
  config.py      поставки од .env
  api/           рути (auth, upload, jobs, speakers)
  auth/          JWT
  db/            модели и конекција
  storage/       MinIO (S3)
  services/      пајплајн: audio, diarization, stt, merge, embeddings, matching, llm
frontend/app.py  Streamlit
notebooks/       Kaggle тестови
data/samples/    тест снимки (не одат во git)
```
