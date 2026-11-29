"""英語・ポルトガル語の柔術の区分名（IBJJF・ASJJF など）を、JBJJF と同じ日本語の書き方に直す（template/app.js の divNorm と同じ決まり）"""
import re

EBELT = [('白', r'\b(white|branca)\b'), ('灰', r'\b(gr[ae]y|cinza)\b'), ('黄', r'\b(yellow|amarela)\b'), ('オレンジ', r'\b(orange|laranja)\b'),
         ('緑', r'\b(green|verde)\b'), ('青', r'\b(blue|azul)\b'), ('紫', r'\b(purple|roxa)\b'), ('茶', r'\b(brown|marrom)\b'), ('黒', r'\b(black|preta)\b')]
EWT = [('ライトフェザー級', r'light[\s-]*feather|pluma'), ('ミディアムヘビー級', r'medium[\s-]*heavy|meio[\s-]*pesado'),
       ('スーパーヘビー級', r'super[\s-]*heavy|super[\s-]*pesado'), ('ウルトラヘビー級', r'ultra[\s-]*heavy|pesad[ií]ssimo'),
       ('オープンクラス', r'open|absolut'), ('ルースター級', r'rooster|\bgalo\b'), ('フェザー級', r'feather|\bpena\b'),
       ('ライト級', r'\blight\b|\bleve\b'), ('ミドル級', r'middle|m[eé]dio'), ('ヘビー級', r'heavy|pesado')]
MAGE = {30: 1, 35: 2, 36: 2, 40: 3, 41: 3, 45: 4, 46: 4, 50: 5, 51: 5, 55: 6, 56: 6, 60: 7, 61: 7}


def div_ja(raw):
    s = str(raw or '').strip()
    if not s or re.search(r'[ぁ-んァ-ヶ一-龥]', s):
        return s
    kg = (re.search(r'\(([^)]*(?:kg|lb)[^)]*)\)', s, re.I) or [None, ''])[1]
    t = re.sub(r'\([^)]*\)', ' ', s)
    fem = re.search(r'\b(female|feminino|women)\b', t, re.I)
    belt = next((j for j, r in EBELT if re.search(r, t, re.I)), '')
    wt = next((j for j, r in EWT if re.search(r, t, re.I)), '')
    age = ''
    if m := re.search(r'\bmaster\s*(\d+)', t, re.I):
        age = 'マスター' + str(MAGE.get(int(m.group(1)), int(m.group(1))))
    elif re.search(r'\bmaster\b', t, re.I):
        age = 'マスター'
    elif m := re.search(r'\bsenior\s*(\d+)', t, re.I):
        age = 'シニア' + m.group(1)
    elif m := re.search(r'\bjuvenil(?:e)?\s*(\d)?', t, re.I):
        age = 'ジュブナイル' + (m.group(1) or '')
    elif re.search(r'\b(adult|adulto)\b', t, re.I):
        age = 'アダルト'
    elif m := re.search(r'\bteen\s*(\d)?', t, re.I):
        age = 'ティーン' + (m.group(1) or '')
    elif m := re.search(r'\bjunior\s*(\d)?', t, re.I):
        age = 'ジュニア' + (m.group(1) or '')
    elif m := re.search(r'\bpee[\s-]*wee\s*(\d)?', t, re.I):
        age = 'ピーウィー' + (m.group(1) or '')
    elif m := re.search(r'\b(infant|kids?|mirim|infantil)\s*(\d)?', t, re.I):
        age = 'キッズ' + (m.group(2) or '')
    if not (belt or wt or age):
        return s
    return (('女子' if fem else '') + age + (belt + '帯' if belt else '') + (' ' + wt if wt else '') + (f'（{kg}）' if kg else '')).strip()
