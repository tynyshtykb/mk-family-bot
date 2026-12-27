"""Attach the restaurant's own product image to a menu suggestion."""
import json
import re
from pathlib import Path

from recommend import is_kk, query

PHOTOS = json.loads(Path(__file__).with_name("photos.json").read_text(encoding="utf8"))
SITE = "https://aktobefood.kz/"
PHOTO = re.compile(r"(?:покажи(?:те)? |пришли(?:те)? |можно |жибер(?:ши)? )?(?:фото(?:графи[яю])?|картинк[ау]|сурет(?:ин|и)?)(?:\s*№?\s*(\d{1,2}))?(?: бар ма| жиберши| корсетши)?[?.! ]*")


def lookup(row):
    photo = PHOTOS.get(row["id"])
    if photo and photo["name"] == row["name"] and photo["restaurant"] == row["restaurant"]:
        return photo["url"]


def respond(text, state, rows):
    """Read-only actions must not change the cart or advance checkout."""
    t = query(text)
    match = PHOTO.fullmatch(t)
    link = re.fullmatch(r"(?:дай(?:те)? |открой |покажи )?(?:сайт|ссылка|ссылку|ссылка на меню|полное меню|сайт ресторана|сайтка силтеме|толык мазир|силтеме)[?.! ]*", t)
    if not match and not link:
        return
    kk = is_kk(text, state.get("kk", False))
    items = state.get("items", [])
    result = dict(items=items, choices=[], generated=False, menu_url=SITE, kk=kk)
    if items:
        result["menu_url"] = rows[items[0][0]]["source_url"]
    if link:
        result["reply"] = "Толық мәзірді мына жерден көре аласыз." if kk else "Здесь можно посмотреть полное меню."
        return result
    index = int(match[1] or 1) - 1
    if not items:
        result["reply"] = "Қай тағамның суретін көргіңіз келеді?" if kk else "Какое блюдо показать? Напишите название."
        return result
    if not 0 <= index < len(items):
        result["reply"] = (f"Тағам нөмірін таңдаңыз (1–{len(items)})." if kk
                           else f"Укажите номер блюда от 1 до {len(items)}.")
        return result
    row = rows[items[index][0]]
    result["reply"] = row["restaurant"] + " · " + row["name"]
    url = lookup(row)
    if url:
        result.update(photo=url, photo_name=row["name"])
    else:
        result["reply"] += "\n" + ("Бұл тағамның суреті табылмады." if kk else "Фото этого блюда в меню не нашлось.")
    return result


def attach(text, state, result, rows):
    items = result.get("items", [])
    kk = state.get("kk", False)
    result["kk"] = kk
    if query(text).strip(" !?.") in ("меню", "мазыр", "мазир", "не бар", "что есть"):
        result["menu_url"] = SITE
    if not items or result.get("order") or result.get("handoff"):
        return
    direct = re.fullmatch(r"(?:заказать|тапсырыс беру|алу)?\s*mk\d{3}(?:\s*[×xх*]\s*\d{1,2})?", query(text))
    offer = state.get("stage") == "offer" and "\n• " in result["reply"]
    if not (direct or offer or ("\n• " in result["reply"] and state.get("stage") in ("zone", "mode", "time", "extra"))):
        return
    row = next((rows[key] for key, _ in items if lookup(rows[key])), rows[items[0][0]])
    photo = lookup(row)
    if photo:
        result.update(photo=photo, photo_name=row["name"])
    if not photo or state.get("linked_menu") != row["restaurant"]:
        result["menu_url"] = row["source_url"]
        state["linked_menu"] = row["restaurant"]
    if len(items) > 1 and offer:
        for index, (key, _) in enumerate(items, 1):
            if key != row["id"] and lookup(rows[key]):
                result["choices"].append(("Сурет " if kk else "Фото ") + str(index))
                break

