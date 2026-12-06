#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
M3U Ultra Repair & Rebuilder
Однострочный M3U -> два полноценных M3U-файла.

Без проверки доступности потоков.
Без дедупликации.
Без удаления альтернативных источников.
"""

from pathlib import Path
import re
import sys
import logging


# ============================================================
# НАСТРОЙКИ
# ============================================================

OUTPUT_DIR = Path("Main/Work/Output")
LOG_DIR = Path("Main/Work/Logs")

PART_1_NAME = "repus_part_1.m3u"
PART_2_NAME = "repus_part_2.m3u"

# Максимально равномерное деление по количеству каналов.
# Записи никогда не разделяются между файлами.


# ============================================================
# ИСХОДНЫЙ ПЛЕЙЛИСТ
# ============================================================

RAW_M3U = r"""
ВСТАВЬ СЮДА ВЕСЬ ПРЕДОСТАВЛЕННЫЙ ОДНОСТРОЧНЫЙ M3U
"""


# ============================================================
# LOGGING
# ============================================================

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(
            LOG_DIR / "rebuild.log",
            encoding="utf-8"
        ),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger("M3U_REBUILDER")


# ============================================================
# НОРМАЛИЗАЦИЯ ИСХОДНОГО ТЕКСТА
# ============================================================

def normalize_source(text: str) -> str:
    text = text.replace("\ufeff", "")
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # Убираем внешние пробелы, но не удаляем содержимое записей.
    return text.strip()


# ============================================================
# ИЗВЛЕЧЕНИЕ ЗАПИСЕЙ ИЗ ОДНОЙ СТРОКИ
# ============================================================

def split_records(source: str):
    """
    Разделяет однострочный плейлист по #EXTINF.

    Все записи сохраняются в исходном порядке.
    Дубликаты и альтернативные URL не удаляются.
    """

    source = normalize_source(source)

    positions = [
        match.start()
        for match in re.finditer(r"#EXTINF\s*:", source)
    ]

    if not positions:
        raise ValueError("Не обнаружены записи #EXTINF")

    records = []

    for index, start in enumerate(positions):
        end = (
            positions[index + 1]
            if index + 1 < len(positions)
            else len(source)
        )

        record = source[start:end].strip()

        if record:
            records.append(record)

    return records


# ============================================================
# ИЗВЛЕЧЕНИЕ URL
# ============================================================

URL_PATTERN = re.compile(
    r"https?://[^\s<>\"']+",
    re.IGNORECASE
)


def extract_stream_url(record: str):
    """
    В записи могут присутствовать URL логотипа и URL потока.
    Используем последний HTTP(S)-адрес как адрес потока.
    """

    matches = list(URL_PATTERN.finditer(record))

    if not matches:
        return None, record

    match = matches[-1]

    url = match.group(0).strip()
    prefix = record[:match.start()].strip()

    return url, prefix


# ============================================================
# ИСПРАВЛЕНИЕ EXTINF
# ============================================================

def repair_extinf(prefix: str) -> str:
    """
    Исправляет некорректные значения длительности
    и повреждённые SVG data URI в tvg-logo.
    """

    prefix = re.sub(
        r"#EXTINF\s*:\s*-0(?=\s|$)",
        "#EXTINF:-1",
        prefix
    )

    # Удаляем некорректный SVG data URI в tvg-logo.
    # Остальные атрибуты и название канала сохраняются.
    prefix = re.sub(
        r'tvg-logo="data:image/svg\+xml,.*?(?=\s+group-title=)',
        'tvg-logo=""',
        prefix,
        flags=re.IGNORECASE
    )

    # Удаляем лишние пробелы между частями записи.
    prefix = re.sub(r"[ \t]+", " ", prefix)

    return prefix.strip()


# ============================================================
# ОБРАБОТКА ОДНОЙ ЗАПИСИ
# ============================================================

def rebuild_record(record: str):
    """
    Формирует полноценную многострочную запись M3U.
    """

    url, prefix = extract_stream_url(record)

    if not url:
        logger.warning(
            "Пропущена запись без URL потока: %s",
            record[:120]
        )
        return None

    prefix = repair_extinf(prefix)

    if not prefix.startswith("#EXTINF:"):
        logger.warning("Некорректная запись EXTINF")
        return None

    # Извлекаем VLC-опции, если они присутствуют.
    options = re.findall(
        r"#EXTVLCOPT:[^\n#]*",
        prefix,
        flags=re.IGNORECASE
    )

    # Убираем опции из строки EXTINF.
    extinf = re.sub(
        r"#EXTVLCOPT:[^\n#]*",
        "",
        prefix,
        flags=re.IGNORECASE
    ).strip()

    # Защита от пустого названия.
    if "," not in extinf:
        extinf += ",Unknown channel"

    result = [extinf]

    for option in options:
        option = option.strip()
        if option:
            result.append(option)

    result.append(url)

    return "\n".join(result)


# ============================================================
# ПЕРЕСБОРКА ВСЕГО ПЛЕЙЛИСТА
# ============================================================

def rebuild_playlist(source: str):
    raw_records = split_records(source)

    logger.info(
        "Обнаружено исходных записей: %d",
        len(raw_records)
    )

    rebuilt = []

    for number, record in enumerate(raw_records, start=1):
        try:
            result = rebuild_record(record)

            if result:
                rebuilt.append(result)

        except Exception as error:
            logger.error(
                "Ошибка записи %d: %s",
                number,
                error
            )

    if not rebuilt:
        raise RuntimeError("Не удалось восстановить ни одной записи")

    logger.info(
        "Успешно пересобрано записей: %d",
        len(rebuilt)
    )

    return rebuilt


# ============================================================
# СОЗДАНИЕ ДВУХ ПОЛНОЦЕННЫХ M3U
# ============================================================

def save_two_parts(records):
    total = len(records)

    split_index = (total + 1) // 2

    part_1 = records[:split_index]
    part_2 = records[split_index:]

    output_1 = OUTPUT_DIR / PART_1_NAME
    output_2 = OUTPUT_DIR / PART_2_NAME

    def write_playlist(path: Path, channels):
        content = "#EXTM3U\n\n"

        content += "\n\n".join(channels)

        content += "\n"

        path.write_text(
            content,
            encoding="utf-8",
            newline="\n"
        )

        logger.info(
            "Создан файл: %s | записей: %d | размер: %d байт",
            path,
            len(channels),
            path.stat().st_size
        )

    write_playlist(output_1, part_1)
    write_playlist(output_2, part_2)

    return output_1, output_2


# ============================================================
# MAIN
# ============================================================

def main():
    logger.info("=" * 60)
    logger.info("M3U ULTRA REPAIR & REBUILDER")
    logger.info("=" * 60)

    if not RAW_M3U.strip():
        raise RuntimeError("RAW_M3U пуст. Вставь исходный плейлист.")

    records = rebuild_playlist(RAW_M3U)

    file_1, file_2 = save_two_parts(records)

    logger.info("=" * 60)
    logger.info("ПЕРЕСБОРКА ЗАВЕРШЕНА")
    logger.info("Всего каналов: %d", len(records))
    logger.info("PART 1: %s", file_1)
    logger.info("PART 2: %s", file_2)
    logger.info("Дедупликация: ОТКЛЮЧЕНА")
    logger.info("Проверка потоков: НЕ ВЫПОЛНЯЛАСЬ")
    logger.info("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        logger.exception("Критическая ошибка: %s", error)
        sys.exit(1)