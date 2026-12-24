"""Private first-run profile. Run with Python 3 and PyYAML."""
import json
import os
from pathlib import Path
import sys
import tempfile
from datetime import date

import yaml

ROOT = Path(__file__).resolve().parents[1] / "data"
FIRST = "Для кого будем планировать питание?"


def save(path, data):
    text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
    if yaml.safe_load(text) != data:
        raise ValueError("Ошибка проверки YAML")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w",
                                     encoding="utf-8") as file:
        file.write(text)
    tmp = Path(file.name)
    try:
        os.replace(tmp, path)
        if yaml.safe_load(path.read_text(encoding="utf-8")) != data:
            raise ValueError("Не удалось проверить сохранение")
    finally:
        tmp.unlink(missing_ok=True)


def merge(target, patch):
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            merge(target[key], value)
        else:
            target[key] = value


def run(root, command="start", request=None):
    if command not in ("start", "answer", "finish", "update", "purchased"):
        raise ValueError("start, answer, finish, update, purchased")
    path = root / "family.yaml"
    if not path.exists():
        if command != "start" or path.is_symlink():
            raise ValueError("Нет профиля")
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        (root / "plans").mkdir(mode=0o700, exist_ok=True)
        data = dict(profile_date=date.today().isoformat(), members={}, preferences={},
                    meal_planning={"shared_menu": None}, shopping={}, kitchen={},
                    portion_planning={}, planning_checks={}, family_dishes={},
                    interview={"stage": "intro", "status": "active", "revision": 0, "next": FIRST})
        save(path, data)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("members"), dict):
        raise ValueError("Проверьте family.yaml. Файл сохранён без изменений.")
    if "interview" not in data:
        if not data["members"] or command not in ("start", "update", "purchased"):
            raise ValueError("Проверьте существующий профиль")
        if command == "start":
            return {"status": "existing", "stage": "ongoing", "revision": 0}
        data["interview"] = {"status": "existing", "stage": "ongoing",
                             "revision": 0, "next": None}
    state = data["interview"]
    state.setdefault("stage", "intro" if state["status"] == "active" else "ongoing")
    if command == "start":
        return state
    if request["revision"] != state["revision"]:
        raise ValueError("Перечитайте актуальный профиль")
    if (command in ("answer", "finish")) != (state["stage"] == "intro"):
        raise ValueError("Команда не соответствует этапу")
    changes = request["changes"]
    if not isinstance(changes, dict) or "interview" in changes:
        raise ValueError("Некорректные изменения")
    merge(data, changes)
    if command == "finish":
        people = data["meal_planning"]["shared_menu"]
        if not isinstance(people, list) or not people or not all(
                k in data["members"] for k in people):
            raise ValueError("Уточните участников общего меню")
        state.update(status="complete", stage="first_shop", next=None)
    elif command in ("update", "purchased"):
        if command == "purchased":
            if request.get("confirmed") is not True:
                raise ValueError("Покупка не подтверждена")
            state.update(stage="ongoing", next=None)
        elif "next" in request:
            question = request["next"]
            if question is not None and (not isinstance(question, str) or not question.strip()):
                raise ValueError("Проверьте следующий вопрос")
            state["next"] = question
    else:
        if not isinstance(request["next"], str) or not request["next"].strip():
            raise ValueError("Укажите следующий вопрос")
        state["next"] = request["next"]
    state["revision"] += 1
    save(path, data)
    return state


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "start"
    payload = None if action == "start" else json.load(sys.stdin)
    print(json.dumps(run(ROOT, action, payload), ensure_ascii=False))
