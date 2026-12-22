# Аполлон-11 (Saturn V)

Курсовой проект по дисциплине «Введение в авиационную и ракетно-космическую технику». Цель проекта: смоделировать полный полёт ракеты-носителя Saturn V с выводом на орбиту Кербина (около 100×100 км) в Kerbal Space Program с управлением через kRPC v0.7.0. Исторический прототип миссии: «Аполлон-11».

Для анализа полёта подготовлены расчётная модель и скрипты телеметрии (`autopilot_saturn_v.py`, `log_telemetry.py`, расчёты и построение графиков в Python/NumPy). Зарегистрированные данные полёта (`data/screenrecord_final.csv`) и ключевые этапы миссии (`media/01_liftoff.png` – `media/05_orbit.png`) сопоставлены с расчётным профилем полёта.

## Структура проекта
- `data/` — телеметрия KSP (`screenrecord_final.csv`) и расчётные данные.
- `python/` — автопилот (`autopilot_saturn_v.py`), логгер (`log_telemetry.py`) и скрипты анализа/графиков.
- `media/` — скриншоты этапов полёта (`01_liftoff.png` – `05_orbit.png`).
- `report/` — отчёт и презентация.
- `requirements.txt` — зависимости Python.

## Видеозапись
[Запись полёта (Google Диск)](https://drive.google.com/file/d/1ALQspL6mDlXA4MGMB3C9KMzlyn0G28sw/view?usp=sharing)
