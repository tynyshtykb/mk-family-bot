"""Deterministic menu search. Only CSV rows may become order lines."""

import re
from functools import lru_cache
from itertools import product


_TRANSLATE = str.maketrans("әғқңөұүіһё", "агкноууихе")


def norm(text):
    return text.lower().translate(_TRANSLATE)


_LATIN = {
    "salem": "салем", "sälem": "салем", "salam": "салем", "qalay": "калай",
    "magan": "маган", "mağan": "маган", "bizge": "бизге", "biz": "биз",
    "bir": "бир", "eki": "еки", "ush": "уш", "üsh": "уш", "tort": "торт",
    "bes": "бес", "alty": "алты", "zheti": "жети", "adamga": "адамга",
    "adamğa": "адамга", "adam": "адам", "kisi": "киси", "kisige": "кисиге",
    "tamak": "тамак", "tamaq": "тамак", "kerek": "керек",
    "bar": "бар", "ma": "ма", "ne": "не", "mazir": "мазир",
    "qansha": "канша", "kansha": "канша", "ming": "мын", "myn": "мын",
    "tenge": "тенге", "tengege": "тенгеге", "deyin": "дейин", "dein": "дейин", "ashchy": "ащы",
    "ashy": "ашы", "emes": "емес", "bolmasyn": "болмасын", "bolsyn": "болсын",
    "zhetkizu": "жеткизу", "ozim": "озим", "alamyn": "аламын", "zhok": "жок",
    "joq": "жок", "ia": "иа", "iya": "ия", "zhaksy": "жаксы", "rahmet": "рахмет",
    "rakhmet": "рахмет", "tapsyrys": "тапсырыс", "berem": "берем",
    "palau": "палау", "doner": "донер", "burger": "бургер",
    "sushi": "суши", "pizza": "пицца", "shai": "шай", "sorpa": "сорпа",
    "erten": "ертен", "sagat": "сагат", "qazir": "казир", "qos": "кос",
    "rastaimyn": "растаймын", "kartamen": "картамен", "arzan": "арзан",
}


def query(text):
    t = re.sub(r"\b[a-zäüğ]+\b", lambda m: _LATIN.get(m[0], m[0]), norm(text.strip()))
    t = re.sub(r"\b(?:сэлем|салемм+)\b", "салем", t)
    t = re.sub(r"\b(?:ашшы|ащщы|ачы|ашы)(?=сыз\b|\b)", "ащы", t)
    t = re.sub(r"\b(?:екы|ики)\b", "еки", t)
    t = re.sub(r"\b(?:тенге|тнг)\b", "тенге", t)
    return re.sub(r"\b(?:дейн|деин|дейин)\b", "дейин", t)


def is_kk(text, default=False):
    t = query(text)
    if re.search(r"\b(?:хочу|хотим|посоветуй|подскажи|что-нибудь|что-то|нас двое|сколько стоит)\b", t):
        return False
    if re.search(r"[әғқңөұүіһ]", text.lower()) or re.search(
        r"\b(салем\w*|ассалаума\w*|маган|бизге|биз|еки|адам\w*|киси\w*|тамак\w*|керек|ащы\w*|"
        r"емес|болсын|болмасын|канша|бирдене|тенгеге|дейин|жеткиз\w*|озим|аламын|расимде\w*|ия|иа|жок|баска|"
        r"тапсырыс\w*|рахмет|ракмет|жаксы|калай|барма|бар\s+ма|неше|нше|маз[еи]р\w*|кос(?:у|ыныз|шы|а\w*)?|"
        r"ертен|казир|сагат\w*|картамен|колма\w*|кала\w*|мынга|мын|арзан\w*|уакыт\w*|"
        r"палау|сорпа|шай|тауык\w*|балалар\w*|берш[иы]|бериниз|бересиз|усын\w*|корсет\w*|"
        r"барсыз\w*|жибер\w*|растаймын|тегин|суши\s+бар|казы|кисиге|бир|уш|екеу\w*|"
        r"саламат\w*|кешир\w*|кешке|танертен|не\s+бар|не\s+жейс\w*|болад\w*|бола\s+ма|"
        r"растайм|макул|келисем\w*|дурыс|аламыз|кашан|кымбат|багасы|турады|жегим|"
        r"калайсыз|калайсын|ашпын|карным|комек\w*|тагам\w*|дана|бас тарту|коспа\w*|алгы\w*)\b", t
    ):
        return True
    if re.search(r"\b(хотелось|нас|давайте|без|бюджет до|привет|здравствуй\w*|"
                 r"пожалуйста|спасибо|сколько|какое|какие|можно|покажи\w*|что|подскаж\w*)\b", t):
        return False
    return default


def money(amount):
    return f"{amount:,} ₸".replace(",", " ")


# Aliases, a short reason in both languages and preferred signature dishes.
TAKSIM, WOK, FRIDAY, NAN, AF, FAMILY, SAR, COFFEE = (
    "Taksim Fast Food", "Wok Point", "Friday", "NAN Cakes&Bakes",
    "AFSONA", "Afsona Family", "Sarqyt", "Traveler's Coffee",
)
PLACES = {
    FAMILY: (r"(?:афсона|afsona)\s*(?:ф[эе]мили|family)", "семейная кухня", "отбасылық ас мәзірі", "плов|манты с мясом"),
    AF: (r"афсон\w*|afsona", "узбекская кухня", "өзбек тағамдары", "плов чайханский|манты с мясом|лагман по"),
    SAR: (r"саркы[тд]\w*|sarqyt|sarkyt", "казахская кухня", "қазақ тағамдары", "бешбармак из мясного|бешбармак из отварной|тай куырдак"),
    WOK: (r"wok\s*point|вок\s*по[ий]нт", "паназиатская кухня", "паназиялық тағамдар", "сомян|жареный рис с курицей|токио дрим|кимчи бейс|филадельфия"),
    FRIDAY: (r"friday|фрайд[еэ]й", "халяльный фастфуд", "халал фастфуд", "чикен шницель|кацу бургер"),
    NAN: (r"nan|нан", "кафе-пекарня", "наубайхана-кафе", "классический омлет|завтрак с гренками|чизкейк ванильный"),
    COFFEE: (r"travel+er\w*|тр[еэ]вел\w*", "кофейня с завтраками и десертами", "таңғы ас пен десерт ұсынатын кофехана", "капучино s|сырники|торт морковный"),
    TAKSIM: (r"taksim|таксим\w*", "турецкий фастфуд", "түрік фастфуды", "обед с дурумом|дурум из курицы|донер бокс|сэндвич-донер курица"),
}

# Query pattern, preferred venue, expression over dish name + category.
INTENTS = [
    (r"пицц|маргарит|пепп?ерон", WOK, r"пицц[аы]"),
    (r"б[еа][сш]бармак|беш\b", SAR, "бешбармак"),
    (r"куырдак|каурдак", SAR, "куырдак"),
    (r"плов|палау", AF, "плов"),
    (r"лагман|лагмен", AF, "лагман"),
    (r"мант[ыи]", AF, "манты"),
    (r"шашлы|мангал|грил", AF, "шашлы|мангал|грил"),
    (r"дон[еэ]р|д[еэ]нер|шаурм|шаверм", TAKSIM, "донер.* /"),
    (r"дурум", TAKSIM, "дурум"),
    (r"бургер", TAKSIM, "бургер.* /"),
    (r"сэндвич|сендвич", TAKSIM, "сэндвич"),
    (r"бурек|самс", AF, "бурек|самс"),
    (r"рам[эе]н", WOK, "рамен"),
    (r"том[ -]?ям", WOK, "том[ -]?ям"),
    (r"ролл|суши|япон", WOK, r"роллы|японская кухня"),
    (r"вок\b(?!\s*по)|wok\b(?!\s*point)|лапш|кеспе", WOK, "воккер|лапш|кеспе|удон|рамен"),
    (r"суп|сорпа|шурпа|жылынг|жылытай", AF, "супы"),
    (r"салат|легк|женил", FAMILY, "салат|боул"),
    (r"завтрак|тангы", NAN, "завтрак|брекфест"),
    (r"кофе|кофэ", COFFEE, "капучино|латте|американо|раф |кофе"),
    (r"чай\b|шай\b", COFFEE, "чай "),
    (r"торт(?!\s+(?:адам|киси|порц|дана|бала|донер|бургер|пицц|суши|палау))", COFFEE, "торт"),
    (r"сладк|десерт|татти", NAN, "десерт|пахлава|сладк"),
    (r"выпеч|пекар", NAN, "выпечка|круассан"),
    (r"куриц|курин|тауык", FRIDAY, "куриц|курин|чикен|цыплен|шницель"),
    (r"рыб|балык", FAMILY, "рыб|семг|лосос|судак|осетр"),
    (r"казах|казак|улттык|национал", SAR, "бешбармак|куырдак|сорпа|казы |баурсак"),
    (r"узбек|озбек|восточ", AF, "плов|манты|лагман|шурпа"),
    (r"ази[аяй]|азиат|корей|китай|панази|шыгыс", WOK, "воккер|рамен|роллы|том[ -]ям|удон|токпокки|лапша wok| / азия"),
    (r"турец|турик", TAKSIM, "донер|дурум|пиде|кебаб|турецк"),
    (r"хал[яа]л", FRIDAY, "чикен|бургер|ролл"),
    (r"комбо|набор|сет\b", TAKSIM, "комбо|сет |сэт "),
    (r"фастфуд|перекус|тез ", TAKSIM, "донер|дурум|бургер|сэндвич"),
]

NUMBERS = [
    "один одна одного одной одному бир жалгыз", "два две двое двоих вдвоем двоим еки екеу екеумиз",
    "три трое троих втроем троим уш ушеу ушеумиз", "четыре четверо четверых вчетвером торт тортеу",
    "пять пятеро пятерых бес бесеу", "шесть шестеро шестерых алты", "семь семеро семерых жети",
    "восемь восьмерых сегиз", "девять девятерых тогыз", "десять десятерых он",
    "одиннадцать", "двенадцать",
]
COUNTS = {w: i for i, group in enumerate(NUMBERS, 1) for w in group.split()}


def parameters(t):
    """Separate quantities from money, clock times and minutes."""
    t = query(t)
    t = re.sub(r"\b(\d{1,2})\s*[- ]?(?:де|да|те|та|ге|га|ке|ка)\b", "", t)
    t = re.sub(r"\b(?:ертен|кешке|танертен|тусте)\s+\d{1,2}\b", "", t)
    t = re.sub(r"\b(?:бир|еки|уш|торт|бес|алты|жети|сегиз|тогыз|он)\s+сагат\w*", "", t)
    t = re.sub(r"\b(жиырма|отыз)\s+(?=мын)", lambda m: str({"жиырма": 20, "отыз": 30}[m[1]]) + " ", t)
    t = re.sub(r"\b\d{1,2}[:.]\d\d\b|\b\d+\s*(?:мин\w*|сага\w*|час\w*)\b|\b(?:к|в|сагат)\s+\d{1,2}\b", "", t)
    t = re.sub(r"\b(\d{1,3})[ \xa0\u202f]+(\d{3})\b", r"\1\2", t)
    t = re.sub(r"\b(\w+)\s+(?=тыс|мын|тенге)", lambda m: str(COUNTS.get(m[1], m[1])) + " ", t)
    t = re.sub(r"\b(\d{1,2})(?=(?:адам|киси|дана|порц))", r"\1 ", t)
    budget = people = None
    for m in re.finditer(r"\b(\d{1,9})\s*(тыс\w*|мын\w*|[кk]\b|₸|тг\w*|тенге\w*|kzt)?", t):
        n, unit = int(m[1]), m[2] or ""
        if unit or n >= 100 or re.search(r"(?:бюджет|до|за)\s*$", t[:m.start()]):
            budget = n * (1000 if unit.startswith(("тыс", "мын", "к", "k")) else 1)
        elif people is None:
            people = n
    if people is None and re.search(r"\b(?:я|мы) (?:вместе )?с (?:другом|подругой|мужем|женой|братом|сестрой|мамой|папой|коллегой|девушкой|парнем)\b", t):
        people = 2
    if people is None:
        for m in re.finditer(r"\b[а-я]+\b", t):
            if m[0] in COUNTS:
                if m[0] in {"торт", "он", "уш", "бес"} and not re.match(
                        r"\s+(адам|киси|порц|дана|бала|донер|бургер|пицц|палау|шашлы|манты|ролл|суши|сорпа|лагман|кофе|шай|тамак|су\b)", t[m.end():]):
                    continue
                people = COUNTS[m[0]]
                break
    if budget is not None and people and re.search(r"на (?:кажд|человек|одного)|адам басына|ар адамга|аркайсысына", t):
        budget *= people
    return people, budget


DIET = {
    "milk": (r"без мол|без лакт|безмол|сутсиз|сут кос|сут болмасын", "молок|молоч|слив|сыр|айран|кумыс|шубат|сметан|йогурт|творог|моцарел|кефир|чиз|фет[ауы]|брынз|майонез"),
    "onion": (r"без лук|пиязсыз|пияз кос", r"\bлук|луков"),
    "meat": (r"вегетар|без мяс|етсиз|ет кос|ет болмасын|веган", "мяс|говя|кури|конин|рыб|морепр|цыпл|чикен|семг|лосос|фарш|баран|кревет|тунц|бекон|ветчин|колбас|сосиск|теля|ягнен|бульон|салями|кебаб|люля|шашлы|плов|донер|дурум|шницель|пепперони"),
    "egg": (r"без яиц|без яйца|веган|жумырткасыз|жумыртка кос", "яиц|яйц|омлет|майонез|пашот"),
    "nuts": (r"без орех|без арахис|жангаксыз", "орех|арахис|фисташ|миндал|кешью"),
    "gluten": (r"без глют|безглют|глютенсиз", "мук[аи]|хлеб|тест[оа]|лаваш|пшен|булоч|лапш|макарон|паст[ау]"),
}


@lru_cache(maxsize=2048)
def _tokens(name):
    words = set(re.findall(r"[a-zа-я]{4,}", norm(name)))
    return words - {"меню", "микс", "одного", "двоих", "блюдо", "персоны", "компанию", "семейный",
                    "таксим", "афсона", "саркыт", "обед", "тамак", "блюда", "один", "человек", "двое",
                    "мясом", "мясо", "таги", "острая", "завтрак", "сладости", "напитки"}


def _safe(row, state):
    if state["mild"] and (row["spiciness"] != "неострое" or row["spiciness_note"]):
        return False
    if state.get("spicy") and row["spiciness"] != "острое":
        return False
    if state.get("kids") and row["category"] != "Детское меню":
        return False
    if state["diet"]:
        if not (row["description"] or row["composition"]):
            return False
        ingredients = norm(" ".join(row[k] for k in ("name", "description", "composition")))
        if any(re.search(DIET[d][1], ingredients) for d in state["diet"]):
            return False
        if "meat" in state["diet"] and not re.search(
            "овощ|тыкв|огур|помидор|кабач|чечев|гриб|греч|овсян|шампиньон|фрукт|ягод", ingredients
        ):
            return False
    return True


def _main(row):
    return row["category"] in {
        "Горячие блюда", "Основные блюда", "Донер Кебаб", "Дурум", "Бургер", "Воккер",
        "Кебабы", "Чикен", "Лагманы", "Паста", "Боулы", "Азия", "Бургеры и сэндвичи",
    } or norm(row["name"]) in {"обед с дурумом", "лапша wok с курицей", "лапша wok с говядиной"}


def _rank(row, preferred, tokens):
    venue, name = row["restaurant"], norm(row["name"])
    favorites = PLACES[venue][3].split("|")
    rank = next((i for i, prefix in enumerate(favorites) if name.startswith(prefix)), len(favorites))
    return (-len(tokens & _tokens(name)), venue != preferred, rank, row["price_kzt"])


def _basket(rows, count, budget, variety):
    """One serving per guest. Reserve enough for all remaining servings."""
    cheapest = min(rows, key=lambda x: x["price_kzt"])
    minimum = count * cheapest["price_kzt"]
    if budget is not None and minimum > budget:
        return [(cheapest, count)]
    remaining = budget if budget is not None else float("inf")
    choices = rows[:1]
    if variety:
        # Prefer different dishes over several fillings of the same dish.
        families = set()
        choices = []
        for row in rows:
            family = norm(row["name"]).split()[0]
            if family not in families:
                choices.append(row)
                families.add(family)
            if len(choices) == 3:
                break
        choices.extend(row for row in rows[:3] if row not in choices)
        choices = choices[:3]
    if cheapest not in choices:
        choices = choices + [cheapest]
    quantities = {}
    for i in range(count):
        limit = remaining - (count - i - 1) * cheapest["price_kzt"]
        options = [r for r in choices if r["price_kzt"] <= limit]
        row = min(options, key=lambda r: quantities.get(r["id"], 0) if variety and r in rows[:3] else count)
        quantities[row["id"]] = quantities.get(row["id"], 0) + 1
        remaining -= row["price_kzt"]
    return [(row, quantities[row["id"]]) for row in choices if row["id"] in quantities]


def _complete_set(lines, pool, people, budget, previous, exclusions):
    """One main per person, shared starters and bread, individual drinks and sweets."""
    place = lines[0][0]["restaurant"]
    spent = sum(row["price_kzt"] * qty for row, qty in lines)
    if budget is not None and spent >= budget:
        return lines
    shared = (people + 1) // 2
    groups = [
        ("starter", r"салат|закуски|гарнир", shared, r"ачичук|греческ|фри|свеж", 6),
        ("drink", r"напитки|лимонады|авторский чай", people, r"компот|айран|морс|айс-ти|кола", 5),
        ("bread", r"^хлеб$|выпечка", shared, r"лепешка|баурсак|самса", 2),
        ("sweet", r"десерты|пахлава", people, r"медовик|пахлава|чизкейк", 3),
    ]
    used = {row["id"] for row, _ in lines}
    options = []
    for role, category, qty, preferred, weight in groups:
        if role in exclusions:
            continue
        candidates = [r for r in pool if r["restaurant"] == place and r["id"] not in used
                      and re.search(category, norm(r["category"]))
                      and not re.search(r"на компанию|ассорти|на \d|набор", norm(r["name"]))]
        if not candidates:
            continue
        favorites = preferred.split("|")
        def rank(row):
            name = norm(row["name"])
            match = next((i for i, word in enumerate(favorites) if word in name), len(favorites))
            return row["id"] in previous, match, row["price_kzt"]

        candidates.sort(key=rank)
        picks = candidates[:4]
        cheapest = min(candidates, key=lambda r: r["price_kzt"])
        if cheapest not in picks:
            picks.append(cheapest)
        options.append([(None, 0, 0)] + [(r, qty, weight * 10 - rank) for rank, r in enumerate(picks)])

    # Bounded search: at most six options in each of four categories.
    best_score = 0
    best = []
    for combination in product(*options):
        cost = sum(r["price_kzt"] * qty for r, qty, _ in combination if r)
        if budget is not None and spent + cost > budget:
            continue
        score = sum(points for _, _, points in combination)
        if score > best_score:
            best_score = score
            best = [(r, qty) for r, qty, _ in combination if r]
    return lines + best


def recommend(text, state, menu, available):
    t = query(text)
    state["kk"] = kk = is_kk(text, state.get("kk", False))

    def lang(ru, kz):
        return kz if kk else ru

    def answer(reply, choices=(), items=(), miss=False):
        return dict(reply=reply, choices=list(choices), items=list(items), miss=miss)

    count, budget = parameters(t)
    if count is not None and not 1 <= count <= 99:
        return answer(lang("На сколько человек собрать заказ? Укажите от 1 до 99.", "Қанша адамға? 1-ден 99-ға дейін көрсетіңіз."), miss=True)
    if budget is not None:
        state["budget"] = budget
    budget = state.setdefault("budget", None)
    if count:
        state["people"] = count
    count = state.get("people") or 1
    if re.search(r"только (?:горячее|основное)|без (?:сета|добавок)|тек ыстык", t):
        state["set_menu"] = False
    elif re.search(r"\b(?:сет(?:ы|ик)?|набор\w*|жинак\w*|дастархан\w*|тойымды|плотн\w*|сытн\w*|"
                   r"полноценн\w*|ужин\w*|обед\w*|кешки ас|туски ас)|полн\w* (?:тележ|корзин|стол)", t):
        state["set_menu"] = True
    exclusions = set(state.get("set_exclusions", []))
    for role, pattern in (("drink", "напит|сусын"), ("sweet", "сладк|десерт|татти"),
                          ("bread", "хлеб|выпеч|нан"), ("starter", "салат|закус|гарнир")):
        if re.search(r"\bбез (?:" + pattern + r")|\b(?:" + pattern + r")\w*(?:сыз|сиз| керек емес)", t):
            exclusions.add(role)
    state["set_exclusions"] = sorted(exclusions)
    if re.search(r"без остр|не\s*остр|без перц|(?:остр\w*|ащы\w*)\s+емес|ащысыз|ащы (?:болмасын|болмаса|керек емес|жок)|б(у|о)рышсыз", t):
        state.update(mild=True, spicy=False)
    elif re.search(r"\b(остр|поостр|ащы|спайси)", t):
        state.update(mild=False, spicy=True)
    state.setdefault("mild", False)
    if re.search(r"детск|ребен|детям|детей|бала\w*", t):
        state.update(kids=True, mild=True, spicy=False)
    diet = set(state.get("diet", []))
    diet.update(key for key, (pattern, _) in DIET.items() if re.search(pattern, t))
    if "веган" in t:
        diet.add("milk")
    state["diet"] = sorted(diet)
    again = bool(re.search("другой вариант|баска нуска|баскасын|баска тагам|тагы не|еще вариант|другое|замени", t))
    if not available:
        return answer(lang("Сейчас все рестораны закрыты. На какое время подобрать заказ?", "Қазір барлық мейрамхана жабық. Қай уақытқа тапсырыс бересіз?"), miss=True)

    # Persist only recognized menu tags, never the original message.
    places = [p for p, v in PLACES.items() if re.search(r"\b(?:" + v[0] + r")\b", t)]
    if FAMILY in places and AF in places:
        places.remove(AF)
    if len(places) > 1:
        return answer(lang("В одном заказе можно выбрать один ресторан. С какого начнём?",
                           "Бір тапсырысқа бір мейрамхана таңдаңыз. Қайсысынан бастаймыз?"),
                      [p for p in places if p in available] or ["Оператор"], miss=True)
    explicit = places[0] if places else None
    search = t
    if t in ("только горячее", "тек ыстык", "собрать сет", "жинак курастыр"):
        search = ""
    elif state.get("set_menu"):
        search = re.sub(r"\b(?:набор\w*|сет(?:ы|ик)?|собрать сет|(?:без|с|и) (?:десерт|напит|салат|хлеб|сладк)\w*)\b", "", t)
    index = next((i for i, (key, _, _) in enumerate(INTENTS) if re.search(r"\b(?:" + key + ")", search)), None)
    vocabulary = set().union(*(_tokens(r["name"]) for r in menu))
    words = _tokens(search) & vocabulary
    if re.search(r"торт\s+(адам|киси|дана|порц|бала|донер|бургер|пицц|суши|палау)", t):
        words.discard("торт")
    if re.search(r"куриц|курин|тауык", t):
        words.update({"курица", "курицы", "курицей", "чикен"})
    if re.search(r"говяд|сиыр", t):
        words.update({"говядина", "говядины", "говядиной"})
    if explicit or index is not None or words:
        state.update(venue=explicit, intent=index, tokens=sorted(words))
    elif again or count or budget is not None or diet or re.search(r"\d|бюджет|остр|ащы|без |дешев|арзан|двоих|троих|адам", t):
        explicit, index = state.get("venue"), state.get("intent")
        words = set(state.get("tokens", []))
    preferred, category = INTENTS[index][1:] if index is not None else (TAKSIM, None)
    if state.get("kids"):
        preferred = FAMILY
    generic = not explicit and not category and not words
    needs_count = state.get("set_menu") or (generic and budget is not None)
    if needs_count and not state.get("people") and not state.get("asked_count"):
        state["asked_count"] = True
        return answer(lang("На сколько человек собрать набор? Можно сразу указать, если нужно без острого.",
                           "Неше адамға жинаймын? Ащы болмасын десеңіз, айта кетіңіз."),
                      lang(["На одного", "На двоих", "Трое, без острого"], ["Бір адамға", "Екі адамға", "Үш адамға, ащы емес"]))
    state["people"] = count
    pool = [r for r in menu if r["restaurant"] in available and _safe(r, state)]
    notes = []
    miss = False
    if explicit and explicit not in available:
        notes.append(lang(f"{explicit} в это время закрыт.", f"{explicit} бұл уақытта жабық."))
        miss = True
    if state.get("kids"):
        notes.append(lang("Подбираю из детского меню.", "Балалар мәзірінен ұсынамын."))
    if category:
        rows = [r for r in pool if re.search(category, norm(r["name"] + " / " + r["category"]))]
        if "роллы" in category:
            rows = [r for r in rows if "онигири" not in norm(r["name"])]
    elif words:
        rows = [r for r in pool if words & _tokens(r["name"])]
    else:
        rows = [r for r in pool if _main(r) or state.get("kids")]
    # A group package isn't a single serving. Never multiply it by the guest count.
    rows = [r for r in rows if r["category"] != "Блюда на компанию" and not re.search(
        r"на (?:\d|двоих|компанию)|дуэт|ассорти на |сет |сэт |дурум бокс|два бургера|суповое свидание", norm(r["name"]))]

    if not rows:
        notes.append(lang("Точного совпадения среди доступных блюд не нашёл.", "Қолжетімді мәзірден дәл сәйкес тағам табылмады."))
        rows = [r for r in pool if _main(r) or state.get("kids")]
        miss = True
    if explicit and explicit in available:
        local = [r for r in rows if r["restaurant"] == explicit]
        if local:
            rows = local
        else:
            notes.append(lang(f"В {explicit} такого варианта не нашёл.", f"{explicit} мәзірінен мұндай нұсқа таппадым."))
            miss = True
    if not rows:
        return answer(" ".join(notes) + lang(" Уточнить состав или замену у оператора?", " Оператордан құрамын немесе баламасын сұраймыз ба?"), ["Оператор"], miss=True)
    unknown = generic and not re.search(
        r"тамак|бирдене|небудь|нибудь|что[ -]?то|любо|накорми|поесть|обед|ужин|офис|голод|сытн|недорог|дешев|"
        r"арзан|тама[кг]|карным|бюджет|подбери|посоветуй|предложи|остр|ащы|адам|семьей|компани|меню|усын|киси|дана|тойымды|жегим|жеймин|ашпын|керек", t)
    modifiers = re.findall(r"\b(?:с|со|из)\s+([а-яa-z]{4,})", search)
    companions = {"семьей", "доставкой", "детьми", "друзьями", "другом", "подругой", "мужем", "женой",
                  "девушкой", "парнем", "братом", "сестрой", "мамой", "папой", "коллегой"}
    ingredients = [w[:4] for w in modifiers if w not in companions
                   and not any(re.match(v[0], w) for v in PLACES.values())]
    for stem in ingredients:
        matching = [r for r in rows if stem in norm(" ".join(r[k] for k in ("name", "description", "composition")))]
        if matching:
            rows = matching
        else:
            notes.append(lang("Такой состав по меню подтвердить не могу. Предлагаю замену.",
                              "Мәзір бойынша бұл құрамды растай алмаймын. Балама ұсынамын."))
            miss = True
            break
    if unknown and not (diet or budget is not None or state.get("set_menu") or not search or state.get("kids") or again or state.get("asked_count")):
        if kk:
            return answer("Қандай тағам іздеп жүрсіз? Тағамның атауын, адам санын немесе бюджетіңізді жазыңыз.",
                          ["Палау", "Дөнер", "Суши"], miss=True)
        notes.append(lang("Точное совпадение не нашёл. Могу предложить замену.", "Дәл сәйкестік табылмады. Балама ұсынамын."))
        miss = True

    rows.sort(key=lambda r: _rank(r, preferred, words))
    if again:
        previous = {line[0] for line in state.get("items", [])}
        updated = [r for r in rows if r["id"] not in previous]
        if updated:
            rows = updated
        else:
            notes.append(lang("Других совпадений нет.", "Басқа нұсқа жоқ."))
    if budget is not None:
        affordable = [r for r in rows if r["price_kzt"] * count <= budget]
        rows = affordable or sorted(rows, key=lambda r: r["price_kzt"])
    place = rows[0]["restaurant"]
    venue_rows = [r for r in rows if r["restaurant"] == place]
    variety = generic or (category and ("воккер" in category or "плов|манты" in category or "роллы" in category))
    make_set = state.get("set_menu", bool(budget and budget >= count * 5000 and (generic or variety)))
    if make_set and not state.get("kids"):
        mains = [r for r in venue_rows if r["category"] not in ("Комбо", "Супы", "Хлеб", "Гарниры")]
        venue_rows = mains or venue_rows
    lines = _basket(venue_rows, count, budget, variety or make_set)
    if make_set:
        previous = {key for key, _ in state.get("items", [])} if again else set()
        sides = pool
        if state.get("spicy"):
            side_state = {**state, "spicy": False, "mild": True}
            sides = [r for r in menu if r["restaurant"] == place and _safe(r, side_state)]
        lines = _complete_set(lines, sides, count, budget, previous, exclusions)
    total = sum(r["price_kzt"] * q for r, q in lines)
    if budget is not None and total > budget:
        notes.append(lang(f"На {money(budget)} подходящий заказ не собрать. Вариант дороже бюджета:",
                          f"{money(budget)} сомасына сәйкес тапсырыс табылмады. Қымбатырақ нұсқа:"))
        miss = True
    notes.append(f"{place} — {PLACES[place][2 if kk else 1]}. " + lang(f"На {count} чел.", f"{count} адамға."))
    if make_set and len(lines) > 1:
        notes.append(lang("Сет на ваш стол", "Дастарханға арналған жинақ"))
    elif make_set and total <= (budget if budget is not None else total):
        notes.append(lang("Под условия подходит только одна позиция.", "Шарттарға бір ғана тағам сай келеді."))
    for row, qty in lines:
        notes.append(f"• {row['name']} — {money(row['price_kzt'])}" + (f" × {qty}" if qty > 1 else ""))
    notes.append(lang("Итого за блюда", "Тағамдар сомасы") + f" — {money(total)}.")
    if state["mild"]:
        notes.append(lang("В меню отмечено как неострое, кухне нужно подтвердить.", "Мәзірде ащы емес деп көрсетілген, асүй растауы керек."))
    elif any(r["spiciness"] == "острое" for r, _ in lines):
        notes.append(lang("В заказе есть острое.", "Тапсырыста ащы тағам бар."))
    elif any(r["spiciness_note"] for r, _ in lines):
        notes.append(lang("К блюду подают острый перец.", "Тағаммен бірге ащы бұрыш беріледі."))
    if any("куриц" in norm(r["name"]) and "говяд" in norm(r["description"]) for r, _ in lines):
        notes.append(lang("Название и описание мяса расходятся. Оператору нужно проверить состав.",
                          "Атауы мен сипаттамасындағы ет түрі сәйкес емес. Оператор тексеруі керек."))
    if diet:
        notes.append(lang("В описании не вижу исключённых ингредиентов, но состав неполный. Нужна проверка оператора.",
                          "Сипаттамада бұл өнімдер жоқ, бірақ құрамы толық емес. Оператор тексеруі керек."))
    if budget is not None and total > budget:
        return answer("\n".join(notes), [lang(f"Бюджет {money(total)}", f"{money(total)} дейін")], miss=True)
    if budget and budget > total:
        notes.append(lang("Остаток бюджета на еду", "Бюджеттен қалатыны") + " — " + money(budget - total) + ".")
    notes.append(lang("Оформляем?", "Рәсімдейміз бе?"))
    choices = lang(["Оформить", "Другой вариант"], ["Рәсімдеу", "Басқа нұсқа"])
    choices.append(lang("Только горячее", "Тек ыстық") if make_set else lang("Собрать сет", "Жинақ құрастыр"))
    return answer("\n".join(notes), choices, [[r["id"], q] for r, q in lines], miss)
