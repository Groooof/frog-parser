import argparse
import contextlib
import importlib
import json
import logging
import os
from datetime import datetime


def setup_logging(enable_stdout: bool, log_dir: str = "logs", max_files: int = 5) -> None:
    # 1. Создаем папку, если её нет
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)

    # 2. Очистка старых файлов (оставляем только N последних по дате изменения)
    files = [os.path.join(log_dir, f) for f in os.listdir(log_dir) if f.endswith(".log")]
    if len(files) >= max_files:
        # Сортируем файлы по времени изменения (от старых к новым)
        files.sort(key=os.path.getmtime)
        # Удаляем лишние, чтобы осталось (max_files - 1), так как сейчас создадим новый
        files_to_delete = files[: len(files) - max_files + 1]
        for f in files_to_delete:
            with contextlib.suppress(OSError):
                os.remove(f)

    # 3. Формируем имя для нового файла
    current_time = datetime.now().strftime("%Y-%m-%d_%H:%M:%S")
    log_filename = os.path.join(log_dir, f"log_{current_time}.log")

    # 4. Настройка логирования
    handlers: list[logging.Handler] = [logging.FileHandler(log_filename, encoding="utf-8")]
    if enable_stdout:
        handlers.append(logging.StreamHandler())

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=handlers,
    )


def main():
    argparser = argparse.ArgumentParser(description="Управление скриптом через CLI")
    argparser.add_argument("site", help="Сайт для парсинга (например, wlw)", choices=["wlw"])
    argparser.add_argument("--id", help="Идентификатор объекта (если не указан, парсим и возвращаем список)")
    argparser.add_argument("--stdout-logs", action="store_true", help="Включить отображение логов")
    argparser.add_argument("--result-indent", action="store_true", help="Вывод результата с отступом")
    args = argparser.parse_args()

    setup_logging(args.stdout_logs, max_files=2)
    parser = importlib.import_module(f"src.{args.site}.parser")
    data = parser.get_one(args.id) if args.id else parser.get_all()
    indent = 2 if args.result_indent else None
    data_json = json.dumps(data, ensure_ascii=False, indent=indent)
    print(data_json)


if __name__ == "__main__":
    main()
