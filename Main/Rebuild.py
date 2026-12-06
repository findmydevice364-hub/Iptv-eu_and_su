
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
M3U ULTRA REPAIR & REBUILDER v2.0
=================================

НАЗНАЧЕНИЕ:
Восстановление повреждённых IPTV M3U/M3U8 плейлистов.

ВОЗМОЖНОСТИ:
1. Обработка однострочных M3U.
2. Разделение склеенных записей.
3. Восстановление структуры EXTINF.
4. Обработка повреждённых кавычек атрибутов.
5. Сохранение tvg-id, tvg-name, tvg-logo.
6. Сохранение group-title и остальных атрибутов.
7. Сохранение EXTVLCOPT, KODIPROP, EXTGRP.
8. Сохранение HLS, DASH и обычных HTTP-ссылок.
9. Сохранение всех альтернативных потоков.
10. ОТСУТСТВИЕ ДЕДУПЛИКАЦИИ.
11. Отчёт о восстановлении.

ВАЖНО:
- Никакие URL не проверяются.
- Никакие URL не удаляются.
- Одинаковые URL сохраняются.
- Альтернативные потоки сохраняются.
- Порядок записей сохраняется насколько возможно.

Запуск:
python m3u_ultra_repair.py repus.m3u

С указанием выходного файла:
python m3u_ultra_repair.py repus.m3u result.m3u
"""

import os
import re
import sys
import csv
import html
import argparse

from collections import Counter


VERSION = "2.0"

URL_PATTERN = re.compile(
    r'https?://[^\s<>"\']+',
    re.IGNORECASE
)

ATTRIBUTE_NAMES = [
    "tvg-id",
    "tvg-name",
    "tvg-logo",
    "tvg-chno",
    "tvg-language",
    "tvg-country",
    "tvg-url",
    "group-title",
    "radio",
    "catchup",
    "catchup-source",
    "catchup-days",
    "timeshift",
    "tvg-shift",
]

KNOWN_DIRECTIVES = (
    "#EXTM3U",
    "#EXTINF:",
    "#EXTVLCOPT:",
    "#EXTGRP:",
    "#EXTHTTP:",
    "#KODIPROP:",
    "#EXT-X-",
    "#EXT-X-STREAM-INF:",
    "#EXT-X-MEDIA:",
)


# ============================================================
# ЧТЕНИЕ ФАЙЛА
# ============================================================

def read_input(path):

    encodings = [
        "utf-8-sig",
        "utf-8",
        "cp1251",
        "latin-1",
    ]

    for encoding in encodings:

        try:
            with open(
                path,
                "r",
                encoding=encoding
            ) as file:

                return file.read(), encoding

        except UnicodeDecodeError:
            continue

    raise RuntimeError(
        "Не удалось определить кодировку файла"
    )


# ============================================================
# НОРМАЛИЗАЦИЯ ТЕКСТА
# ============================================================

def normalize_text(text):

    text = text.replace("\ufeff", "")
    text = text.replace("\x00", "")

    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # Декодируем HTML-сущности.
    text = html.unescape(text)

    # Убираем управляющие символы.
    text = "".join(
        char
        for char in text
        if char in "\n\t" or ord(char) >= 32
    )

    return text


# ============================================================
# РАЗДЕЛЕНИЕ СКЛЕЕННЫХ ДИРЕКТИВ
# ============================================================

def split_concatenated_text(text):

    # Разделяем основные M3U-директивы,
    # если они склеены с предыдущим содержимым.

    tags = [
        "#EXTM3U",
        "#EXTINF:",
        "#EXTVLCOPT:",
        "#EXTGRP:",
        "#EXTHTTP:",
        "#KODIPROP:",
    ]

    for tag in tags:

        pattern = (
            r'(?<!\n)'
            + re.escape(tag)
        )

        text = re.sub(
            pattern,
            "\n" + tag,
            text,
            flags=re.IGNORECASE
        )

    # Отделяем URL от следующей директивы.
    # Параметры URL сохраняются.

    text = re.sub(
        r'(https?://[^\s]+?)'
        r'(?=#(?:EXTINF|EXTVLCOPT|EXTGRP|EXTHTTP|KODIPROP))',
        r'\1\n',
        text,
        flags=re.IGNORECASE
    )

    return text


# ============================================================
# ИСПРАВЛЕНИЕ АТРИБУТОВ
# ============================================================

def repair_attributes(line):

    result = line

    # Нормализуем пробелы вокруг знака равенства.
    result = re.sub(
        r'\s*=\s*',
        '=',
        result
    )

    # Обрабатываем известные атрибуты.
    for attribute in ATTRIBUTE_NAMES:

        pattern = re.compile(
            rf'({re.escape(attribute)}=)'
            rf'(?:"([^"]*)"|([^\s,]+))',
            re.IGNORECASE
        )

        def replace_attribute(match):

            name = match.group(1)

            value = (
                match.group(2)
                if match.group(2) is not None
                else match.group(3)
            )

            value = value.strip()

            # Экранируем кавычки внутри значения.
            value = value.replace('"', "%22")

            return name + '"' + value + '"'

        result = pattern.sub(
            replace_attribute,
            result
        )

    return result.strip()


# ============================================================
# ИСПРАВЛЕНИЕ EXTINF
# ============================================================

def fix_extinf(line):

    if not line:

        return (
            "#EXTINF:-1,"
            "Unknown channel"
        )

    line = repair_attributes(line)

    if not line.upper().startswith("#EXTINF:"):

        line = (
            "#EXTINF:-1,"
            + line
        )

    # Проверяем длительность.
    if not re.match(
        r'#EXTINF:\s*-?\d+',
        line,
        re.IGNORECASE
    ):

        line = re.sub(
            r'#EXTINF:',
            '#EXTINF:-1,',
            line,
            count=1,
            flags=re.IGNORECASE
        )

    # Проверяем наличие имени.
    if "," not in line:

        line += ",Unknown channel"

    return line


# ============================================================
# ПОЛУЧЕНИЕ URL
# ============================================================

def clean_url(url):

    url = url.strip()

    # Убираем только завершающую пунктуацию.
    # Параметры запроса не изменяются.

    while url and url[-1] in ",;":

        url = url[:-1]

    return url


def extract_url(line):

    match = URL_PATTERN.search(line)

    if not match:
        return None

    return clean_url(
        match.group(0)
    )


# ============================================================
# НАЗВАНИЕ КАНАЛА
# ============================================================

def get_channel_name(extinf):

    if not extinf:
        return "Unknown"

    if "," in extinf:

        return extinf.rsplit(
            ",",
            1
        )[-1].strip()

    return "Unknown"


# ============================================================
# РАЗБОР M3U
# ============================================================

def parse_playlist(text):

    lines = text.split("\n")

    entries = []

    global_directives = []

    orphan_lines = []

    current = {
        "extinf": None,
        "directives": [],
        "url": None,
        "extra": [],
    }

    def save_current():

        nonlocal current

        if (
            current["extinf"]
            or current["url"]
        ):

            entries.append(
                current.copy()
            )

        current = {
            "extinf": None,
            "directives": [],
            "url": None,
            "extra": [],
        }

    for raw_line in lines:

        line = raw_line.strip()

        if not line:
            continue

        # Заголовок плейлиста.
        if line.upper() == "#EXTM3U":

            if (
                not entries
                and not current["extinf"]
            ):

                global_directives.append(
                    "#EXTM3U"
                )

            continue

        # Новая запись канала.
        if line.upper().startswith("#EXTINF:"):

            # Сохраняем предыдущую запись.
            save_current()

            current["extinf"] = fix_extinf(
                line
            )

            continue

        # Другие директивы.
        if line.startswith("#"):

            if (
                current["extinf"]
                or current["url"]
            ):

                current["directives"].append(
                    line
                )

            else:

                global_directives.append(
                    line
                )

            continue

        # URL потока.
        url = extract_url(line)

        if url:

            if current["url"]:

                # Не выбрасываем предыдущую ссылку.
                # Создаём отдельную запись для неё.
                entries.append(
                    current.copy()
                )

                current = {
                    "extinf": current["extinf"],
                    "directives": [],
                    "url": None,
                    "extra": [],
                }

            current["url"] = url

            save_current()

        else:

            orphan_lines.append(line)

    save_current()

    return (
        entries,
        global_directives,
        orphan_lines
    )


# ============================================================
# ВОССТАНОВЛЕНИЕ ПЛЕЙЛИСТА
# ============================================================

def rebuild_playlist(
    entries,
    global_directives,
    orphan_lines
):

    output = [
        "#EXTM3U"
    ]

    stats = Counter()

    report = []

    # Глобальные директивы.
    for directive in global_directives:

        if directive.upper() != "#EXTM3U":

            output.append(
                directive
            )

    # Сохраняем ВСЕ записи.
    # Дедупликация полностью отключена.

    for index, entry in enumerate(
        entries,
        start=1
    ):

        url = entry.get("url")

        extinf = fix_extinf(
            entry.get("extinf")
        )

        if not url:

            stats["missing_url"] += 1

            report.append({
                "index": index,
                "channel": get_channel_name(extinf),
                "url": "",
                "status": "MISSING_URL",
            })

            continue

        url = clean_url(url)

        # Каждая запись сохраняется независимо.
        output.append(extinf)

        for directive in entry.get(
            "directives",
            []
        ):

            output.append(
                directive.strip()
            )

        output.append(url)

        stats["kept"] += 1

        report.append({
            "index": index,
            "channel": get_channel_name(extinf),
            "url": url,
            "status": "PRESERVED_NOT_CHECKED",
        })

    stats["orphan_lines"] = len(
        orphan_lines
    )

    return (
        "\n".join(output) + "\n",
        stats,
        report
    )


# ============================================================
# СОХРАНЕНИЕ ОТЧЁТА
# ============================================================

def write_report(path, report):

    with open(
        path,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "index",
                "channel",
                "url",
                "status",
            ]
        )

        writer.writeheader()

        writer.writerows(report)


# ============================================================
# СОХРАНЕНИЕ НЕРАСПОЗНАННЫХ СТРОК
# ============================================================

def write_orphans(path, orphan_lines):

    if not orphan_lines:
        return

    with open(
        path,
        "w",
        encoding="utf-8-sig"
    ) as file:

        for line in orphan_lines:

            file.write(
                line + "\n"
            )


# ============================================================
# ОСНОВНАЯ ПРОГРАММА
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "M3U Ultra Repair & Rebuilder v2.0"
        )
    )

    parser.add_argument(
        "input",
        help="Исходный M3U файл"
    )

    parser.add_argument(
        "output",
        nargs="?",
        default=None,
        help="Выходной M3U файл"
    )

    args = parser.parse_args()

    input_path = args.input

    if not os.path.isfile(input_path):

        print(
            "ОШИБКА: файл не найден:",
            input_path
        )

        sys.exit(1)

    output_path = (
        args.output
        or (
            os.path.splitext(input_path)[0]
            + "_FIXED.m3u"
        )
    )

    print("=" * 60)

    print(
        "M3U ULTRA REPAIR & REBUILDER",
        VERSION
    )

    print("=" * 60)

    print("\nЧтение исходного файла...")

    raw_text, encoding = read_input(
        input_path
    )

    print(
        "Кодировка:",
        encoding
    )

    print(
        "Исходный размер:",
        len(raw_text),
        "символов"
    )

    print("\nНормализация текста...")

    text = normalize_text(
        raw_text
    )

    print(
        "Разделение склеенных директив..."
    )

    text = split_concatenated_text(
        text
    )

    print(
        "Разбор записей..."
    )

    (
        entries,
        global_directives,
        orphan_lines
    ) = parse_playlist(
        text
    )

    print(
        "Найдено записей:",
        len(entries)
    )

    print(
        "Восстановление структуры..."
    )

    (
        rebuilt,
        stats,
        report
    ) = rebuild_playlist(
        entries,
        global_directives,
        orphan_lines
    )

    # Сохраняем M3U.
    with open(
        output_path,
        "w",
        encoding="utf-8-sig",
        newline="\n"
    ) as file:

        file.write(
            rebuilt
        )

    # Сохраняем CSV-отчёт.
    report_path = (
        os.path.splitext(output_path)[0]
        + "_REPORT.csv"
    )

    write_report(
        report_path,
        report
    )

    # Сохраняем нераспознанные строки.
    orphan_path = (
        os.path.splitext(output_path)[0]
        + "_ORPHANS.txt"
    )

    write_orphans(
        orphan_path,
        orphan_lines
    )

    print("\n" + "=" * 60)

    print("РЕЗУЛЬТАТ ВОССТАНОВЛЕНИЯ")

    print("=" * 60)

    print(
        "Всего найдено записей:",
        len(entries)
    )

    print(
        "Сохранено потоков:",
        stats["kept"]
    )

    print(
        "Записей без URL:",
        stats["missing_url"]
    )

    print(
        "Нераспознанных строк:",
        stats["orphan_lines"]
    )

    print(
        "Удалено дублей: 0"
    )

    print(
        "Проверка URL: НЕ ВЫПОЛНЯЛАСЬ"
    )

    print("\nВыходные файлы:")

    print(
        "M3U:",
        output_path
    )

    print(
        "Отчёт:",
        report_path
    )

    if orphan_lines:

        print(
            "Нераспознанные строки:",
            orphan_path
        )

    print("\nГотово!")

    print(
        "Все обнаруженные URL сохранены."
    )

    print(
        "Дедупликация отключена."
    )


if __name__ == "__main__":

    main()
