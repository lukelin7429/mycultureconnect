#!/usr/bin/env python3
"""
Build Dom Jones slide decks for mycultureconnect.org.

    python3 scripts/build_decks.py

Reads one JSON per deck from data/decks/ and writes:

    slides/index.html                 bilingual library (English first)
    slides/<slug>/index.html          the deck itself — no site chrome
    slides/<slug>/qr.svg              Padlet QR, generated locally

Deck pages carry no site navigation on purpose: you open one to project it in
a classroom, so the site menu would only be clutter.

Two kinds of deck live here: the 115 decks are built from typed slides (quiz,
game, video…) and are interactive; the 114 decks are the original pre-rendered
JPG sets and just page through their images.
"""
import html
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))



def download_row(slug):
    """Offline copies for the classroom PC — see scripts/export_decks.py.

    Classroom displays differ, and a browser is one more thing that can go wrong
    five minutes before an assembly. The PDF and PPTX are byte-identical in
    appearance on any machine, and the click-to-reveal answers survive as
    separate pages.
    """
    here = os.path.join(ROOT, 'slides', slug)
    have = [(ext, label) for ext, label in (('pdf', 'PDF'), ('pptx', 'PowerPoint'))
            if os.path.exists(os.path.join(here, f'{slug}.{ext}'))]
    if not have:
        return ''
    btns = ''.join(f'<a class="deck-dl-btn" href="{slug}.{ext}" download>⬇ {label}</a>'
                   for ext, label in have)
    return ('  <p class="deck-dl"><span class="deck-dl-lab">'
            '離線備用 · Offline backup for the classroom PC</span>' + btns + '</p>')

def _asset_version():
    """Hash of the deck assets, appended to their URLs so a fix never reaches a
    classroom as a stale cached file."""
    import hashlib
    h = hashlib.sha1()
    for rel in ("assets/css/deck.css", "assets/js/deck.js", "assets/js/deck-fit.js"):
        try:
            with open(os.path.join(ROOT, rel), "rb") as f:
                h.update(f.read())
        except FileNotFoundError:
            pass
    return h.hexdigest()[:8]


ASSET_V = _asset_version()
DECK_DIR = os.path.join(ROOT, "data", "decks")
OUT_DIR = os.path.join(ROOT, "slides")
LIB = "/slides/"


# How many items one slide may carry before it is split in two. A slide can only
# enlarge its text into the space it has (deck-fit.js): four true/false statements
# or eight sorting tiles leave no space, so the text stayed too small to read from
# the back of a classroom however the sizes were tuned. Same content, more slides.
PER_SLIDE = {"truefalse": ("items", 2), "sort": ("items", 4), "timeline": ("stops", 3)}


def paginate(slides):
    out = []
    for s in slides:
        key, size = PER_SLIDE.get(s["type"], (None, 0))
        rows = s.get(key) if key else None
        if not rows or len(rows) <= size:
            out.append(s)
            continue
        # even chunks: five timeline stops read better as 3 + 2 than as 3 + 1 + 1
        n = -(-len(rows) // size)
        per = -(-len(rows) // n)
        for i in range(n):
            part = dict(s)
            part[key] = rows[i * per:(i + 1) * per]
            part["part"] = (i + 1, n)
            if s["type"] == "timeline":
                part["is_last"] = i == n - 1
                if i < n - 1:
                    part.pop("note_en", None)      # the closing line belongs to the last part
            out.append(part)
    return out


def load_decks():
    if not os.path.isdir(DECK_DIR):
        return []
    out = []
    for fn in sorted(os.listdir(DECK_DIR)):
        if fn.endswith(".json"):
            with open(os.path.join(DECK_DIR, fn), encoding="utf-8") as f:
                d = json.load(f)
            d["slides"] = paginate(d["slides"])
            out.append(d)
    return out


IMG_DECKS_FILE = os.path.join(ROOT, "data", "decks-114.json")
VISIT_DIR = os.path.join(ROOT, "data", "visits")


def load_visits():
    """One bilingual run-of-day per school visit."""
    if not os.path.isdir(VISIT_DIR):
        return []
    out = []
    for fn in sorted(os.listdir(VISIT_DIR)):
        if fn.endswith(".json"):
            with open(os.path.join(VISIT_DIR, fn), encoding="utf-8") as f:
                out.append(json.load(f))
    return out


def load_image_decks():
    """The 114 decks: one folder of NN.jpg per deck, described in decks-114.json."""
    if not os.path.isfile(IMG_DECKS_FILE):
        return []
    with open(IMG_DECKS_FILE, encoding="utf-8") as f:
        raw = json.load(f)
    out = []
    ls = raw.get("life_story")
    if ls:
        out.append({**ls, "kind": "image", "year": "story",
                    "sub": ls.get("title_zh", "")})
    for d in raw.get("schools", []):
        out.append({**d, "kind": "image", "year": "114",
                    "sub": f'{d.get("school_en", "")} {d["school"]} · {d["date"]}'})
    for d in raw.get("templates", []):
        out.append({**d, "kind": "image", "year": "template",
                    "sub": "Reusable template · 通用範本"})
    return out


def write(rel, content):
    """Only touch the file when the bytes actually change.

    The offline PDF/PPTX are considered stale when they are older than
    index.html, so rewriting an unchanged page every run would make them look
    stale forever.
    """
    path = os.path.join(ROOT, rel.strip("/"), "index.html")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            if f.read() == content:
                return path
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


def e(s):
    return html.escape(str(s))


def ensure_webp():
    """Make a .webp beside every deck .png/.jpg that doesn't have an up-to-date one.

    Automatic so that dropping a new illustration into assets/img/decks/ is all
    anyone has to do. Skipped silently if Pillow isn't installed — the pages
    still work, they just fall back to the PNG.
    """
    try:
        from PIL import Image
    except ImportError:
        return 0
    made = 0
    folder = os.path.join(ROOT, "assets", "img", "decks")
    for name in sorted(os.listdir(folder)):
        stem, ext = os.path.splitext(name)
        if ext not in (".png", ".jpg"):
            continue
        png = os.path.join(folder, name)
        webp = os.path.join(folder, stem + ".webp")
        if os.path.exists(webp) and os.path.getmtime(webp) >= os.path.getmtime(png):
            continue
        Image.open(png).convert("RGB").save(webp, "WEBP", quality=82, method=6)
        made += 1
    return made


def picture(src, cls=""):
    """<picture> with a WebP source and the PNG as fallback.

    WebP is ~80% smaller, which is the difference between a slide appearing
    instantly and Dom waiting in front of a class. The PNG stays as the <img>
    so an old classroom PC still shows something.

    Never loading="lazy". Every slide of a deck WILL be shown in the next forty
    minutes, so deferring the download only moves the wait to the worst possible
    moment — Dom standing in front of a class. Without the attribute the browser
    fetches the whole deck while the first slide is already on screen.
    """
    webp = os.path.splitext(src)[0] + ".webp"
    has_webp = os.path.exists(os.path.join(ROOT, "assets", "img", "decks", webp))
    source = (f'<source type="image/webp" srcset="/assets/img/decks/{e(webp)}">'
              if has_webp else "")
    return (f'<picture{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>{source}'
            f'<img src="/assets/img/decks/{e(src)}" alt="" decoding="async"></picture>')


def art(s_):
    """Optional illustration. Any slide type can carry one — it renders as a
    right-hand panel and the text column narrows to make room."""
    if not s_.get("img"):
        return "", ""
    name = s_["img"]
    src = name if "." in name else name + ".png"
    return " has-art", f'<div class="hs-art">{picture(src)}</div>' 


def bi(en, zh, cls=""):
    c = f" {cls}" if cls else ""
    return f'<div class="hs-bi{c}"><span class="hs-en">{en}</span><span class="hs-zh">{zh}</span></div>'


# ---------------------------------------------------------------- slide types
def badge(d):
    """The round badge on the cover: the SDG number, or a heart for a
    character-education deck that belongs to no single goal."""
    if d.get("sdg"):
        return f'<div class="hs-badge"><span>SDG</span><b>{e(d["sdg"])}</b></div>'
    if d.get("badge"):  # a topic outside both, e.g. culture: {"icon": "🌎", "label": "CULTURE"}
        b = d["badge"]
        return f'<div class="hs-badge hs-badge--char"><b>{e(b["icon"])}</b><span>{e(b["label"])}</span></div>'
    return '<div class="hs-badge hs-badge--char"><b>♥</b><span>CHARACTER</span></div>'


def t_title(s, d):
    chips = "".join(bi(e(c["en"]), e(c["zh"]), "hs-chip") for c in s.get("chips", []))
    strip = "".join(
        f'<div class="hs-stat"><b>{e(x["num"])}</b>'
        f'<span class="hs-en">{e(x["en"])}</span><span class="hs-zh">{e(x["zh"])}</span></div>'
        for x in s.get("strip", []))
    acls, aimg = art(s)
    return f'''<div class="hs hs-title{acls}">{aimg}
  <div class="hs-titlerow">
    {badge(d)}
    <div class="hs-titletext"><h2>{e(d["title_en"])}</h2><p class="hs-zh-big">{e(d["title"])}</p></div>
  </div>
  <div class="hs-rule"></div>
  {bi(e(s["eyebrow_en"]), e(s["eyebrow_zh"]), "hs-eyebrow")}
  <div class="hs-chips">{chips}</div>
  <div class="hs-strip">{strip}</div>
  <div class="hs-school">{e(d["school_en"])} {e(d["school"])} · {e(d["date"])}</div>
</div>'''


def t_intro(s, d):
    lines = "".join(bi(e(x["en"]), e(x["zh"]), "hs-line") for x in s["lines"])
    acls, aimg = art(s)
    return f'''<div class="hs hs-intro{acls}">{aimg}
  <h3 class="hs-head">{e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <div class="hs-lines">{lines}</div>
  <div class="hs-ask">🙋 {bi(e(s["ask_en"]), e(s["ask_zh"]))}</div>
</div>'''


def t_video(s, d):
    small = " hs-video--compact" if s.get("compact") else ""  # 標題兩行時縮小影片框，免得說明被切掉
    return f'''<div class="hs hs-video{small}">
  <h3 class="hs-head">{e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <div class="hs-yt" data-yt="{e(s["yt"])}">
    <img src="https://i.ytimg.com/vi/{e(s["yt"])}/hqdefault.jpg" alt="">
    <button type="button" class="hs-play" aria-label="Play animation">▶</button>
  </div>
  <div class="hs-note">{bi(e(s["note_en"]), e(s["note_zh"]))}</div>
</div>'''


def t_standup(s, d):
    items = "".join(f'<li>{bi(e(x["en"]), e(x["zh"]))}</li>' for x in s["prompts"])
    return f'''<div class="hs hs-standup">
  <h3 class="hs-head">🙋 {e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <ol class="hs-prompts">{items}</ol>
  <div class="hs-punch">{bi(e(s["punch_en"]), e(s["punch_zh"]))}</div>
</div>'''


def t_topic(s, d):
    kws = "".join(f'<span class="hs-kw"><b>{e(k["en"])}</b>{e(k["zh"])}</span>'
                  for k in s.get("keywords", []))
    acls, aimg = art(s)
    return f'''<div class="hs hs-topic{acls}">{aimg}
  <h3 class="hs-head">{e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <p class="hs-body-en">{e(s["body_en"])}</p>
  <p class="hs-body-zh">{e(s["body_zh"])}</p>
  <div class="hs-kws">{kws}</div>
</div>'''


def t_quiz(s, d):
    letters = "ABCD"
    opts = "".join(
        f'<button type="button" class="hs-opt{" is-right" if i == s["answer"] else ""}">'
        f'<span class="hs-letter">{letters[i]}</span>'
        f'<span class="hs-en">{e(o["en"])}</span><span class="hs-zh">{e(o["zh"])}</span></button>'
        for i, o in enumerate(s["options"]))
    bonus = '<span class="hs-bonus">BONUS 加碼</span>' if s.get("bonus") else ""
    acls, aimg = art(s)
    return f'''<div class="hs hs-quiz{acls}" data-reveal-group>{aimg}
  <div class="hs-qbar"><span class="hs-qtag">🎮 Game Time! 遊戲時間</span>{bonus}
    <span class="hs-qn">Q{s["n"]}</span></div>
  <div class="hs-q">{bi(e(s["q_en"]), e(s["q_zh"]))}</div>
  <div class="hs-opts">{opts}</div>
  <div class="hs-explain">✅ {bi(e(s["explain_en"]), e(s["explain_zh"]))}</div>
  <div class="hs-tap">👆 Tap any option to reveal · 點任一選項公布答案</div>
</div>'''


def t_bigstat(s, d):
    acls, aimg = art(s)
    return f'''<div class="hs hs-bigstat{acls}">{aimg}
  <div class="hs-bignum">{e(s["num"])}</div>
  <h3 class="hs-bighead">{e(s["head_en"])}</h3>
  <p class="hs-bighead-zh">{e(s["head_zh"])}</p>
  <div class="hs-rule"></div>
  <div class="hs-lines">{bi(e(s["body_en"]), e(s["body_zh"]), "hs-line")}</div>
  <div class="hs-ask">❓ {bi(e(s["ask_en"]), e(s["ask_zh"]))}</div>
</div>'''


def part(s_):
    """ '1/2' beside the heading when a long slide was split (see paginate). """
    p = s_.get("part")
    return f' <i class="hs-part">{p[0]}/{p[1]}</i>' if p else ""


def t_truefalse(s, d):
    items = "".join(
        f'<button type="button" class="hs-tf">'
        f'<span class="hs-tfq">{bi(e(x["en"]), e(x["zh"]))}</span>'
        f'<span class="hs-tfa">{"⭕ TRUE" if x["answer"] else "❌ FALSE"}'
        f'<em>{e(x["note_en"])}<br>{e(x["note_zh"])}</em></span></button>'
        for x in s["items"])
    return f'''<div class="hs hs-tflist">
  <h3 class="hs-head">{e(s["head_en"])}{part(s)}<span>{e(s["head_zh"])}</span></h3>
  <div class="hs-tfs">{items}</div>
  <div class="hs-tap">👆 Tap each one to reveal · 點每一題公布答案</div>
</div>'''


def t_game(s, d):
    # A hint can be a plain string (a vocabulary prompt, always visible) or an
    # object carrying an answer — those must stay hidden until tapped, otherwise
    # the answer is printed on the slide and there is no game left to play.
    parts = []
    for h in s.get("hints", []):
        if isinstance(h, dict):
            mark = "👍" if h["a"] == "up" else "👎"
            parts.append(
                f'<button type="button" class="hs-hintbtn">'
                f'<span class="hs-hint-q"><b>{e(h["en"])}</b> {e(h["zh"])}</span>'
                f'<span class="hs-hint-a">{mark}</span></button>')
        else:
            parts.append(f'<span class="hs-hint">{e(h)}</span>')
    hints = "".join(parts)
    # long revealable items pack far better in two columns than as wrapping pills
    hints_cls = "hs-hints hs-hints-reveal" if any(isinstance(h, dict) for h in s.get("hints", [])) else "hs-hints"
    bonus = '<span class="hs-bonus">BONUS 加碼</span>' if s.get("bonus") else ""
    return f'''<div class="hs hs-game">
  <h3 class="hs-head">{e(s.get("icon", "🎯"))} {e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>{bonus}
  <div class="hs-rule-box">{bi(e(s["rule_en"]), e(s["rule_zh"]))}</div>
  <div class="{hints_cls}">{hints}</div>
  <div class="hs-target">{bi(e(s["target_en"]), e(s["target_zh"]))}</div>
</div>'''


def t_pairshare(s, d):
    return f'''<div class="hs hs-pair">
  <h3 class="hs-head">👥 {e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <div class="hs-prompt">{bi(e(s["prompt_en"]), e(s["prompt_zh"]))}</div>
  <div class="hs-sentence"><b>{e(s["sentence_en"])}</b><span>{e(s["sentence_zh"])}</span></div>
  <div class="hs-time">⏱ {bi(e(s["time_en"]), e(s["time_zh"]))}</div>
</div>'''


def t_rank(s, d):
    items = "".join(f'<div class="hs-rankitem"><b>{i+1}</b>{bi(e(x["en"]), e(x["zh"]))}</div>'
                    for i, x in enumerate(s["items"]))
    return f'''<div class="hs hs-rank" data-reveal-group>
  <h3 class="hs-head">✋ {e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <div class="hs-sub">{bi(e(s["sub_en"]), e(s["sub_zh"]))}</div>
  <div class="hs-ranks">{items}</div>
  <button type="button" class="hs-revealbtn">Reveal 公布</button>
  <div class="hs-explain">{bi(e(s["reveal_en"]), e(s["reveal_zh"]))}</div>
</div>'''


def t_action(s, d):
    items = "".join(f'<div class="hs-act"><b>{e(x["num"])}</b>{bi(e(x["en"]), e(x["zh"]))}</div>'
                    for x in s["items"])
    return f'''<div class="hs hs-action">
  <h3 class="hs-head">{e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <div class="hs-acts">{items}</div>
</div>'''


def t_phrases(s, d):
    items = "".join(f'<div class="hs-phrase"><b>{e(x["en"])}</b><span>{e(x["zh"])}</span></div>'
                    for x in s["items"])
    return f'''<div class="hs hs-phrases">
  <h3 class="hs-head">🗣 {e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <div class="hs-phraselist">{items}</div>
</div>'''


def t_padlet(s, d):
    return f'''<div class="hs hs-padlet">
  <h3 class="hs-head">💬 {e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <div class="hs-prompt">{bi(e(s["body_en"]), e(s["body_zh"]))}</div>
  <div class="hs-site">{e(s.get("site",""))}</div>
  <div class="hs-sentence"><b>{e(s["sentence_en"])}</b><span>{e(s["sentence_zh"])}</span></div>
</div>'''


MAP_BANDS = {"map-usa-taiwan.svg": (0.32, 0.80)}


def t_map(s, d, icon="🌏"):
    """Full-bleed map: the heading and the question sit on top of it, so none of
    the slide is wasted on letterbox bars beside a contained image."""
    photo = "" if s["img"].endswith(".svg") else " hs-map--photo"
    # the part of the picture that must stay in view (top, bottom, as shares of
    # its height): on the world map, the two pins and their labels
    band = MAP_BANDS.get(s["img"])
    keep = f' data-keep="{band[0]},{band[1]}"' if band else ""
    return f'''<div class="hs hs-map{photo}"{keep}>
  <div class="hs-mapimg">{picture(s["img"])}</div>
  <h3 class="hs-head">{e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <div class="hs-ask">{e(s.get("icon", icon))} {bi(e(s["ask_en"]), e(s["ask_zh"]))}</div>
</div>'''


def t_photo(s, d):
    """A real photograph, full-bleed — same frame as the map. Seeing their own
    campus on the screen does more for a class than any illustration."""
    return t_map(s, d, icon="📷")


def t_closing(s, d):
    acls, aimg = art(s)
    return f'''<div class="hs hs-closing{acls}">{aimg}
  <div class="hs-bigline">{s["big_en"]}</div>
  <div class="hs-bigline-zh">{e(s["big_zh"]).replace("&lt;br&gt;", "<br>")}</div>
  <div class="hs-rule"></div>
  <div class="hs-sign">{e(s["sign_en"])}<span>{e(s["sign_zh"])}</span></div>
</div>'''


# ------------------------------------------- 低年級版型（二年級用，英文近乎零基礎）
# 共同原則：抽象換成身體動作、答案一律點擊才出現、一頁只做一件事。
def t_tpr(s, d):
    """跟我做：一句目標句 ＋ 三個動作。低年級靠身體記英文，不靠翻譯。"""
    steps = "".join(
        f'<li><span class="hs-tprico">{e(x["icon"])}</span>{bi(e(x["en"]), e(x["zh"]))}</li>'
        for x in s["steps"])
    acls, aimg = art(s)
    return f'''<div class="hs hs-tpr{acls}">{aimg}
  <h3 class="hs-head">🙌 {e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <div class="hs-say"><b>{e(s["say_en"])}</b><span>{e(s["say_zh"])}</span></div>
  <ol class="hs-tprsteps">{steps}</ol>
</div>'''


def t_count(s, d):
    """數數：整排圖案數得出來，數字點擊才公布。"""
    n = int(s["n"])
    icon = e(s.get("icon", "🍚"))
    row = "".join(f'<span class="hs-cntitem">{icon}</span>' for _ in range(n))
    return f'''<div class="hs hs-count" data-reveal-group>
  <h3 class="hs-head">🔢 {e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <div class="hs-cntrow">{row}</div>
  <button type="button" class="hs-revealbtn">Count together 一起數</button>
  <div class="hs-explain hs-cntans"><b>{n}</b>{bi(e(s["say_en"]), e(s["say_zh"]))}</div>
  <div class="hs-tap">👆 {e(s["hint_en"])} · {e(s["hint_zh"])}</div>
</div>'''


def t_chant(s, d):
    """口訣：每一句配一個動作，唸三遍就記住了。"""
    lines = "".join(
        f'<li>{bi(e(x["en"]), e(x["zh"]))}'
        f'<span class="hs-chantdo">{e(x["do_en"])} · {e(x["do_zh"])}</span></li>'
        for x in s["lines"])
    acls, aimg = art(s)
    return f'''<div class="hs hs-chant{acls}">{aimg}
  <h3 class="hs-head">🎵 {e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <ol class="hs-chantlines">{lines}</ol>
  <div class="hs-punch">{bi(e(s["note_en"]), e(s["note_zh"]))}</div>
</div>'''


def t_people(s, d):
    """把大數字換成「我們班」：一排小人，點一下才有人變灰。"""
    total, mark = int(s["total"]), int(s["mark"])
    figs = "".join(
        f'<span class="hs-fig{" is-mark" if i < mark else ""}">{e(s.get("icon", "🧒"))}</span>'
        for i in range(total))
    return f'''<div class="hs hs-people" data-reveal-group>
  <h3 class="hs-head">👥 {e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <div class="hs-figs">{figs}</div>
  <button type="button" class="hs-revealbtn">Show me 讓我看看</button>
  <div class="hs-explain">{bi(e(s["reveal_en"]), e(s["reveal_zh"]))}</div>
  <div class="hs-tap">👆 {e(s["ask_en"])} · {e(s["ask_zh"])}</div>
</div>'''


def t_sort(s, d):
    """二選一分類：每一項點下去才公布屬於哪一邊（需要／想要、能再用／該回收）。
    中年級最需要的是分類思考，比是非題多一層判斷，又比開放題安全。"""
    items = "".join(
        f'<button type="button" class="hs-sortitem hs-side-{e(x["a"])}">'
        f'<span class="hs-sortico">{e(x.get("icon", "•"))}</span>'
        f'<span class="hs-sortq">{bi(e(x["en"]), e(x["zh"]))}'
        f'<span class="hs-sortans">→ {e(s["a_en"] if x["a"] == "a" else s["b_en"])}'
        f'<em>{e(s["a_zh"] if x["a"] == "a" else s["b_zh"])}</em></span></span></button>'
        for x in s["items"])
    few = " hs-sortitems--few" if len(s["items"]) <= 4 else ""
    return f'''<div class="hs hs-sort">
  <h3 class="hs-head">🗂 {e(s["head_en"])}{part(s)}<span>{e(s["head_zh"])}</span></h3>
  <div class="hs-sidebar">
    <span class="hs-side hs-side-a">{e(s["a_en"])}<em>{e(s["a_zh"])}</em></span>
    <span class="hs-side hs-side-b">{e(s["b_en"])}<em>{e(s["b_zh"])}</em></span>
  </div>
  <div class="hs-sortitems{few}">{items}</div>
  <div class="hs-tap">👆 {e(s["note_en"])} · {e(s["note_zh"])}</div>
</div>'''


def t_timeline(s, d):
    """時間軸：年份在上、事件在下，最後一站標成「現在」。講地方史、校史用。"""
    stops = s["stops"]
    items = "".join(
        f'<li class="{"is-now" if i == len(stops) - 1 and s.get("is_last", True) else ""}">'
        f'<b class="hs-tl-year">{e(x["year"])}</b><span class="hs-tl-dot"></span>'
        f'{bi(e(x["en"]), e(x["zh"]))}</li>'
        for i, x in enumerate(stops))
    note = (f'<div class="hs-punch">{bi(e(s["note_en"]), e(s["note_zh"]))}</div>'
            if s.get("note_en") else "")
    return f'''<div class="hs hs-timeline">
  <h3 class="hs-head">🕰 {e(s["head_en"])}{part(s)}<span>{e(s["head_zh"])}</span></h3>
  <ol class="hs-tl" style="--n:{len(stops)}">{items}</ol>
  {note}
</div>'''


def t_card(s, d):
    """卡片句型：畫面本身就是一張卡，每一行是可以照著填的英文句型。
    中高年級寫作最需要的不是題目，而是一個可以照抄結構的範本。"""
    lines = "".join(
        f'<li><span class="hs-en">{e(x["en"])}</span><span class="hs-zh">{e(x["zh"])}</span></li>'
        for x in s["lines"])
    acls, aimg = art(s)
    tip = (f'<div class="hs-cardtip">{bi(e(s["tip_en"]), e(s["tip_zh"]))}</div>'
           if s.get("tip_en") else "")
    return f'''<div class="hs hs-cardslide{acls}">{aimg}
  <h3 class="hs-head">✉️ {e(s["head_en"])}<span>{e(s["head_zh"])}</span></h3>
  <ol class="hs-card">{lines}</ol>
  {tip}
</div>'''


ZH_NUM = "零一二三四五六七八九十"


def t_interview(s, d):
    """學生採訪：題目先出現，學生問完、Dom 回答後再點開她的答案（學校會把答案挖空做學習單）。"""
    kws = "".join(f'<span class="hs-kw"><b>{e(k["en"])}</b>{e(k["zh"])}</span>'
                  for k in s.get("keywords", []))
    g = int(s["group"])
    return f'''<div class="hs hs-iv" data-reveal-group>
  <div class="hs-qbar"><span class="hs-qtag">🎤 {e(s["section_en"])} {e(s["section_zh"])}</span>
    <span class="hs-ivgroup">Group {g} 第{ZH_NUM[g]}組</span><span class="hs-qn">Q{s["n"]}</span></div>
  <div class="hs-q">{bi(e(s["q_en"]), e(s["q_zh"]))}</div>
  <button type="button" class="hs-revealbtn">Dom's answer · Dom 的回答</button>
  <div class="hs-ivans">
    <p class="hs-body-en">{e(s["a_en"])}</p>
    <p class="hs-body-zh">{e(s["a_zh"])}</p>
    <div class="hs-kws">{kws}</div>
  </div>
</div>'''


RENDER = {
    "title": t_title, "intro": t_intro, "video": t_video, "standup": t_standup,
    "topic": t_topic, "quiz": t_quiz, "bigstat": t_bigstat, "truefalse": t_truefalse,
    "game": t_game, "pairshare": t_pairshare, "rank": t_rank, "action": t_action,
    "map": t_map, "phrases": t_phrases, "padlet": t_padlet, "closing": t_closing,
    "tpr": t_tpr, "count": t_count, "chant": t_chant, "people": t_people,
    "sort": t_sort, "photo": t_photo, "timeline": t_timeline, "card": t_card,
    "interview": t_interview,
}


# ----------------------------------------------------------------- the pages
def deck_page(d):
    slides = []
    for s in d["slides"]:
        fn = RENDER.get(s["type"])
        if not fn:
            sys.exit(f"unknown slide type {s['type']!r} in {d['slug']}")
        slides.append(
            f'<div class="deck-slide"><div class="hs-canvas" data-theme="{d.get("theme","amber")}">'
            f'{fn(s, d)}<div class="hs-foot">{e(d["footer"])}</div></div></div>')
    n = len(slides)
    nl = "\n"
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(d["title_en"])} · {e(d["school_en"])} — My Culture Connect</title>
<meta name="description" content="Dom Jones bilingual assembly deck for {e(d["school_en"])} ({e(d["date"])}).">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/img/icon-32.png">
<link rel="icon" type="image/png" sizes="192x192" href="/assets/img/icon-192.png">
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/assets/css/deck.css?v={ASSET_V}">
</head>
<body class="deck-body">
<div class="deck">
  <div class="deck-top">
    <a class="deck-back" href="{LIB}">← Slide Library</a>
    <div class="deck-heading"><h1>{e(d["title_en"])}</h1>
      <div class="sub">{e(d["school_en"])} {e(d["school"])} · {e(d["date"])}</div></div>
    <div class="deck-pos-wrap"><b class="deck-pos">1</b> / {n}</div>
  </div>
  <div class="deck-stage">
    <div class="deck-track">
{nl.join(slides)}
    </div>
    <button class="deck-arrow prev" aria-label="Previous">&lsaquo;</button>
    <button class="deck-arrow next" aria-label="Next">&rsaquo;</button>
  </div>
  <div class="deck-progress"><div class="bar"></div></div>
  <p class="deck-hint">Swipe or use ← → to change slides · tap a question to reveal the answer</p>
{download_row(d["slug"])}
</div>
<script src="/assets/js/deck-fit.js?v={ASSET_V}"></script>
<script src="/assets/js/deck.js?v={ASSET_V}"></script>
</body>
</html>'''


def image_deck_page(d):
    n = int(d["count"])
    nl = "\n"
    slides = nl.join(
        f'<div class="deck-slide"><img src="{i:02d}.jpg" alt="{e(d["title"])} — slide {i}" '
        f'loading="{"eager" if i == 1 else "lazy"}"></div>' for i in range(1, n + 1))
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(d.get("title_en", d["title"]))} · {e(d.get("school_en", "Dom Jones"))} — My Culture Connect</title>
<meta name="description" content="Dom Jones bilingual assembly deck: {e(d.get("title_en", d["title"]))}.">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/img/icon-32.png">
<link rel="icon" type="image/png" sizes="192x192" href="/assets/img/icon-192.png">
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/assets/css/deck.css?v={ASSET_V}">
</head>
<body class="deck-body">
<div class="deck">
  <div class="deck-top">
    <a class="deck-back" href="{LIB}">← Slide Library</a>
    <div class="deck-heading"><h1>{e(d.get("title_en", d["title"]))}</h1>
      <div class="sub">{e(d["title"])} · {e(d["sub"])}</div></div>
    <div class="deck-pos-wrap"><b class="deck-pos">1</b> / {n}</div>
  </div>
  <div class="deck-stage">
    <div class="deck-track">
{slides}
    </div>
    <button class="deck-arrow prev" aria-label="Previous">&lsaquo;</button>
    <button class="deck-arrow next" aria-label="Next">&rsaquo;</button>
  </div>
  <div class="deck-progress"><div class="bar"></div></div>
  <p class="deck-hint">Swipe or use ← → to change slides</p>
</div>
<script src="/assets/js/deck-fit.js?v={ASSET_V}"></script>
<script src="/assets/js/deck.js?v={ASSET_V}"></script>
</body>
</html>'''


def visit_page(v):
    rows = []
    for it in v["items"]:
        when = (f'<span class="vp-period">{e(it["period_en"])}<em>{e(it["period_zh"])}</em></span>'
                if it.get("period_en") else "")
        klass = (f'<span class="vp-class">{e(it["class"])}</span>' if it.get("class") else "")
        deck = (f'<a class="vp-deck" href="{LIB}{it["deck"]}/">Open the slides 開啟簡報 →</a>'
                if it.get("deck") else
                f'<a class="vp-deck" href="{e(it["link"])}">{e(it["link_label"])} →</a>' if it.get("link") else "")
        detail = (f'<p class="vp-detail">{e(it["detail_en"])}<em>{e(it["detail_zh"])}</em></p>'
                  if it.get("detail_en") else "")
        note = (f'<p class="vp-note">{e(it["note_en"])} {e(it["note_zh"])}</p>'
                if it.get("note_en") else "")
        rows.append(f'''<li class="vp-item">
  <div class="vp-when"><b>{e(it["time"])}</b>{when}</div>
  <div class="vp-what">{klass}
    <h3>{e(it["label_en"])}</h3><p class="vp-zh">{e(it["label_zh"])}</p>
    {detail}{note}{deck}</div>
</li>''')
    nl = "\n"
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(v["school_en"])} · {e(v["date"])} — Run of Day</title>
<meta name="robots" content="noindex">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/img/icon-32.png">
<link rel="icon" type="image/png" sizes="192x192" href="/assets/img/icon-192.png">
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
<style>
  :root {{ --ink:#1b2321; --muted:#5f6d69; --key:#e2620f; --key2:#b8480a; --line:#e8e3d8; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; padding:26px 18px 60px; background:#fbf9f4; color:var(--ink);
    font:16px/1.6 -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif; }}
  em {{ font-style:normal; font-family:'PingFang TC','Apple LiGothic Medium','Microsoft JhengHei',sans-serif; }}
  .wrap {{ max-width:660px; margin:0 auto; }}
  .hd {{ border-bottom:3px solid var(--key); padding-bottom:16px; margin-bottom:8px; }}
  .hd h1 {{ font-size:1.8rem; margin:0; line-height:1.15; }}
  .hd .zh {{ font-family:'PingFang TC',sans-serif; font-size:1.15rem; color:var(--muted); }}
  .hd .when {{ margin-top:10px; font-weight:700; color:var(--key2); }}
  ul {{ list-style:none; margin:0; padding:0; }}
  .vp-item {{ display:flex; gap:16px; padding:20px 0; border-bottom:1px solid var(--line); }}
  .vp-when {{ flex:0 0 136px; }}
  .vp-when b {{ display:block; font-size:1.12rem; color:var(--key2); white-space:nowrap; }}
  .vp-period {{ display:block; margin-top:4px; font-size:.82rem; color:var(--muted); font-weight:700; }}
  .vp-period em {{ display:block; font-weight:400; }}
  .vp-what {{ flex:1; }}
  .vp-class {{ display:inline-block; background:var(--key); color:#fff; border-radius:999px;
    padding:2px 12px; font-size:.82rem; font-weight:800; margin-bottom:6px; }}
  .vp-what h3 {{ margin:0; font-size:1.14rem; line-height:1.25; }}
  .vp-zh {{ margin:2px 0 0; font-family:'PingFang TC',sans-serif; color:var(--muted); }}
  .vp-detail {{ margin:6px 0 0; color:var(--muted); font-size:.95rem; }}
  .vp-detail em {{ display:block; }}
  .vp-note {{ margin:6px 0 0; color:var(--muted); font-size:.88rem; font-style:italic; }}
  .vp-deck {{ display:inline-block; margin-top:10px; background:var(--key); color:#fff;
    text-decoration:none; border-radius:999px; padding:9px 20px; font-weight:700; font-size:.92rem; }}
  .vp-deck:hover {{ background:var(--key2); }}
  .foot {{ margin-top:20px; color:var(--muted); font-size:.9rem; }}
  .foot em {{ display:block; }}
  @media (max-width:520px) {{
    /* 手機上 136px 的時間欄會把「09:25 – 10:10」折成兩行，改成上下堆疊 */
    .vp-item {{ flex-direction:column; gap:8px; }}
    .vp-when {{ flex:none; display:flex; align-items:baseline; gap:10px; }}
    .vp-when b {{ font-size:1.05rem; white-space:nowrap; }}
    .vp-period {{ margin-top:0; }}
    .vp-period em {{ display:inline; margin-left:4px; }}
    .vp-deck {{ display:block; text-align:center; }}
  }}
  @media print {{ body {{ background:#fff; padding:0; }} .vp-deck {{ display:none; }} }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hd">
    <h1>{e(v["school_en"])}</h1>
    <div class="zh">{e(v["school"])}</div>
    <div class="when">{e(v["date"])} · {e(v["weekday_en"])} {e(v["weekday_zh"])}</div>
  </div>
  <ul>
{nl.join(rows)}
  </ul>
  <p class="foot">{e(v["footnote_en"])}<em>{e(v["footnote_zh"])}</em></p>
</div>
</body>
</html>'''


def library_page(decks):
    def card(d):
        interactive = d.get("kind") != "image"
        if interactive:
            cover = (f'<span class="dc-cover" data-theme="{d.get("theme","amber")}">'
                     f'<span class="dc-sdg">{("SDG " + e(d["sdg"])) if d.get("sdg") else (e(d["badge"]["lib"]) if d.get("badge") else "♥ Character 品格")}</span>'
                     f'<span class="dc-en">{e(d["title_en"])}</span>'
                     f'<span class="dc-zh">{e(d["title"])}</span></span>')
            sub = f'{e(d["school_en"])} {e(d["school"])} · {e(d["date"])}'
            cnt = f'{len(d["slides"])} slides · interactive →'
        else:
            cover = (f'<span class="dc-cover dc-photo">'
                     f'<img loading="lazy" src="{LIB}{d["slug"]}/01.jpg" alt="{e(d["title"])}"></span>')
            sub = e(d["sub"])
            cnt = f'{d["count"]} slides →'
        anchor = f' id="deck-{e(d["group"])}"' if d.get("group") else ""
        return f'''<a class="dcard" href="{LIB}{d["slug"]}/"{anchor}>
  {cover}
  <span class="dc-body"><b>{e(d.get("title_en", d["title"]))}</b>
    <span class="dc-zh-title">{e(d["title"])}</span>
    <span class="dc-sub">{sub}</span><span class="dc-cnt">{cnt}</span></span>
</a>'''

    order = ["115", "114", "story", "template"]
    labels = {
        "115": ("Academic Year 115 (2026–2027) · 115 學年度",
                "Interactive decks — questions reveal their answers when you tap them. 互動簡報，題目點一下公布答案。"),
        "114": ("Academic Year 114 (2025–2026) · 114 學年度",
                "The first school tour across Changhua County. 第一輪彰化縣校園巡迴。"),
        "story": ("Dom's Own Story · Dom 的故事", ""),
        "template": ("Reusable Templates · 通用範本", ""),
    }
    by = {}
    for d in decks:
        by.setdefault(str(d.get("year", "114")), []).append(d)

    groups = []
    for y in order:
        if not by.get(y):
            continue
        title, blurb = labels[y]
        note = f'<p class="muted" style="margin-top:-.6em">{blurb}</p>' if blurb else ""
        groups.append(f'''<section class="dgroup">
  <h2>{title}</h2>{note}
  <div class="dgrid">{"".join(card(d) for d in by[y])}</div>
</section>''')

    nl = "\n"
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Slide Library — Dom Jones School Tour · My Culture Connect</title>
<meta name="description" content="Every bilingual slide deck Dom Jones presents at school assemblies across Changhua County.">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/img/icon-32.png">
<link rel="icon" type="image/png" sizes="192x192" href="/assets/img/icon-192.png">
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noticia+Text:wght@400;700&family=Questrial&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/css/style.css">
<style>
  .dgroup {{ margin-bottom:60px; }}
  .dgroup h2 {{ font-size:1.5rem; margin-bottom:.5em; }}
  .dgrid {{ display:grid; grid-template-columns:repeat(3,1fr); gap:26px; margin-top:24px; }}
  .dcard {{ display:flex; flex-direction:column; background:#fff; border:1px solid #e7e7e7;
    border-radius:16px; overflow:hidden; text-decoration:none; color:var(--ink);
    box-shadow:0 8px 26px rgba(20,20,20,.07); transition:transform .28s, box-shadow .28s;
    scroll-margin-top:100px; }}
  .dcard:hover {{ transform:translateY(-6px); box-shadow:0 24px 50px rgba(245,130,32,.18);
    text-decoration:none; }}
  .dc-cover {{ aspect-ratio:16/9; display:flex; flex-direction:column; justify-content:center;
    gap:6px; padding:22px 24px; background:var(--c-bg); }}
  .dc-cover[data-theme="amber"]  {{ --c-bg:#fdf4e3; --c-key:#e2620f; --c-key2:#b8480a; --c-ink:#3a2a12; }}
  .dc-cover[data-theme="teal"]   {{ --c-bg:#093a4a; --c-key:#16a394; --c-key2:#8fd8d0; --c-ink:#eaf6f8; }}
  .dc-cover[data-theme="violet"] {{ --c-bg:#f5f0fb; --c-key:#7a3fc4; --c-key2:#5b2a9b; --c-ink:#2c1a48; }}
  .dc-cover[data-theme="sky"]    {{ --c-bg:#eaf6fd; --c-key:#1183b8; --c-key2:#0a6590; --c-ink:#0f2f46; }}
  .dc-cover[data-theme="leaf"]   {{ --c-bg:#eef6ec; --c-key:#2f7d3b; --c-key2:#1f5e2b; --c-ink:#17301c; }}
  .dc-photo {{ padding:0; background:#eee; }}
  .dc-photo img {{ width:100%; height:100%; object-fit:cover; display:block; }}
  .dc-sdg {{ align-self:flex-start; background:var(--c-key); color:#fff; border-radius:999px;
    padding:5px 15px; font-size:.78rem; font-weight:800; font-family:var(--eyebrow); }}
  .dc-en {{ font-family:var(--serif); font-size:1.55rem; color:var(--c-key2); line-height:1.1; }}
  .dc-zh {{ font-size:.98rem; color:var(--c-ink); opacity:.8; }}
  .dc-body {{ padding:22px 24px; display:flex; flex-direction:column; gap:5px; }}
  .dc-body b {{ font-family:var(--serif); font-weight:400; font-size:1.2rem; line-height:1.2; }}
  .dc-zh-title {{ font-size:1rem; color:var(--ink); opacity:.75; }}
  .dc-sub {{ color:var(--muted-2); font-size:.94rem; }}
  .dc-cnt {{ margin-top:8px; font-family:var(--eyebrow); color:var(--orange-dark);
    font-weight:700; font-size:.92rem; }}
  @media(max-width:880px) {{ .dgrid {{ grid-template-columns:1fr; }} }}
</style>
<link rel="stylesheet" href="/assets/css/search.css">
</head>
<body>
<header class="site-header"><div class="wrap">
  <a class="brand" href="/index.html">
    <img src="/assets/img/logo.png" alt="My Culture Connect logo">
    <span><b>My Culture Connect</b><span>Renshi · 人師教育協會</span></span>
  </a>
  <button class="nav-toggle" aria-label="Menu" aria-expanded="false"><span></span><span></span><span></span></button>
  <nav class="main">
    <a href="/index.html">Home</a>
    <a href="/team.html">Team</a>
    <a href="/partners.html">Partners</a>
    <a href="/opportunities.html">Opportunities</a>
    <a href="/school-tour.html" class="active">School Tour</a>
    <a href="/library/">Library</a>
    <a href="/contact.html">Contact</a>
  </nav>
</div></header>

<section class="page-hero">
  <div class="wrap">
    <a class="backlink" href="/dom-school-tour.html">← Dom Jones School Tour</a>
    <p class="eyebrow">Slide Library · 簡報庫</p>
    <h1>The decks Dom presents, slide by slide</h1>
    <p class="lead">Every bilingual deck Dom Jones uses in a Changhua classroom — swipe through
      on any device.</p>
    <p class="lead" style="color:var(--muted-2);font-size:1rem">
      Dom 在彰化每一場集會實際使用的雙語簡報，手機電腦都能左右滑動瀏覽。</p>
  </div>
</section>

<section>
  <div class="wrap">
{nl.join(groups)}
  </div>
</section>

<footer class="site-footer"><div class="wrap">
  <div class="cb-credit">
    © <span id="yr"></span> My Culture Connect · 人師教育協會. All rights reserved.<br>
    No. 136, Sec. 1, Wenyuan Rd., Beidou Township, Changhua County 521, Taiwan (R.O.C.)
  </div>
</div></footer>
<script src="/assets/js/main.js"></script>
<script defer src="/assets/js/search.js"></script>
</body>
</html>'''


def main():
    n = ensure_webp()
    if n:
        print(f"  ✓ {n} new .webp generated from .png")
    decks = load_decks()
    for d in decks:
        write(f"{LIB}{d['slug']}/", deck_page(d))
        print(f"  ✓ {d['slug']}  ({len(d['slides'])} slides, interactive)")

    img = load_image_decks()
    for d in img:
        write(f"{LIB}{d['slug']}/", image_deck_page(d))
    print(f"  ✓ {len(img)} image deck(s) from 114")

    for v in load_visits():
        write(f"/visits/{v['slug']}/", visit_page(v))
        print(f"  ✓ /visits/{v['slug']}/ (run of day)")

    alld = decks + img
    if not alld:
        sys.exit("no decks found")
    write(LIB, library_page(alld))
    print(f"  ✓ {LIB} (library, {len(alld)} decks)")

    # the offline PDF/PPTX are produced by a separate pass; say so when they are
    # missing or older than the page, otherwise the download buttons go stale
    stale = []
    for d in decks:
        here = os.path.join(ROOT, "slides", d["slug"])
        src = os.path.join(here, "index.html")
        outs = [os.path.join(here, f'{d["slug"]}.{x}') for x in ("pdf", "pptx")]
        if any(not os.path.exists(o) or os.path.getmtime(o) < os.path.getmtime(src)
               for o in outs):
            stale.append(d["slug"])
    if stale:
        print(f"  ! {len(stale)} deck(s) need offline files — "
              f"run: python3 scripts/export_decks.py")


if __name__ == "__main__":
    main()
