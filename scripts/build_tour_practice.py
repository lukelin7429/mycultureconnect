#!/usr/bin/env python3
"""Build the practice page for students who will guide Teacher Dom around their school.

    AZURE_SPEECH_KEY=... python3 scripts/build_tour_practice.py

A school writes a campus-tour script (who says what, at which stop) and asks for
a way for the student guides to practice it. Each data/tours/<slug>.json becomes
/preview/<slug>/index.html, in the same look as the "get ready" pages: tour
words with a listening game, then every line of the tour with a speaker button
and a star, grouped by guide and by stop, and a button that plays the whole tour.

Recordings and the page parts are shared with build_previews.py, so a line that
is already recorded there is never recorded twice.
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_previews as bp  # noqa: E402

e = bp.e

EXTRA_CSS = r"""
  .tp-roles { display:grid; gap:14px; grid-template-columns:repeat(auto-fit, minmax(240px, 1fr)); }
  .tp-role { background:var(--card); border-radius:20px; padding:18px 20px; box-shadow:0 8px 24px rgba(0,0,0,.06);
    border-top:6px solid var(--key); }
  .tp-role b { display:block; font-size:1.25rem; color:var(--key2); }
  .tp-role em { display:block; font-size:1rem; opacity:.8; }
  .tp-role ol { margin:10px 0 0; padding-left:1.3em; }
  .tp-role li { margin:3px 0; font-weight:600; }
  .tp-role li em { display:inline; margin-left:6px; font-weight:400; font-size:.92rem; }
  .tp-stop { margin:26px 0 10px; display:flex; align-items:center; gap:12px; font-size:1.18rem; }
  .tp-stop i { flex:none; font-style:normal; width:30px; height:30px; border-radius:9px; background:var(--key2); color:#fff;
    display:grid; place-content:center; font-size:.95rem; font-weight:800; }
  .tp-stop em { opacity:.7; font-size:1rem; }
  .tp-lead { margin:-2px 0 10px; opacity:.85; }
  .tp-lead em { display:block; font-size:.93rem; }
  .pv-read { padding:14px 16px; }
  .pv-rl .pv-star { width:38px; height:38px; font-size:1.1rem; }
  .tp-choices { margin:14px 0 0; padding:14px 16px; border-radius:18px; background:var(--bg); }
  .tp-choices p { margin:0 0 8px; font-weight:700; }
  .tp-choices p em { display:block; font-weight:400; font-size:.93rem; opacity:.8; }
"""


def stop_block(k, stop):
    lead = (f'<p class="tp-lead">{e(stop["lead_en"])}<em>{e(stop["lead_zh"])}</em></p>' if stop.get('lead_en') else '')
    rows = bp.line_rows(stop['lines'], start=k * 100, star=True, cls='pv-rl')
    extra = ''
    if stop.get('choices'):
        ch = stop['choices']
        extra = (f'<div class="tp-choices"><p>{e(ch["en"])}<em>{e(ch["zh"])}</em></p>'
                 f'<ul class="pv-lines pv-lines--plain">{bp.line_rows(ch["lines"], star=False)}</ul></div>')
    return (f'<h3 class="tp-stop"><i>{k}</i><span>{e(stop["en"])} <em>{e(stop["zh"])}</em></span></h3>'
            f'{lead}<ol class="pv-read">{rows}</ol>{extra}')


def page(tour):
    key, key2, bg, ink = bp.THEMES.get(tour.get('theme'), bp.THEMES['leaf'])
    secs, nav, n = [], [], 0

    def sec(en, zh, lead_en, lead_zh, body, extra='', short=None):
        nonlocal n
        n += 1
        lead = f'<p class="pv-lead">{e(lead_en)}<em>{e(lead_zh)}</em></p>' if lead_en else ''
        secs.append(f'<section class="pv-sec rv" id="s{n}"><h2><span>{n}</span>{e(en)}<em>{e(zh)}</em></h2>'
                    f'{lead}{extra}{body}</section>')
        if short:
            nav.append((short[0], short[1], n))

    # who says what
    k, roles = 0, []
    for part in tour['parts']:
        items = []
        for stop in part['stops']:
            k += 1
            items.append(f'<li>{k}. {e(stop["en"])}<em>{e(stop["zh"])}</em></li>')
        roles.append(f'<div class="tp-role"><b>{e(part["en"])}</b><em>{e(part["zh"])}</em><ol style="list-style:none;padding:0">{"".join(items)}</ol></div>')
    sec('How the Tour Works', '導覽怎麼進行', 'Two guides take Teacher Dom around the school. Find your part and practice your lines.',
        '兩位小小導覽員帶 Dom 老師參觀校園。找到你負責的段落，練熟你的台詞。',
        f'<div class="tp-roles">{"".join(roles)}</div>', short=('Tour', '導覽'))

    # tour words + listening game
    cards = []
    for i, w in enumerate(tour['words']):
        cards.append(f'<li class="pv-word rv" style="--i:{i}" data-id="w{i}" data-zh="{e(w["zh"])}" data-en="{e(w["en"])}">'
                     f'{bp.speak_btn(w["en"], "pv-say pv-say--card")}<b>{e(w["en"])}</b><em>{e(w["zh"])}</em>'
                     '<button type="button" class="pv-star" aria-label="I can say it" aria-pressed="false">★</button></li>')
    tools = ('<div class="pv-tools"><button type="button" class="pv-tool" id="all">▶ Play all<em>全部播放</em></button>'
             '<button type="button" class="pv-tool" id="slow" aria-pressed="false">🐢 Slow<em>慢速</em></button></div>')
    sec('Tour Words', '導覽單字', f'{len(cards)} words you will use on the tour. Tap a card to hear it, then say it three times.',
        f'導覽會用到的 {len(cards)} 個字。點卡片聽發音，跟著唸三次。',
        f'<ul class="pv-words">{"".join(cards)}</ul>', tools, short=('Words', '單字'))
    sec('Listening Game', '聽力小遊戲', 'Listen to a word. Tap what it means. Ten rounds — how many can you get?',
        '聽一個英文字，點出它的中文意思。一共十題，你能答對幾題？',
        '''<div class="pv-game" id="game">
  <div class="pv-game-top"><span id="g-round">Round 1 / 10</span><span id="g-score">★ 0</span></div>
  <button type="button" class="pv-game-play" id="g-play"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4z"/><path d="M16 9.2a4 4 0 0 1 0 5.6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><path d="M18.6 6.6a7.6 7.6 0 0 1 0 10.8" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg><span>Start<em>開始</em></span></button>
  <div class="pv-game-opts" id="g-opts"></div>
  <p class="pv-game-msg" id="g-msg" aria-live="polite"></p>
</div>''', short=('Game', '遊戲'))

    # the tour itself
    k = 0
    for pi, part in enumerate(tour['parts']):
        blocks = []
        for stop in part['stops']:
            k += 1
            blocks.append(stop_block(k, stop))
        play_all = ('<div class="pv-tools"><button type="button" class="pv-tool" id="story">▶ Play the whole tour<em>播放整段導覽</em></button></div>'
                    if pi == 0 else '')
        sec(part['en'], part['zh'], 'Listen to each line, then say it like a real guide: loud, slow, and with a smile. Tap the star when you can say it without looking.',
            '每一句先聽，再像真正的導覽員一樣說出來：大聲、慢慢說、面帶微笑。不看稿也會說了，就點星星。',
            ''.join(blocks), play_all, short=(part['en'].split('·')[-1].strip(), part['zh'].split('・')[-1].split('（')[0]))

    navhtml = ''.join(f'<a href="#s{i}">{e(en)}<em>{e(zh)}</em></a>' for en, zh, i in nav)
    css = (bp.CSS + EXTRA_CSS).replace('KEY2', key2).replace('KEY', key).replace('BG', bg).replace('INK', ink)
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tour Practice: {e(tour["title_en"])} · {e(tour["school_en"])} — My Culture Connect</title>
<meta name="description" content="Practice the English campus tour before Teacher Dom visits {e(tour["school_en"])}.">
<meta name="robots" content="noindex">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/img/icon-32.png">
<link rel="icon" type="image/png" sizes="192x192" href="/assets/img/icon-192.png">
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
<style>{css}</style>
</head>
<body>
<header class="pv-hero"><div class="wrap">
  <span class="pv-tag">Tour Practice<em>導覽練習</em></span>
  <h1>{e(tour["title_en"])}</h1>
  <div class="zh">{e(tour["title"])}</div>
  <div class="pv-meta">{e(tour["school_en"])} {e(tour["school"])} · Student Guides 小小導覽員 · {e(tour["date"])}
    <em>Teacher Dom 來訪之前，先把你的導覽詞練熟。</em></div>
  <ul class="pv-how">
    <li>🔊 Tap to listen<em>點一下，聽發音</em></li>
    <li>🗣 Say it out loud<em>跟著大聲唸</em></li>
    <li>★ Tap the star when you can say it<em>會說了，就點星星</em></li>
  </ul>
</div></header>

<div class="pv-bar"><div class="wrap">
  <span class="pv-count"><span id="n">0</span> / <span id="t">0</span> ★<em>我會說了</em></span>
  <div class="pv-track"><div class="pv-fill" id="fill"></div></div>
</div><nav class="pv-nav wrap">{navhtml}</nav></div>

<main class="wrap">
{"".join(secs)}
<div class="pv-done rv"><b>You are ready to be a guide!</b><em>你準備好當導覽員了！</em></div>
</main>

<footer class="pv-foot wrap">Made for {e(tour["school_en"])} by <a href="/">My Culture Connect</a> 人師教育協會</footer>
<script>{bp.JS.replace("SLUG", tour["slug"])}</script>
</body>
</html>
'''


def main():
    built = 0
    for path in sorted(glob.glob(os.path.join(bp.ROOT, 'data', 'tours', '*.json'))):
        with open(path, encoding='utf-8') as f:
            tour = json.load(f)
        print(f'  {tour["slug"]}')
        out = os.path.join(bp.ROOT, 'preview', tour['slug'], 'index.html')
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, 'w', encoding='utf-8') as f:
            f.write(page(tour))
        built += 1
    print(f'{built} tour practice page(s) -> /preview/<slug>/')
    if not bp.KEY:
        print('  (AZURE_SPEECH_KEY not set: no new recordings were made)', file=sys.stderr)


if __name__ == '__main__':
    main()
