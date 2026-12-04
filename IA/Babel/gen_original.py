#!/usr/bin/env python3
"""
Générateur d'image pour challenge OCR (hackathon IA).

Une très grande image (8000x8000 par défaut) formée d'un seul bloc de petit texte
multilingue (FR/EN/ES/DE, RU, EL, AR, ZH/JA/KO), polices et langues mélangées
au sein même des lignes. Le flag est introduit par une phrase discrète
("The flag for this challenge is ..."), sans police ni mise en forme distinctes.

Usage :
    python3 gen_original.py --out challenge.png
    python3 gen_original.py --seed 42 --flag "pyr-ctf{mon_flag}" --out challenge.png
    python3 gen_original.py --no-decoys
    python3 gen_original.py --out /tmp/x.png --solution /tmp/x_solution.json   # écrit la solution (contient le flag !)

Le JSON de solution n'est écrit que si --solution est donné : il contient le flag, ne jamais
le livrer avec l'image.

Sans --seed, la graine est dérivée du flag (SHA-256) : chaque équipe a une image différente
(ligne, position et police de la phrase du flag, texte autour), et le même flag redonne
toujours la même image. Comparer deux images d'équipes ne désigne donc pas la phrase.
"""
import argparse
import hashlib
import json
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# --------------------------------------------------------------------------- #
# Polices
# --------------------------------------------------------------------------- #
D = "/usr/share/fonts/truetype/dejavu/"
F = "/usr/share/fonts/truetype/freefont/"
L = "/usr/share/fonts/truetype/liberation/"
C = "/usr/share/fonts/truetype/crosextra/"
G = "/usr/share/fonts/truetype/google-fonts/"
I = "/usr/share/fonts/opentype/inter/"
N = "/usr/share/fonts/opentype/noto/"

# (chemin, index_ttc)
LATIN = [
    (D + "DejaVuSans.ttf", 0), (D + "DejaVuSerif.ttf", 0),
    (D + "DejaVuSansMono.ttf", 0), (D + "DejaVuSansCondensed.ttf", 0),
    (D + "DejaVuSerif-Italic.ttf", 0), (D + "DejaVuSans-Oblique.ttf", 0),
    (F + "FreeSerif.ttf", 0), (F + "FreeSans.ttf", 0), (F + "FreeMono.ttf", 0),
    (F + "FreeSerifItalic.ttf", 0),
    (L + "LiberationMono-Regular.ttf", 0), (L + "LiberationSans-Regular.ttf", 0),
    (L + "LiberationSerif-Regular.ttf", 0), (L + "LiberationSerif-Italic.ttf", 0),
    (C + "Carlito-Regular.ttf", 0), (C + "Carlito-Italic.ttf", 0),
    (C + "Caladea-Regular.ttf", 0), (C + "Caladea-Italic.ttf", 0),
    (G + "Lora-Variable.ttf", 0), (G + "Lora-Italic-Variable.ttf", 0),
    (G + "Poppins-Regular.ttf", 0), (G + "Poppins-Light.ttf", 0),
    (G + "Poppins-Italic.ttf", 0), (G + "Poppins-Medium.ttf", 0),
    (I + "Inter-Regular.otf", 0), (I + "Inter-Medium.otf", 0),
    (I + "Inter-Light.otf", 0), (I + "InterDisplay-Regular.otf", 0),
]
CYRILLIC = [
    (D + "DejaVuSans.ttf", 0), (D + "DejaVuSerif.ttf", 0),
    (D + "DejaVuSansMono.ttf", 0), (D + "DejaVuSansCondensed.ttf", 0),
    (F + "FreeSerif.ttf", 0), (F + "FreeSans.ttf", 0), (F + "FreeMono.ttf", 0),
    (L + "LiberationMono-Regular.ttf", 0), (L + "LiberationSans-Regular.ttf", 0),
    (L + "LiberationSerif-Regular.ttf", 0),
    (C + "Carlito-Regular.ttf", 0), (C + "Caladea-Regular.ttf", 0),
    (G + "Lora-Variable.ttf", 0), (I + "Inter-Regular.otf", 0),
]
GREEK = [
    (D + "DejaVuSans.ttf", 0), (D + "DejaVuSerif.ttf", 0),
    (D + "DejaVuSansMono.ttf", 0),
    (F + "FreeSerif.ttf", 0), (F + "FreeSans.ttf", 0),
    (L + "LiberationSans-Regular.ttf", 0), (L + "LiberationSerif-Regular.ttf", 0),
    (C + "Carlito-Regular.ttf", 0), (C + "Caladea-Regular.ttf", 0),
    ("/usr/share/fonts/opentype/porson/GFSPorson.otf", 0),
    ("/usr/share/fonts/truetype/baskerville/GFSBaskerville.otf", 0),
    (I + "Inter-Regular.otf", 0),
]
ARABIC = [
    (D + "DejaVuSans.ttf", 0), (D + "DejaVuSans-Bold.ttf", 0),
    (D + "DejaVuSansCondensed.ttf", 0),
    (F + "FreeSerif.ttf", 0), (F + "FreeSans.ttf", 0),
]
CJK = {
    "zh": [(N + "NotoSansCJK-Regular.ttc", 2), (N + "NotoSansCJK-Medium.ttc", 2),
           (N + "NotoSansCJK-Light.ttc", 2), (N + "NotoSansCJK-Bold.ttc", 2)],
    "ja": [(N + "NotoSansCJK-Regular.ttc", 0), (N + "NotoSansCJK-Medium.ttc", 0),
           (N + "NotoSansCJK-Light.ttc", 0),
           ("/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf", 0)],
    "ko": [(N + "NotoSansCJK-Regular.ttc", 1), (N + "NotoSansCJK-Medium.ttc", 1),
           (N + "NotoSansCJK-Light.ttc", 1)],
}
FLAG_FONT = (D + "DejaVuSansMono-Bold.ttf", 0)

FONTS = {
    "fr": LATIN, "en": LATIN, "es": LATIN, "de": LATIN,
    "ru": CYRILLIC, "el": GREEK, "ar": ARABIC,
    "zh": CJK["zh"], "ja": CJK["ja"], "ko": CJK["ko"],
}

# Probabilité de chaque langue pour une ligne
LANG_WEIGHTS = {
    "fr": 14, "en": 14, "es": 11, "de": 11,
    "ru": 12, "el": 10, "ar": 12,
    "zh": 6, "ja": 5, "ko": 5,
}
RTL = {"ar"}
NO_SPACE = {"zh", "ja"}  # Le coréen utilise des espaces

# --------------------------------------------------------------------------- #
# Corpus (phrases originales)
# --------------------------------------------------------------------------- #
CORPUS = {
    "fr": [
        "Les modèles de langage apprennent à partir de grandes quantités de texte collecté sur Internet.",
        "Le soleil se couche lentement derrière les collines tandis que les oiseaux regagnent leurs nids.",
        "Un bon algorithme est avant tout un algorithme que l'on peut comprendre et maintenir.",
        "La reconnaissance optique de caractères transforme une image de texte en données exploitables.",
        "Il faut parfois chercher longtemps avant de trouver l'aiguille dans la botte de foin.",
        "Les équipes du hackathon ont travaillé toute la nuit autour de quelques cafés et de beaucoup d'idées.",
        "Le marché du samedi matin sent le pain chaud, le fromage et les fruits mûrs.",
        "La curiosité reste la meilleure qualité d'un développeur qui veut progresser chaque jour.",
        "Dans la bibliothèque municipale, le silence n'est troublé que par le bruit des pages tournées.",
        "Chaque erreur de segmentation rappelle que la lecture automatique est plus difficile qu'il n'y paraît.",
        "Un train traverse la vallée en suivant le cours paisible de la rivière.",
        "Les données propres valent mieux qu'un modèle sophistiqué entraîné sur du bruit.",
    ],
    "en": [
        "Machine learning models are only as good as the data they have been trained on.",
        "The old lighthouse stood at the edge of the cliff, watching over the quiet harbor below.",
        "Optical character recognition struggles when fonts, sizes and alphabets change from one line to the next.",
        "Somewhere in this wall of text hides a small secret waiting for a patient reader.",
        "Good engineers write code for humans first and for machines second.",
        "A cup of tea on a rainy afternoon makes every bug feel a little less serious.",
        "The committee reviewed the proposal carefully before announcing its final decision on Friday.",
        "Teams in the hackathon built prototypes, broke them, and rebuilt them before the deadline.",
        "Fresh snow covered the village overnight and the streets were silent until morning.",
        "Reading a long document is easy for people but surprisingly hard for automated systems.",
        "The library opens at nine, and the first visitors usually come for the newspapers.",
        "Every great search begins with a simple question and a stubborn desire to find the answer.",
    ],
    "es": [
        "El aprendizaje automático necesita datos de calidad para obtener resultados fiables.",
        "Al caer la tarde, la plaza del pueblo se llena de niños, música y conversaciones animadas.",
        "El reconocimiento óptico de caracteres convierte imágenes de texto en información que se puede buscar.",
        "Buscar una pequeña pista entre miles de palabras requiere paciencia y mucha atención.",
        "Los equipos del hackatón trabajaron hasta la madrugada para terminar sus proyectos a tiempo.",
        "El mercado de la ciudad huele a pan recién hecho, a naranjas y a café molido.",
        "Un buen programador revisa su código con calma antes de presentarlo a los demás.",
        "Las montañas del norte están cubiertas de nieve durante la mayor parte del invierno.",
        "La biblioteca abre sus puertas a las nueve y los primeros lectores ya esperan en la entrada.",
        "Cada idea nueva empieza como una pregunta que nadie se había atrevido a hacer.",
        "El río atraviesa el valle despacio, reflejando el cielo y las nubes de la mañana.",
        "Los resultados del experimento sorprendieron incluso a los investigadores más escépticos.",
    ],
    "de": [
        "Maschinelles Lernen braucht gute Daten, um verlässliche Ergebnisse zu liefern.",
        "Am Abend legt sich der Nebel über die Wiesen und die Stadt wird ganz still.",
        "Die optische Zeichenerkennung wandelt Bilder von Text in durchsuchbare Informationen um.",
        "Wer eine kleine Nachricht in einem riesigen Textblock finden will, braucht Geduld und Aufmerksamkeit.",
        "Die Teams des Hackathons arbeiteten die ganze Nacht an ihren Prototypen.",
        "Auf dem Wochenmarkt riecht es nach frischem Brot, Käse und reifen Äpfeln.",
        "Ein guter Entwickler liest seinen Code noch einmal in Ruhe, bevor er ihn weitergibt.",
        "Die Bibliothek öffnet um neun Uhr, und die ersten Besucher warten schon vor der Tür.",
        "Jede neue Idee beginnt mit einer Frage, die sich bisher niemand zu stellen traute.",
        "Der Zug fährt langsam durch das Tal, vorbei an Feldern, Dörfern und kleinen Bächen.",
        "Die Ergebnisse der Untersuchung überraschten selbst die skeptischsten Forscher.",
        "Im Herbst färben sich die Blätter der alten Eichen rot, gelb und golden.",
    ],
    "ru": [
        "Модели машинного обучения хороши лишь настолько, насколько хороши данные, на которых они обучены.",
        "Вечером туман медленно опускается на поля, и город погружается в тишину.",
        "Оптическое распознавание символов превращает изображение текста в данные, по которым можно искать.",
        "Найти маленький секрет в огромном блоке текста может только терпеливый читатель.",
        "Команды хакатона работали всю ночь, чтобы успеть закончить свои проекты.",
        "На рынке по субботам пахнет свежим хлебом, сыром и спелыми яблоками.",
        "Хороший разработчик всегда перечитывает свой код, прежде чем показать его другим.",
        "Библиотека открывается в девять часов, и первые читатели уже ждут у входа.",
        "Каждая новая идея начинается с вопроса, который раньше никто не решался задать.",
        "Поезд медленно идёт по долине мимо полей, деревень и маленьких рек.",
        "Результаты эксперимента удивили даже самых скептически настроенных исследователей.",
        "Осенью листья старых дубов становятся красными, жёлтыми и золотыми.",
    ],
    "el": [
        "Τα μοντέλα μηχανικής μάθησης είναι τόσο καλά όσο τα δεδομένα με τα οποία εκπαιδεύονται.",
        "Το βράδυ η ομίχλη απλώνεται πάνω από τα χωράφια και η πόλη ησυχάζει.",
        "Η οπτική αναγνώριση χαρακτήρων μετατρέπει εικόνες κειμένου σε δεδομένα που μπορούν να αναζητηθούν.",
        "Για να βρεις ένα μικρό μυστικό μέσα σε ένα τεράστιο κείμενο χρειάζεται υπομονή και προσοχή.",
        "Οι ομάδες του χάκαθον δούλεψαν όλη τη νύχτα για να τελειώσουν τα έργα τους.",
        "Στη λαϊκή αγορά μυρίζει φρέσκο ψωμί, τυρί και ώριμα μήλα.",
        "Ένας καλός προγραμματιστής διαβάζει ξανά τον κώδικά του πριν τον δείξει σε άλλους.",
        "Η βιβλιοθήκη ανοίγει στις εννέα και οι πρώτοι αναγνώστες περιμένουν ήδη στην είσοδο.",
        "Κάθε νέα ιδέα ξεκινά από μια ερώτηση που κανείς δεν είχε τολμήσει να κάνει.",
        "Το τρένο περνά αργά μέσα από την κοιλάδα, δίπλα σε χωράφια, χωριά και μικρά ποτάμια.",
        "Τα αποτελέσματα του πειράματος εξέπληξαν ακόμη και τους πιο δύσπιστους ερευνητές.",
        "Το φθινόπωρο τα φύλλα των παλιών δρυών γίνονται κόκκινα, κίτρινα και χρυσά.",
    ],
    "ar": [
        "نماذج التعلم الآلي جيدة بقدر جودة البيانات التي تدربت عليها.",
        "في المساء يخيم الضباب على الحقول وتهدأ المدينة شيئًا فشيئًا.",
        "يحوّل التعرف الضوئي على الحروف صور النصوص إلى معلومات يمكن البحث فيها.",
        "العثور على سر صغير داخل نص ضخم يحتاج إلى صبر وانتباه كبيرين.",
        "عمل المشاركون في الهاكاثون طوال الليل لإنهاء مشاريعهم في الوقت المحدد.",
        "تفوح من سوق المدينة رائحة الخبز الطازج والبرتقال والقهوة.",
        "المبرمج الجيد يراجع شيفرته بهدوء قبل أن يعرضها على الآخرين.",
        "تفتح المكتبة أبوابها في التاسعة صباحًا وينتظر القراء الأوائل عند المدخل.",
        "كل فكرة جديدة تبدأ بسؤال لم يجرؤ أحد على طرحه من قبل.",
        "يعبر القطار الوادي ببطء مارًا بالحقول والقرى والأنهار الصغيرة.",
        "أدهشت نتائج التجربة حتى أكثر الباحثين تشككًا.",
        "في الخريف تتحول أوراق أشجار البلوط القديمة إلى الأحمر والأصفر والذهبي.",
    ],
    "zh": [
        "机器学习模型的好坏取决于它们所使用的训练数据。",
        "傍晚时分，薄雾笼罩着田野，整座城市渐渐安静下来。",
        "光学字符识别可以把图片中的文字转换为可以搜索的数据。",
        "想在巨大的文字块中找到一个小秘密，需要耐心和专注。",
        "黑客松的参赛队伍通宵工作，只为按时完成自己的项目。",
        "周末的集市上弥漫着新鲜面包、奶酪和熟苹果的香味。",
        "优秀的开发者在把代码交给别人之前，总会再认真检查一遍。",
        "图书馆九点开门，第一批读者已经在门口等候。",
        "每一个新想法，都始于一个以前没有人敢问的问题。",
        "火车缓缓穿过山谷，经过田野、村庄和小河。",
        "实验的结果让最怀疑的研究人员也感到惊讶。",
        "秋天，老橡树的叶子变成红色、黄色和金色。",
    ],
    "ja": [
        "機械学習モデルの品質は、学習に使われたデータの質に左右されます。",
        "夕方になると霧が畑を覆い、町は静かになっていきます。",
        "光学文字認識は、画像の中の文字を検索できるデータに変換します。",
        "巨大な文章の中から小さな秘密を見つけるには、忍耐と集中力が必要です。",
        "ハッカソンのチームは、締め切りに間に合わせるために一晩中作業しました。",
        "土曜日の市場には、焼きたてのパンとチーズと熟したりんごの香りが漂っています。",
        "優れた開発者は、コードを人に見せる前にもう一度落ち着いて読み返します。",
        "図書館は九時に開き、最初の利用者はすでに入口で待っています。",
        "新しいアイデアは、これまで誰も聞こうとしなかった疑問から始まります。",
        "列車は野原や村や小さな川のそばを通り、ゆっくりと谷を渡ります。",
        "実験の結果は、最も懐疑的な研究者さえも驚かせました。",
        "秋になると、古い樫の木の葉は赤や黄色や金色に変わります。",
    ],
    "ko": [
        "기계 학습 모델의 품질은 학습에 사용된 데이터의 품질에 달려 있습니다.",
        "저녁이 되면 안개가 들판을 덮고 도시는 조용해집니다.",
        "광학 문자 인식은 이미지 속 글자를 검색할 수 있는 데이터로 바꿔 줍니다.",
        "거대한 글 더미에서 작은 비밀을 찾으려면 인내와 집중이 필요합니다.",
        "해커톤 참가 팀들은 마감 시간에 맞추기 위해 밤새 작업했습니다.",
        "토요일 시장에는 갓 구운 빵과 치즈와 잘 익은 사과의 향기가 가득합니다.",
        "좋은 개발자는 코드를 보여 주기 전에 차분히 한 번 더 읽어 봅니다.",
        "도서관은 아홉 시에 문을 열고 첫 번째 독자들은 이미 입구에서 기다립니다.",
        "모든 새로운 아이디어는 아무도 감히 묻지 못했던 질문에서 시작됩니다.",
        "기차는 들판과 마을과 작은 강을 지나 천천히 계곡을 건넙니다.",
        "실험 결과는 가장 회의적인 연구자들마저 놀라게 했습니다.",
        "가을이 되면 오래된 참나무의 잎이 붉은색, 노란색, 금색으로 물듭니다.",
    ],
}

LATIN_LANGS = ["fr", "en", "es", "de"]

# --------------------------------------------------------------------------- #
# Outils
# --------------------------------------------------------------------------- #
_font_cache = {}


def load_font(spec, size):
    key = (spec, size)
    if key not in _font_cache:
        path, idx = spec
        _font_cache[key] = ImageFont.truetype(
            path, size, index=idx, layout_engine=ImageFont.Layout.RAQM
        )
    return _font_cache[key]


_cmap_cache = {}


def covers(spec, chars):
    """Vrai si la police possède un glyphe pour tous les caractères donnés."""
    from fontTools.ttLib import TTFont
    if spec not in _cmap_cache:
        path, idx = spec
        try:
            f = TTFont(path, fontNumber=idx, lazy=True)
            _cmap_cache[spec] = set(f.getBestCmap().keys())
        except Exception:
            _cmap_cache[spec] = set()
    cmap = _cmap_cache[spec]
    return all(ord(c) in cmap for c in chars)


def usable(specs, lang):
    """Garde les polices présentes ET couvrant tous les caractères du corpus de la langue."""
    needed = set("".join(CORPUS[lang])) - {" "}
    return [s for s in specs if os.path.exists(s[0]) and covers(s, needed)]


def text_kwargs(lang):
    if lang in RTL:
        return {"direction": "rtl", "language": "ar"}
    return {}


def measure(font, text, lang):
    return font.getlength(text, **text_kwargs(lang))


def pick_lang(rng):
    langs = list(LANG_WEIGHTS)
    return rng.choices(langs, weights=[LANG_WEIGHTS[l] for l in langs])[0]


def build_text(rng, lang, font, max_w):
    """Assemble des phrases tirées au hasard jusqu'à remplir max_w pixels."""
    if max_w <= 0:
        return ""
    sentences = CORPUS[lang]
    if lang in NO_SPACE:
        pool = "".join(rng.sample(sentences, len(sentences)))
        units, sep = list(pool), ""
    else:
        words = []
        for s in rng.sample(sentences, len(sentences)):
            words.extend(s.split())
        # Un peu de rotation pour ne pas toujours commencer une phrase
        shift = rng.randrange(len(words))
        units, sep = words[shift:] + words[:shift], " "
    out = ""
    for u in units:
        cand = u if not out else out + sep + u
        if measure(font, cand, lang) > max_w:
            break
        out = cand
    return out


DECOY_TEMPLATES = [
    "The key for this challenge is {}",
    "The flag for this exercise is {}",
    "The password for this challenge is {}",
    "The flag of the previous challenge is {}",
]
FLAG_TEMPLATE = "The flag for this challenge is {}"


def make_decoy_value(rng):
    alphabet = "abcdefghijklmnopqrstuvwxyz0123456789"
    return "".join(rng.choice(alphabet) for _ in range(rng.randint(18, 28)))


# --------------------------------------------------------------------------- #
# Génération
# --------------------------------------------------------------------------- #
def generate(args):
    seed = args.seed
    if seed is None:
        seed = int.from_bytes(hashlib.sha256(args.flag.encode()).digest()[:8], "big")
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    W, H = args.width, args.height
    margin = 40

    for k in FONTS:
        FONTS[k] = usable(FONTS[k], k)
        assert FONTS[k], f"Aucune police disponible pour {k}"
        print(f"[{k}] {len(FONTS[k])} polices")

    img = Image.new("L", (W, H), 255)
    draw = ImageDraw.Draw(img)

    # --- Un seul bloc : lignes serrées, pleine largeur ---------------------
    lh = int(args.max_size * 1.2)
    nlines = (H - 2 * margin) // lh
    flag_line = rng.randint(nlines // 6, nlines - nlines // 6)
    # Écart minimal entre flag et leurres : 15 lignes sur l'image par défaut, réduit sur les
    # petites images (sinon la boucle ne trouve jamais de place et ne termine pas).
    gap = min(15, max(1, nlines // 8))
    decoy_lines = []
    n_decoys = 0 if args.no_decoys else 3
    for _ in range(10_000):
        if len(decoy_lines) >= n_decoys:
            break
        c = rng.randint(nlines // 10, nlines - nlines // 10)
        if abs(c - flag_line) > gap and all(abs(c - d) > gap for d in decoy_lines):
            decoy_lines.append(c)
    assert len(decoy_lines) == n_decoys, (
        f"Image trop petite pour placer {n_decoys} leurres ({nlines} lignes) : augmenter --height")

    solution = {}
    inner_w = W - 2 * margin

    for li in range(nlines):
        y_base = margin + li * lh + int(args.max_size * 1.0)

        special = None
        if li == flag_line:
            special = FLAG_TEMPLATE.format(args.flag)
            kind = "flag"
        elif li in decoy_lines:
            special = rng.choice(DECOY_TEMPLATES).format(make_decoy_value(rng))
            kind = "decoy"
        target = rng.uniform(0.2, 0.75) * inner_w  # position du segment spécial

        x = margin
        end = margin + inner_w
        while end - x > 30:
            remaining = end - x
            size = rng.randint(args.min_size, args.max_size)
            gray = rng.randint(0, 60)

            # Segment spécial (flag / leurre) : police et taille « ordinaires »
            if special is not None and x >= target:
                spec = rng.choice(FONTS["en"])
                font = load_font(spec, size)
                w = measure(font, special, "en")
                if w < remaining:
                    draw.text((x, y_base), special, font=font, fill=gray, anchor="ls")
                    if kind == "flag":
                        solution = {
                            "flag": args.flag,
                            "sentence": special,
                            "bbox_xyxy": [int(x), int(y_base - size), int(x + w), int(y_base + size * 0.3)],
                            "line_index": li,
                            "font": os.path.basename(spec[0]),
                            "font_size": size,
                        }
                    special = None
                    x += w + size * 0.4
                    continue

            lang = pick_lang(rng)
            spec = rng.choice(FONTS[lang])
            font = load_font(spec, size)
            seg_w = min(remaining, rng.randint(120, 650))
            if remaining - seg_w < 150:
                seg_w = remaining
            text = build_text(rng, lang, font, seg_w)
            if not text:
                x += 6
                continue
            w = measure(font, text, lang)
            if lang in RTL:
                draw.text((x + w, y_base), text, font=font, fill=gray, anchor="rs",
                          **text_kwargs(lang))
            else:
                draw.text((x, y_base), text, font=font, fill=gray, anchor="ls")
            x += w + size * 0.4

    # --- Bruit léger (difficulté « moyenne ») ------------------------------
    arr = np.asarray(img, dtype=np.float32).copy()
    if args.noise > 0:
        arr += np_rng.standard_normal(arr.shape, dtype=np.float32) * np.float32(args.noise)
    sx = ((np.arange(W, dtype=np.float32) - W / 2) / W) ** 2
    sy = ((np.arange(H, dtype=np.float32) - H / 2) / H) ** 2
    arr *= (1.0 - 0.03 * (sy[:, None] + sx[None, :])).astype(np.float32)
    np.clip(arr, 0, 255, out=arr)
    Image.fromarray(arr.astype(np.uint8), "L").save(args.out, compress_level=6)

    print(f"Image : {args.out}  ({W}x{H}, {nlines} lignes)")
    if args.solution:
        with open(args.solution, "w", encoding="utf-8") as f:
            json.dump(solution, f, ensure_ascii=False, indent=2)
        print(f"Solution : {args.solution}")
        print(json.dumps(solution, ensure_ascii=False))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--width", type=int, default=8000)
    p.add_argument("--height", type=int, default=8000)
    p.add_argument("--min-size", type=int, default=13)
    p.add_argument("--max-size", type=int, default=17)
    p.add_argument("--noise", type=float, default=0.0, help="écart-type du bruit gaussien (0 = aucun ; >1 alourdit beaucoup le PNG)")
    p.add_argument("--seed", type=int, default=None,
                   help="graine fixe (défaut : dérivée du flag, une image différente par flag)")
    p.add_argument("--flag", default="pyr-ctf{Pyr3n33s_H4yst4ck_Hunt3r}")
    p.add_argument("--no-decoys", action="store_true", help="désactive les fausses phrases-leurres")
    p.add_argument("--out", default="challenge.png")
    p.add_argument("--solution", default=None, help="chemin du JSON de solution (contient le flag)")
    generate(p.parse_args())


if __name__ == "__main__":
    main()