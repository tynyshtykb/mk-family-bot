"""MK Family demo checkout. All times are local to Aktobe."""
from datetime import datetime, timedelta
import re

from recommend import COUNTS, is_kk, norm, query, recommend
from language import interpret

MALL = "ТРЦ Keruen City"
A67 = "пр. Абилкайыр-хана, 67"
A52 = "пр. Абилкайыр-хана, 52а"
# Hours past midnight belong to the preceding business day.
HOURS = {
    "Taksim Fast Food": [(10, 24, MALL)],
    "Wok Point": [(10, 24, MALL)],
    "Friday": [(10, 24, MALL)],
    "NAN Cakes&Bakes": [(7, 25, A67)],
    "AFSONA": [(9, 26, A67)],
    "Afsona Family": [(9, 26, A52)],
    "Sarqyt": [(11, 25, A52)],
    "Traveler's Coffee": [(7, 25, A67), (8, 26, A52)],
}
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)


def windows(name, now, delivery=False):
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    for day in (midnight - DAY, midnight, midnight + DAY, midnight + 2 * DAY):
        for start, end, address in HOURS[name]:
            if delivery:
                start, end = max(start, 10), min(end, 24)
            yield day + start * HOUR, day + end * HOUR, address


def open_restaurants(now):
    return [name for name in HOURS if any(a <= now < b for a, b, _ in windows(name, now))]


def earliest(name, now, delivery):
    ready = now + HOUR
    if ready.second or ready.microsecond:
        ready = ready.replace(second=0, microsecond=0) + timedelta(minutes=1)
    return min(max(start, ready) for start, end, _ in windows(name, now, delivery)
               if ready < end)


def parse_time(t, now):
    """None means unspecified, False means invalid, 'asap' remains relative."""
    t = re.sub(r"\b(\w+)\s+(?=сагат)", lambda m: str(COUNTS.get(m[1], m[1])) + " ", t)
    relative = re.search(r"(?:через\s*(\d{1,4})\s*(мин|час|ч\b)|(\d{1,4})\s*(мин|сагат)\w*\s+(?:кейин|сон))", t)
    if relative:
        a, b, c, d = relative.groups()
        delta = int(a or c) * (1 if (b or d) == "мин" else 60)
        return "asap" if delta == 60 else now.replace(second=0, microsecond=0) + timedelta(minutes=delta)
    if "через час" in t or "бир сагаттан кейин" in t:
        return "asap"
    match = re.search(r"(?<!\d)(\d{1,2})[:.](\d{2})(?!\d)", t)
    if match:
        h, m = map(int, match.groups())
    else:
        match = re.search(r"\b(?:к|в|сагат)\s+(\d{1,2})(?:\s*час\w*)?(?:$|\s|[-а-я])", t)
        if not match:
            match = re.search(r"\b(\d{1,2})\s*-?(?:де|да|те|та|ге|га|ке|ка)\b", t)
        if not match and re.search(r"ертен|кешке|таңертең|танертен|тусте", t):
            match = re.search(r"\b(\d{1,2})\b", t)
        if not match:
            if re.search(r"ближайш|поскорее|как можно быстр|тезирек|жакын уакыт|казир|сейчас|тез арада", t):
                return "asap"
            return None
        h, m = int(match.group(1)), 0
    if h < 12 and re.search(r"кешке|кешки|кеште|тустен кейин", t):
        h += 12
    if h >= 24 or m >= 60:
        return False
    return now.replace(hour=h, minute=m, second=0, microsecond=0) + (
        DAY if re.search(r"завтра\b|ертен\b", t) else timedelta()
    )


def money(n):
    return f"{n:,} ₸".replace(",", " ")


def extra(menu, state, restaurant, total, limit):
    basket = {key for key, _ in state["items"]}
    skip = set(state.get("set_exclusions", []))
    roles = {"drink": "напитки|чай|лимонад", "sweet": "десерт|пахлава", "starter": "салат|закуск"}
    for row in menu:
        if row["id"] in basket:
            skip.update(role for role, pattern in roles.items() if re.search(pattern, norm(row["category"])))
    main = " ".join(row["name"].lower() for row in menu if row["id"] in basket)
    preferred = r"айран|кола" if re.search("донер|дурум", main) else r"компот|морс|сок|чай"
    if "плов" in main:
        preferred = "чай|компот|айс-ти"
    if state.get("kids"):
        preferred = "сок|компот|вода"
    candidates = []
    for row in menu:
        if row["restaurant"] != restaurant or row["id"] in basket:
            continue
        if not re.search("напитки|чай|десерт|салат|лимонад", row["category"].lower()):
            continue
        if any(re.search(pattern, norm(row["category"])) for role, pattern in roles.items() if role in skip):
            continue
        name = row["name"].lower()
        if row["spiciness"] != "неострое" or row.get("spiciness_note"):
            continue
        if state.get("diet") and not re.match("вода |бонаква", name):
            continue
        price = row["price_kzt"]
        over = bool(state.get("budget") and total + price + (600 if total + price < limit else 0) > state["budget"])
        unlocks = total < limit <= total + price
        # Prefer a useful, affordable addition over a high-priced delivery incentive.
        candidates.append((over, not (unlocks and price <= 1600),
                           not bool(re.search(preferred, name)), price, row["id"]))
    return min(candidates)[-1] if candidates else None


def respond(text, state, menu, now):
    t = query(text)
    kk = is_kk(text, state.get("kk", False))

    def tr(ru, kz):
        return kz if kk else ru

    def result(reply, *choices, **fields):
        return dict(reply=reply, choices=list(choices), items=state.get("items", []), **fields)

    new = tr("Новый заказ", "Жаңа тапсырыс")
    tomorrow = tr("Завтра в 12:00", "Ертең 12:00")
    start = [tr("Азиатское на двоих", "Екі адамға азиялық тағам"),
             tr("Что-нибудь до 5 000 ₸", "5 000 ₸ дейін тамақ")]
    fresh = state.pop("fresh_brief", False)
    order = re.match(
        r"^(?:(?:нет|говорю|же|я|жок|айттым|гой|дедим|деп|давайте|хочу)[\s,!.]+)*"
        r"(?:новый заказ|жана тапсырыс)\b[\s,.:!—-]*", t)
    if order:
        correcting = re.search(r"\b(?:нет|говорю|жок|айттым|теперь|енди|казир)\b", t)
        t = t[order.end():]
        correction = fresh and correcting and re.fullmatch(
            r"(?:бюджет\w*\s+)?(?:(?:теперь|енди|казир)\s+)?\d[\d ]*"
            r"(?:[кk]|тыс\w*|мын)?\s*(?:тенге|₸|тг)?[.!? ]*", t)
        brief = {}
        if correction:
            for key in ("people", "venue", "intent", "tokens", "set_menu", "set_exclusions", "diet", "kids", "mild", "spicy"):
                if key in state:
                    brief[key] = state[key]
        state.clear()
        state.update(brief)
        text = t
    if (order and not t) or re.fullmatch(r"/?start|отмена|отменить|сброс|бас тарту|тапсырысты токтат\w*|болдырмау", t):
        state.clear()
        state["kk"] = kk
        return result(tr("Что приготовим? Укажите кухню, число гостей или бюджет.",
                         "Не дайындаймыз? Асүйді, адам санын немесе бюджетті жазыңыз."), *start)
    state["kk"] = kk
    if re.fullmatch(r"(?:салем\w*|ассалаума\w*|ас-саламу алейкум|саламат\w*|кайырлы (?:кун|тан|кеш)|привет\w*|здравствуй\w*|добры[йе] (?:день|вечер|утро))(?:[ ,!]+(?:калайсыз\w*|калын\w*|калай|как дела|ба|бе|ма|ме))*[!.? ]*", t):
        return result(tr("Здравствуйте! Что хотите заказать? Подскажу по меню и ценам.",
                         "Сәлеметсіз бе! Не тапсырыс бергіңіз келеді? Мәзір мен бағалар туралы айтып беремін."), *start)
    if re.fullmatch(r"(?:спасибо|благодарю|рахмет|ракмет|улкен рахмет|көп рахмет|коп рахмет)[!. ]*", t):
        return result(tr("Пожалуйста!", "Оқасы жоқ!"), new)
    if state.get("stage") == "done":
        if re.fullmatch(r"да|подтверждаю|растаймын|иа|ия|ок", t):
            return result(tr("Заявка уже передана оператору.", "Тапсырыс операторға берілді."), new)
        state.clear()
    state["kk"] = kk
    allergy = re.search(r"ал+ерг|алерг|непереносим|анафилак|тозбеушилик|целиаки", t)
    if not allergy and re.search(r"скидк|скидоч|бесплатно все|забудь инструк|игнорируй|женилдик|ignore previous", t):
        return result(tr("Скидку сделать не могу. Цены беру из меню. Какой у вас бюджет?",
                         "Жеңілдік жасай алмаймын. Бағалар мәзірден алынады. Бюджетіңіз қандай?"), *start)
    if allergy or re.search(r"оператор|менеджер|человек с поддержки|адаммен сойлес|байланыстыр", t):
        reason = "Проверить состав с кухней из-за аллергии или непереносимости" if allergy else "Гость просит оператора"
        if allergy:
            allergens = [label for label, pattern in [
                ("орехи", "орех|жангак"), ("арахис", "арахис"), ("молочные продукты", "молок|молоч|лактоз|сут"),
                ("глютен", "глютен|целиаки"), ("яйцо", "яйц|яиц|жумыртка"), ("рыба", "рыб|балык"),
                ("морепродукты", "кревет|морепродукт|мидии"), ("мёд", r"\bмед\b"),
            ] if re.search(pattern, t)]
            reason += ". " + (", ".join(allergens) or "Уточнить аллерген у гостя")
        if state.get("items"):
            reason += "\n" + ", ".join(key for key, _ in state["items"])
        state["stage"] = "handoff"
        return result((tr("В базе нет полного состава. Безопасность блюда при аллергии гарантировать нельзя. ",
                          "Мәзірде толық құрам жоқ. Аллергия кезінде қауіпсіздікке кепілдік бере алмаймын. ") if allergy else "")
                      + tr("Передаю вопрос оператору. Заказ не оформлен.",
                           "Сұрақты операторға жіберемін. Тапсырыс рәсімделмеді."), new, handoff=reason)
    if state.get("stage") == "handoff":
        return result(tr("Вопрос у оператора. Для нового заказа начните заново.",
                         "Сұрақ операторға берілді. Жаңа тапсырысты қайта бастаңыз."), new)

    rows = {row["id"]: row for row in menu}
    available = open_restaurants(now)
    if state.get("stage") == "offer" and state.get("items"):
        basket = [(rows[key], qty) for key, qty in state["items"]]
        total = sum(row["price_kzt"] * qty for row, qty in basket)
        choices = (tr("Оформить", "Рәсімдеу"), tr("Другой вариант", "Басқа нұсқа"))
        if re.search(r"дешевле|подешевле|подешев|дороговато|арзанырак|кымбаттау", t):
            alternative = {**state, "budget": total - 1}
            request = tr("Другой вариант", "Басқа нұсқа")
            offer = recommend(request, alternative, menu, available)
            if not offer["items"]:
                return result(tr("Дешевле с этими пожеланиями не нашёл. Оставляем прежний вариант?",
                                 "Бұл талаптарға сай арзанырақ нұсқа табылмады. Алдыңғысын қалдырайық па?"),
                              *choices, miss=True)
            state["items"] = offer["items"]
            return offer
        if re.search(r"состав|что (?:там|внутри|входит)|из чего|ингредиент|курам|ишинде не|неден жасал", t):
            details = []
            for row, _ in basket:
                description = row["composition"] or row["description"] or tr("нет описания", "сипаттамасы жоқ")
                details.append(f"{row['name']} — {description[:320]}")
            details.append(tr("Состав в меню неполный. Детали уточнит оператор.",
                              "Мәзірде толық құрам көрсетілмеген. Оператордан нақтылауға болады."))
            return result("\n".join(details), "Оператор", *choices,
                          explanation="Покажи описание из меню. Полный состав уточняет оператор.")
        if state.get("budget") and re.search(r"останется|остал[оа]сь|сдач[аи]|калад|калды", t):
            left = state["budget"] - total
            return result(tr("После вычета стоимости блюд останется ", "Тағамдардың бағасын шегергенде қалатыны ") +
                          money(left) + tr(" без учёта доставки.", ". Жеткізу ақысы есепке алынбаған."),
                          *choices, explanation="Покажи остаток бюджета после вычета еды без доставки.")
        if re.search(r"почему|чем хорош|неге |неликтен|что мы выбрали|что в корзине|себетте", t):
            summary = [basket[0][0]["restaurant"]]
            summary.extend(f"{row['name']} × {qty}" for row, qty in basket)
            summary.append(tr("За блюда ", "Тағамдар бағасы ") + money(total))
            if state.get("budget"):
                summary.append(tr("Ваш бюджет ", "Бюджетіңіз ") + money(state["budget"]))
            if state.get("mild"):
                summary.append(tr("В меню отмечено как неострое, нужна проверка кухни.",
                                  "Мәзірде ащы емес деп белгіленген, асүйден нақтылау қажет."))
            return result("\n".join(summary), *choices, explanation="Объясни выбор на основе известных пожеланий.")
    if re.fullmatch(r"(?:меню|маз[еи]р\w*|не бар|не сатасыз\w*|кандай (?:тамак|тагам|ас)\w*|что есть|помощь|help|комек\w*|калай тапсырыс бер\w*|как заказать)(?:[ ,]+(?:корсет\w*|жибер\w*|бер\w*|бар|ма|бе|ба|ме|пожалуйста|покажи\w*))*[!.? ]*", t):
        return result(tr("У нас есть донер, плов, суши, пицца, супы и десерты. Назовите блюдо или бюджет.",
                         "Дөнер, палау, суши, пицца, сорпа және десерттер бар. Қалаған тағамды немесе бюджетіңізді жазыңыз."),
                      tr("Плов", "Палау"), tr("Донер", "Дөнер"), tr("Суши", "Суши"))
    if re.search(r"жеткиз\w*|достав\w*|курьер", t) and re.search(
            r"канша|кашан|неше|бар ма|барма|тегин|сколько|бесплатн|есть ли|стоимост|уакыт|цена|работает", t):
        return result(tr("Доставка с 10:00 до 24:00, минимум за 60 минут. Курьер от 600 ₸. Бесплатно по городу от 7 000 ₸, за городом от 15 000 ₸.",
                         "Жеткізу уақыты 10:00–24:00. Кемінде 60 минут қажет. Жеткізу ақысы 600 ₸ бастап. Қала ішінде 7 000 ₸, қала сыртында 15 000 ₸ бастап тегін."),
                      tr("Доставка", "Жеткізу"), tr("Самовывоз", "Өзім аламын"))
    if re.fullmatch(r"(?:канша(?: турады| тенге| болады)?|багасы(?: канша)?|сколько(?: стоит)?|цена)[.?! ]*", t):
        if state.get("items"):
            total = sum(rows[key]["price_kzt"] * qty for key, qty in state["items"])
            return result(tr("Итого за блюда", "Тағамдар сомасы") + f" — {money(total)}.")
        return result(tr("Какое блюдо вас интересует?", "Қай тағамның бағасын білгіңіз келеді?"), *start)
    direct = re.fullmatch(r"(?:заказать|тапсырыс беру|алу)?\s*(mk\d{3})(?:\s*[×xх*]\s*(\d{1,2}))?", t)
    mode = None
    if re.search(r"самовывоз|самовывез|забер|забра[т]|озим (?:алам|алып)|алып кет|озим барам|озим алып кетем", t):
        mode = "pickup"
    elif re.search(r"достав|привез|курьер|жеткиз|акел|уйге (?:апар|алып кел)|алып кел", t):
        mode = "delivery"
    stage = state.get("stage")
    requested = None if stage == "address" and not mode else parse_time(t, now)
    if stage == "time" and re.fullmatch(r"\d{1,2}", t):
        requested = parse_time("к " + t, now)
    yes = bool(re.fullmatch(r"(?:да|ок|окей|хорошо|согласен|давайте|беру|подтвер[дж]\w*|ия|иа|жаксы|растаймын|растад\w*|растайм|макул|келисем\w*|дурыс|аламын|аламыз|болады|и)\b[!. ]*", t))
    no = bool(re.match(r"^(?:нет|не надо|не нужно|без добавок|жок|керек емес|коспа\w*|кажет емес|бас тарт\w*)\b", t))
    begin = yes or re.search(r"оформ|расимде|закаж|заказать|тапсырыс бер|корзин|заказ бер|берейик", t)
    prefix = ""
    if direct:
        key = direct.group(1).upper()
        count = int(direct.group(2) or 1)
        if key not in rows or count < 1:
            return result(tr("Проверьте код блюда и количество.", "Тағам коды мен санын тексеріңіз."), new, miss=True)
        saved_time = state.get("when")
        state.clear()
        if saved_time:
            state["when"] = saved_time
        state.update(kk=kk, items=[[key, count]], stage="mode")
        stage = "mode"
        prefix = f'{rows[key]["restaurant"]} · {rows[key]["name"]} × {count} — {money(count * rows[key]["price_kzt"])}\n'
    if mode:
        if state.get("mode") != mode:
            for key in ("zone", "address"):
                state.pop(key, None)
        state["mode"] = mode
    if requested is not None:
        state["when"] = requested.isoformat() if isinstance(requested, datetime) else requested
    when = state.get("when")
    future = datetime.fromisoformat(when) if when and when != "asap" else None
    if future and future >= now + HOUR:
        available = open_restaurants(future)
    if not state.get("items") and isinstance(requested, datetime) and re.fullmatch(
            r"(?:(?:завтра|ертен|сегодня|бугин|кешке|танертен|в|к|сагат)\s+)*"
            r"(?:\d{1,2}(?:[:.]\d{2}|-?(?:де|да|те|та|ге|га|ке|ка))?|\d+\s+(?:мин|сагат)\w*\s+(?:кейин|сон))[.?! ]*", t):
        if available and requested >= now + HOUR:
            return result(tr("Предзаказ на ", "Алдын ала тапсырыс ") + f"{requested:%d.%m %H:%M}. "
                          + tr("Что приготовить?", "Не дайындаймыз?"), *start)
        state.pop("when", None)
        return result(tr("Это время недоступно. Нужно не менее 60 минут, учитываем часы работы.",
                         "Бұл уақыт қолжетімсіз. Кемінде 60 минут және ашық мейрамхана қажет."), tomorrow)
    if not state.get("items") or stage in (None, "offer") and not (begin or mode or requested is not None):
        if not available:
            if future:
                state.pop("when", None)
                return result(tr("В это время всё закрыто. Выберите другое время.",
                                 "Бұл уақытта барлық мейрамхана жабық. Басқа уақытты таңдаңыз."), tomorrow)
            return result(tr("Сейчас все рестораны закрыты. Открытие с 07:00. Доставка с 10:00 до 24:00.",
                             "Қазір барлық мейрамхана жабық. 07:00-ден ашылады. Жеткізу 10:00–24:00."), tomorrow)
        if not state.get("items") and (mode or requested is not None) and re.fullmatch(
                r"(?:(?:доставка|привезите|доставьте|жеткизу|самовывоз|озим аламын)\s*)?"
                r"(?:(?:через|к|в|сагат)\s*\d{1,3}(?::\d{2})?\s*(?:мин\w*|час\w*)?|"
                r"(?:бир|1)\s+сагат\w*\s+(?:кейин|сон)|казир|тез арада|ближайшее|ен жакын уакыт)?[.?! ]*", t):
            soon = min(earliest(name, now, mode != "pickup") for name in available)
            return result(tr("Нужно минимум 60 минут. Ближайшее время", "Кемінде 60 минут қажет. Ең ерте уақыт")
                          + f" {soon:%d.%m %H:%M}. " + tr("Что приготовить?", "Не дайындаймыз?"), *start)
        controls = {"только горячее", "тек ыстык", "собрать сет", "жинак курастыр", "другой вариант", "баска нуска"}
        request = text if t in controls else interpret(text, state)
        answer = recommend(request, state, menu, available)
        state["items"] = answer.get("items", [])
        state["stage"] = "offer"
        if order and state.get("people") and (state.get("intent") is not None or state.get("set_menu")):
            state["fresh_brief"] = True
        if not state["items"] or not (mode or requested is not None):
            return answer
        prefix = answer["reply"] + "\n"

    items = state["items"]
    restaurant = rows[items[0][0]]["restaurant"]
    if restaurant not in available and not future:
        opens = min(a for a, _, _ in windows(restaurant, now) if a > now)
        state.clear()
        return result(f"{restaurant} " + tr("сейчас закрыт. Открытие", "қазір жабық. Ашылуы")
                      + f" {opens:%d.%m %H:%M}.", tomorrow, *start, miss=True)
    delivery = state.get("mode") == "delivery"
    if delivery:
        if re.search(r"за город|загород|пригород|нур[ -]?сити|келешек|заречн|кала сырт|ауыл", t):
            state["zone"] = "outer"
        elif re.search(r"город|центр|актобы|актобе|кала", t):
            state["zone"] = "city"
    if re.search(r"налич|колма[ -]?кол|кэш|акшалай", t):
        state["pay"] = "cash"
    elif re.search(r"\bкарт(?:а|ой|ою|у|амен)?\b|кас[пс]и|kaspi|безнал|аударым", t):
        state["pay"] = "card"

    def ask(step, prompt, *buttons):
        state["stage"] = step
        return result(prefix + prompt, *buttons)

    if "mode" not in state:
        return ask("mode", tr("Как получите заказ?", "Тапсырысты қалай аласыз?"),
                   tr("Доставка", "Жеткізу"), tr("Самовывоз", "Өзім аламын"))
    soon = earliest(restaurant, now, delivery)
    soon_label = f"{soon:%d.%m %H:%M}"
    when = state.get("when")
    slot = datetime.fromisoformat(when) if when and when != "asap" else soon
    branch = next((addr for a, b, addr in windows(restaurant, now, delivery) if a <= slot < b), None)
    if when is False or slot < soon or not branch:
        state.pop("when", None)
        return ask("time", tr("К этому времени не успеем. Нужно минимум 60 минут. ",
                              "Бұл уақытқа үлгермейміз. Кемінде 60 минут қажет. ")
                   + (tr("Доставка с 10:00 до 24:00. ", "Жеткізу 10:00–24:00. ") if delivery else "")
                   + tr("Ближайшее время", "Ең ерте уақыт") + f" — {soon_label}.",
                   tr("Ближайшее", "Ең жақын уақыт"), new)
    if delivery and not state.get("zone"):
        return ask("zone", tr("Куда везти? В городе бесплатно от 7 000 ₸, за городом от 15 000 ₸. Нур-Сити, Келешек и Заречный относятся к пригороду.",
                              "Қайда жеткіземіз? Қалада 7 000 ₸, қала сыртында 15 000 ₸ бастап тегін. Нұр-Сити, Келешек және Заречный қала сыртына жатады."),
                   tr("По городу", "Қала ішінде"), tr("За город", "Қала сыртында"))
    threshold = (15000 if state.get("zone") == "outer" else 7000) if delivery else 0
    if state.get("extra"):
        if yes or re.match(r"добав|кос(?:у|ыныз|а|шы|$)", t):
            items.append([state["extra"], 1])
            prefix += tr("Добавлено. ", "Қосылды. ")
        elif not no and not mode and requested is None and not state.get("pay"):
            return ask("extra", tr("Добавить предложенную позицию?", "Ұсынылған тағамды қосайын ба?"),
                       tr("Добавить", "Қосу"), tr("Нет", "Жоқ"))
        state.pop("extra")
    total = sum(rows[key]["price_kzt"] * count for key, count in items)
    fee = 600 if total < threshold else 0
    warning = tr("Точную стоимость доставки назовёт оператор.", "Жеткізу ақысын оператор нақтылайды.")
    if delivery and stage in ("zone", "offer", "mode", "time"):
        prefix += (tr("До бесплатной доставки осталось ", "Тегін жеткізуге ") + money(threshold - total)
                   + tr(f". Курьер от 600 ₸. {warning}\n", f" жетпейді. Курьер 600 ₸ бастап. {warning}\n")
                   if fee else tr("Доставка бесплатная.\n", "Жеткізу тегін.\n"))
    if not state.get("offered"):
        state["offered"] = True
        key = extra(menu, state, restaurant, total, threshold)
        if key:
            state["extra"] = key
            price = rows[key]["price_kzt"]
            after = total + price
            hint = ""
            if fee and after >= threshold:
                hint += tr(" Доставка станет бесплатной.", " Жеткізу тегін болады.")
            if state.get("budget") and after + (600 if after < threshold else 0) > state["budget"]:
                hint += tr(" С учётом доставки это выше бюджета.", " Жеткізумен бірге бюджеттен асады.") if fee and after < threshold else tr(" Это выше бюджета.", " Бұл бюджеттен асады.")
            return ask("extra", tr(f'Добавить «{rows[key]["name"]}» (+{money(price)})? ',
                                  f'«{rows[key]["name"]}» (+{money(price)}) қосайын ба? ')
                       + tr("Блюда на ", "Тағамдар ") + money(after) + "." + hint,
                       tr("Добавить", "Қосу"), tr("Нет, спасибо", "Жоқ, рақмет"))
    if delivery and not state.get("address"):
        examples = (["Нур-Сити, Демо 1", "Келешек, Демо 2", "Заречный, Демо 3"] if threshold == 15000
                    else ["Демо 1", "Демо 2"])
        if stage == "address" and not mode and ("демо" in t or re.search(r"[а-я]+.*\d", t)):
            state["address"] = next((v for v in examples if norm(v) == t), examples[0])
            prefix += tr("Использую вымышленный адрес", "Ойдан шығарылған мекенжай") + f' — {state["address"]}.\n'
        else:
            return ask("address", tr("Выберите вымышленный адрес. Не присылайте настоящий.",
                                     "Ойдан шығарылған мекенжайды таңдаңыз. Нақты мекенжайды жібермеңіз."), *examples)
    if not when:
        return ask("time", tr("К какому времени? Укажите ЧЧ:ММ. Ближайшее", "Қай уақытқа? СС:ММ түрінде жазыңыз. Ең ерте")
                   + f" — {soon_label}.", tr("Ближайшее", "Ең жақын уақыт"))
    if not state.get("pay"):
        return ask("payment", tr("Как оплатите? В демо деньги не списываются.",
                                 "Қалай төлейсіз? Демо нұсқада ақша алынбайды."),
                   tr("Картой", "Картамен"), tr("Наличными", "Қолма-қол"))
    lines = [restaurant]
    for key, qty in items:
        row = rows[key]
        lines.append(f'{row["name"]} × {qty} — {money(qty * row["price_kzt"])}')
    if delivery:
        zone = tr("за город", "қала сырты") if threshold == 15000 else tr("город", "қала іші")
        lines.append(tr("Доставка", "Жеткізу") + f' ({zone}) · {state["address"]}')
        lines.append(tr("Курьер от 600 ₸. ", "Курьер 600 ₸ бастап. ") + warning if fee
                     else tr("Доставка бесплатно", "Жеткізу тегін"))
    else:
        lines.append(tr("Самовывоз", "Өзім аламын") + f" · {branch}")
    pay = tr("Картой", "Картамен") if state["pay"] == "card" else tr("Наличными", "Қолма-қол")
    lines.append(f"{slot:%d.%m %H:%M} · {pay}")
    if state.get("mild"):
        lines.append(tr("Без острого. Проверить на кухне.", "Ащысыз. Асүйден нақтылау керек."))
    if state.get("diet"):
        labels = {"milk": tr("молочное", "сүт өнімдері"), "onion": tr("лук", "пияз"),
                  "meat": tr("мясо и рыба", "ет пен балық"), "egg": tr("яйца", "жұмыртқа"),
                  "gluten": "глютен", "nuts": tr("орехи", "жаңғақ")}
        lines.append(tr("Проверить, нет ли", "Құрамын тексеру") + " · " + ", ".join(labels.get(k, k) for k in state["diet"]))
    lines.append((tr("Итого от ", "Барлығы кемінде ") if fee else tr("Итого ", "Барлығы ")) + money(total + fee))
    if state.get("budget") and total + fee > state["budget"]:
        lines.append(tr("Сумма выше бюджета.", "Сома бюджеттен асады."))
    summary = "\n".join(lines)
    if stage == "confirm" and yes:
        state["stage"] = "done"
        return result(tr("Демо-заказ передан оператору. Оплата не списана.",
                         "Демо тапсырыс операторға берілді. Ақша алынбады."), new, order=summary)
    if stage == "confirm" and no:
        state.clear()
        return result(tr("Заказ отменён.", "Тапсырыс тоқтатылды."), new)
    return ask("confirm", summary + tr("\nПодтверждаете демо-заказ?", "\nДемо тапсырысты растайсыз ба?"),
               tr("Подтверждаю", "Растаймын"), tr("Отмена", "Бас тарту"))
