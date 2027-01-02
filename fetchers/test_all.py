"""取り込みプログラムが、保存してある本物の公式ページ（tests/）を正しく読めるか確かめる。
公式サイトの作りが変わったときは、新しいページを tests/ に保存し直し、ここの確認も合わせて直す。"""
import glob, os, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
from common import text_lines
import pancrase, deep, shooto, rizin, grachan, wardog, upcoming

def read(n): return open(os.path.join(here, 'tests', n), encoding='utf-8', errors='replace').read()

ev, b = pancrase.parse(text_lines(read('pancrase_368.html')), 'x')
assert ev['date'] == '2026-11-08' and ev['name'] == 'PANCRASE 368' and len(b) == 11, (ev, len(b))
assert b[0]['fighter1'] == '菊入正行' and b[0]['winner'] == '1' and b[0]['round'] == '2' and b[0]['time'] == '2:21'
# 公式の「TO/…」「TS/…」「判定/3-0」は data/core と同じ「一本（…）」「判定3-0」にそろえる（作業5 2026-12-23）
assert [x['method'] for x in b][:4] == ['TKO（グラウンドのパンチ）', '判定0-3', 'TKO（肋骨の負傷）', '一本（三角絞め）'], [x['method'] for x in b]
assert [x['method'] for x in b if x['fighter1'] == 'ギレルメ・ナカガワ'] == ['一本（肩固め）']
assert pancrase.tidy_method('TO/スコティッシュツイスター') == '一本（スコティッシュツイスター）' and pancrase.tidy_method('ドクターストップ') == 'ドクターストップ'
ev, b = deep.parse(text_lines(read('deep_133.html')), 'x')
assert ev['date'] == '2026-09-13' and ev['name'] == 'DEEP 133 IMPACT' and len(b) == 8, (ev, len(b))
assert b[1]['fighter2'] == '新井丈' and b[1]['winner'] == '2' and b[1]['time'] == '1:42'
ev, b = deep.parse(text_lines(read('deep_134.html')), 'x')   # 勝ちの印が「￮」の大会
assert ev['name'] == 'DEEP 134 IMPACT' and len(b) == 10 and all(x['winner'] in ('1', '2') for x in b), (ev, len(b))
assert [x for x in b if x['match_no'] == 1][0]['method'] == '判定3-0'
ev, b = deep.parse(text_lines(read('deep_tokyo_impact_2026_6th.html')), 'x')   # 番号の無い見出し「セミファイナルファイナル DEEPフェザー級 5分3R」（106回目）
assert ev['date'] == '2026-12-13' and len(b) == 14 and [(x['match_no'], x['fighter2'], x['winner']) for x in b[:2]] == [(12, '石坂空志', '1'), (11, '透暉鷹', '2')], (ev, [(x['match_no'], x['fighter1']) for x in b])
assert [(x['method'], x['round'], x['time']) for x in b if x['match_no'] == 7][0] == ('一本（RNC）', '2', '4:42')   # 「2R 4分42秒 …」の形。技の名前だけの決まり手は「一本（…）」に（作業5 2026-12-23）
ev, b = deep.parse(text_lines(read('deep_osaka_impact_2026_6th.html')), 'x')   # 【試合結果】の見出しが無い・負けの印「⚫︎」・第1〜3試合に番号が無い（作業11 2026-12-27）
assert ev['date'] == '2026-12-26' and ev['name'] == 'DEEP OSAKA IMPACT 2026 6th ROUND' and len(b) == 13, (ev, len(b))
assert [(x['match_no'], x['fighter1'], x['winner']) for x in b[:1]] == [(11, '切嶋龍輝', '2')] and [x['match_no'] for x in b[8:11]] == [3, 2, 1], [(x['match_no'], x['fighter1']) for x in b]
ev, b = deep.parse(text_lines(read('deep_osaka_impact_2026_7th.html')), 'x')   # 【中止対戦カード】の下のオープニングファイトも読む（作業11 2026-12-27）
assert ev['name'] == 'DEEP OSAKA IMPACT 2026 7th ROUND' and len(b) == 10 and (b[-1]['fighter1'], b[-1]['winner'], b[-1]['method']) == ('加藤礼人', '1', '判定2-1'), [(x['match_no'], x['fighter1']) for x in b]
ev, b = shooto.parse(read('shooto_299.html'), 'x')
assert ev['date'] == '2026-06-28' and len(b) == 10, (ev, len(b))
assert b[0]['winner'] == '2' and b[1]['method'] == '一本（三角絞め）' and b[1]['time'] == '2:19'
# オープニングファイト（DEEP「OP第2試合」「オープニング第1試合」・修斗「【OP2】」）は番号を空に（本戦の第1・2試合と重なっていた。作業5 2027-01-01）
ev, b = deep.parse(text_lines(read('deep_tokyo_impact_2026_6th.html')), 'x')
assert [(x['match_no'], x['fighter1']) for x in b][-3:] == [(1, '窪田大羅'), (None, '森谷風真'), (None, 'サンシャイン')], [(x['match_no'], x['fighter1']) for x in b]
ev, b = deep.parse(text_lines(read('deep_osaka_impact_2026_6th.html')), 'x')
assert [x['match_no'] for x in b][-5:] == [3, 2, 1, None, None], [x['match_no'] for x in b]
ev, b = shooto.parse(read('shooto_272.html'), 'x')
assert [(x['match_no'], x['fighter1']) for x in b][:3] == [(None, '森 秀翔'), (None, '小山 丈太郎'), (1, '水本 悠我')], [(x['match_no'], x['fighter1']) for x in b]
assert (ev['name'], ev['venue']) == ('プロ修斗12月6日山口大会『TORAO41』', '山口・KDDI維新ホール'), ev   # 公式の大会名称の欄が「会場 主催：…」だけのとき（作業5 2027-01-01）
ev, b = rizin.parse(read('rizin_53.html'), 'x')
assert ev['date'] == '2026-05-10' and ev['name'] == 'RIZIN.53' and len(b) >= 10, (ev, len(b))
assert rizin.dec_time('判定3-0', 'RIZIN MMAルール：5分 3R（61.0kg）', '3') == '5:00'
assert rizin.dec_time('判定2-1', 'RIZIN甲子園 MMA特別ルール 3分2R', '2') == '3:00'
assert rizin.dec_time('判定3-0', 'RIZIN MMAルール：5分 3R（61.0kg）', '2') == ''   # ラウンド数が合わない
assert rizin.dec_time('KO', 'RIZIN MMAルール：5分 3R', '3') == ''
assert rizin.RES.match('3R 40秒 KO（スタンドパンチ）').group(4) == '40'
assert b[0]['winner'] == '2' and b[0]['round'] == '1' and b[0]['time'] == '2:08'
ev, b = grachan.parse(text_lines(read('grachan_86.html')), 'x')
assert ev['name'] == 'GRACHAN86' and len(b) == 8, (ev, len(b))
assert b[0]['fighter1'] == '岡田達朗' and b[0]['winner'] == '2' and b[0]['round'] == '2' and b[0]['time'] == '1:09'
assert grachan.list_items(read('grachan_result_list.html'))[1][:2] == ('https://grachan.jp/grachan86-result/', '2026-10-25')
# 2026年12月（GRACHAN87）からの書き方：「▼第1試合｜階級 5分2R 延長1R」「2R 3分41秒 トゥホールド（タップアウト）」「延長R 0分10秒 …」、結果の次の行に説明
ev, b = grachan.parse(text_lines(read('grachan_87.html')), 'x')
assert ev['name'] == 'GRACHAN87' and len(b) == 13, (ev, len(b))
_b = {x['match_no']: x for x in b}
# 見出しが2行（「▼第13試合｜メインイベント①」の次の行に「ライト級暫定王者決定戦 5分3R」）の試合も読む
assert (_b[13]['fighter2'], _b[13]['winner'], _b[13]['round'], _b[13]['weight']) == ('岡野裕城', '2', '3', 'ライト級暫定王者決定戦 5分3R'), _b[13]
assert (_b[14]['fighter2'], _b[14]['method'], _b[14]['time']) == ('藏ノ介', 'TKO（グラウンドでのパンチ）', '2:32'), _b[14]
assert (_b[1]['fighter2'], _b[1]['winner'], _b[1]['method'], _b[1]['round'], _b[1]['time'], _b[1]['gym2']) == ('堤成矢', '2', '一本（トゥホールド）', '2', '3:41', 'MASTER JAPAN FUKUOKA'), _b[1]
assert (_b[2]['method'], _b[2]['round']) == ('判定3-0', '2'), _b[2]
assert (_b[6]['fighter2'], _b[6]['round'], _b[6]['time']) == ('丸山大輝', '3', '1:25'), _b[6]
assert (_b[8]['winner'], _b[8]['round'], _b[8]['time']) == ('2', '3', '0:10'), _b[8]
assert 5 not in _b   # 試合中止
ev, b = wardog.parse(text_lines(read('wardog_59.html')), 'x')
assert ev['name'] == 'WARDOG.59' and ev['date'] == '2026-11-08' and len(b) >= 10, (ev, len(b))
assert b[-1]['fighter1'] == '浅野こうき' and b[-1]['winner'] == '1' and b[-1]['time'] == '4:07'
rows = upcoming.parse_efight_month(read('efight_202612.html'))
assert any(r[1] == 'DEEP 135 IMPACT' and r[0] == '2026-12-13' for r in rows), rows
assert upcoming.promo_of('DEEP 135 IMPACT') == 'DEEP' and upcoming.promo_of('DEEP☆KICK 81') == '' and upcoming.promo_of('PANCRASE 369') == 'パンクラス'
v, c = upcoming.parse_efight_event(read('efight_event.html'))
assert len(c) == 9 and c[0][0] == 'イリー・プロハースカ', c[:2]
# トーナメントの「参戦選手」の番号つきの一覧は対戦にしない（PANCRASE BLOOD.13 で 1: 猿魔 / 2: 今井洋希 を組にしていた。作業5 2027-01-03）
assert upcoming.cards_from_lines(['対戦カード', '【第33回ネオブラッド・トーナメント参戦選手】', '▼ストロー級', '1: 猿魔 （パラエストラ大阪）', '2: 今井洋希 (禅道会)', '3: 檀原諒平 (禅道会)', '▼フェザー級', '1: 林田大寿 (坂口道場一族)', '2: 山田浩平 (ハイブリッドレスリング八戸)']) == []
assert upcoming.cards_from_lines(['【対戦カード】', '▼フライ級 5分3R', '1: 山田太郎', '2: 鈴木次郎']) == [['山田太郎', '鈴木次郎', 'フライ級 5分3R']]
print('今後の予定：参戦選手の一覧を対戦にしない ok（作業5）')
# RIZIN 公式の大会情報の一覧と大会ページ（2027年の大会が今後の予定に無かった。作業5 2027-01-02 58回目）
_rl = upcoming.parse_rizin_list(read('rizin_event_list.html'))
assert _rl[:4] == [['2027-05-29', '超RIZIN.7', ''], ['2027-04-24', 'RIZIN.56', ''], ['2027-03-27', 'RIZIN WORLD SERIES in HAWAII', ''], ['2027-03-06', 'RIZIN LANDMARK 17 in KAGAWA', 'https://jp.rizinff.com/_ct/17879214']], _rl[:4]
# ゴング格闘技の予定表から消えた大会（Lemino修斗.11 → THE ACE.1）は外す・THE ACE は MMA の大会（作業5 2027-01-02 58回目）
assert upcoming.promo_of('THE ACE.1') == 'THE ACE' and upcoming.promo_of('NTTドコモ presents THE ACE.1') == 'THE ACE'
_gu = 'https://gonkaku.jp/events?event%5Bmonth%5D=1&event%5Byear%5D=2027'
upcoming.GONKAKU_OK.add(_gu)
_got = [('ゴング格闘技', [{'d': '2027-01-22', 'n': 'THE ACE.1', 'p': 'THE ACE', 'c': [], 'src': [_gu]}])]
_mg = upcoming.drop_gone(upcoming.merge([{'d': '2027-01-22', 'n': 'Lemino修斗.11', 'p': '修斗', 'c': [], 'src': [_gu]}, {'d': '2027-01-31', 'n': 'プロ修斗公式戦', 'p': '修斗', 'c': [], 'src': [_gu, 'x']}], _got), _got)
assert sorted(e['n'] for e in _mg) == ['THE ACE.1', 'プロ修斗公式戦'], _mg
upcoming.GONKAKU_OK.clear()
v, c = upcoming.parse_rizin_event(read('rizin_landmark17.html'))
assert v == 'あなぶきアリーナ香川' and [x[:2] for x in c] == [['トニー・ララミー', '伊藤裕樹'], ['イルホム・ノジモフ', '野村駿太'], ['カルシャガ・ダウトベック', '木村柊也'], ['萩原京平', '千春']] and c[0][2].startswith('フライ級タイトルマッチ'), (v, c)
# 同じ日の昼・夜の2大会（DEEP OSAKA IMPACT 2026 6th・7th）に、番号の無い eFight の大会のカードを違う方へ入れない（作業8 2026-12-27）
_ef = {'d': '2026-12-26', 'n': 'DEEP OSAKA IMPACT', 'p': 'DEEP', 'c': [['延命そら', '小川道的', ''], ['甲', '乙', '']], 'src': ['ef']}
_m = upcoming.merge([], [('eFight', [_ef]), ('DEEP', [{'d': '2026-12-26', 'n': 'DEEP OSAKA IMPACT 2026 6th ROUND', 'p': 'DEEP', 'c': [['延命そら', '小川道的', '']], 'src': ['6']},
                                                     {'d': '2026-12-26', 'n': 'DEEP OSAKA IMPACT 2026 7th ROUND', 'p': 'DEEP', 'c': [['ストラッサー起一', '真野アミル', '']], 'src': ['7']}])])
assert sorted((x['n'][-9:], x['c'][0][0]) for x in _m) == [('6th ROUND', '延命そら'), ('7th ROUND', 'ストラッサー起一')], _m
import shootboxing   # シュートボクシング公式の結果ページの名前・所属（古いページは所属が名前の（ ）の中。肩書き・国名は所属にしない）
assert shootboxing.split_name('菅原悠次（シーザージム/SB日本ライト級1位）', '') == ('菅原悠次', 'シーザージム')
assert shootboxing.split_name('MASAYA（シーザージム/SB日本スーパーライト級1位）※松花征也から改名', '') == ('MASAYA', 'シーザージム')
assert shootboxing.split_name('郷野聡寛（フリー/PRIDEウェルター級GP2006第3位）', '') == ('郷野聡寛', '')
assert shootboxing.split_name('黄智軒（＝ジャスティン・ウォン・チーヒン）', 'MCSF') == ('黄智軒', 'MCSF')
assert shootboxing.gym('タイ/コーンパサージム/プロムエタイ協会南部王者') == 'コーンパサージム'
assert shootboxing.gym('COMRADE）※プロデビュー戦') == 'COMRADE' and shootboxing.gym('タイ') == ''
assert shootboxing.gym('Unit-K/バンゲリングベイ・スピリット') == 'Unit-K/バンゲリングベイ・スピリット'
# 「延長3R判定」の 3 は延長の何ラウンド目か：本戦のラウンド数が分かれば通しのラウンドにし、分からなければ空にする
assert shootboxing.ext_round('3', 'エキスパートクラスルール3分3R延長無制限R') == '6'
assert shootboxing.ext_round('3', 'エキスパートクラスルール 3分5R延長無制限R ※ヒジ打ちあり') == '8'
assert shootboxing.dec_round('判定3-0', '57.0kg契約 / STCJr ルール 2分2R延長なし', '判定3-0　※20-19、20-18、20-18') == ('2', '2:00')
assert shootboxing.dec_round('判定3-0', 'STC チャンピオンカーニバル2026 1分30秒2R延長なし', '判定3-0') == ('2', '1:30')
assert shootboxing.dec_round('判定3-0', 'エキスパートクラスルール 3分3R延長無制限R', '判定3-0') == ('', '')   # 延長ありで採点なし
assert shootboxing.dec_round('判定3-0', 'エキスパートクラスルール 3分3R延長無制限R', '3R 判定3-0', '3') == ('3', '3:00')   # 本戦の最終ラウンドの判定と書かれている
assert shootboxing.dec_round('判定2-0', 'MAX FCルール 2分3R延長1R', '判定2-0 ※30-29、30-30、30-27') == ('3', '2:00')
assert shootboxing.dec_round('判定3-0', 'アマチュアS-2クラス特別ルール 2分3R延長1分1R', '判定3-0 ※三者とも20-18') == ('', '')   # 試合時間が2つ
assert shootboxing.dec_round('延長判定3-0', '3分3R延長無制限R', '延長判定3-0 ※10-9') == ('', '')
assert shootboxing.ext_round('1', 'メインイベント ＳＢ日本Ｓ・バンタム級 / ２分×３Ｒ（ＥＸ２分×１Ｒ）') == '4'
assert shootboxing.ext_round('1', 'SBエキスパートクラス特別ルール（3分×5ラウンド：延長無制限ラウンド）') == '6'
assert shootboxing.ext_round('1', 'エキスパートクラス特別ルール') == ''
print('見本ページの読み取り: すべて正常')
import jbjjf_bracket   # JBJJF のトーナメント表（第15回全日本マスター柔術選手権 2021年9月24日 1マット）
bb = jbjjf_bracket.usable(jbjjf_bracket.parse(os.path.join(here, 'tests', 'jbjjf_bracket_20210924.csv')))
x = [b for b in bb if b['match_no'] == '2'][0]
assert (x['f1'], x['f2'], x['winner'], x['round']) == ('藤原靖典', '長屋英一', '2', '準々決勝'), x
x = [b for b in bb if b['match_no'] == '12'][0]
assert (x['f1'], x['f2'], x['winner'], x['round']) == ('中村圭太', 'Sergey Vedenev', '1', '決勝'), x
assert not [b for b in bb if b['n'] <= 3]
# 勝ち上がりの印の書き間違い（「5」）：第11回関西柔術オープン（2022年3月6日）アダルト白帯オープンクラス。試合46の勝者の印が「5」
bb = jbjjf_bracket.parse(os.path.join(here, 'tests', 'jbjjf_bracket_20220306.csv'))
x = {b['match_no']: b for b in bb if b['division'] == 'アダルト白帯オープンクラス'}
assert (x['52']['f1'], x['52']['f2'], x['52']['winner']) == ('前薗渓', '近藤高寅', '1'), x['52']
assert (x['53']['f1'], x['53']['f2'], x['53']['winner']) == ('越智柊一朗', '早川太喜', '2'), x['53']
assert (x['46']['winner'], x['46']['by']) == ('2', 'next')   # 印は「1」「2」でないが、次の試合52の選手として近藤高寅の名前がある（2026-12-16 から。前は勝者を空にしていた）
# 両者欠場の枠：第9回全日本マスター（2026年9月20日）マスター3茶帯ライトフェザー級。試合84が両者欠場なので試合89（迫慶太の不戦）は作らない
bb = jbjjf_bracket.parse(os.path.join(here, 'tests', 'jbjjf_bracket_20260920.csv'))
x = {b['match_no']: b for b in bb if b['division'] == 'マスター3茶帯ライトフェザー級'}
assert '89' not in x, x.get('89')
assert (x['90']['f1'], x['90']['f2'], x['90']['winner']) == ('利根好明', '大石航輔', '2'), x['90']
print('JBJJF のトーナメント表の読み取り: 正常')
import common   # 自動取り込みの判定の試合の R・時間（試合ごとのルールから）
assert common.dec_fill({'method': '判定3-0', 'weight': 'DEEPフェザー級 5分2R'})['time'] == '5:00'
assert not common.dec_fill({'method': '判定3-0', 'weight': '1MC 70kg 1R2分2R1分'}).get('time')
assert not common.dec_fill({'method': '判定3-0', 'weight': 'フライ級 5分2R延長1R'}).get('time')
assert not common.dec_fill({'method': '延長判定3-0', 'weight': 'フライ級 5分2R'}).get('time')
assert not common.dec_fill({'method': '判定3-0', 'weight': 'フライ級 5分3R', 'round': '2'}).get('time')
print('自動取り込みの判定の R・時間: 正常')

import sherdog_match   # 海外の記録サイトとの突き合わせの部品（決まり手の種類・名前の似かた）
for m, w, k in (('Decision (Unanimous)', '1', 'dec'), ('判定3-0', '1', 'dec'), ('一本（RNC）', '1', 'sub'), ('Technical Submission (Armbar)', '1', 'sub'),
                ('TKO (Punches)', '1', 'ko'), ('KO（パンチ）', '2', 'ko'), ('Draw (Majority)', 'draw', 'draw'), ('引き分け（判定1-0）', 'd', 'draw'),
                ('反則（消極姿勢）', '2', 'dq'), ('No Contest', 'nc', 'nc'), ('', '1', '')):
    assert sherdog_match.kind(m, w) == k, (m, w, sherdog_match.kind(m, w))
assert sherdog_match.sim(sherdog_match.keys_en('Kyoji Horiguchi'), sherdog_match.keys_en('Horiguchi Kyoji')) == 1.0
assert 0.6 < sherdog_match.sim({'takayamakouki'}, sherdog_match.keys_en('Kouki Takayama')) <= 1.0
assert sherdog_match.sim({'abcdefgh'}, {'xyzabcdefghq'}) >= 0.93   # 片方がもう片方を含む（6文字以上）
print('海外の記録サイトとの突き合わせの部品: 正常')

import ganryujima   # 巌流島公式の大会の結果ページ（巌流島バーチャルファイト 2024年5月3日）
ev, bs = ganryujima.parse(read('ganryujima_20240503.html'))
assert ev == {'date': '2024-05-03', 'name': '巌流島バーチャルファイト', 'venue': '日活調布撮影所／Virtual Line Studios'}, ev
assert len(bs) == 4, len(bs)
assert bs[0] == [1, '第1試合／キックボクシングルール／3分3R', '江畑秀範', 'テコンドー／日本', 'クリスティアン・エスクリグ', '怪力コンテスト／スペイン', '1', 'TKO', '2', '2:10'], bs[0]
assert bs[1][2] == 'ぱんちゃん璃奈' and bs[1][6] == '2' and bs[1][7] == '判定2-1' and bs[1][8] == '3', bs[1]
assert bs[3][2] == '木村“フィリップ”ミノル' and bs[3][7] == 'KO' and bs[3][9] == '1:03', bs[3]
print('巌流島公式: 正常')

import sherdog   # 海外の記録サイトの大会ページ（DEEP 134 IMPACT）と選手ページ（ページの形が変わると取り込みが空になる）
e, fs_ = sherdog.parse_event(read('sherdog_event_deep134.html'))
assert e == {'name': 'Deep - 134 Impact', 'org': '/organizations/Deep-24', 'orgname': 'Deep', 'date': '2026-11-22', 'location': 'New Pier Hall, Minato, Tokyo, Japan'}, e
assert len(fs_) == 11, len(fs_)
assert fs_[0]['f1_name'] == 'Shunki Mitsui' and fs_[0]['winner'] == '1' and fs_[0]['round'] == '2' and fs_[0]['time'] == '1:14', fs_[0]
assert fs_[-1] == {'match_no': '1', 'f1_url': '/fighter/Toa-Kikuchi-507967', 'f1_name': 'Toa Kikuchi', 'f2_url': '/fighter/Reito-Suzuki-511394', 'f2_name': 'Reito Suzuki',
                   'winner': '1', 'method': 'Submission (Rear-Naked Choke)', 'round': '1', 'time': '2:10'}, fs_[-1]
f, evs = sherdog.parse_fighter(read('sherdog_fighter.html'))
assert f['name'] == 'Gunther Parpinel' and f['nationality'] == 'Italy', f
assert f['record'] == '2012-10-14|win|/fighter/Vicenzo-Ficco-109529|Vicenzo Ficco|/events/PNFC-Power-Nation-Fighting-Championship-2-25919|Submission (Triangle Choke)|1|3:55', f
assert evs == ['/events/PNFC-Power-Nation-Fighting-Championship-2-25919'], evs
print('海外の記録サイトの大会・選手ページ: 正常')

import matchlog   # 柔術の入賞記録（大会ページ。第19回全日本マスター柔術選手権）
ev, rows = matchlog.parse(10, read('matchlog_10.html'))
assert ev == ['10', 'JBJJF', '2025-02-01', '第19回全日本マスター柔術選手権', 'https://www.jbjjf.com/2025/02/44704/', '228', '749'], ev
assert len(rows) == 749 and rows[0] == ['10', 'マスター1紫帯ウルトラヘビー級', '1', '405', 'Kwak', 'moonbjj'], rows[0]
assert rows[-1] == ['10', '女子マスター5青帯ルースター級', '3', '993', '百瀬美希', 'CARPEDIEM MATSUMOTO'], rows[-1]
print('柔術の入賞記録: 正常')

import fighter_sources   # 選手名鑑（FIGHT BASE の選手ページ・Mニュースの選手ページ）
p, pb = fighter_sources.penlab_parse('https://gym.penlab.jp/fighters/6976/', read('penlab_6976.html'))
assert p == ['6976', 'ミノワマン', 'Ikuhisa Minowa', '日本', '1976年1月12日（50歳）', '175cm', 'ウェルター級', 'フリー', '63勝45敗8分', 'https://gym.penlab.jp/fighters/6976/'], p
assert len(pb) == 118 and pb[0] == ['6976', '総合格闘技の全戦績', '2022年11月6日', '●', '侍マーク・ハント', '', 'RIZIN LANDMARK 4', '', 'TKO（グラウンドパンチ）', '1R 2:24'], pb[0]
assert pb[-1][1] == 'グラップリングの戦績' and pb[-1][4] == 'ボビー・オロゴン', pb[-1]
m, mb = fighter_sources.mnews_parse('https://www.mnews.jp/fighters/x', read('mnews_fighter.html'))
assert m == ['x', 'かずややねんけど', '', '1987年4月27日（39歳）', '京都府', '174cm', 'https://www.mnews.jp/fighters/x'], m
assert mb == [['x', '2025-09-21', 'loss', '松本洋平', '%E6%9D%BE%E6%9C%AC%E6%B4%8B%E5%B9%B3', 'GLADIATOR 032 in OSAKA', 'org/rizin', '判定 0-3']], mb
print('選手名鑑: 正常')

import sb_wiki   # Wikipedia の選手の記事の戦績表（宍戸大樹。api.php の action=parse の本文）
t = sb_wiki.tables(read('wiki_parse_shishido.html'))
assert len(t) == 1 and t[0][0] == '戦績' and len(t[0][1]) == 86, (len(t), t[0][0], len(t[0][1]))
assert t[0][1][0] == (['×', '太聖', '2R TKO', 'SHOOT BOXING 花やしき Extreme.1', '2019年6月2日'], []), t[0][1][0]
assert t[0][1][-1][0] == ['○', '兵頭英樹', '2R終了 KO', 'SHOOTBOXING S・K－XX 2nd', '1998年6月4日'], t[0][1][-1]
assert sb_wiki.jdate('1998年6月4日') == '1998-06-04', sb_wiki.jdate('1998年6月4日')
print('Wikipedia の戦績表: 正常')

# 修斗公式：両方の写真が薄い（勝者が写真から決まらない）試合は、ページの下の文字の結果の「×」「〇」で勝者を決める（2026年12月6日 山口大会 第4試合）
ev, b = shooto.parse(read('shooto_272.html'), 'x')
x = [y for y in b if y['fighter1'] == '赤木 紘平'][0]
assert x['winner'] == '2' and x['method'] == 'TKO（グランドパンチ）' and x['round'] == '2' and x['time'] == '3:40', x
assert [y['winner'] for y in b if y['fighter1'] == '水本 悠我'] == ['draw']
print('修斗公式の文字の結果の印: 正常')
# シュートボクシング公式（shootboxing.yml が毎週読む。55回目）：結果ページ（2026年11月8日 act.6 in AICHI）と、結果一覧から大会の番号を読めること
import re, shootboxing
_m, _b = shootboxing.parse(read('shootboxing_37434.html'))
assert _m == {'name': 'SHOOT BOXING 2026 act.6 in AICHI', 'date': '2026-11-08', 'venue': '愛知・刈谷市産業振興センターあいおいホール'}, _m
assert len(_b) == 26 and _b[0] == ['第1試合', '57.0kg契約 / STCJr ルール 2分2R延長なし', '相馬真翔', 'K-style', '川口櫻峨', 'G.O.S 草津', '1', '判定3-0', '2', '2:00'], _b[0]
assert _b[-1][2:9] == ['片山魁', 'TEAM FOREST', 'コンティエット・コーンパサージム', 'コーンパサージム', '1', 'KO', '2'], _b[-1]
_ids = list(dict.fromkeys(re.findall(r'shootboxing\.org/result/(\d+)/', read('shootboxing_result_list.html'))))
assert len(_ids) >= 10 and '37434' in _ids, _ids[:12]
print('シュートボクシング公式: 正常')
# 自動の取り込みで、各団体の公式の結果ページから所属も読む（data/auto/gyms.tsv。53回目）
from common import clean_gym
ev, b = pancrase.parse(text_lines(read('pancrase_368.html')), 'x')
assert (b[0]['gym1'], b[0]['gym2']) == ('(NEVER QUIT)', '(綱島柔術/ZST)'), b[0]
assert clean_gym([x for x in b if x['fighter1'] == '松井 涼'][0]['gym2']) == 'Brazilian Top Team'   # 「(Brazilian Top Team/ブラジル)」の国名を外す
ev, b = deep.parse(text_lines(read('deep_133.html')), 'x')
assert (b[0]['gym1'], b[0]['gym2']) == ('Battle-Box', 'チームセラヴィ') and b[1]['gym2'] == '和術慧舟會HEARTS', b[:2]
ev, b = shooto.parse(read('shooto_272.html'), 'x')
assert (b[0]['fighter1'], b[0]['gym1'], b[0]['gym2']) == ('森 秀翔', 'KTCMMA', '毛利道場'), b[0]
ev, b = grachan.parse(text_lines(read('grachan_86.html')), 'x')
assert (b[0]['gym1'], b[0]['gym2']) == ('パラエストラ大阪', '闇愚羅'), b[0]
assert clean_gym('シークレットベースドミネート・コブラ会／同級5位') == 'シークレットベースドミネート・コブラ会'
ev, b = wardog.parse(text_lines(read('wardog_59.html')), 'x')
assert (b[0]['gym1'], b[0]['gym2']) == ('COMRADE', 'HYBRID'), b[0]
assert clean_gym('フリー') == '' and clean_gym('タイ') == '' and clean_gym('BRAVE／同級4位') == 'BRAVE'
print('所属の読み取り: OK')
# 海外の記録サイトとの突き合わせで手で書く表（54回目）：data/sherdog_bout_links.tsv の大会・選手名が作ったサイト（_site/data/bouts.json）の試合にあり、
# data/sherdog_event_dates.tsv の大会番号があること（大会や選手の名前を直したときに、手で結んだ試合が黙って外れないように）。_site が無いときは見ない
import csv as _csv, json as _json, re
_root = os.path.dirname(here)
_bj = os.path.join(_root, '_site', 'data', 'bouts.json')
if os.path.exists(_bj):
    _B = _json.load(open(_bj, encoding='utf-8'))
    for _r in _csv.DictReader(open(os.path.join(_root, 'data', 'sherdog_bout_links.tsv'), encoding='utf-8'), delimiter='\t'):
        assert _r['sd_event'].startswith('/events/') and _r['f1_url'].startswith('/fighter/') and _r['f2_url'].startswith('/fighter/'), _r
        assert any({_b[2], _b[4]} == {_r['fighter1'], _r['fighter2']} for _b in _B.get(_r['event_id'], [])), ('手で結んだ試合が見つからない', _r['event_id'], _r['fighter1'], _r['fighter2'])
        # 突き合わせは MMA の試合（rule 列が空）だけなので、キック・空道などの試合を書いても結ばれない（55回目）
        # 「アマチュア（MMA）」の試合（DEEP のアマチュアSルールなど。海外の記録サイトにもアマチュアの試合として載っている）はよい（作業13 2026-12-25）
        assert any({_b[2], _b[4]} == {_r['fighter1'], _r['fighter2']} and _b[11] in ('', 'アマチュア（MMA）') for _b in _B.get(_r['event_id'], [])), ('手で結んだ試合が MMA でない', _r['event_id'], _r['fighter1'], _r['fighter2'])
    for _r in _csv.DictReader(open(os.path.join(_root, 'data', 'sherdog_event_dates.tsv'), encoding='utf-8'), delimiter='\t'):
        assert _r['event_id'] in _B and re.match(r'^\d{4}-\d\d-\d\d$', _r['date']), _r
    print('手で結んだ試合の表: OK')
# シュートボクシング公式の結果の R・時間の補い（fetchers/shootboxing.py の fill_rt。2026-12-08・61回目）
assert shootboxing.fill_rt('延長判定3-0', '60.0kg契約 / エキスパートクラスルール 3分3R延長無制限R', '', '') == ('延長判定3-0', '4', '3:00')
assert shootboxing.fill_rt('再延長R 判定3-0', 'エキスパートクラスルール 3分5R延長無制限R ※ヒジあり', '', '') == ('再延長R 判定3-0', '7', '3:00')
assert shootboxing.fill_rt('延長判定2-1', '59.0㎏契約 / アマチュアSB 2分2R延長1R', '', '') == ('延長判定2-1', '3', '2:00')
assert shootboxing.fill_rt('KO（2分53秒／南国がシュートポイント1、ダウン2回獲得）', 'エキスパートクラス特別ルール', '1', '') == ('KO（南国がシュートポイント1、ダウン2回獲得）', '1', '2:53')
assert shootboxing.fill_rt('TKO 終了時', 'エキスパートクラスルール 3分3R延長無制限R', '1', '') == ('TKO 終了時', '1', '3:00')
assert shootboxing.fill_rt('判定3-0', 'エキスパートクラスルール／3分×3ラウンド≪無制限延長ラウンド≫', '3', '') == ('判定3-0', '3', '3:00')
assert shootboxing.fill_rt('判定3-0', 'エキスパートクラス特別ルール', '3', '') == ('判定3-0', '3', '')   # ルールに時間が無ければ入れない
assert shootboxing.fill_rt('延長判定3-0', '57.0kg契約 / STCJr ルール 2分2R延長なし', '', '') == ('延長判定3-0', '', '')
assert ganryujima.rule_len('第2試合／トーナメント1回戦／巌流島ルール／5分1R') == (300, 1) and ganryujima.rule_len('第8試合／MIXルール／1R3分、2R5分') is None

# 今後の予定の柔術（BJJ MATCH LOG の大会スケジュールの JSON-LD）：いちばん上が一覧・主催や場所が文字でも止まらない（2026年12月8日、'str' object has no attribute 'get' で止まっていた）
import json as _json2
_ld = _json2.loads('[{"@type":"ItemList","itemListElement":["x",{"item":"https://example.com/"},{"item":{"startDate":"2027-01-10T09:00","name":"Test Open","organizer":"JBJJF","location":{"name":"東京 体育館"},"url":"u"}}]},{"@graph":[{"itemListElement":[{"item":{"startDate":"2027-02-01","name":"Test Cup","organizer":[{"name":"SJJJF"}],"location":"大阪"}}]}]}]')
_got = [(_d, _n, _o, _v) for g in upcoming._graphs(_ld) for it in upcoming._D(g).get('itemListElement') or []
        for e in [upcoming._D(upcoming._D(it).get('item')) or upcoming._D(it)] if e
        for _d, _n, _o, _v in [(str(e.get('startDate'))[:10], upcoming._S(e.get('name')), upcoming._S(e.get('organizer')), upcoming._S(e.get('location')))]]
_got = [x for x in _got if x[0][:2] == '20']   # 日付の無いものは from_matchlog で捨てる
assert _got == [('2027-01-10', 'Test Open', 'JBJJF', '東京 体育館'), ('2027-02-01', 'Test Cup', 'SJJJF', '大阪')], _got
print('今後の予定（柔術の大会スケジュール）の読み取り: 正常')

# 柔術の大会の日付の補い（matchlog_dates.py）：日付が分からなかった大会は60日間調べ直さない（30分の制限で打ち切られて何も保存されなかったため。2026年12月）
import datetime as _dt, matchlog_dates as _mld
assert _mld.tried_recently({'source': 'none:' + _mld.TODAY.isoformat()})
assert not _mld.tried_recently({'source': 'none:' + (_mld.TODAY - _dt.timedelta(days=61)).isoformat()})
assert not _mld.tried_recently({'source': 'https://ibjjf.com/events/1'})
print('柔術の大会の日付の補い: 正常')

# Wikipedia（日本語版）の選手記事の総合格闘技の戦績表（wiki_fetch.py が毎月1日に読む。66回目）：
# 「== 総合格闘技 ==」の節だけを読み、{{MMA recordbox}} の数字と {{Fight-cont|○|相手|決まり手|大会|日付}} の行を取る。キックの節の表は読まない。
sys.path.insert(0, os.path.dirname(here))
import wiki_fetch as _wf
_txt = '''== 戦績 ==
=== 総合格闘技 ===
{{MMA recordbox
| total = 3
| wins = 2
| losses = 1
}}
{{Fight-start}}
{{Fight-cont|○|[[山田太郎 (格闘家)|山田太郎]]|1R 2:10 一本（[[腕ひしぎ十字固め]]）|[[DEEP 120 IMPACT]]|2024年7月6日}}
{{Fight-cont|×|{{仮リンク|ジョン・スミス|en|John Smith}}|判定0-3|PANCRASE 340<ref>出典</ref>|2023年12月10日}}
{{Fight-cont|○|鈴木一郎|TKO|修斗|2023年1月5日}}
{{Fight-cont|試合前|佐藤|-|RIZIN|2027年1月1日}}
{{Fight-end}}
=== キックボクシング ===
{{Fight-cont|○|田中|KO|K-1|2022年5月1日}}
'''
_rec, _rows = _wf.parse(_txt)
assert _rec == {'total': '3', 'wins': '2', 'losses': '1'}, _rec
assert len(_rows) == 3, _rows
assert _rows[0] == {'result': 'win', 'opponent': '山田太郎', 'method': '1R 2:10 一本（腕ひしぎ十字固め）', 'event': 'DEEP 120 IMPACT', 'date': '2024-07-06', 'opp_key': '山田太郎'}, _rows[0]
assert (_rows[1]['result'], _rows[1]['opponent'], _rows[1]['event'], _rows[1]['date']) == ('loss', 'ジョン・スミス', 'PANCRASE 340', '2023-12-10'), _rows[1]
assert _wf.parse('== 経歴 ==\n本文だけ\n') == (None, [])
print('Wikipedia の通算戦績の読み取り: 正常')

# 海外の記録サイトの取り込みで、大会の前に読んで試合が無いまま・勝者が空のまま残った最近の大会を読み直す（66回目）。
# 一度見た団体の大会一覧も7日ごとに1ページ目だけ見直す（年が明けて新しく決まった大会を見つけるため）
import datetime as _dt2
_today = _dt2.date(2026, 12, 9)
_ev = {'/events/a': {'date': '2026-12-06', 'location': 'Tokyo, Japan', 'org': ''},      # 試合0 → 読み直す
       '/events/b': {'date': '2026-11-22', 'location': 'Tokyo, Japan', 'org': ''},      # 結果あり → 読まない
       '/events/c': {'date': '2026-11-20', 'location': 'Bangkok, Thailand', 'org': '/organizations/One'},  # 日本の団体 → 勝者が空なので読み直す
       '/events/d': {'date': '2026-12-20', 'location': 'Tokyo, Japan', 'org': ''},      # まだ先の大会 → 読まない
       '/events/e': {'date': '2026-09-01', 'location': 'Tokyo, Japan', 'org': ''},      # 60日より前 → 読まない
       '/events/f': {'date': '2026-12-01', 'location': 'Las Vegas, USA', 'org': '/organizations/UFC'}}   # 日本でも日本の団体でもない → 読まない
_fi = [{'event_url': '/events/b', 'winner': '1'}, {'event_url': '/events/c', 'winner': ''}]
assert sherdog.refresh_targets(_ev, _fi, {'/organizations/One': {}}, _today) == ['/events/a', '/events/c'], sherdog.refresh_targets(_ev, _fi, {'/organizations/One': {}}, _today)
assert sherdog.stale_org({'done': '2026-12-01'}, _today) and not sherdog.stale_org({'done': '2026-12-03'}, _today) and not sherdog.stale_org({'done': ''}, _today)
_orgp = read('sherdog_org_cw.html')
_or = sherdog.org_recent(_orgp)
assert ('/events/CW-216-Cage-Warriors-216-Newcastle-114629', '2026-12-05') in _or and len(_or) > 12, _or
_fn = sherdog.follow_new('/organizations/Cage-Warriors-186', _orgp, {'/events/CW-215-Cage-Warriors-215-Manchester-114550': {}}, _dt2.date(2026, 12, 15))
assert _fn[:2] == ['/events/CW-216-Cage-Warriors-216-Newcastle-114629', '/events/CW-214-Cage-Warriors-214-Unplugged-114549'] and not any('Academy' in x or '-217-' in x for x in _fn), _fn   # 続けて載せている海外の団体（119回目）
print('海外の記録サイトの最近の大会の読み直し: 正常')

# 海外の記録サイトにしか無い日本の大会を自動で足したもの（大会番号 sd…、build.py の add_sherdog_only。66回目）が、
# 同じ団体の前後1日の大会と二重になっていないこと（_site が無いときは見ない）
if os.path.exists(_bj):
    import datetime as _dt3
    _E = _json.load(open(os.path.join(_root, '_site', 'data', 'events.json'), encoding='utf-8'))
    import collections as _co
    _pd = _co.defaultdict(list)
    for _e in _E:
        _pd[(_e[2], _e[1])].append(_e[0])
    _fol = set((_json.load(open(os.path.join(_root, 'data', 'site.json'), encoding='utf-8')).get('sherdog_org_promotions') or {}).values())
    for _e in _E:
        if _e[0].startswith('sd') and _e[2] not in ('overseas_mma', 'immaf'):   # 「海外のMMA大会」はいろいろな団体の大会の集まりなので、同じ日に別の大会がある（124回目）
            _d = _dt3.date.fromisoformat(_e[1])
            _near = [x for k in (-1, 0, 1) for x in _pd[(_e[2], (_d + _dt3.timedelta(days=k)).isoformat())] if x != _e[0] and not (_e[2] in _fol and x.startswith('sd'))]   # Cage Warriors は金・土と続けて開く（119回目）
            assert not _near, ('あちらの記録から足した大会が同じ団体の大会と重なっている', _e[0], _e[1], _e[2], _near)
            assert _e[5] == ['海外の記録サイト'] or '海外の記録サイト' in _e[5], _e
            # その団体のほかの大会がこの3年のうちにあること（K-1 のブルガリアの大会が HERO'S として入っていた。110回目）
            _lo = (_d - _dt3.timedelta(days=1095)).isoformat()
            assert any(_lo <= x[1] <= _e[1] and not x[0].startswith('sd') for x in _E if x[2] == _e[2]), ('あちらの記録から足した大会の団体に、この3年のほかの大会が無い', _e[0], _e[1], _e[2], _e[3])
    print('あちらの記録から足した大会の重なり: なし')

# 同じ大会が2つの大会として入っていないか（93回目）：前後3日の別の大会に、同じ組み合わせの試合が4つ以上あれば知らせる。
# 柔術・アマチュア・UWF の巡業は同じ選手どうしが続けて当たるので見ない。新しい公式の取り込みで二重ができても毎日の更新は止めない（知らせるだけ）。
# 直し方：HANDOVER.md の「二重の大会の直し方」（data/event_fixes.tsv の merge・source、data/exclude.tsv、build.py の SAMEDAY）
if os.path.exists(_bj):
    _B = _json.load(open(_bj, encoding='utf-8'))
    _ED = {_e[0]: _e for _e in _E}
    _idx = _co.defaultdict(set)
    for _k, _bl in _B.items():
        _e = _ED.get(_k)
        if not _e or _e[2] in ('jbjjf', 'asjjf', 'ibjjf', 'uwf_1st', 'uwf', 'uwf_inter', 'pwfg') or _e[2].endswith('_ama') or _e[2] in ('jmmaf', 'asian_games'):
            continue
        for _x in _bl:
            _idx[frozenset((_x[1], _x[3]))].add(_k)
    _cnt = _co.Counter()
    for _ks in _idx.values():
        _ks = sorted(_ks)
        for _i in range(len(_ks)):
            for _j in range(_i + 1, len(_ks)):
                if len(_ED[_ks[_i]][1]) < 10 or len(_ED[_ks[_j]][1]) < 10:   # 年だけ分かっている大会（日付の無い海外の柔術の大会など。作業D 2026-12-16）
                    continue
                if abs((_dt3.date.fromisoformat(_ED[_ks[_i]][1]) - _dt3.date.fromisoformat(_ED[_ks[_j]][1])).days) <= 3:
                    _cnt[(_ks[_i], _ks[_j])] += 1
    # ギの大会とノーギの大会（同じ日・同じ選手どうしでも別の試合。SJJIF World・KOK キッズフェスティバル。リーダーの決め事(m) 2026-12-27。作業8）
    _ng = lambda t: bool(re.search(r'(?i)no[-\s]?gi|ノーギ', t))
    _dup = [(a, b, n) for (a, b), n in _cnt.items() if n >= 4 and _ng(_ED[a][3]) == _ng(_ED[b][3])]
    for a, b, n in _dup:
        print('注意: 同じ大会が二重かもしれない', a, _ED[a][1], _ED[a][3], '／', b, _ED[b][1], _ED[b][3], f'（同じ組み合わせ {n} 試合）')
    print(f'二重の大会の見張り: {len(_dup)} 組')

# JBJJF の【公式結果】の記事のトーナメント表の自動の取り込み（fetchers/jbjjf_auto.py、jbjjf.yml が毎日読む。66回目）：
# 結果一覧から【公式結果】の記事を取り、記事から大会名・日付・会場・スプレッドシート・優勝者を読めること。2日に分かれた大会は日付を空にする
import jbjjf_auto
_ps = jbjjf_auto.posts(read('jbjjf_result_list.html'))
assert len(_ps) == 10 and _ps[0] == ('https://www.jbjjf.com/2026/11/72375/', '第2回西日本ノーギ柔術選手権'), _ps[:2]
_i = jbjjf_auto.post_info(read('jbjjf_post_72375.html'))
assert (_i['name'], _i['date'], _i['venue']) == ('第2回西日本ノーギ柔術選手権', '2026-11-21', '大阪府・だいしん大浜武道館'), _i
assert len(_i['sheets']) == 1 and _i['champ'].get('アダルト青帯ライトフェザー級') == '浅井悠信', _i['champ']
_i = jbjjf_auto.post_info(read('jbjjf_post_72272.html'))
assert (_i['name'], _i['date'], _i['day1'], len(_i['sheets']), [d for _s, d in _i['days']]) == ('第10回南日本柔術選手権', '', '2026-11-07', 2, [7, 8]), _i   # 2日の大会は日ごとの表（11.7・11.8）
assert jbjjf_auto.tabs('items.push({name: "１マット", pageUrl: "https://docs.google.com/x/pubhtml/sheet?headers\\x3dfalse\\x26gid\\x3d123", gid: "123",initialSheet: true});') == [('１マット', '123')]
# 記事の本文から入賞者も読めること（jbjjf_auto.podium_one が使う。作業D 2026-12-14）
import jbjjf_podium as _jp
_r = _jp.parse(_jp.lines_of_html(read('jbjjf_post_72375.html')))
assert len(_r) == 31 and _r[0][:5] == ['アダルト青帯ライトフェザー級', '1', '浅井悠信', '', 'Carpe Diem芦屋'], _r[:2]
assert _jp.lines_of_html('<html>本文なし</html>') == []
print('JBJJF の公式結果の記事: 正常')
# ブラジルブログの「主な結果」の記事（fetchers/btbrasil_podium.py。作業D 2026-12-14）
import btbrasil_podium as _bt
_r = _bt.parse(['アダルト紫帯ライト', '', '優　勝　ヨン・ジュンド / WIRE BJJ', '準優勝　プトロ・ジマス / アリアンシ', '３　位　ホニ・ヒデキ / グレイシーバッハ香川　イヴァン・ロドリゲス / RRT',
                'アダルト黒帯ライト', '優　勝　五味良太（X-TREME EBINA）', '３　位　アン・テウ / ジョンフランクルJJ ハオ・ハラン / Jiu Jitsu Land'])
assert _r == [['アダルト紫帯ライト', '1', 'ヨン・ジュンド', 'WIRE BJJ'], ['アダルト紫帯ライト', '2', 'プトロ・ジマス', 'アリアンシ'],
              ['アダルト紫帯ライト', '3', 'ホニ・ヒデキ', 'グレイシーバッハ香川'], ['アダルト紫帯ライト', '3', 'イヴァン・ロドリゲス', 'RRT'],
              ['アダルト黒帯ライト', '1', '五味良太', 'X-TREME EBINA'], ['アダルト黒帯ライト', '3', 'アン・テウ', 'ジョンフランクルJJ'], ['アダルト黒帯ライト', '3', 'ハオ・ハラン', 'Jiu Jitsu Land']], _r
print('ブラジルブログの結果の記事: 正常')

# 海外の記録サイトの英語の決まり手（（ ）の中）の日本語化（methods._EN_BODY。71回目）
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import methods as _methods
assert _methods.tidy('TKO（Front Kick to the Body and Punches）') == 'TKO（ボディへの前蹴り&パンチ）'
assert _methods.tidy('ノーコンテスト（Missed Weight）') == 'ノーコンテスト（計量オーバー）'
assert _methods.tidy('TKO（Elbow Injury）') == 'TKO（肘の負傷）' and _methods.tidy('TKO（Finger Injury）') == 'TKO（指の負傷）'   # 作業15
assert _methods.tidy('一本（Sleeper Choke Neckcrank）') == '一本（Sleeper Choke Neckcrank）'   # 知らない言葉があればそのまま（Side-Naked Choke は作業5 2026-12-26 に訳を足した）
print('英語の決まり手の日本語化: 正常')

# 団体公式の YouTube 動画の一覧（yt_videos.py、毎週）：yt-dlp が読めなくなって動画が大きく減った団体は、前の一覧を残す（75回目）
import yt_videos
_old = [{'promotion': 'deep', 'channel': 'c', 'url': f'u{i}', 'title': f't{i}'} for i in range(10)] + \
       [{'promotion': 'rizin', 'channel': 'c', 'url': f'r{i}', 'title': f't{i}'} for i in range(4)]
_new = yt_videos.keep_old([['deep', 'c', 'u0', 't0']] + [['rizin', 'c', f'r{i}', 'x'] for i in range(3)], _old)
assert sum(1 for o in _new if o[0] == 'deep') == 10, _new   # 1本しか読めなかった → 前の10本を残す
assert sum(1 for o in _new if o[0] == 'rizin') == 3, _new   # 3本（前の4本の半分以上）→ 新しい一覧だけ
assert yt_videos.keep_old([], []) == []
print('YouTube 動画の一覧の守り: 正常')

# 自動の取り込みが、相手のサイトの作りが変わって読めなくなったときに、今までの表を空で上書きしないこと（common.shrank。75回目）
import common, tempfile
with tempfile.TemporaryDirectory() as _d:
    _p = os.path.join(_d, 'x.tsv')
    assert not common.shrank(_p, 0)   # ファイルが無いときは比べない
    open(_p, 'w', encoding='utf-8').write('h\n' + 'r\n' * 100)
    assert common.shrank(_p, 0) and common.shrank(_p, 49) and not common.shrank(_p, 50) and not common.shrank(_p, 120)
    open(_p, 'w', encoding='utf-8').write('h\n' + 'r\n' * 3)
    assert not common.shrank(_p, 0)   # 行が少ない表は比べない
    assert common.shrank(_p, 0, least=3)
print('取り込みの空の上書きの守り: 正常')

# 巌流島公式の結果の「（1R1分16秒、一本勝ち）」のように全体が（ ）で囲まれた書き方（78回目）
_h = ('<p>2015 6.27（土） 巌流島 開催場所： 会場 観衆</p><div class="event-result-outer"><p class="result-title">第1試合 Aルール 3分2R 延長3分1R</p>'
      '<div class="table winner"><h3>甲</h3><p class="base">MMA / 日本</p></div><div class="vs">'
      '<div class="table"><h3>乙</h3><p class="base">空手 / 日本</p></div><div class="how-win">（1R1分16秒、一本勝ち）</div></div>')
_m, _b = ganryujima.parse(_h)
assert _b and _b[0][6:] == ['1', '一本勝ち', '1', '1:16'], _b
print('巌流島の決まり手の（ ）: 正常')

# 決まり手の書き方の残り（methods.ALIAS。78回目）
assert _methods.tidy('エキシビジョンマッチの為勝敗無し') == '勝敗なし'
assert _methods.tidy('3分2R終了 判定3-0') == '判定3-0' and _methods.tidy('4分1R終了 判定20-15') == '判定（20-15）'
for _a, _b in (('左ハイキック→KO勝ち', 'KO（左ハイキック）'), ('膝蹴り→5ノックダウン→TKO勝ち', 'TKO（膝蹴り→5ノックダウン）'), ('ノックアウト勝ち', 'KO'), ('反則勝ち', '反則'), ('反則勝ち（急所蹴り）', '反則（急所蹴り）'),
               ('3-0判定', '判定3-0'), ('延長R 判定2-1', '延長判定2-1'), ('本戦KO 右ストレート', 'KO（右ストレート）'), ('勝敗無し', '勝敗なし'), ('判定3-0(30:27)×3', '判定3-0（30-27・30-27・30-27）'),
               ('判定20-18 20-18 20-19', '判定3-0（20-18・20-18・20-19）'), ('判定3-0', '判定3-0'), ('一本（RNC）', '一本（RNC）'), ('左ハイキック→片エビ固め', '左ハイキック→片エビ固め')):   # UWF 系などの残り（作業B 11回目）
    assert _methods.tidy(_a) == _b, (_a, _methods.tidy(_a))
assert _methods.tidy('4分1R終了 ポイント21-20') == '判定（ポイント21-20）'
assert _methods.tidy('KO 左ストレートにてダウン×2') == 'KO（2ノックダウン：左ストレート）' and _methods.tidy('KO (2ノックダウン：膝蹴り)') == 'KO（2ノックダウン：膝蹴り）'
assert _methods.tidy('一本勝ち') == '一本' and _methods.tidy('不戦 山中選手負傷欠場') == '不戦勝（山中選手負傷欠場）' and _methods.tidy('ポイント2－0') == 'ポイント2-0'
assert _methods.tidy('不戦勝 ※※佐久間の試合直前の体調不良') == '不戦勝（佐久間の試合直前の体調不良）'
assert _methods.tidy('一本（アームバー） ※コーナーストップ') == '一本（アームバー）※コーナーストップ'  # 二重の（ にしない（79回目）
assert _methods.tidy('TKO（（ドクターストップ）※払い腰であばらを骨折）') == 'TKO（ドクターストップ）※払い腰であばらを骨折'
print('決まり手の書き方の残り: 正常')

# 団体公式の選手ページの SNS（sns_official.py、毎週）：保存した本物のページ（RIZIN 秋元強真・ONE 若松佑弥・K-1 ヴァディム・ルング）から本人のアカウントを読めること（79回目）
import sns_official as _so
assert _so.rizin_sns(read('rizin_fighter_akimoto.html')) == (['kyoma_mma'], ['kyoma_mma'])
assert _so.one_sns(read('one_athlete_wakamatsu.html'))[1] == ['yw0209c4']
_k1 = read('k1_fighter_1892.html')
assert 'ch_vadim__' in _so.sns(_k1)[1] and _so.title(_k1).startswith('ヴァディム・ルング')
_nx = read('nexus_fighter_nakagiri.html')   # Fighting NEXUS の選手ページ（作業9 2026-12-25）
assert _so.nexus_name(_nx) == '中桐 涼輔' and _so.sns_q(_so.nexus_block(_nx)) == (['nakakidou13'], []), (_so.nexus_name(_nx), _so.sns_q(_so.nexus_block(_nx)))
_bb = read('bigbang_fighter_fujimura.html')   # Bigbang の出場選手解説のページ（作業9 2026-12-25）
assert _so.bigbang_name(_bb) == '藤村 大輔' and _so.sns_q(_so._between(_bb, '<td>SNS</td>', '</tr>')) == (['DAISUKE_fff'], ['daisuke_fujmura'])
print('団体公式の SNS の読み取り: 正常')
# Wikidata の選手の SNS（sns_wikidata.py、毎月）：SPARQL の結果（results.bindings の形）から記事ごとの X・Instagram を集め、2つ以上あるものは空にすること（82回目）
import collections as _c, sns_wikidata as _sw
_xs, _igs = _c.defaultdict(set), _c.defaultdict(set)
_sw.add([{'title': {'value': '選手甲'}, 'x': {'value': '@koh_x'}, 'ig': {'value': 'koh_ig'}},
         {'title': {'value': '選手乙'}, 'ig': {'value': 'otsu_ig'}},
         {'title': {'value': 'A'}, 'x': {'value': 'a1'}}, {'title': {'value': 'A'}, 'x': {'value': 'a2'}},
         {'title': {'value': 'B'}}], _xs, _igs)
assert sorted(_sw.to_rows(_xs, _igs)) == [['選手乙', '', 'otsu_ig'], ['選手甲', 'koh_x', 'koh_ig']], _sw.to_rows(_xs, _igs)
print('Wikidata の SNS の集め方: 正常')
_b = _sw.bindings_from_api({'Q1': {'sitelinks': {'jawiki': {'title': '選手丙'}}, 'claims': {'P2002': [{'mainsnak': {'datavalue': {'value': 'hei'}}}],
                                                                                      'P2003': [{'mainsnak': {'datavalue': {'value': 'hei_ig'}}}]}},
                            'Q2': {'sitelinks': {}, 'claims': {'P2002': [{'mainsnak': {'datavalue': {'value': 'nolink'}}}]}}})
_xs, _igs = _c.defaultdict(set), _c.defaultdict(set)
_sw.add(_b, _xs, _igs)
assert _sw.to_rows(_xs, _igs) == [['選手丙', 'hei', 'hei_ig']], _b
print('Wikidata の選手の SNS（API で読んだとき）: 正常')
# 海外の選手の SNS を Wikidata の海外の記録サイトの選手番号（P2818）で結ぶ（sns_wikidata_sherdog.py、毎月。作業9 2026-12-25）：
# 番号は最後の数字だけで比べ、2つ以上ある・2つ以上の項目に出るアカウント・2つ以上の選手ページに結ばれた番号は外すこと
import sns_wikidata_sherdog as _wsd
_r = _wsd.rows_from([{'sd': {'value': 'Conor-McGregor-29688'}, 'x': {'value': '@TheNotoriousMMA'}, 'ig': {'value': 'thenotoriousmma'}},
                     {'sd': {'value': 'a-b-111'}, 'x': {'value': 'x1'}}, {'sd': {'value': 'a-b-111'}, 'x': {'value': 'x2'}, 'ig': {'value': 'ig111'}},
                     {'sd': {'value': '222'}, 'x': {'value': 'same'}}, {'sd': {'value': '333'}, 'x': {'value': 'same'}, 'ig': {'value': 'ig333'}},
                     {'sd': {'value': '444'}, 'x': {'value': 'two'}}],
                    {'29688': {'n1'}, '111': {'n2'}, '222': {'n3'}, '333': {'n4'}, '444': {'n5', 'n6'}})
assert _r == [['n2', '111', '', 'ig111'], ['n4', '333', '', 'ig333'], ['n1', '29688', 'TheNotoriousMMA', 'thenotoriousmma']], _r
print('Wikidata の SNS（海外の記録サイトの選手番号）: 正常')
_b = _wsd.bindings_from_entities({'Q1': {'claims': {'P2818': [{'mainsnak': {'datavalue': {'value': 'Conor-McGregor-29688'}}}],
                                                   'P2002': [{'mainsnak': {'datavalue': {'value': 'TheNotoriousMMA'}}}],
                                                   'P2003': [{'mainsnak': {'datavalue': {'value': 'thenotoriousmma'}}}]}},
                                    'Q2': {'claims': {'P2002': [{'mainsnak': {'datavalue': {'value': 'nosd'}}}]}}})
assert _wsd.rows_from(_b, {'29688': {'n1'}}) == [['n1', '29688', 'TheNotoriousMMA', 'thenotoriousmma']], _b
print('Wikidata の SNS（API の検索で読んだとき）: 正常')
# 職業が格闘技の選手の Wikidata の項目（sns_wikidata_occ.py、毎月。作業9 2026-12-25）：日本語の名前が1つ・アカウントが1つ・ほかの項目に出ないものだけ
import sns_wikidata_occ as _woc
_it = {}
_woc.add([{'item': {'value': 'http://www.wikidata.org/entity/Q1'}, 'ja': {'value': '選手甲'}, 'birth': {'value': '1990-01-02T00:00:00Z'}, 'x': {'value': '@koh'}},
          {'item': {'value': 'http://www.wikidata.org/entity/Q2'}, 'ja': {'value': '選手乙'}, 'x': {'value': 'o1'}},
          {'item': {'value': 'http://www.wikidata.org/entity/Q2'}, 'ja': {'value': '選手乙'}, 'x': {'value': 'o2'}, 'ig': {'value': 'otsu'}},
          {'item': {'value': 'http://www.wikidata.org/entity/Q3'}, 'ja': {'value': '選手丙'}, 'ig': {'value': 'otsu'}}], 'mma', _it)
_woc.add([{'item': {'value': 'http://www.wikidata.org/entity/Q1'}, 'ja': {'value': '選手甲'}, 'ig': {'value': 'koh.ig'}}], 'kick', _it)
assert _woc.rows_from(_it) == [['Q1', '選手甲', '1990-01-02', 'kick mma', 'koh', 'koh.ig']], _woc.rows_from(_it)
print('Wikidata の SNS（職業が格闘技の項目）: 正常')
_it, _al = {}, {}
_woc.items_from_entities({'Q5': {'labels': {'ja': {'value': '選手丙'}}, 'aliases': {'ja': [{'value': 'リングネーム丙'}]},
                                 'claims': {'P2002': [{'mainsnak': {'datavalue': {'value': 'hei_x'}}}],
                                            'P569': [{'mainsnak': {'datavalue': {'value': {'time': '+1991-03-04T00:00:00Z'}}}}]}},
                          'Q6': {'labels': {}, 'claims': {'P2003': [{'mainsnak': {'datavalue': {'value': 'nolabel'}}}]}},
                          'Q7': {'labels': {'ja': {'value': '選手丁'}}, 'claims': {'P2003': [{'mainsnak': {'datavalue': {'value': 'tei'}}}],
                                 'P569': [{'mainsnak': {'datavalue': {'value': {'time': '+1980-00-00T00:00:00Z'}}}}]}}}, 'kick', _it, _al)
assert _woc.rows_from(_it) == [['Q5', '選手丙', '1991-03-04', 'kick', 'hei_x', ''], ['Q7', '選手丁', '', 'kick', '', 'tei']], _woc.rows_from(_it)
assert _al == {'Q5': {'リングネーム丙'}}, _al
print('Wikidata の SNS（職業の項目を API の検索で読んだとき）: 正常')
_ar = _woc.alias_rows([{'item': {'value': 'http://www.wikidata.org/entity/Q1'}, 'alias': {'value': 'コウ'}},
                       {'item': {'value': 'http://www.wikidata.org/entity/Q1'}, 'alias': {'value': '選手甲'}},
                       {'item': {'value': 'http://www.wikidata.org/entity/Q9'}, 'alias': {'value': 'キュウ'}}],
                      [['Q1', '選手甲', '1990-01-02', 'kick mma', 'koh', 'koh.ig']])
assert _ar == [['Q1', 'コウ', '1990-01-02', 'kick mma', 'koh', 'koh.ig']], _ar
print('Wikidata の SNS（職業が格闘技の項目の別名）: 正常')
# 選手番号の無い Wikidata の項目を英字の名前と生年月日で結ぶ（sns_wikidata_en.py、毎月。作業9 2026-12-25 9回目）：
# 名前（アクセント・記号を除く）と生年月日が両方同じで、どちらも1人だけ・選手ページが1つだけのものだけ
import sns_wikidata_en as _wen
_it = {}
_wen.collect([{'item': {'value': 'Q1'}, 'en': {'value': 'José Ánderson-Silva'}, 'birth': {'value': '1990-01-02T00:00:00Z'}, 'ig': {'value': 'jose_ig'}},
              {'item': {'value': 'Q2'}, 'en': {'value': 'Same Name'}, 'birth': {'value': '1991-01-01T00:00:00Z'}, 'x': {'value': 'sn1'}},
              {'item': {'value': 'Q3'}, 'en': {'value': 'Same Name'}, 'birth': {'value': '1991-01-01T00:00:00Z'}, 'x': {'value': 'sn2'}},
              {'item': {'value': 'Q4'}, 'en': {'value': 'Other Person'}, 'birth': {'value': '1992-03-04T00:00:00Z'}, 'x': {'value': 'op'}},
              {'item': {'value': 'Q5'}, 'en': {'value': 'Birth Differs'}, 'birth': {'value': '1993-01-01T00:00:00Z'}, 'x': {'value': 'bd'}}], _it)
_r = _wen.match(_it, [('/fighter/Jose-Anderson-Silva-11', 'Jose Anderson Silva', '1990-01-02'), ('/fighter/Same-Name-12', 'Same Name', '1991-01-01'),
                      ('/fighter/Other-Person-13', 'Other Person', '1992-03-04'), ('/fighter/Other-Person-14', 'Other  Person', '1992-03-04'),
                      ('/fighter/Birth-Differs-15', 'Birth Differs', '1993-01-02')],
                {'11': {'n1'}, '12': {'n2'}, '13': {'n3'}, '14': {'n4'}, '15': {'n5'}})
assert _r == [['n1', '11', '', 'jose_ig', 'Q1']], _r
print('Wikidata の SNS（英字の名前と生年月日）: 正常')
# 記録サイト gidstats の選手ページ（sns_gidstats.py、毎月。作業9 2026-12-25）：ld+json の sameAs の SNS と、試合の日・相手（予定の試合は外す）
import sns_gidstats as _gid
_h = '''<script type="application/ld+json">{"@type": "Person", "name": "Oleg Borisov", "sameAs": ["https://instagram.com/oleg_b", "https://ru.wikipedia.org/wiki/X"]}</script>
<ul class="history-list"><li class="history-list__item history-list__item--upcoming"><span class="pair"><a href="/fighters/next_one.html">N</a></span><p class="date">01.02.2027 • ACA</p></li>
<li class="history-list__item history-list__item--win"><span class="pair"> <span>VS</span> <a href="/fighters/dek_tom.html">Tomáš Deák</a></span> <p class="date">15.08.2025 • ACA 190</p></li></ul>'''
assert _gid.parse(_h) == ('Oleg Borisov', '', 'oleg_b', [('2025-08-15', 'https://gidstats.com/fighters/dek_tom.html')]), _gid.parse(_h)
assert _gid.norm_url('https://gidstats.com/es/fighters/denis_silva.html') == 'https://gidstats.com/fighters/denis_silva.html'
print('gidstats の選手ページの SNS: 正常')

# OKTAGON 公式の選手ページ（sns_oktagon.py。作業9 2026-12-25）："links" の Instagram と海外の記録サイトの番号。団体のアカウントは取らない
import sns_oktagon as _okt
_h = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'oktagon_fighter_konrad.html'), encoding='utf-8').read()
assert _okt.parse(_h) == ('Michal Konrád', '231045', '', 'michalmigelkonrad'), _okt.parse(_h)
assert _okt.parse('') == ('', '', '', '')
print('OKTAGON 公式の選手ページの SNS: 正常')

# PFL 公式の選手ページ（sns_pfl.py。作業9 2026-12-25）：ld+json の Person の名前・生年月日・本人のアカウント。団体のアカウントは取らない
import sns_pfl as _pfl
_h = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'pfl_fighter_tandia.html'), encoding='utf-8').read()
assert _pfl.parse(_h) == ('Oualy Tandia', '2002-05-12', 'Oualy_Tandia', 'oualy_tandia'), _pfl.parse(_h)
assert _pfl.parse('') == ('', '', '', '')
print('PFL 公式の選手ページの SNS: 正常')

# AgentMMA の選手ページ（sns_agentmma.py。作業9 2026-12-26）："sameAs" の本人のアカウントと海外の記録サイトの番号。サイト自身のアカウントは取らない
import sns_agentmma as _agm
_h = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'agentmma_fighter_fissori.html'), encoding='utf-8').read()
assert _agm.parse(_h) == ('Bryanna Fissori', '124301', 'pinkrangermma', 'pinkrangermma'), _agm.parse(_h)
assert _agm.parse('') == ('', '', '', '')
assert _agm.slug('Mauricio Rúa') == 'mauricio-rua'
print('AgentMMA の選手ページの SNS: 正常')

# KSW 公式の選手ページ（sns_ksw.py。作業9 2026-12-25）：題名の名前と「social-media」の欄の本人のアカウント。団体のアカウントは取らない
import sns_ksw as _ksw
_h = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'ksw_fighter_jurkowski.html'), encoding='utf-8').read()
assert _ksw.parse(_h) == ('Łukasz Jurkowski', 'Jurasmma', 'jurasmma'), _ksw.parse(_h)
assert _ksw.key('Łukasz Jurkowski') == 'lukasz jurkowski'
print('KSW 公式の選手ページの SNS: 正常')
# ムエタイの記録サイト muaythairecords の選手ページ（sns_mtr.py、毎月。作業9 2026-12-25）：ld+json の Person の sameAs の SNS と、ONE の大会の数
import sns_mtr as _mtr
_h = '''<script type="application/ld+json">{"@type": "Person", "name": "Charlie Guest", "sameAs": ["https://www.instagram.com/charlieguest96/"]}</script>
<a href="https://muaythairecords.com/events/one-fight-night-48-th">ONE</a><a href="https://muaythairecords.com/events/one-fight-night-44-th">ONE</a>
<a href="https://muaythairecords.com/events/combat-fight-series-20-gb">CFS</a><a href="https://www.instagram.com/muaythairecords">site</a>'''
assert _mtr.parse_mtr(_h) == ('Charlie Guest', '', 'charlieguest96', 2), _mtr.parse_mtr(_h)
print('muaythairecords の選手ページの SNS: 正常')
# Wikipedia の記事の「外部リンク」の節の SNS（sns_wikipedia.py、毎月。作業9 2026-12-25）：外部リンクの節だけを読み、ジムなどの行は外し、
# 2つ以上あるものは空、3つ以上の記事に出るアカウントは外すこと
import sns_wikipedia as _swp
_t = '''本文 [https://x.com/hoka_hito 別の人]
== 戦績 ==
x
== 外部リンク ==
* {{Twitter|Koh_X}}
* [https://www.instagram.com/koh.ig/ 選手甲] - Instagram
* [https://x.com/gym_acc 所属ジム] - X
{{Normdaten}}
[[Category:日本の男子総合格闘家]]
'''
assert _swp.parse(_t) == ({'koh_x'}, {'koh.ig'}), _swp.parse(_t)
assert _swp.parse('== 外部リンク ==\n* {{Twitter|a1}}\n* {{Twitter|a2}}') == ({'a1', 'a2'}, set())
assert _swp.parse('== 関連項目 ==\n* {{Twitter|zz}}') == (set(), set())
assert _swp.parse('== 外部リンク ==\n* {{Twitter|ab.ufc}}') == (set(), set())   # X の名前に「.」は入らない
_f = {'甲': ({'koh_x'}, {'koh.ig'}), 'A': ({'a1', 'a2'}, set()), 'B': ({'org'}, set()), 'C': ({'org'}, set()), 'D': ({'org'}, {'d_ig'})}
assert _swp.to_rows(_f) == [['D', '', 'd_ig'], ['甲', 'koh_x', 'koh.ig']], _swp.to_rows(_f)
assert _swp.parse('== Career ==\n[https://x.com/other z]\n== External links ==\n* {{Twitter|KohX}}\n* [https://instagram.com/gymacc Gym]\n', en=True) == ({'kohx'}, set())   # 英語版（official_enwiki.tsv）
assert _swp.EN_FIGHT_WORD.search('[[Category:American male mixed martial artists]]') and not _swp.EN_FIGHT_WORD.search('[[Category:American singers]]')   # ennames（作業9 2026-12-27）
print('Wikipedia の外部リンクの SNS の集め方: 正常')

# 柔術のアルファベット表記の入賞者を日本語名につなぐ表（en_links.py、毎週の matchlog.yml）：名前・ローマ字のそろえ方（87回目）
import en_links as _el
assert _el.name_key('Haru  ISHII') == _el.name_key('Ishii Haru') == 'haru ishii'
assert _el.rn('Yuuzirou') == _el.rn('Yujiro') and _el.rn('Gotou') == _el.rn('Goto') and _el.rn('Ishii') == _el.rn('Ishi')
assert _el.fedp('ASJJF Japan') == 'asjjf' and _el.fedp('') == 'jbjjf'
try:
    import pykakasi   # 毎日の更新（update.yml）には入っていないので、入っているときだけ確かめる
except ImportError:
    pykakasi = None
if pykakasi:
    assert _el.same_team('Tri-Force Ikebukuro', 'トライフォース池袋') and not _el.same_team('Carpe Diem', 'トライフォース池袋')
    assert _el.rn(_el.rom('陽一朗')) == _el.rn('Yoichiro') or _el.rn('Youichirou') == _el.rn('Yoichiro')   # 「ouichi」のそろえ方（作業H 4回目）
    assert _el.composes('陽真', _el.rn('Haruma')) and _el.composes('大雅', _el.rn('Taiga')) and not _el.composes('陽真', _el.rn('Kenta'))
_nr = list(_el.tsv('name_readings.tsv'))
assert len(_nr) > 200000 and all(_el.rn(r) == r for x in _nr[:3000] for r in x['readings'].split())   # rn を直したら fetchers/name_readings.py で作り直す
import bjjsame as _bs
_pg = {'n1': [['2024-05-01', 'a', 'アダルト青帯 フェザー級', '1', 'X道場']], 'n2': [['2024-09-01', 'b', 'アダルト青帯 フェザー級', '1', 'X道場']],
       'n3': [['2024-09-01', 'b', 'アダルト白帯 フェザー級', '1', 'X道場']]}
assert len(_bs.merge_map(_pg, {'n1': '髙橋一郎', 'n2': '高橋 一郎', 'n3': '別人太郎'}, lambda x: x, str.maketrans({'髙': '高'}))) == 1   # 異体字・空白だけの違いはまとめる
assert not _bs.merge_map(_pg, {'n1': '髙橋一郎', 'n2': '別人花子', 'n3': '高橋一郎'}, lambda x: x, str.maketrans({'髙': '高'}))   # 帯が下がるのでまとめない
assert _bs.age('グラップリング プレビギナー フライ級') != 'K' and _bs.age('プレティーン白帯') == 'K'
print('柔術の英字の入賞者のつなぎ方: 正常')

# 毎日の SNS 投稿の文（xpost.py）：公開中のデータの形（upcoming.json・events.json・bouts.json・meta.json）から投稿文を作れること（87回目）
import datetime as _dt, importlib.util as _iu
_sp = _iu.spec_from_file_location('xpost', os.path.join(os.path.dirname(here), 'xpost.py'))
_xp = _iu.module_from_spec(_sp); _sp.loader.exec_module(_xp)
assert _xp.weight('abc') == 3 and _xp.weight('あい') == 4 and _xp.weight('https://example.com/x') == 23
assert _xp.short_venue('ニューピアホール（東京）') == 'ニューピアホール'
_fake = {'data/upcoming.json': [{'d': '2026-12-13', 'n': 'DEEP 135 IMPACT', 'v': 'ニューピアホール（東京）', 'm': {'f1': '甲', 'f2': '乙'}}],
         'data/events.json': [['e1', '2016-12-13', 'deep', '昔の大会', '', [], 1], ['e2', '2016-12-13', 'jbjjf', '柔術の大会', '', [], 1]],
         'data/bouts.json': {'e1': [[1, 'f1', '丙', 'f2', '丁', 2, '一本', '1', '1:00', '', 0, '']]},
         'data/meta.json': {'bjj': ['jbjjf']}}
_xp.get = lambda p: _fake[p]
_t = _xp.build_text(_dt.date(2026, 12, 13), False, False)
assert '【本日の大会】\n・DEEP 135 IMPACT（ニューピアホール）\n　メイン：甲 vs 乙' in _t and '10年前（2016年）昔の大会\n　メイン：丁 def. 丙' in _t and '柔術の大会' not in _t, _t
assert _xp.weight(_t) <= 280
print('毎日の SNS 投稿の文: 正常')

# Fighting NEXUS 公式（nexus.py、89回目に足した）：大会の一覧のカード、プロの大会の「赤○／青◯（2R2分39秒三角絞め）」、アマチュアの大会の「名前 ◯ / 名前 ✕ / (1R 2:54 TKO)」
import nexus
_el = nexus.event_list(read('nexus_result_list.html'))
assert _el[0] == ('https://fighting-nexus.net/event.php?id=mania2026-3', '2026-11-14', 'クラウドWi-Fi presents NEXUS MANIA 2026 3rd ROUND in 後楽園ホール 2026.11.14(Sat)', '後楽園ホール'), _el[0]
assert len(_el) == 4 and _el[-1][1] == '2014-09-28', _el
_b = nexus.parse(text_lines(read('nexus_yokosuka2026.html')), 'x')
assert len(_b) == 45 and not any(re.search('KICK|JUNIOR', x['weight']) for x in _b), len(_b)   # キック・ジュニアの試合は取り込まない
_x = [x for x in _b if x['fighter1'] == '柿沼和敬'][0]
assert _x['winner'] == '2' and _x['method'] == '一本（三角絞め）' and _x['round'] == '2' and _x['time'] == '2:39' and _x['gym2'] == 'CROW FOREST' and _x['match_no'] == 13, _x
_x = [x for x in _b if x['fighter1'] == '北野一声'][0]   # 「第１８試合トリプルメインイベント第3試合」の見出し・「青○ 2R 1分04秒 肩固め」
assert _x['match_no'] == 18 and _x['winner'] == '2' and _x['time'] == '1:04' and 'トリプルメインイベント' in _x['weight'], _x
assert [x for x in _b if x['fighter1'] == '齋藤悠太'][0]['method'] == '判定2-1'   # 「（判定2−1）」の全角のマイナス
assert not any(x['fighter1'] == '梅津ガブリエル' for x in _b)   # 中止の試合
assert nexus.parse(text_lines(read('nexus_sprout23.html')), 'x') == []   # 試合ごとのルールが無く、キックもある大会は取り込まない
_b = nexus.parse(text_lines(read('nexus_sprout23.html')), 'x', mma_only_event=True)
_x = [x for x in _b if x['match_no'] == 45][0]
assert (_x['fighter1'], _x['fighter2'], _x['winner'], _x['method'], _x['round'], _x['time']) == ('リキ', '浩志', '2', 'TKO', '1', '2:54'), _x
assert [x for x in _b if x['match_no'] == 44][0]['method'] == '判定3-0'   # 「(判定3-0)R:出口」のレフェリー名
# NEXUS 46 の結果のページ：名前の後ろの計量の体重・「延長R 判定2-1」（作業5 2026-12-24）
_b = nexus.parse(['第2試合', 'NEXUS MMA 5分2R（延長1R）63kg契約', '村元ヒロキ 62.5kg', 'ロータス世田谷', 'VS', '吉田哲之 62.7kg', 'ALLIANCE', '赤○ 延長R 判定2-1'], 'x')
assert [(x['fighter1'], x['fighter2'], x['winner'], x['method'], x['round']) for x in _b] == [('村元ヒロキ', '吉田哲之', '1', '判定2-1', '3')], _b
print('Fighting NEXUS 公式: 正常')

# GLADIATOR 公式（gladiator.py、89回目に足した）：1部・2部で振り直される試合の番号を通しにする、所属の折り返し、■の無い見出し・2行の見出し
import gladiator
_l = gladiator.event_links(read('gladiator_result_list.html'))
assert _l[-1] == 'https://gladiator-fc.com/result/gladiator037/' and 'https://gladiator-fc.com/result/gladiator-cs01/' in _l and not any('feed' in x for x in _l), _l[-3:]
_e, _b = gladiator.parse(text_lines(read('gladiator_037.html')), 'x')
assert (_e['date'], _e['name'], _e['venue']) == ('2026-11-15', 'GLADIATOR 037 in OSAKA', '176BOX') and len(_b) == 16, (_e, len(_b))
assert [x['match_no'] for x in _b] == list(range(1, 17))
_x = _b[4]   # 1部の第5試合：負けた側の所属が次の行に折り返している
assert (_x['fighter1'], _x['fighter2'], _x['winner'], _x['method'], _x['gym2']) == ('谷口隆元', '熊崎夏暉', '1', '判定3-0', 'BRAVEGYM/第8代GLADIATORフライ級王者'), _x
_x = _b[6]   # 2部の第1試合 → 通しの7
assert (_x['fighter1'], _x['fighter2'], _x['match_no']) == ('渡辺天太', '東風月', 7) and _b[3]['method'] == '一本（ギロチン）' and _b[3]['time'] == '1:01', _x
_e, _b = gladiator.parse(text_lines(read('gladiator_036.html')), 'x')
assert len(_b) == 18 and _b[1]['fighter1'] == '富士谷雅也' and _b[15]['fighter1'] == 'クォン・ミンス' and '次期タイトル戦決定戦' in _b[15]['weight'], [x['fighter1'] for x in _b]
assert gladiator.method_of('2R 2分24秒 KO') == ('2', '2:24', 'KO') and gladiator.method_of('判定 2-1') == ('', '', '判定2-1')
print('GLADIATOR 公式: 正常')

# RISE 公式（rise.py、90回目に足した）：印（○〇◎×△）・所属（国名・肩書き・読み仮名を外す）・1つの枠に2試合・延長R
import rise
_e, _b = rise.parse_event(read('rise_192.html'), 'u')
assert (_e['sb_id'], _e['date'], _e['name'], _e['venue']) == ('26494', '2025-10-19', 'RISE192', '東京・後楽園ホール') and len(_b) == 10, (_e, len(_b))
_x = [x for x in _b if x['match_no'] == '10'][0]
assert (_x['fighter1'], _x['gym1'], _x['fighter2'], _x['winner'], _x['method']) == ('常陸飛雄馬', 'TARGET SHIBUYA', 'GUMP', '1', '判定3-0') and _x['video'] == 'https://youtu.be/B0CMyLs-i3s', _x
_x = [x for x in _b if x['match_no'] == '9'][0]
assert (_x['fighter1'], _x['gym1'], _x['gym2']) == ('パヌワット・TGT', 'TARGET', 'team AKATSUKI'), _x   # 「タイ/TARGET／同級1位」
_x = [x for x in _b if x['match_no'] == '3'][0]
assert (_x['winner'], _x['method'], _x['round'], _x['time']) == ('2', 'KO（左フック）', '1', '1:35'), _x   # ◎ も勝ち
_e, _b = rise.parse_event(read('rise_120.html'), 'u')
assert len(_b) == 10 and sorted(int(x['match_no']) for x in _b) == list(range(1, 11)), [x['match_no'] for x in _b]
_x = [x for x in _b if x['fighter1'] == '白井達也'][0]   # 1つの枠に2試合（2試合目の見出しが枠の中）
assert (_x['match_no'], _x['fighter2'], _x['winner'], _x['round'], _x['time']) == ('4', '瑠夏', '2', '3', '1:24'), _x
assert [x for x in _b if x['fighter2'] == '畠山岬'][0]['fighter1'] == '加藤雄'   # 「加藤 雄」の空白を詰める
_e, _b = rise.parse_event(read('rise_west19.html'), 'u')
_x = [x for x in _b if x['fighter1'] == '山元剣心'][0]
assert (_x['winner'], _x['method'], _x['round'], _x['time']) == ('2', 'KO', '4', '0:33'), _x   # 3分3R延長1R の「延長R 0分33秒」→ 4R
assert [x for x in _b if x['fighter1'] == '祐輝'][0]['winner'] == 'draw'
assert rise.parse_event('<h3 class="p-result__article-title">RISE60</h3><span class="-date">2009年11月22（日）</span>', 'u')[0]['date'] == '2009-11-22'   # 「日」の無い日付（97回目）
assert rise.split_fighter('⚪︎松本天志（HAWK GYM／同級2位）') == ('w', '松本天志', 'HAWK GYM')   # RISE170 の勝ちの印「⚪︎」（97回目）
assert rise.parse_method('2R反則勝ち') == ('反則', '2', '') and rise.parse_method('判定　2−0（30-29,29-29,30-28）') == ('判定2-0', '', '')
assert rise.parse_method('ノーコンテスト※偶然のローブローにより愛翔がドクターストップで続行不可能、1R 1分01秒ノーコンテスト')[0] == '無効試合'   # ドクターストップの文字があっても無効試合（98回目）
assert rise.parse_method('延長R KO[2分59秒]', '3分3R延長1R') == ('KO', '4', '2:59') and rise.parse_method('延長R TKO[3分00秒]ドクターストップ', '3分3R延長1R') == ('TKO（ドクターストップ）', '4', '3:00')   # 前は決まり手が「延長」になっていた（作業1 2026-12-21）
assert rise.event_links('<a href="https://rise-rc.com/result/rise192_result/">x</a><a href="https://rise-rc.com/result/resultyear/2025/">') == ['https://rise-rc.com/result/rise192_result/']
print('RISE 公式: 正常')

# KNOCK OUT 公式（knockout.py、90回目に足した）：勝敗の印・判定の数（採点の表から）・引き分け
import knockout
_e, _b = knockout.parse_event(read('knockout_70.html'), 'marooms_presents_knock_out70')
_e2, _b2 = knockout.parse_event(read('knockout_70.html').replace('1R 1:08', '1R 終了時', 1), 'x')   # 「1R 終了時」＝見出しの「3分3R」の1ラウンドの終わり（作業5 2026-12-23）
assert ('KO', '1', '3:00') in [(b['method'], b['round'], b['time']) for b in _b2], _b2
assert [(b['round'], b['time']) for b in _b if b['winner'] == 'draw'] == [('3', '3:00')]   # 採点のある引き分け（延長の無い 3分3R）は 3R 3:00
assert (_e['date'], _e['name'], _e['venue']) == ('2026-11-15', 'MAROOMS presents KNOCK OUT.70', '後楽園ホール') and len(_b) == 11, (_e, len(_b))
_x = [x for x in _b if x['match_no'] == '11'][0]
assert (_x['fighter1'], _x['fighter2'], _x['winner'], _x['method'], _x['round'], _x['time']) == ('木村“フィリップ”ミノル', '高塩竜司', '1', 'KO', '1', '1:08'), _x
_x = [x for x in _b if x['match_no'] == '4'][0]
assert (_x['winner'], _x['method']) == ('2', '判定2-1'), _x   # 「28-29｜29-28｜28-29」
assert [x for x in _b if x['match_no'] == '1'][0]['winner'] == 'draw'
for _r in ('1R3分・2R2分・3R1分', '1R目3分・2R目2分・3R目1分'):   # UNLIMITED ルールのラウンドごとの長さ：本戦の判定は 3R 1:00（作業5 2026-12-25）
    _e3, _b3 = knockout.parse_event(read('knockout_70.html').replace('3分3R', _r), 'x')
    assert [(x['round'], x['time']) for x in _b3 if x['match_no'] in ('4', '8')] == [('3', '1:00')] * 2, _b3
print('KNOCK OUT 公式: 正常')

# NJKF 公式（njkf.py、90回目に足した）：WordPress の記事の本文。印・「VS」の行・「VS」の無い年（2021年の west）・「0-3判定」・題名の日付
import njkf, json as _json
_d = _json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'njkf_posts.json'), encoding='utf-8'))
_b = njkf.parse_post(_d[0]['content']['rendered'], 'x')
assert len(_b) == 11 and njkf.find_date(njkf.lines_of(_d[0]['content']['rendered']), _d[0]['title']['rendered'], '2009') == '2009-02-08', len(_b)
_x = _b[0]
assert (_x['match_no'], _x['fighter1'], _x['gym1'], _x['fighter2'], _x['winner'], _x['method']) == ('11', 'HANAWA', 'ブリザード', 'KING皇兵', '1', '判定2-0'), _x
assert (_b[2]['winner'], _b[3]['method'], _b[3]['round'], _b[3]['time']) == ('draw', 'KO', '2', '0:56'), _b[3]
_b = njkf.parse_post(_d[2]['content']['rendered'], 'x')
assert len(_b) == 16 and (_b[0]['fighter1'], _b[0]['winner'], _b[0]['method']) == ('泉丈成', '1', '判定3-0') and (_b[2]['round'], _b[2]['time']) == ('1', '0:25'), _b[:3]
assert njkf.find_date(njkf.lines_of(_d[3]['content']['rendered']), _d[3]['title']['rendered'], '2026') == '2026-10-24'   # 本文の選手の生年月日を開催日にしない
assert njkf.event_name('2009年02月08日 試合結果 ROAD TO REAL KING 7【GO FOR BROKE】') == 'ROAD TO REAL KING 7【GO FOR BROKE】'
assert njkf.find_date(['大会情報', '2026 年 4 月 5 日(日)', '東京・後楽園ホール'], '4.5(日) NJKF×CHALLENGER 13 試合結果', '2025') == '2026-04-05' and njkf.find_venue(['大会情報', '2026 年 4 月 5 日(日)', '東京・後楽園ホール']) == '東京・後楽園ホール'   # 分類の年が違う記事・空白の入った日付（98回目）
assert njkf.find_venue(["「NJKF2020 west Young Fight」", "2020年12月6日（日）", "岡山・FIGHT CLUB拳之会", "OPEN 12:30 / START 13:00", "第5試合　交流戦　100kg契約　3分3R"]) == "岡山・FIGHT CLUB拳之会"   # 日付だけの行の次の会場（101回目）
assert njkf.find_date(["ROAD TO REAL KING 14", "NJKF主催興行", "2009年11月28日(土)　東京・後楽園ホール", "OPEN：16時45分"], "2010年11月28日 試合結果 ROAD TO REAL KING 14", "2009") == "2009-11-28"   # 題名の日付が間違っている記事は本文の曜日つきの日付（101回目）
_b = njkf.parse_post(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'njkf_2015_6th.html'), encoding='utf-8').read(), 'x')   # 「VS 判定0-3 … ○ 名前」が1行につながった記事（NJKF 2015 6th。101回目）
assert len(_b) == 2 and (_b[0]['fighter2'], _b[0]['winner'], _b[1]['fighter1'], _b[1]['method'], _b[1]['round'], _b[1]['time']) == ('アランチャイ・ギャットパッタラパン', '2', 'Alexis Barateau', 'KO', '2', '3:04'), _b
print('NJKF 公式: 正常')

# DEEP☆KICK 公式（deepkick.py、90回目に足した）：印（○◎⚪︎×△）・「2'14"」の時間・本文の開催日と会場・題名の「9.20」
import deepkick
# 「〇名前（所属）」・決まり手の行・「×名前（所属）」の形、開催日はページの下の「DEEP☆KICK 40」の次の行、「KO 2R20秒」（103回目）
_e, _b = deepkick.parse(read('deepkick40.html'), 'x', '201909')
assert (_e['date'], _e['name'], _e['venue']) == ('2019-09-15', 'DEEP☆KICK 40', '泉大津市・テクスピア大阪') and len(_b) == 12, (_e, len(_b))
assert (_b[0]['fighter1'], _b[0]['winner'], _b[0]['method']) == ('滉大', '1', '判定3-0') and (_b[1]['method'], _b[1]['round'], _b[1]['time']) == ('KO', '2', '0:20') and _b[7]['winner'] == 'draw', _b[:2]
_e, _b = deepkick.parse(read('deepkick_1.html'), 'x', '200907')
assert (_e['date'], _e['name'], _e['venue']) == ('2009-07-05', 'DEEP☆KICK 旗揚げ興行', '大阪市・Zepp Osaka'), _e
_x = [x for x in _b if x['fighter1'] == '中嶋平八'][0]
assert (_x['gym1'], _x['fighter2'], _x['gym2'], _x['winner'], _x['method'], _x['round'], _x['time']) == ('NJKF・誠至会', 'ヨックタイ・シスオー', '', '1', 'KO', '2', '0:28'), _x
assert [x for x in _b if x['fighter1'] == '北野大和'][0]['winner'] == '2' and not any('空手' in x['title'] for x in _b)
_e, _b = deepkick.parse(read('deepkick_80.html'), 'x', '202610')
assert _e['date'] == '2026-09-20' and _e['name'] == '株式会社アドバンス presents DEEP☆KICK 80' and len(_b) == 5, (_e, len(_b))
assert (_b[1]['fighter2'], _b[1]['winner'], _b[1]['method']) == ('鉢田歩揮', '2', '判定3-0'), _b[1]   # 「⚪︎」も勝ち
# 2019〜2021年の記事：日付・会場が本文の頭の「4月7日テクスピア大阪で行われた」「6月9日(日) 大阪市・平野区民ホールにおいて」だけ（97回目）
_e, _b = deepkick.parse(read('deepkick_39.html'), 'x', '201904')
assert (_e['date'], _e['name'], _e['venue']) == ('2019-04-07', 'DEEP☆KICK 39', 'テクスピア大阪') and len(_b) == 11, (_e, len(_b))
_e, _b = deepkick.parse(read('deepkick_zero_20190609.html'), 'x', '201906')
assert (_e['date'], _e['name'], _e['venue']) == ('2019-06-09', 'DEEP☆KICK ZERO', '大阪市・平野区民ホール') and len(_b) == 9, (_e, len(_b))
_e, _b = deepkick.parse(read('deepkick_81.html'), 'x', '20261213')
assert (_e['date'], _e['venue']) == ('2026-12-06', '泉大津市・テクスピア大阪') and len(_b) == 11 and sum(x['winner'] == 'nc' for x in _b) == 1, (_e, len(_b))   # ページの下の「大会情報」の会場（次の大会の案内は使わない。98回目）。由知 vs 長谷川心 の無効試合も（120回目）
_e, _b = deepkick.parse(read('deepkick_45.html'), 'x', '202008')
assert (_e['date'], _e['name'], _e['venue']) == ('2020-07-26', 'DEEP☆KICK 45', '泉大津市・テクスピア大阪') and len(_b) == 9, (_e, len(_b))   # 本文に日付が無く、下の「大会情報」の「同日開催」（前の大会の日付）（101回目）
assert not any('OP' in x['label'] and 'NEXT' in x['title'] for x in deepkick.parse(read('deepkick_39.html'), 'x', '201904')[1])   # NEXT☆LEVEL（アマチュア）の OP の試合は入れない（決め事(w)。作業5 36回目。39・45・81・ZERO で 18→11・10→9・13→11・11→9）
print('DEEP☆KICK 公式: 正常')

# Bigbang 公式（bigbang.py、90回目に足した）：「勝者 名前」と対戦の名前を照らす・「勝者 城戸康裕（防衛1）」・引き分け・不戦勝は入れない
import bigbang
_e, _b = bigbang.parse(read('bigbang_20.html'), 'x')
assert (_e['date'], _e['name'], _e['venue']) == ('2015-02-15', 'Bigbang20', 'ディファ有明') and len(_b) == 17, (_e, len(_b))
assert (_b[0]['fighter1'], _b[0]['winner'], _b[0]['method']) == ('城戸康裕', '1', '判定3-0'), _b[0]
_x = [x for x in _b if x['fighter1'] == '笹谷淳'][0]
assert (_x['winner'], _x['method'], _x['round'], _x['time']) == ('1', 'TKO', '2', '1:05'), _x
assert [x for x in _b if x['fighter1'] == '宮崎勇樹'][0]['winner'] == 'draw'
_e, _b = bigbang.parse(read('bigbang_58.html'), 'x')
assert len(_b) == 12 and not any(x['fighter1'].startswith('ボーンチャンナロン') for x in _b) and [x for x in _b if x['fighter2'] == '小林海優'][0]['winner'] == '2'
_e, _b = bigbang.parse('<div class="entry"><p>Bigbang 44 / 2023年1月22日 / 後楽園ホール</p><p>オープニング 第1試合曽我好健 vs 大久保祐</p><p>52kg契約 / 2分2R</p><p>勝者 曽我好健 / 判定2-1</p></div>', 'x')
assert [(x['fighter1'], x['fighter2'], x['winner']) for x in _b] == [('曽我好健', '大久保祐', '1')], _b   # 「第1試合」を名前に入れない（118回目）
print('Bigbang 公式: 正常')

# HOOST CUP 公式（hoostcup.py、90回目に足した）：Shift_JIS・「【勝者：大岩】」（名字だけ）・昼の部と夜の部・「2R KO 1’43”」
import hoostcup
_e, _b = hoostcup.parse(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'hoostcup_20260726.html'), 'rb').read().decode('cp932', 'replace'), '20260726-hoostcup')
assert (_e['date'], _e['name'], _e['venue']) == ('2026-07-26', 'HOOST CUP CENTRAL KICK Vol.1', '名古屋ダイヤモンドホール') and len(_b) == 14, (_e, len(_b))
assert (_b[0]['fighter1'], _b[0]['winner'], _b[0]['method']) == ('大岩竜世', '1', '判定3-0') and _b[1]['winner'] == '2' and _b[5]['winner'] == 'draw', _b[:2]
assert (_b[6]['method'], _b[6]['round'], _b[6]['time']) == ('KO', '2', '1:43') and not any('xxx' in x['fighter1'] for x in _b), _b[6]
# 2022年11月より前の古い形のページ（97回目）：選手の枠の class="p11 win"（2019年）・「勝者」の文字（2014年）・「○名前 VS ×名前」（2022年）
def _hc(n, sid):
    return hoostcup.parse(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', n), 'rb').read().decode('cp932', 'replace'), sid)
_e, _b = _hc('hoostcup_20190526.html', '20190526-hoostcup')
assert (_e['date'], _e['name']) == ('2019-05-26', 'KINGS NAGOYA6') and len(_b) == 17, (_e, len(_b))
assert (_b[0]['fighter1'], _b[0]['gym1'], _b[0]['winner'], _b[0]['method'], _b[0]['round'], _b[0]['time']) == ('大石駿介', 'OISHI-GYM', '1', 'KO', '1', '2:58'), _b[0]
assert (_b[1]['fighter2'], _b[1]['winner']) == ('高橋一眞', '2') and _b[4]['method'] == '延長判定2-0', _b[4]
_e, _b = _hc('hoostcup_20160320.html', '20160320-hoostcup')   # 結果の前に動画の枠のある古い形（作業5 2026-12-23。前は決まり手・R・時間が空）
assert [(b['method'], b['round'], b['time']) for b in _b[:2]] == [('TKO', '3', '1:34'), ('判定3-0', '', '')], _b[:2]
_e, _b = _hc('hoostcup_20141227.html', '20141227-hoostcup')
assert [(b['round'], b['time']) for b in _b if b['winner'] == 'draw'] == [('3', '3:00')], _b   # 採点のある引き分け（3分3R）は 3R 3:00（作業5 2026-12-23）
assert len(_b) == 13 and (_b[0]['fighter2'], _b[0]['winner'], _b[0]['method']) == ('健太', '2', '延長判定2-1'), _b[0]
assert [x['winner'] for x in _b if x['fighter1'] == '石井一成'] == ['draw'] and [(x['method'], x['round'], x['time']) for x in _b if x['fighter1'] == '和真'] == [('KO', '3', '2:17')]
_e, _b = _hc('hoostcup_20220710.html', '20220710-hoostcup')
assert _e['name'] == 'KINGS NAGOYA11' and len(_b) == 15 and (_b[1]['fighter2'], _b[1]['winner']) == ('MAMUTI', '2') and _b[2]['fighter1'] == '溝口孝湖', _b[:3]
# 公式の表の「TK0」（O が数字の 0）・「3R 1’22”」（R・時間だけ）を読む（作業5 2026-12-23）
from rise import parse_method as _pm
assert _pm(hoostcup.norm_mt("1R TK02'42” 平野に1Rダウン2有。3回目でTKO"))[:3] == ('TKO', '1', '2:42')
assert _pm(hoostcup.norm_mt("3R TK0 1'36”")) == ('TKO', '3', '1:36') and _pm(hoostcup.norm_mt("4R 2'04” TK0")) == ('TKO', '4', '2:04')
assert _pm(hoostcup.norm_mt('3R 1’22”'))[1:] == ('3', '1:22') and _pm(hoostcup.norm_mt('2R KO 1’43”')) == ('KO', '2', '1:43')
assert hoostcup.old_method('【2R 終了GONG間際】TKO(ヒジ攻撃で[x]がドクターチェック）') == ('TKO', '2', '') and hoostcup.old_method('【2R】2分38秒 KO') == ('KO', '2', '2:38') and hoostcup.old_method('【1R】2分40秒 右ハイキックによるKO') == ('KO', '1', '2:40')
# R が先で時間が決まり手の後（RISE「2R KO[2分41秒]」「2R KO [43秒]」、ジャパンキック「2RTKO 46秒」）・NJKF「TKO 3R.0分54秒」「TKO 3R 2’49」（作業5 2026-12-23）
assert _pm('2R KO[2分41秒]') == ('KO', '2', '2:41') and _pm('2R KO [43秒] 顔面への膝蹴り') == ('KO（顔面への膝蹴り）', '2', '0:43') and _pm('2RTKO 46秒') == ('TKO', '2', '0:46')
assert _pm('TKO 3R.0分54秒') == ('TKO', '3', '0:54') and _pm('TKO 3R 2’49') == ('TKO', '3', '2:49') and _pm('3RTKO') == ('TKO', '3', '')
assert _pm('1R 終了時TKO', 'ウェルター級 / 3分3R') == ('TKO', '1', '3:00') and _pm('TKO 4R終了時', 'ライト級 3分5R') == ('TKO', '4', '3:00') and _pm('4RTKO終了 ※カットによるストップ', '') == ('TKO', '4', '') and _pm('1R終了時 TKO', '3分3R 延長2分1R') == ('TKO', '1', '')
import jka as _jka
assert _jka.method_of('2RTKO 46秒') == ('TKO', '2', '0:46') and _jka.method_of('3RTKO') == ('TKO', '3', '')
assert _pm('KO 3R(2分58秒)') == ('KO', '3', '2:58') and _pm('KO 1R(35秒)') == ('KO', '1', '0:35') and _pm('2R(KO 0分25秒)') == ('KO', '2', '0:25') and _pm('KO 3R(延長1R)') == ('KO', '3', '')   # RISE 公式（作業5 2026-12-23）
assert _pm('3R 0-3【27-29、27-29、26-30】', '3分3R') == ('判定3-0', '3', '') and _pm('1R KO【00分54秒】 ※左フック（3ノックダウン）', '3分3R') == ('KO', '1', '0:54')   # 「判定」の字が無い（RISE WORLD SERIES 2026 TOKYO FINAL。作業5 2026-12-24）
assert hoostcup.title_name('<title>KINGS NAGOYA20【ホーストカップHoostCup】2026年12月13日  名古屋金城ふ頭アリーナ</title>') == 'HOOST CUP KINGS NAGOYA20' and hoostcup.title_name('<title>x</title>') == ''
print('HOOST CUP 公式: 正常')

# NKB 公式（nkb.py、90回目に足した）：印が名前の前・後ろ、「本戦 判定ドロー」「延長 判定3-0」で印が両方△の試合は入れない、2019年の「●」（勝ち）と「×」
import nkb
_d = _json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'nkb_posts.json'), encoding='utf-8'))
_p = [x for x in _d if '鐡人' in x['title']['rendered']][0]
_b = nkb.parse_post(_p['content']['rendered'], 'x')
assert nkb.event_of(_p)['date'] == '2026-10-10' and nkb.event_of(_p)['venue'] == '後楽園ホール'
_x = _b[0]
assert (_x['fighter1'], _x['gym1'], _x['fighter2'], _x['winner'], _x['method'], _x['round'], _x['time']) == ('大月慎也', 'Team arco iris', '健吾', '2', 'KO', '2', '1:35'), _x
assert not any(x['fighter1'] == '堀井幸輝' for x in _b) and not any(x['fighter1'] == '中澤花道' for x in _b)
_p = [x for x in _d if x['title']['rendered'].startswith('2019')][0]
_b = nkb.parse_post(_p['content']['rendered'], 'x')
assert (_b[0]['fighter1'], _b[0]['fighter2'], _b[0]['winner']) == ('ひろあき', '髙橋亮', '2'), _b[0]
print('NKB 公式: 正常')

# ジャパンキックボクシング協会 公式（jka.py、90回目に足した）：1試合1行の書き方（●が負け）・前の書き方（印の行が2つと決まり手の行）・開催日は会場の付いた日付の行
import jka
_e, _b = jka.parse(read('jka_insist26.html'), 'x')
assert (_e['date'], _e['name'], _e['venue']) == ('2026-03-15', 'KICK Insist26', '後楽園ホール') and len(_b) == 13, (_e, len(_b))
assert (_b[0]['fighter1'], _b[0]['gym1'], _b[0]['winner'], _b[0]['method']) == ('瀧澤博人', 'ビクトリージム', '2', '判定3-0'), _b[0]
assert (_b[2]['method'], _b[2]['round'], _b[2]['time']) == ('KO', '1', '2:18') and _b[5]['winner'] == 'draw' and not any(x['fighter1'] == '西原茉生' for x in _b)
_e, _b = jka.parse(read('jka_challenger6.html'), 'x')   # 見出しが「9.ダブルメインイベント2」（「・」でなく「.」）・「2R1分19秒TKO」（101回目）
assert (_e['date'], _e['name']) == ('2022-09-18', 'Challenger6') and len(_b) == 9 and (_b[0]['fighter1'], _b[0]['winner'], _b[0]['method'], _b[0]['round'], _b[0]['time']) == ('モトヤスック', '1', 'TKO', '2', '1:19'), (_e, _b[:1])
assert jka.method_of('3R 21秒 TKO') == ('TKO', '3', '0:21')
_e, _b = jka.parse(read('jka_insist10.html'), 'x')
assert _e['date'] == '2020-11-22' and len(_b) == 10 and (_b[0]['fighter1'], _b[0]['winner'], _b[0]['method']) == ('瀧澤博人', '1', '判定2-1'), _b[0]
# 2019〜2023年ごろの「<7・ダブルメインイベント2 …>」「○名前(肩書き/所属)」・決まり手・「●名前(…)」の形（97回目）
_e, _b = jka.parse(read('jka_kick_insist15.html'), 'x')
assert (_e['date'], _e['name']) == ('2023-03-19', 'KICK Insist15') and len(_b) == 14, (_e, len(_b))
assert (_b[0]['fighter1'], _b[0]['gym1'], _b[0]['winner'], _b[0]['method'], _b[0]['round'], _b[0]['time']) == ('永澤サムエル聖光', 'ビクトリー', '1', 'KO', '1', '2:48'), _b[0]
assert _b[1]['fighter1'] == '睦雅' and _b[3]['winner'] == '2' and _b[4]['winner'] == 'draw', _b[1:5]
# 見出しが「9.メインイベント …」で、選手の行・「(決まり手)」の行・選手の行が別々の形（Road to KING、2023年5月21日。103回目）
_e, _b = jka.parse(read('jka_road_to_king.html'), 'x')
assert (_e['date'], _e['name']) == ('2023-05-21', 'Road to KING') and len(_b) == 7, (_e, len(_b))
assert (_b[0]['fighter1'], _b[0]['winner'], _b[0]['method'], _b[0]['round']) == ('睦雅', '1', 'TKO', '1') and _b[1]['winner'] == 'draw' and (_b[2]['method'], _b[5]['winner']) == ('判定3-0', '2'), _b[:3]
print('ジャパンキックボクシング協会 公式: 正常')

# eFight の試合結果の記事（efight_kick.py、90回目に足した。公式に結果の一覧が無い MA日本キック・REBELS・J-NETWORK・2020年までの KNOCK OUT）
import efight_kick
# 年の無い日付の行「10月23日(日)東京・後楽園ホール」は記事が出た日の年（103回目）
_e, _b = efight_kick.parse(efight_kick.body_lines(read('efight_titans31.html')), 'x', '2022-10-24')
assert (_e['date'], _e['name'], _e['venue']) == ('2022-10-23', 'TITANS NEOS 31', '東京・後楽園ホール') and _b and _b[0]['fighter1'] == '重森陽太', (_e, _b[:1])
_e, _b = efight_kick.parse(efight_kick.body_lines(read('efight_majkf_tekken12.html')), 'x')
assert (_e['date'], _e['venue']) == ('2019-07-07', '千葉・ハミルトンホテル上総') and len(_b) == 8, (_e, len(_b))   # エキシビション2試合は入れない
assert (_b[0]['fighter1'], _b[0]['gym1'], _b[0]['fighter2'], _b[0]['winner'], _b[0]['method'], _b[0]['round'], _b[0]['time']) == ('島野浩太朗', '菅原道場', 'ウ・スンボム', '1', 'KO', '1', '2:51'), _b[0]
assert _b[2]['winner'] == 'draw' and _b[3]['winner'] == '2'
_e, _b = efight_kick.parse(efight_kick.body_lines(read('efight_knockout_20170212.html')), 'x')   # 2017年ごろの古い形（印が名前の後ろ・所属が次の行）
assert _e['name'] == 'KNOCK OUT vol.1' and len(_b) == 7, (_e, len(_b))
assert (_b[0]['fighter1'], _b[0]['gym1'], _b[0]['fighter2'], _b[0]['winner'], _b[0]['method'], _b[0]['round'], _b[0]['time']) == ('不可思', 'クロスポイント大泉', '山口裕人', '1', 'KO', '3', '1:50'), _b[0]
assert _b[3]['winner'] == 'draw' and _b[6]['method'] == '判定3-0'
# ムエタイSF（108回目）：「判定2-0(30-29、29-29、30-28)」・「2RTKO(…)」、セミプロの試合は入る（build.py でアマチュア（立ち技）にする）
_e, _b = efight_kick.parse(efight_kick.body_lines(read('efight_mtsf_vol12_p3.html')), 'x')
assert len(_b) == 7 and (_b[0]['fighter1'], _b[0]['winner'], _b[0]['method']) == ('袴田悠太', '1', '判定2-0') and (_b[3]['method'], _b[3]['round']) == ('TKO', '2'), _b[:4]
_e, _b = efight_kick.parse(['2026年8月8日(土)愛知・東別院テラスホール', '▼メインイベント第10試合 58kg契約 3分3R', '△ 一仁(真樹ジムAICHI)', 'ドロー(1-0/30-29、29-29,29-29)', '△中島大翔(GETOVER)'], 'x')
assert (_b[0]['winner'], _b[0]['method']) == ('draw', '判定1-0'), _b
print('eFight の試合結果の記事: 正常')

# BOUTREVIEW の試合結果の記事（boutreview_kick.py、91回目に足した。公式に結果の一覧が無いキックの団体・大会）
import boutreview_kick
# 「1R KO」「4R 判定0-3」の決まり手（KING OF STRIKERS ROUND 49）、見出しが「メインイベント(第16試合)」（KING OF SOUL vol.7.5）（103回目）
def _brp(n):
    _L = boutreview_kick.body_lines(read(n))
    _i = next(j for j, x in enumerate(_L) if re.match(r'^\d{4}年\s*\d{1,2}月\s*\d{1,2}日', x))
    return boutreview_kick.parse(_L[max(0, _i - 2):])
_e, _b = _brp('br_kos49.html')
assert _e['date'] == '2026-02-15' and len(_b) == 11, (_e, len(_b))
_x = [x for x in _b if x['fighter1'] == '百田海愛'][0]
assert (_x['winner'], _x['method'], _x['round'], _x['time']) == ('1', 'KO', '1', ''), _x
_x = [x for x in _b if x['fighter1'] == '山口唯翔'][0]
assert (_x['winner'], _x['method'], _x['round']) == ('2', '判定3-0', ''), _x
_e, _b = _brp('br_kos75.html')
assert len(_b) == 3 and (_b[0]['label'], _b[0]['fighter2'], _b[0]['winner'], _b[0]['method'], _b[0]['round'], _b[0]['time']) == ('メインイベント', '礼司', '2', 'TKO', '1', '1:43'), _b[:1]
_e, _b = boutreview_kick.parse(boutreview_kick.body_lines(read('boutreview_hoostcup_20181223.html')))
assert (_e['date'], _e['name'], _e['venue']) == ('2018-12-23', 'グループエスカラデーPRESENTS HOOST CUP KINGS NAGOYA 5', '名古屋国際会議場 イベントホール'), _e
assert len(_b) == 11 and (_b[0]['fighter1'], _b[0]['gym1'], _b[0]['fighter2'], _b[0]['winner'], _b[0]['method']) == ('大石駿介', 'OISHI GYM', 'ウナイ・カロ', '1', '判定3-0'), _b[0]
assert (_b[2]['method'], _b[2]['round'], _b[2]['time']) == ('KO', '1', '1:23') and _b[6]['winner'] == 'draw', _b[2]
_e, _b = boutreview_kick.parse(boutreview_kick.body_lines(read('boutreview_bom_20181209.html')))
assert _e['date'] == '2018-12-09' and (_b[3]['fighter2'], _b[3]['winner'], _b[3]['method'], _b[3]['round'], _b[3]['time']) == ('一航', '2', 'KO', '1', '2:38'), _b[3]
print('BOUTREVIEW の試合結果の記事: 正常')

# K-1 JAPAN GROUP 公式（k1group.py）：Krush.193 の結果ページ（勝敗の印・決まり手・R・時間・動画）
import k1group
_e, _b = k1group.parse_event(read('k1group_krush193.html'), '16676', 'u')
assert (_e['date'], _e['name'], _e['venue']) == ('2026-10-31', 'Krush.193', '後楽園ホール') and len(_b) == 12, (_e, len(_b))
assert (_b[0]['fighter1'], _b[0]['winner'], _b[0]['method'], _b[0]['round'], _b[0]['time'], _b[0]['video']) == ('ケンジ・ザノリニ', '1', 'KO', '2', '0:54', 'https://youtu.be/oE9rCBqccis'), _b[0]
assert (_b[2]['winner'], _b[2]['method']) == ('2', '判定3-0（29-28・30-29・30-29）'), _b[2]   # 採点の行「28:29/29:30/29:30」を勝者の側から（受け箱 873・作業5）
assert _b[4]['method'] == '判定2-0（30-29・30-30・29-28）', _b[4]
assert k1group.judge_scores('2-0 28:30/30:30/29:30', '1', 2, 0) == ''   # 向きが票と合わない採点は入れない
assert k1group.judge_scores('3-0 10:9/10:9/10:9', 'draw', 3, 0) == ''
assert (_b[0]['k1_id1'], _b[0]['k1_id2'], _b[1]['k1_id2']) == ('1813', '1814', '1817'), _b[0]   # 名前のリンク先の公式の選手番号（作業3 2026-12-25）
_k1h = '<title>Krush.90|x</title><h4 class="c-match-card-headline">第1試合</h4><div class="fighter__figure "><p class="fighter__name">A</p></div><div class="fighter__figure --lose"><p class="fighter__name">B</p></div><p class="info__text">判定<span class="info__detail">3\u20100</span></p>'
assert k1group.parse_event(_k1h, 'kr90', 'u')[1][0]['method'] == '判定3-0'   # 票の U+2010 の「‐」（受け箱 723・作業5）
print('K-1 JAPAN GROUP 公式: 正常')

# UWF系の取り込み（uwf.py）：プロレス試合結果データベースの記事（勝ちの印 ○・〇、「3回0分50秒」、名前の後ろの D0E3・注5 を外す）
import uwf
_t = read('pwdata_19870326.html')
_e, _b = uwf.parse(re.search(r'<title>(.*?)</title>', _t, re.S).group(1), _t.split('<body', 1)[-1])
assert _e['date'] == '1987-03-26' and _e['venue'] == '大阪城ホール', _e
_k = [x for x in _b if x['fighter1'] == '木村健吾'][0]
assert (_k['fighter2'], _k['winner'], _k['round'], _k['time']) == ('ケリー・J・ウィルソン', '1', '2', '1:17'), _k
_e, _b = uwf.parse('藤原組「旗揚げ戦」1991年3月4日　後楽園ホール　試合結果', '<p>▼30分1本勝負<br>①〇臼田勝美D0E3（11分6秒　腕ひしぎ逆十字固め）×船木勝一D2E4<br>②田中稔D0E5注5（11分30秒　足首固め）×小野武志</p>')
assert [(x['fighter1'], x['fighter2'], x['winner']) for x in _b] == [('臼田勝美', '船木勝一', '1'), ('田中稔', '小野武志', '1')], _b
print('UWF系の取り込み: 正常')

# バトル・ニュースの【試合結果】の記事（battlenews_kick.py、92回目）
import battlenews_kick
_e, _b = efight_kick.parse(battlenews_kick.lines(read('battlenews_knockout_20170401.html')), 'x')
assert (_e['date'], _e['name'], _e['venue']) == ('2017-04-01', 'KNOCK OUT vol.2', '大田区総合体育館') and len(_b) == 6, (_e, len(_b))
assert (_b[0]['fighter1'], _b[0]['gym1'], _b[0]['winner'], _b[0]['method'], _b[0]['round'], _b[0]['time']) == ('不可思', 'クロスポイント吉祥寺', '1', 'TKO', '4', '1:01'), _b[0]
assert (_b[4]['winner'], _b[4]['method']) == ('2', '判定2-0') and (_b[5]['method'], _b[5]['round'], _b[5]['time']) == ('KO', '2', '0:18')
print('バトル・ニュースの試合結果の記事: 正常')
assert boutreview_kick.fix_year('2021-03-13', '2022-03-14T09:00:00') == '2022-03-13' and boutreview_kick.fix_year('2021-12-30', '2022-01-02T00:00:00') == '2021-12-30'
print('BOUTREVIEW の記事の年の書き違い: 正常')
_e, _b = efight_kick.parse(efight_kick.body_lines(read('efight_bom_20210926.html')), 'x')   # 「2021年9月25日(日)」は曜日の合う9月26日に直す
assert _e['date'] == '2021-09-26' and efight_kick.fix_day('2021-09-25', '土') == '2021-09-25' and efight_kick.fix_day('2021-09-25', '') == '2021-09-25', _e
assert efight_kick.fix_day('2016-04-16', '日', '2016-04-16') == '2016-04-16' and efight_kick.fix_day('2021-09-25', '日', '2021-09-27') == '2021-09-26'   # 記事が出た日より後の日には直さない（101回目）
print('eFight の記事の日付と曜日の食い違い: 正常')

# Wikipedia の戦績表から足したキックの試合（build.py の KWP、96回目）：同じ大会に、両方の名前が似た試合が2つ入っていないか
_p = os.path.join(here, '..', '_site', 'data', 'wiki_kick_added.tsv')
if os.path.exists(_p):
    import csv as _csv, json as _json, difflib as _dl
    _B = _json.load(open(os.path.join(here, '..', '_site', 'data', 'bouts.json'), encoding='utf-8'))
    _n = lambda s: re.sub(r'[\s・ー＝="“”]', '', s or '')
    _sim = lambda a, b: a == b or _dl.SequenceMatcher(None, a, b).ratio() >= 0.6
    _bad = []
    for _a in _csv.DictReader(open(_p, encoding='utf-8'), delimiter='\t'):
        _x1, _x2 = _n(_a['fighter1']), _n(_a['fighter2'])
        # 似た試合が2つ以上あれば二重（1つだけなら、あとで data/bout_ids.tsv で名前を直したその試合。119回目）
        _hit = [_b0 for _b0 in _B.get(_a['event_id'], [])
                if any(_sim(_x1, _n(_b0[_p1])) and _sim(_x2, _n(_b0[_p2])) for _p1, _p2 in ((2, 4), (4, 2)))]
        if len(_hit) > 1:
            _bad.append((_a['event_id'], _a['fighter1'], _a['fighter2'], [(_b0[2], _b0[4]) for _b0 in _hit]))
    assert not _bad, _bad[:5]
    print('Wikipedia の戦績表から足したキックの試合の二重: なし')
# build.py の dec_full_time：判定の試合の最終ラウンド・終了時間を見出しのルールから出す（99回目）
import re as _re, unicodedata as _ud
_src = open(os.path.join(os.path.dirname(here), 'build.py'), encoding='utf-8').read()
_i = _src.index('def dec_full_time'); _ns = {'re': _re, 'unicodedata': _ud}
exec(_src[_i:_src.index('\ndef ', _i + 5)], _ns); _dft = _ns['dec_full_time']
assert _dft('K-1スーパー・ライト級(-65kg)/3分3R・延長1R', '判定3-0', '1') == ('3', '3:00')
assert _dft('30kg 級 1 分 30 秒 3R', '判定2-1', '1') == ('3', '1:30')
assert _dft('3分5R', '判定3－0', '2') == ('5', '3:00')
assert _dft('3分3R', '判定1-1', 'draw') == ('3', '3:00')
assert _dft('3分3R 延長1R', '判定0-0', '1') == ('', '')        # 延長で決まったかもしれない
assert _dft('Krushフェザー級/3分3R・延長1R', '延長判定（0-3 9:10/9:10/9:10）', '2') == ('4', '3:00')   # 延長が1回だけのルールの延長判定（作業B 10回目）
assert _dft('スーパーフェザー級(-60kg)3分3R延長1R', '延長判定3-0', '1') == ('4', '3:00')
assert _dft('タイトルマッチ 3分5R無制限延長R', '延長判定3-0', '1') == ('', '') and _dft('K-1甲子園準決勝※延長3分1Rあり', '判定3-0', '1') == ('', '')
assert _dft('KIDS MMA 1.5分2R', '判定3-0', '1') == ('2', '1:30')
assert _dft('3分3R延長2分1R', '延長判定3-0', '1') == ('4', '2:00') and _dft('3分3R（延長2分1R）', '判定3-0', '1') == ('3', '3:00')
assert _dft('3分3R延長1R', '再延長判定3-0', '1') == ('', '') and _dft('3分3R延長1R', '延長KO', '1') == ('', '') and _dft('3分3R・最大延長1R', '延長判定2-1', '1') == ('', '')
assert _dft('3分3R', '延長判定3-0', '1') == ('', '')
assert _dft('1R3分2R2分', '判定3-0', '1') == ('', '')
assert _dft('', '判定3-0', '1') == ('', '')
assert _dft('3分3R', 'KO', '1') == ('', '')
assert _dft('62kg・3回戦(1R2分)', '判定3-0', '1') == ('3', '2:00')   # 古い BOUTREVIEW の「3回戦(1R2分)」（110回目）
assert _dft('3回戦(1R2分)', '延長判定3-0', '1') == ('', '')
assert _dft('王座決定トーナメント準決勝・3分3回戦延長1R', '判定2-0', '1') == ('3', '3:00')   # 分数のすぐ後ろの「N回戦」はラウンド数（作業B 12回目）
assert _dft('2分×2R', '判定3-0', '2') == ('2', '2:00')
assert _dft('1R3分・2R1分', '判定2-1', '1') == ('', '')
print('dec_full_time ok')
# fetchers/uwf.py：名前の後ろのダウン・エスケープ・カードの数を外す（99回目）
import uwf as _uwf
assert _uwf.clean_name('リー・ハスデルD0E0Y1') == 'リー・ハスデル' and _uwf.clean_name('坂田亘D4E0警告1') == '坂田亘'
assert _uwf.clean_name('安生洋二D0E3S0注') == '安生洋二' and _uwf.clean_name('安生洋二D0E0=5点') == '安生洋二' and _uwf.clean_name('MS1') == 'MS1'
print('uwf.clean_name ok')
assert _uwf.is_team('藤原喜明　木戸修') and _uwf.is_team('ビターゼ・タリエル　グロム・ザザ　ビターゼ・アミラン') and not _uwf.is_team('安生洋二 D0E3') and not _uwf.is_team('スーパー・タイガー') and not _uwf.is_team('ウェリントン・ウィルキンス Jr') and not _uwf.is_team('上山龍紀 減点1') and _uwf.clean_name('折原昌夫D3E2S2減点3') == '折原昌夫' and _uwf.clean_name('ウェリントン・ウィルキンスJrD2E2') == 'ウェリントン・ウィルキンスJr'
_e, _b = _uwf.parse('UWF「格闘技オリンピア」開幕戦1985年5月18日　山口・下関 試合結果', '<p>⑥○藤原喜明　木戸修（22分59秒　アキレス腱固め）×スーパー・タイガー　ジョー・ソルコフ</p><p>①○山崎一夫（5分1秒　腕固め）×中野龍雄</p>')
assert _e['date'] == '1985-05-18' and [(x['fighter1'], x['fighter2'], x['time']) for x in _b] == [('山崎一夫', '中野龍雄', '5:01')], _b
print('uwf タッグマッチ ok')
# 鹿砦社通信の観戦記（fetchers/rokusaisha.py・roku_add.py。毎週木曜の rokusaisha.yml。104回目）
import rokusaisha as _rk
_e = _rk.parse(read('rokusaisha_insist29.html'))
assert (_e['name'], _e['date'], _e['venue'], len(_e['bouts'])) == ('KICK Insist 29', '2026-11-22', '後楽園ホール', 11), _e
_x = _e['bouts'][0]
assert (_x['match_no'], _x['fighter1'], _x['fighter2'], _x['gym2'], _x['winner'], _x['method'], _x['round']) == ('11', 'ペッダム・ペッティンディーアカデミー', '睦雅', 'ビクトリー', '2', '判定3-0', '5'), _x   # 「挑戦者9位.睦雅（=瀬戸睦雅/…/ビクトリー/…）」
assert (_e['bouts'][1]['method'], _e['bouts'][1]['round'], _e['bouts'][1]['time']) == ('TKO', '3', '0:51'), _e['bouts'][1]
# 昔の形（「◎MAGNUM.42（改行）10月23日 後楽園ホール」、1行の「A（…）vs B（…）」、「引分け / 三者三様」、肩書きの行の次が名前）
_e = _rk.parse(read('rokusaisha_magnum42.html'))
assert (_e['name'], _e['date'], len(_e['bouts'])) == ('MAGNUM.42', '2016-10-23', 6), _e
assert (_e['bouts'][1]['fighter1'], _e['bouts'][1]['fighter2'], _e['bouts'][1]['winner']) == ('泰史', '石川直樹', '2') and _e['bouts'][2]['winner'] == 'd' and _e['bouts'][2]['fighter2'].startswith('シップムーン'), _e['bouts'][:3]
assert (_e['bouts'][2]['fighter1'], _e['bouts'][2]['gym1']) == ('緑川創', '藤本'), _e['bouts'][2]   # 「緑川創（前･日本W級C/藤本/70.0kg）」の肩書きを外す（105回目）
# 韓国の選手の「宋俊奕（ソン・ジュンヒョク/…）」はカタカナの名前にする。「KO 1ラウンド 1分58秒」
_e = _rk.parse(read('rokusaisha_samurai5.html'))
assert (_e['bouts'][0]['fighter2'], _e['bouts'][0]['winner']) == ('ソン・ジュンヒョク', '2') and (_e['bouts'][1]['method'], _e['bouts'][1]['time']) == ('KO', '1:58'), _e['bouts'][:2]
print('rokusaisha ok')

# 作業E：BreakingDown（eFight の全試合結果の記事。fetchers/breakingdown.py）。古い形（印が名前と別の行）と新しい形（〇名前）
import breakingdown
ev, b = breakingdown.parse(read('breakingdown_bd1.txt'))
assert ev['date'] == '2021-07-04' and len(b) == 20, (ev, len(b))
assert (b[0]['fighter1'], b[0]['fighter2'], b[0]['winner'], b[0]['method'], b[0]['round'], b[0]['time']) == ('菊野克紀', '野尻和暉', '1', 'KO', '1', '0:59'), b[0]
assert [x for x in b if x['fighter1'] == 'ガンちゃん'][0]['winner'] == '2'
ev, b = breakingdown.parse(read('breakingdown_bd22.txt'))
assert ev['date'] == '2026-12-13' and ev['name'] == 'BreakingDown22' and len(b) == 39, (ev, len(b))
assert b[0]['fighter1'] == 'YURA' and b[0]['winner'] == '1' and b[0]['method'] == '判定5-0'
assert [x for x in b if x['fighter1'] == 'HIROTO'][0]['method'] == '判定4-1'   # 記事の票の並びにかかわらず多い方を先に
assert [x for x in b if x['fighter1'] == '金剛駿'][0]['winner'] == 'nc'
assert breakingdown.rule_of('バンタム級ワンマッチ MMAルール 61kg以下', '2026-12-13') == 'MMA'
assert breakingdown.rule_of('ミドル級ワンマッチ 84kg以下', '2021-11-27') == 'MMA' and breakingdown.rule_of('ミドル級ワンマッチ 84kg以下', '2022-11-03') == 'キック' and breakingdown.rule_of('バンタム級 ワンマッチ', '2025-05-10') == 'キック'   # BD4 からはキックが基本（MMA は MMA_BOUTS。作業14 2026-12-26）
assert ('2022-11-03', frozenset(('佐々木大', 'てる'))) in breakingdown.MMA_KEYS and len(breakingdown.MMA_BOUTS) == 16
assert breakingdown.method_of('一本 50秒 ※腕十字', '2') == ('一本（腕十字）', '', '0:50')
assert breakingdown.method_of('延長0-3', '2') == ('延長判定3-0', '', '')
bm = breakingdown.better_method   # 全試合結果と速報の記事（作業E 9回目）
assert bm('判定5-0', '延長判定5-0') == '延長判定5-0' and bm('延長判定5-0', '判定5-0') == '延長判定5-0'
assert bm('判定5-0', '判定5-0', '〇涼太\n判定5-0\n●平石光一\nジャッジは5者ドロー。\n延長では、涼太が前へ') == '延長判定5-0'
assert bm('判定5-0', '判定5-0', '昨年は延長判定負けした。延長になったこともある') == '判定5-0'
assert bm('判定4-0', '判定5-0', '●バン仲村\n判定0-5\n〇ユン\n判定はオーディエンス以外の4者がユン') == '判定4-0'
assert bm('判定3-0', '判定5-0', '○YOSHIDA\n判定5-0\n●エド\n判定5-0で吉田が完勝した') == '判定5-0'
assert bm('KO', 'KO（右フック）') == 'KO（右フック）' and bm('KO（延長R）', 'KO（右フック・延長R）') == 'KO（右フック・延長R）'
assert bm('KO', 'TKO（パンチ連打）') == 'TKO（パンチ連打）' and bm('KO（左フック）', 'KO') == 'KO（左フック）'
assert breakingdown.method_of('KO ※左フック 延長R', '1')[0] and breakingdown.method_of('KO 延長R ※右フック', '1')[0] == 'KO（右フック・延長R）'
print('breakingdown ok')

# 格闘技 Wiki（bout.fandom.com/ja）の戦績表（Fight-cont）の読み取り（106回目、fetchers/fandom_wiki.py）
import fandom_wiki
_r = fandom_wiki.parse('立嶋篤史', "== 戦績 ==\n{{Fight-start}}\n{{Fight-cont|×| [[遠藤慎介]]| 1R 0:51 KO| 全日本キックボクシング連盟「BURNING-VI」| 1998年10月16日}}\n{{Fight-cont|○| [[梅下湧暉|梅下]]| 4R 0:40 TKO| 全日本キックボクシング連盟「KICK OVER-IX」<ref>x</ref>| 1997年9月28日}}")
assert len(_r) == 2 and (_r[0]['result'], _r[0]['opponent'], _r[0]['date'], _r[0]['section']) == ('×', '遠藤慎介', '1998-10-16', '戦績'), _r
assert _r[1]['opponent'] == '梅下' and _r[1]['event'] == '全日本キックボクシング連盟「KICK OVER-IX」' and _r[1]['src'].startswith('https://bout.fandom.com/ja/wiki/'), _r[1]
assert fandom_wiki.parse('x', '#REDIRECT [[y]]') == []
print('fandom_wiki ok')

# 柔術の区分名を日本語の書き方にそろえる（divja.py）：昔の JBJJF の結果の書き方（作業D 2026-12-14）
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from divja import div_ja as _dj
assert _dj('紫 アダルト ガロ') == 'アダルト紫帯 ルースター級'   # 帯の字が無い色だけの書き方（2000年）
assert _dj('青 アダルトマスター ガロ') == 'マスター青帯 ルースター級'
assert _dj('アダルト青帯ぺサード級') == 'アダルト青帯 ヘビー級'   # ひらがなの「ぺ」
assert _dj('アダルト青帯スペルぺサード級') == 'アダルト青帯 スーパーヘビー級'
assert _dj('アダルト白帯男子75kg未満') == 'アダルト白帯 75kg未満'   # 括弧の無い体重が落ちていた
assert _dj('アダルト黒帯 -67.0kg') == 'アダルト黒帯 -67.0kg'
assert _dj('アダルト茶帯アブソリュート級') == 'アダルト茶帯 オープンクラス'
# 体重で2つに分かれた無差別・道着とノーギの両方がある大会・IBJJF の2008年までの「Super Feather」（作業D 2026-12-15）
assert _dj('Male / Juvenile 1 / Blue / Open Class Light') == 'ジュブナイル1青帯 オープンクラス ライト'
assert _dj('Female Adult Black Open Heavy') == '女子アダルト黒帯 オープンクラス ヘビー'
assert _dj('male blue adult open weight') == 'アダルト青帯 オープンクラス'
assert _dj('ノーギマスター1青帯フェザー級') == 'ノーギマスター1青帯 フェザー級'
assert _dj('Adult / White / Male / Super Feather') == 'アダルト白帯 ライトフェザー級'
for _w, _j in (('Rooster', 'ルースター級'), ('Light Feather', 'ライトフェザー級'), ('Feather', 'フェザー級'), ('Light', 'ライト級'), ('Middle', 'ミドル級'), ('Medium Heavy', 'ミディアムヘビー級'),
               ('Heavy', 'ヘビー級'), ('Super Heavy', 'スーパーヘビー級'), ('Ultra Heavy', 'ウルトラヘビー級'), ('Open Class', 'オープンクラス')):   # 全部の階級（「Medium Heavy」が「ヘビー級」にまざったことがあった）
    assert _dj(f'Male / Adult / Blue / {_w} (99.9kg)').startswith('アダルト青帯 ' + _j), _w
assert _dj('インファントジュベニウ男子73.0ｋｇ超') == 'インファントジュブナイル 73.0kg超'   # ジュベニウとは別の年代（第1回全日本キッズ2007 など9大会で両方の区分がある。作業D 2026-12-15 に直した）
assert _dj('マスター2黒帯 フェザー級') == 'マスター2黒帯 フェザー級' and _dj('アダルト黒帯（-76kg）') == 'アダルト黒帯（-76kg）'
assert _dj('Master 1 Black Feather') == 'マスター1黒帯 フェザー級'
assert _dj('Male White Blue Purple Juvenile 16-17 Fe..') == 'ジュブナイル白/青/紫帯 フェザー級'   # 合同の帯・途中で切れた階級
assert _dj('Male White Blue Purple Juvenile 16-17 Li..') == 'ジュブナイル白/青/紫帯 ライトフェザー級かライト級'   # Light か Light Feather か決められない
assert _dj('Male Black Master 36 Master 41 Master 46..') == 'マスター2/3/4黒帯'
# 作業H（2026-12-15）：ADCC の「プロフェッショナル」「35歳以上」・「+99kg」の「+」・区切りの無い合同の帯（茶黒帯・灰・白帯混合）・ライトヘビー
assert _dj('男子 プロフェッショナル -65.9kg') == 'プロフェッショナル -65.9kg'
assert _dj('男子 35歳以上 プロフェッショナル -65.9kg') == '35歳以上プロフェッショナル -65.9kg'
assert _dj('男子 プロフェッショナル +99kg') == 'プロフェッショナル +99kg'
assert _dj('男子 35歳以上 インターミディエイト 体重無制限') == '35歳以上インターミディエイト 体重無制限'
assert _dj('女子アダルト茶黒帯 70kg') == '女子アダルト茶/黒帯 70kg'
assert _dj('ピーウィー 灰・白帯混合 フェザー級') == 'ピーウィー灰/白帯 フェザー級'
# ASJJF のキッズの年代（Toddler・Kindergarten・Youth が落ち、Pre Teen と Junior Teen が同じ「ティーン」になっていた。作業H 2026-12-15）
assert _dj('Male White Youth Light Feather') == 'ユース白帯 ライトフェザー級' == _dj('ユース白帯 ライトフェザー級')
assert _dj('Male Gray Pre Teen Feather') == 'プレティーン灰帯 フェザー級' and _dj('Male Gray Junior Teen Feather') == 'ジュニアティーン灰帯 フェザー級'
assert _dj('Mighty-Mite 1 / Female / Grey / Feather') == '女子マイティーマイト1灰帯 フェザー級' and _dj('Teen 2 / Male / Grey / Light') == 'ティーン2灰帯 ライト級'
# ローマ字の書き方だけが違う選手ページのまとめ（bjjsame.py。作業H 2026-12-15）
import bjjsame as _bs
_pg = {'n1': [['2024-01-01', 'a', 'アダルト青帯 ライト級', '1', 'X']], 'n2': [['2025-01-01', 'b', 'アダルト青帯 ライト級', '1', 'X']],
       'n3': [['2025-02-01', 'c', 'アダルト白帯 ライト級', '1', 'X']], 'n4': [['2025-03-01', 'd', 'アダルト青帯 ライト級', '1', 'Y']]}
assert _bs.merge_map(_pg, {'n1': 'Syoutarou Nakajima', 'n2': 'Nakajima Shotaro', 'n3': 'NAKAJIMA SHOTARO', 'n4': 'Shotaro Nakajima'}, str.lower) == {'n2': 'n1'}   # 帯が下がるもの・ジムが違うものはまとめない
assert _dj('プロフェッショナル 紫帯ライトヘビー(-94kg)') == '紫帯プロフェッショナル ライトヘビー級（-94kg）'
assert _dj('修斗グラップリング ウェルター級（-70kg）') == '修斗グラップリング ウェルター級（-70kg）'
# SJJIF の階級・キッズの年代（作業D 2026-12-15）
from divja import ja_canon as _jc
assert _jc('シニア２黒帯 スーパーフェザー') == 'シニア2黒帯 スーパーフェザー級' and _jc('インファンテウ・ペナ') == 'インファンティウ フェザー級'
assert _jc('インファントジュベニウ・ガロ') == 'インファントジュブナイル ルースター級' and _jc('キンダガートン白帯 フェザー') == 'キンダーガーテン白帯 フェザー級'
assert _jc('アダルト黒帯 スーパーヘビー級') == 'アダルト黒帯 スーパーヘビー級' and _jc('ジュベニウ白帯 ペナ') == 'ジュブナイル白帯 フェザー級'
# 部門の名前が落ちて、1つの区分に優勝が何人もいるように見えていたもの（作業H 2026-12-15 3回目）
assert _dj('グラップリング スタンドの部 55kg級 3年未満の部') == 'グラップリング・スタンドの部・3年未満の部 55kg'
assert _dj('グラップリング 66kg級 競技歴一年未満の部') == 'グラップリング・1年未満の部 66kg'
assert _dj('グラップリング アダルトクラスA プルーマ級') == 'グラップリングアダルト・クラスA ライトフェザー級'
assert _dj('グラップリング ジャケット/ライト級エキスパート') == 'グラップリングエキスパート・ジャケット ライト級'
assert _dj('グラップリング フューチャーキング フェザー級(-62kg)') == 'グラップリング・フューチャーキング フェザー級（-62kg）'
assert _dj('キッズ ミリン 中量級A') == 'ミリン 中量級A' and _dj('キッド５灰帯ライトフェザー') == 'キッズ5灰帯 ライトフェザー級'
assert _dj('男子 15〜18歳 ビギナー -65kg') == '15〜18歳ビギナー -65kg'
assert _dj('アダルト茶アブソルート') == 'アダルト茶帯 オープンクラス' and _dj('青 アダルトシニア プルーマ') == 'シニア青帯 ライトフェザー級'
assert _dj('アダルト黒帯ライトオープンクラス') == 'アダルト黒帯 オープンクラス ライト' and _dj('アダルト白帯ライト級') == 'アダルト白帯 ライト級'
assert _dj('Male White Blue Purple Juvenile Light Fe..') == 'ジュブナイル白/青/紫帯 ライトフェザー級' and _dj('male white adult light heavy') == 'アダルト白帯 ライトヘビー級'
# 男女混合・2つの年代の合同・同じ階級の2つ目の山（B）を残す（作業8 2026-12-30）
assert _dj('男女混合 ミリン・インファンティウ白・黄帯 -32kg') == '男女混合ミリン・インファンティウ白/黄帯 -32kg' and _dj('ミリン・インファンティウ白・黄帯 -32kg') == 'ミリン・インファンティウ白/黄帯 -32kg'
assert _dj('女子プレミリン・ミリン白帯 -20kg') == '女子プレミリン・ミリン白帯 -20kg' and _dj('キンダーガーテン白帯 ライト級 B') == 'キンダーガーテン白帯 ライト級 B'
assert _dj('キッズ ミリン 中量級A') == 'ミリン 中量級A' and _dj('アダルト白帯 ライト級') == 'アダルト白帯 ライト級'
assert _dj('ミリン 白帯 20キロ以下') == 'ミリン白帯 20kg以下' and _dj('茶帯オープンクラス（重量級）') == '茶帯 オープンクラス ヘビー'
assert _dj('キッズ柔術 8-9歳重量級') == 'キッズ8〜9歳 重量級' and _dj('キッズ柔術重量級 抑え込みルール') == 'キッズ・抑え込みルール 重量級'
assert _dj('グラップリング ベテラン 68kg級') == 'グラップリング・ベテラン 68kg' and _dj('グラップリング マスターB 82kg級') == 'グラップリングマスター・クラスB 82kg'
assert _dj('ミリン2・インファンティウ1黄帯 アブソルート') == 'ミリン2・インファンティウ1黄帯 オープンクラス' and _dj('アダルト茶帯 146-160LBS') == 'アダルト茶帯（146-160lbs）'
assert _dj('女子キッズ（インファント）灰帯 32kg') == '女子キッズ（インファント）灰帯 32kg'
assert _dj('白帯/8-9才') == '8〜9歳白帯' and _dj('30歳代の部') == '30歳代の部' and _dj('男性ピーウィー3白帯 -39,3 kg') == 'ピーウィー3白帯 -39.3kg' and _dj('GRAPLLING/アダルト白帯プルーマ級') == 'グラップリングアダルト白帯 ライトフェザー級'
assert _dj('ジュニア 灰') == 'ジュニア灰帯' and _dj('ピーウィー 男女／灰') == '男女混合ピーウィー灰帯' and _dj('グラップリング/Aルール 75kg以下級 6分1R') == 'グラップリング・Aルール 75kg以下'
assert _dj('Girls Gi / ジュニア1白帯 -36,20 kg') == '女子ジュニア1白帯 -36.20kg' and _dj('Boys Gi / ジュニア1白帯 -36,20 kg') == 'ジュニア1白帯 -36.20kg'
assert _dj('白帯軽重量級') == '白帯 軽重量級' and _dj('団体戦 男子ライト級 エキスパート セクション2 合計360kg以下') == 'エキスパート・団体戦・セクション2 ライト級'
# Smoothcomp の英語の区分（PEACE CUP）とローマ数字の年代（作業8 2026-12-31）
assert _dj('Male Gi(大人男性ギ) / Blue / Master 4 (46+) / -70 kg (Feather)') == 'マスター4青帯 フェザー級（-70kg）', _dj('Male Gi(大人男性ギ) / Blue / Master 4 (46+) / -70 kg (Feather)')
assert _dj('Boys Gi（キッズ男子） / Grey - Green / Teen / -73,0 kg') == 'ティーン灰/緑帯（-73.0kg）' and _dj('Male No-Gi(大人男性ノーギ) / Blue / Adult / -67,50 kg (Feather)') == 'ノーギアダルト青帯 フェザー級（-67.50kg）'
assert _dj('キッズ男子ティーン III 灰帯 -65,0 kg') == 'ティーン3灰帯 -65.0kg'
assert _dj('キッズ（ティーン）オレンジ/緑帯 62kg') == 'ティーンオレンジ/緑帯 62kg' and _dj('女子キッズ（ジュニア）黄帯 44kg') == '女子ジュニア黄帯 44kg'
print('divja ok')

# アマチュアの立ち技の試合を画面の「キック戦績」に数えないこと（107回目）：template/app.js の kickRows はルールの文字に
# キック・ムエタイ・ボクシングがあれば数えるので、build.py が公開用の bouts.json でアマチュアの団体の試合と、プロの大会の中の
# 「アマチュア」「NEXT☆LEVEL」などの試合のルールを「アマチュア（立ち技）」にしている
if os.path.exists(_bj):
    import re as _re7
    _S7 = _json.load(open(os.path.join(_root, 'data', 'site.json'), encoding='utf-8'))
    _A7 = set(_S7.get('amateur_promotions') or [])
    _B7 = _json.load(open(_bj, encoding='utf-8'))
    _E7 = _json.load(open(os.path.join(_root, '_site', 'data', 'events.json'), encoding='utf-8'))
    _n7 = 0
    for _e in _E7:
        for _b in _B7.get(_e[0], []):
            _k = bool(_re7.search('キック|ムエタイ|ボクシング', _b[11] or '')) and _b[11] != 'ボクシング'
            if _e[2] in _A7 or _re7.search('アマチュア|NEXT[☆・]?LEVEL|TOP☆RUN', (_b[9] or '') + ' ' + (_b[13] or '')):
                assert not _k, ('アマチュアの試合がキック戦績に数えられる', _e[0], _b[2], _b[4], _b[11])
            _n7 += _b[11] == 'アマチュア（立ち技）'
    assert _n7 > 1000, _n7
    print('アマチュアの立ち技の試合:', _n7)
    # プロの団体の名前で入っていたアマチュアの大会（build.py の load の最後。107回目）
    _P7 = {_e[0]: _e[2] for _e in _E7}
    for _k, _v in (('e09384', 'nexus_ama'), ('e01635', 'p4p_ama'), ('e09063', 'rizin_koshien'), ('e02303', 'deep_ama'), ('e03507', 'deep_jewels_ama'), ('e01240', 'smackgirl_ama'), ('e05188', 'pound_4_pound_fighting_championship')):
        if _k in _P7:
            assert _P7[_k] == _v, (_k, _P7[_k], _v)
            assert _v in _A7 or _v == 'pound_4_pound_fighting_championship', _v
    print('アマチュアの大会の団体 ok')
from common import decode_euc as _de
assert _de('優勝 '.encode('euc_jp') + b'\xfc\xe2' + '野 山'.encode('euc_jp') + b'\xf9\xf5') == '優勝 髙野 山﨑'   # 機種依存文字（作業F 2026-12-15）
# ブルテリアブログの公式結果の読み取り（fetchers/bullterrier.py。作業F 2026-12-14）
import bullterrier as _bt
_pg = ('<title>ブルテリアキッズオープン2026公式結果 Resultados</title><div class="article-body-inner">2026年11月14日（土）静岡県浜松市・浜松市武道館にて開催<br>'
       '女子の部 / Feminino<br>白帯 マーティーマイト3/ピーウィー1 / Branca Pre Mirim3/Mirin1 ライトフェザー級 / Light Feather / Pluma<br>'
       '優勝　鈴木 花楓  [Suzuki Kaede] ISHITSUNA MMA<br>準優勝　Kiara Tamashiro Bonsai Jiu-Jitsu<br>３位　石津 真鈴 [Marin Ishizu] Bonsai Jiu-Jitsu<br>３位　Taro Yamada Mitame No Nai Dojo Zz<br>'
       '男子の部 / Masculino<br>燈帯 ティーン2-3 / Laranja Infanto Juvenil2-3 ミドル級 / Middle / Medio<br>優勝　難波 朔 [Saku Namba] SPLASH<br></div><div class="article-footer">')
_r = _bt.parse(_pg, 'u')
assert _r[:3] == ('2026-11-14', 'ブルテリアキッズオープン2026', '浜松市武道館'), _r[:3]
assert [x[3:8] for x in _r[3]] == [['女子マーティーマイト3・ピーウィー1白帯 ライトフェザー級', '1', '鈴木花楓', 'Suzuki Kaede', 'ISHITSUNA MMA'],
                                   ['女子マーティーマイト3・ピーウィー1白帯 ライトフェザー級', '2', 'Kiara Tamashiro', '', 'Bonsai Jiu-Jitsu'],   # [読み] が無くても、知っている所属の名前なら切る
                                   ['女子マーティーマイト3・ピーウィー1白帯 ライトフェザー級', '3', '石津真鈴', 'Marin Ishizu', 'Bonsai Jiu-Jitsu'],
                                   ['ティーン2-3橙帯 ミドル級', '1', '難波朔', 'Saku Namba', 'SPLASH']], _r[3]
assert _r[4] == 1   # 名前と所属の切れ目が分からない行（3位の Taro Yamada …）は入れない
_pg2 = ('<title>コパブルテリアマスター2025公式結果</title><div class="article-body-inner">2025年7月27日（日）静岡県浜松市・浜松市武道館にて開催<br>'
        '男子の部 / Masculino<br>白帯 マスター1 / Branca Master1 ミドル級 / Middle / Medio<br>３位　Rei Hisada [Kengo Omoto] Bonsai Jiu-Jitsu<br>'
        '準優勝　Yuna Uehara [ウエハラ ユナ] Bonsai Jiu-Jitsu<br></div><div class="article-footer">')
assert [x[5:8] for x in _bt.parse(_pg2, 'u')[3]] == [['Rei Hisada', '', 'Bonsai Jiu-Jitsu'], ['ウエハラ・ユナ', 'Yuna Uehara', 'Bonsai Jiu-Jitsu']], _bt.parse(_pg2, 'u')[3]   # 作業5 2026-12-25
print('ブルテリアブログの公式結果の読み取り ok')
# Level-G のオープン大会の公式結果の読み取り（fetchers/levelg.py。作業F 2026-12-14）
import levelg as _lg
_pg = ('<li class="c-date"><time datetime="2026-02-08T10:00:00+09:00">2026.02.08</time></li>'
       '<h1 class="p-article__header-title p-article__header-title--post c-font-type">2／7東京オープン大会結果</h1>'
       '<div class="post_content u-clearfix"><h2 class="styled_h3">男子アダルト/-61.2kg/初級</h2>'
       '<p><b>優勝：</b>京井陽翔/キョウイアキト（有永道場team resolve）<br><b>準優勝：</b><b>準優勝：</b>白井 研太（CARPE DIEM立川）<br><b>第3位：</b>名前だけ</p>'
       '<h2 class="styled_h3">男子マスター/-70.3kg/中級</h2><p><b>優勝：</b>甲（A）</p>'
       '<h2 class="styled_h3">男子マスター/-70.3kg/中級</h2><p><b>優勝：</b>乙（B）</p>'
       '<h2 class="styled_h3">女子/無差別級/中級</h2><p><b>優勝：</b>Johkei Whildin（フリー）</p></div><div class="p-metabox">')
_r = _lg.parse(_pg, 'u')
assert _r[:2] == ('2026-02-07', 'Level-G 東京オープン'), _r[:2]
assert [x[3:8] for x in _r[2]] == [['グラップリング（サブミッションオンリー） 男子アダルト -61.2kg 初級', '1', '京井陽翔', '', '有永道場team resolve'],
                                   ['グラップリング（サブミッションオンリー） 男子アダルト -61.2kg 初級', '2', '白井研太', '', 'CARPE DIEM立川'],
                                   ['グラップリング（サブミッションオンリー） 女子 無差別級 中級', '1', '', 'Johkei Whildin', '']], _r[2]
assert _r[3] == 3   # （ ）の無い行・見出しが2回ある区分は入れない
assert _lg.event_date('12／20東京オープン大会結果', '<time datetime="2027-01-05T') == '2026-12-20'
print('Level-G のオープン大会の公式結果の読み取り ok')
# Amateur QUINTET の公式結果（エントリーリストとトーナメント表）の読み取り（fetchers/amaqui.py。作業F 2026-12-16）
import amaqui as _aq
import csv as _csv
import io as _io
_r = _aq.results(*(list(_csv.reader(_io.StringIO(read(n)))) for n in ('amaqui_entry.csv', 'amaqui_bracket.csv')))
assert len(_r) == 17 and _r[0] == ('男子ライト級 エキスパート 合計370kg以下', 'Team IXS presented by ｻﾌﾞ塾', ['八木隆志', '山口源樹', '橋本敦貴', '浜名海歩', '喜田隼斗'], '優勝'), _r[:1]
assert [(x[1], x[3]) for x in _r if x[0].startswith('マスター')][:2] == [('腕グループ', '優勝'), ('佐野さん以外全員黒帯', '準優勝')], _r
assert _aq.division('Do-Gi QUINTET Female Regular Weight Beginner', '260') == '道着 女子レギュラー級 ビギナー 合計260kg以下'
print('Amateur QUINTET の公式結果の読み取り ok')
# KOK（キッズの柔術大会）の公式結果の読み取り（fetchers/kok.py。作業F 2026-12-15）
import kok as _kk
_pg = ('<div class="class_title"><span class="i_class">RESULT</span>白灰キッズカーニバル2024</div><a href="comp/shiro_hai2025/"><img></a>'
       '<span class="i_class">日時</span>2024年11月3日<br><span class="i_class">会場</span>エネクルスポーツアリーナSOKA<br><a href="comp/shiro_hai2024/">公式結果</a>')
assert _kk.events(_pg) == [('2024-11-03', '白灰キッズカーニバル2024', 'エネクルスポーツアリーナSOKA', 'https://king-of-kids.com/comp/shiro_hai2024/')], _kk.events(_pg)
_pg = ('<div class="jsidojf_tit">公式結果</div><div>道着部門（ギあり）</div><div>女 子</div><p>■ジュニア１｜白帯｜ミドル級（-39.30kg/4分）<br>【優　勝】土屋 絢 ツチヤ ジュン（ジャンプファイトクラブ）<br>'
       '【準優勝】小西 アンナ コニシ アンナ（KULA柔術）<br>【三　位】所属が無い</p><div>男 子</div><p>■ピーウィー３｜白帯｜ライト級（-33.20kg/3分）<br>【優　勝】マクメーキン リース マクメーキン リース（Life  BJJ）</p>'
       '<div>ノーギ部門（ギなし）</div><div>男 子</div><p>■ティーン２｜ヘビー級（-60.50kg/4分）<br>【３　位】山田 太郎（A）</p><div>■アカデミー表彰</div><p>【優　勝】B道場（74P）</p>')
assert _kk.parse(_pg) == [('女子ジュニア1白帯 ミドル級（-39.30kg）', '1', '土屋絢', 'ジャンプファイトクラブ'), ('女子ジュニア1白帯 ミドル級（-39.30kg）', '2', '小西アンナ', 'KULA柔術'),
                          ('ピーウィー3白帯 ライト級（-33.20kg）', '1', 'マクメーキン・リース', 'Life BJJ'), ('ノーギ ティーン2 ヘビー級（-60.50kg）', '3', '山田太郎', 'A')], _kk.parse(_pg)
_cd = lambda m, sx, n, t: f'<div class="marumaru">{m}</div><span class="jjsijf_f">{sx}</span><h1>{n}</h1><h2>ヨミ</h2><span class="dsdfdsdfd">{t}</span>'
_pg = ('<div class="fjtitks"><span>▼</span>ピーウィー１｜灰帯｜ヘビー級（-36.20kg/3分）</div>' + _cd('🥇', '女 子', 'ハック 柚月', 'CD') + _cd('🥈', '女 子', '会田 夢乃', 'TF')
       + '<div class="fjtitks"><span>▼</span>ジュブナイル｜男子｜白帯｜ミドル級（-74.00kg/5分）</div>'.replace('｜男子｜', '（男子）｜') + _cd('🥇', '男 子', '上野 ヴィニシウス', 'IM') + _cd('🥉', '女 子', '坂本 理緒', 'P'))
assert _kk.parse(_pg) == [('女子ピーウィー1灰帯 ヘビー級（-36.20kg）', '1', 'ハック柚月', 'CD'), ('女子ピーウィー1灰帯 ヘビー級（-36.20kg）', '2', '会田夢乃', 'TF'),
                          ('ジュブナイル白帯 ミドル級（-74.00kg）', '1', '上野ヴィニシウス', 'IM'), ('ジュブナイル白帯 ミドル級（-74.00kg）', '3', '坂本理緒', 'P')], _kk.parse(_pg)
print('KOK の公式結果の読み取り ok')
# ADCC JAPAN の公式結果の読み取り（fetchers/adcc_japan.py。作業F 2026-12-16）
import adcc_japan as _aj
_pg = ('<h1>Past Events &amp; Results</h1><div>Dec</div><div>20</div><div>2026</div><h2>ADCC JAPAN &#8211; TEST OPEN 2026</h2><p>Organized By: ADCC JAPAN</p><p>Test Gym, 1-1, Tokyo,<br>Japan</p>'
       '<h3>OFFICIAL RESULTS</h3><p>MEN PROFESSIONALS: &#8211;9KG</p><p>Ryo Horikawa Japan, Carpe Diem Ashiya<br>Jang Juwon, South Korea, Wire Jiu-Jitsu<br>Dustin Betteridge, Canada<br>Fourth Man, Japan, X</p>'
       '<p>MEN MASTERS BEGINNERS +35: -76KG</p><p>Kent Tsujimoto, Japan, Gracie Barra Kobe<br>Nameless</p><p>MEN INTERMEDIATE: -+100KG</p><p>Yohei Tahara, Japan</p>'
       '<p>MEN ABSOLUTE INTERMEDIATE MASTERS +35</p><p>A B, Japan, C</p><p>GIRLS BEGINNERS 11-14YRS: -45KG</p><p>D E, China, F</p><p>BEST TEAM</p><p>Leos, Japan</p>')
assert _aj.parse(_pg) == ('2026-12-20', 'ADCC JAPAN – TEST OPEN 2026', 'Test Gym', [
    ('男子 プロフェッショナル -9kg（公式の表記のまま）', '1', 'Ryo Horikawa', 'Carpe Diem Ashiya'), ('男子 プロフェッショナル -9kg（公式の表記のまま）', '2', 'Jang Juwon', 'Wire Jiu-Jitsu'),
    ('男子 プロフェッショナル -9kg（公式の表記のまま）', '3', 'Dustin Betteridge', ''), ('男子 35歳以上 ビギナー -76kg', '1', 'Kent Tsujimoto', 'Gracie Barra Kobe'),
    ('男子 インターミディエイト +100kg', '1', 'Yohei Tahara', ''), ('男子 35歳以上 インターミディエイト 体重無制限', '1', 'A B', 'C'), ('女子 11〜14歳 ビギナー -45kg', '1', 'D E', 'F')]), _aj.parse(_pg)
assert _aj.parse(_pg.replace('ADCC JAPAN</p>', 'ADCC KOREA</p>').replace('<br>Japan</p>', '<br>South Korea</p>'))[3] == []
assert _aj.same('男子 プロフェッショナル -9kg（公式の表記のまま）', '男子 プロフェッショナル -65.9kg') and _aj.same('男子 7〜10歳 -36kg', '男子 7〜10歳 ビギナー -36kg')
assert not _aj.same('男子 7〜10歳 インターミディエイト -36kg', '男子 7〜10歳 ビギナー -36kg') and not _aj.same('男子 ビギナー -65kg', '男子 インターミディエイト -65kg')
print('ADCC JAPAN の公式結果の読み取り ok')
# ブラジルブログの「【結果】」の記事から ART・KIT・ADCC JAPAN などを読む（fetchers/btbrasil_local.py。作業F 2026-12-15）
import btbrasil_local as _bl
assert _bl.promo_of('【結果】ASJJFプロ柔術「ART.8」メインは…') == ('art', '柔術') and _bl.promo_of('【結果】ADCC JAPAN TOKYO 2025：主な結果') == ('adcc', 'グラップリング')
assert _bl.promo_of('【結果】ASJJF「キン肉マン杯2026」大会初日の主な結果') is None and _bl.promo_of('【結果】IBJJF「マスターアジア2026」主な結果') is None
_pg = ('<div class="mainbody">11/1(日)、愛知碧南の碧南芸術ホールで開催されたASJJF主催のプロ柔術「ART.8」の公式結果です。<br />第2試合・メインイベント<br />■アダルト黒帯ライトフェザー　<br />'
       '○ 近藤 卓弥 / TAISHO Jiu Jitsu Academy<br />vs<br />× ニュートン・マコト / INFIGHT JAPAN<br />腕十字<br />第1試合<br />■キッド6橙帯54kg<br />× 高亀由宇 / TATORU<br />vs<br />○ リース・ルーイ / STARTA MITA<br />0-2<br />'
       '第10試合<br />■アダルト青帯<br />大澤希世人 / 石田道場<br />vs<br />ラン・ヨウチェ / H<br />※中止<br />【Today\'s Pickup】<br />■x<br /></div>')
_L = _bl.body_of(_pg)
assert _bl.event_of('【結果】ASJJFプロ柔術「ART.8」メインは近藤', _L, '2026-11-02') == ('2026-11-01', 'ART.8', '碧南芸術ホール'), _bl.event_of('【結果】「ART.8」', _L, '2026-11-02')
assert _bl.event_of('【結果】「ART.8」', _L, '2025-11-02') is None   # 曜日が合わない年は入れない
assert _bl.bouts_of(_L) == [[1, 'キッド6橙帯54kg', '高亀由宇', 'TATORU', 'リース・ルーイ', 'STARTA MITA', '2', 'ポイント 0-2', ''],
                            [2, 'アダルト黒帯ライトフェザー', '近藤卓弥', 'TAISHO Jiu Jitsu Academy', 'ニュートン・マコト', 'INFIGHT JAPAN', '1', '一本（腕ひしぎ十字固め）', '']], _bl.bouts_of(_L)
assert [_bl.method_of(x) for x in ('レフェリー判定 3-0', '3:42 腕十字', 'ゴールデンスコア・スイープ', 'サドンデス DQ')] == [
    ('判定 3-0', ''), ('一本（腕ひしぎ十字固め）', '3:42'), ('ゴールデンスコア（スイープ）', ''), ('反則', '')]
_L = _bl.body_of('<div class="mainbody">1/18(土)、東京・錦糸町のひがしんアリーナで開催されたADCC主催「ADCC JAPAN TOKYO 2025」の主な結果です。<br>プロフェッショナル-65.9kg<br>優　勝　安楽龍馬 / BAMF<br>準優勝　鈴木太陽 / CARPE DIEM MITA<br>団体戦・男性マスター・エキスパート<br>優　勝　選抜<br></div>')
assert _bl.podium_of(_L) == [('プロフェッショナル-65.9kg', '1', '安楽龍馬', 'BAMF'), ('プロフェッショナル-65.9kg', '2', '鈴木太陽', 'CARPE DIEM MITA')], _bl.podium_of(_L)
print('ブラジルブログの ART・KIT などの結果の記事の読み取り ok')
# パラエストラのブログの試合結果の記事からローカルの大会を読む（fetchers/paraestra_news.py。作業F 2026-12-15）
import paraestra_news as _pn
_L = """［大会名］NO NEED NEW柔術ONE MATCH FIGHT
［日時］2014年3月29日（日）
［会場］東京/墨田区総合体育館 柔道場
【第3試合】青帯
樋口 幸治（nrcdねわざクラブ）
versus
安藤 雅登（パラエストラ渋谷）
【第9試合】青帯
\x08×中村 暁人（サイレント柔術）
三角締め
○上田 直毅（東京/パラエストラ東京）
【第10試合】10分一本勝負
×相澤　史（東京/三番手）[　3'30" 膝十字固め　] 山本 哲也（千葉/三番手）○
■アダルト青帯プルーマ級/7名参加（1名欠場）
優勝　　後小路 英宜（鳥取/PUREBRED柔術チーム鳥取）
３位　　谷川 陽一郎（岡山/セコンドアウト）
兼重 洋平（広島/パラエストラ広島）
┌─兼重 洋平（広島/パラエストラ広島）
優勝━┫P 0-12""".split('\n')
assert _pn.meta(_L, '2015-03-30', '3/29 NO NEED NEW柔術') == ('NO NEED NEW柔術ONE MATCH FIGHT', '2015-03-29', '東京/墨田区総合体育館 柔道場'), _pn.meta(_L, '2015-03-30', '')   # 年の書き間違いは曜日で直す
_b, _p = _pn.parse(_L, 'NO NEED NEW柔術ONE MATCH FIGHT')
assert _pn.person('大和田聖（オオワダ・アキラ）29/160/58/グラバカ赤羽') == ('大和田聖', 'グラバカ赤羽'), _pn.person('大和田聖（オオワダ・アキラ）29/160/58/グラバカ赤羽')   # よみがな・年齢/身長/体重のあとの所属（作業8 2026-12-31）
assert _b == [[9, '青帯', '中村暁人', 'サイレント柔術', '上田直毅', 'パラエストラ東京', '2', '一本（三角締め）', '', '', '柔術'],
              [10, '10分一本勝負', '相澤史', '', '山本哲也', '', '2', '一本（膝十字固め）', '3:30', '', '柔術']], _b
assert _p == [('アダルト青帯プルーマ級', '1', '後小路英宜', 'PUREBRED柔術チーム鳥取'), ('アダルト青帯プルーマ級', '3', '谷川陽一郎', 'セコンドアウト'), ('アダルト青帯プルーマ級', '3', '兼重洋平', 'パラエストラ広島')], _p
assert not _pn.wanted('4/5 JBJJF 第８回関西柔術選手権に５支部11名が入賞！', '', '大阪', []) and not _pn.wanted('11/6 レスリング大会', '', '', []) and _pn.wanted('レグナムJAM 31、試合結果。', 'レグナムJAM 31', '大阪府吹田市', [])
assert [_pn.method(x)[0] for x in ('ポイント　8-6', 'P 0-0/ A 1-2', '引き分け', '0-0　レフリー判定', '内容不明')] == ['ポイント 8-6', 'ポイント 0-0 アドバンテージ 1-2', '引き分け', 'ポイント 0-0・レフェリー判定', '']
assert _pn.promo_of('COPA DE SAITAMA JIU JITSU 2012', '2012-11-18') == 'copa_de_saitama' and _pn.promo_of('S-one 08') == 's_one' and _pn.promo_of('一宮柔術大会') == 'bjj_local'
_T = """┌浜田 幹也（鳥取/PUREBRED柔術チーム鳥取）
┏┫1'11" 三角絞め
│┗青山 直樹（広島/パラエストラ広島）
┏┫P 2-4
┃┃┏下田 一男（広島/総合格闘技道場BURST）
┃┗┫P 8-0
┃　└天野 信彦（島根/VAN-WOLF）
優勝━┫P 4-3
│　┏松井 幸司（鳥取/PUREBRED柔術チーム鳥取）
│┏┫5'50" 腕固め
││└兼重 洋平（広島/パラエストラ広島）
┗┫1'17" 腕がらみ
┃┌大野 智史（岡山/GTPC）欠場
┗┫不戦
┗冨田 昌信（広島/総合格闘技道場BURST）""".split('\n')   # 罫線のトーナメント表
assert sorted((x[0], x[2], x[4], x[6]) for x in _pn.tree(_T)) == sorted([('浜田幹也', '青山直樹', '2', False), ('下田一男', '天野信彦', '1', False), ('青山直樹', '下田一男', '2', False),
    ('松井幸司', '兼重洋平', '1', False), ('松井幸司', '冨田昌信', '2', False), ('下田一男', '冨田昌信', '1', True)]), _pn.tree(_T)
# Smoothcomp の英語の区分・キッズの帯の色（灰・黄）も柔術の区分として読む（作業8 2026-12-31。PEACE CUP の入賞を落としていた）
_p = _pn.parse("""■Boys Gi（キッズ男子） / Grey - Green / Teen / -73,0 kg
準優勝　澤井 駆音（パラエストラ広島）
■Male Gi（大人男性ギ） / Blue / Master 4 (46+) / -70 kg (Feather)
優勝　　山田 英臣（パラエストラ広島）
■男性ジュニア灰帯 -33,20 kg
優勝　　大和 孝太郎（パラエストラ北九州）
■Male No-Gi（大人男性ノーギ） / Blue / Adult / -67,50 kg (Feather)
３位　　ミウラ ケント（パラエストラ広島）""".split('\n'), 'PEACE CUP HIROSHIMA 02')[1]
assert [x[1:3] for x in _p] == [('2', '澤井駆音'), ('1', '山田英臣'), ('1', '大和孝太郎'), ('3', 'ミウラ・ケント')], _p
assert not _pn.BJ.search('XXX No-Gi Championship') and _pn.BJ.search('Male Gi / Blue')
# パラエストラのブログの漢字の名前と、公式のローマ字の入賞をつなぐ（fetchers/paraestra_names.py。作業G 2026-12-16）
import paraestra_names as _pz
_L = """［日時］2016年8月14日（日）
■プレティーン白帯ミドル級
優勝　　北山　毅（パラエストラ和泉）
■マスター白帯フェザー級
３位　　Shintaro Tsuji（パラエストラ東大阪）
西口 隼人（パラエストラ和泉）"""
assert _pz.entries(_L) == [('プレティーン白帯ミドル級', '1', '北山　毅', '北山毅', 'パラエストラ和泉'), ('マスター白帯フェザー級', '3', '西口 隼人', '西口隼人', 'パラエストラ和泉')], _pz.entries(_L)
assert _pz.days(_L) == ['2016-08-13', '2016-08-14', '2016-08-15'] and _pz.dkey('男性マスター36黒帯ライトフェザー級') == ('黒', 'ライトフェザー級')
print('パラエストラのブログの漢字の名前と公式のローマ字の照らし合わせ ok')
assert _pn.tree(_T[:4]) == []   # 途中で切れた表は使わない
print('パラエストラのブログの試合結果の読み取り ok')
# BOUTREVIEW の INNOVATION（山梨）の記事の形（boutreview_kick.py、110回目）：「[MAIN EVENT] 第7試合/…」「1ラウンドTKO 1’17″・…」「判定=0-3(…)」「(所属/県) / 肩書き」
_L = boutreview_kick.body_lines('JAPAN KICKBOXING INNOVATION「戦闘甲斐士29」<br>2025年5月25日(日)　山梨県流通センター<br>'
                                '[MAIN EVENT] 第7試合/INNOVATION・ジム対抗戦/‐71.0kg契約/3分3R(SD1)<br>○磯谷幸貴 (渡辺ジム/山梨) / INNOVATION・S.ウェルター級9位<br>'
                                '×☆HIRO☆ (VERSUS/鳥取) / 元同級8位<br>1ラウンドTKO 1’17″・ローキックで2ダウン、レフリーストップ<br>'
                                '[SEMI FINAL] 第6試合/交流戦/S.フライ級(‐52.0kg契約)/3分3R(SD1)<br>×吉角 綾真 (マイウェイジム/山梨) / INNOVATION・フライ級6位<br>'
                                '○煌 (KANALOA-GYM/岐阜)<br>判定=0-3(28‐30 28‐30 28‐29)<br>'
                                'Opening Game1「戦闘甲斐士Jr.-32.0Kg級王座決定戦」/1:30×3R(SD1)<br>○小貝 春喜 (拳伸ジム/小6/千葉)<br>×林 琥白 (MWS-GYM /竜王小6/山梨)<br>判定=2-0(30‐28 30‐29 29‐29)')
_e, _b = boutreview_kick.parse(_L)
assert (_e['date'], _e['name'], _e['venue']) == ('2025-05-25', '戦闘甲斐士29', '山梨県流通センター'), _e
assert [(x['match_no'], x['fighter1'], x['gym1'], x['fighter2'], x['gym2'], x['winner'], x['method'], x['round'], x['time']) for x in _b] == [
    ('7', '磯谷幸貴', '渡辺ジム', '☆HIRO☆', 'VERSUS', '1', 'TKO', '1', '1:17'),
    ('6', '吉角綾真', 'マイウェイジム', '煌', 'KANALOA-GYM', '2', '判定3-0', '', '')], _b
print('BOUTREVIEW の INNOVATION の記事の読み取り ok')
# BOUTREVIEW の PRO-KARATEDO達人の記事の形（boutreview_kick.py、110回目）：決まり手がかっこの中「（4R0分43秒、TKO）」「（判定3-0）※…」「（1-0ドロー）」
_L = boutreview_kick.body_lines('PRO-KARATEDO 達人 NEO 4<br>2023年11月26日(日) エディオンアリーナ大阪 第2競技場<br>'
                                'ダブルメインイベント第1試合（第10試合）<br>PRO-KARATEDO達人最強王者決定戦フェザー級（-63kg）　3分5R<br>○祖父江泰司（PKF理心塾）<br>（4R0分43秒、TKO）<br>×松崎亮磨（大阪キックT.B. NATION）<br>'
                                '第7試合　PKF達人ルール　交流戦　フライ級（-55kg）　3分3R<br>△佐藤浩輝（PKF理心塾）<br>（1-0ドロー）※29-29、30-29、30-30<br>△YU斗（TOPGUN GYM）<br>'
                                '第3試合　NJKF提供試合　バンタム級　3分3R　ヒジなし<br>○荒川大夢（NJKF心将塾）<br>（2R負傷判定3-0）※19-20、18-20、18-20<br>×児玉夢澪（NJKF理心塾）<br>'
                                '第11試合　全日本グローブ空手道提供試合　-50kg以下　2分2R<br>○坂口眞悠（立志會館）<br>（判定3-0）※三者とも20-19<br>×大部玄太郎（TEAM BLOW）')
_e, _b = boutreview_kick.parse(_L)
assert [(x['match_no'], x['fighter1'], x['fighter2'], x['winner'], x['method'], x['round'], x['time']) for x in _b] == [
    ('10', '祖父江泰司', '松崎亮磨', '1', 'TKO', '4', '0:43'), ('7', '佐藤浩輝', 'YU斗', 'draw', '判定1-0', '', ''), ('3', '荒川大夢', '児玉夢澪', '1', '負傷判定3-0', '', '')], _b
print('BOUTREVIEW の PRO-KARATEDO達人の記事の読み取り ok')
# BOUTREVIEW の「名前(所属)／VS／名前(所属)／勝者 名字 決まり手」の形の記事（boutreview_kick.parse_vs、110回目。NEW GATE・TWO FC）
_L = boutreview_kick.body_lines('NEW GATE(ニュー・ゲート)“2nd IMPACT”<br>2026年6月28日(日)北海道・サッポロイーワンスタジアム<br>NEW GATE“2nd IMPACT”全試合結果<br>第8試合<br>プロマッチ「北海道VS千葉 地域対抗戦」<br>'
                                '斉藤 力毅(武心剛術会)さいとう・りきたか<br>VS<br>鴇田 波琉(モリタキックボクシングジム)ときた・はる<br>勝者 斉藤 2R 2分12秒 TKO(パンチ連打)<br>'
                                'プロマッチ・道内対決<br>55kg契約<br>尾張 魁飛(ELEVEN)おわり かいと<br>VS<br>宮川 勇人(PKS MUAYTHAI GYM)<br>みやかわ ゆうと<br>勝者 尾張 判定3-0 (福田29-28 辻29-28 柴﨑30-29)<br>'
                                'OPEN THE NEWGATE MATCH<br>57kg以下<br>佐藤 優空(ALMA FIGHTGYM BASE)さとう ゆら<br>VS<br>奥田 龍等(ザワジム)おくだ りゅうと<br>勝者 佐藤 判定3-0<br>'
                                '第9試合 フライ級<br>小島佑典(free)<br>VS<br>河野一平(若獅子会館MATSUBARA)<br>勝者 小島佑典 判定3-0(延長)<br>'
                                '第3試合 バンダム級<br>淺居悠太(Team UE)<br>VS<br>TAKUMI(華王州)<br>勝者 淺居悠太<br>3R 55秒 TKO 左フック')
_e, _b = boutreview_kick.parse(_L)
assert _e['date'] == '2026-06-28', _e
assert [(x['match_no'], x['fighter1'], x['gym1'], x['fighter2'], x['gym2'], x['winner'], x['method'], x['round'], x['time']) for x in _b] == [
    ('8', '斉藤力毅', '武心剛術会', '鴇田波琉', 'モリタキックボクシングジム', '1', 'TKO', '2', '2:12'),
    ('', '尾張魁飛', 'ELEVEN', '宮川勇人', 'PKS MUAYTHAI GYM', '1', '判定3-0', '', ''),
    ('9', '小島佑典', '', '河野一平', '若獅子会館MATSUBARA', '1', '延長判定3-0', '', ''),
    ('3', '淺居悠太', 'Team UE', 'TAKUMI', '華王州', '1', 'TKO', '3', '0:55')], _b
print('BOUTREVIEW の VS の形の記事の読み取り ok')
# 所属のかっこの中にかっこがあるとき（boutreview_kick.fighter、110回目）：外側のかっこが最後で閉じるときは前と同じ読み方
assert boutreview_kick.fighter('×喜入 衆(NEXT LEVEL渋谷/元LPNJ(ルンピニー日本)ウェルター級王者、元J-NETWORKスーパーライト級王者)') == ('l', '喜入衆', 'NEXT LEVEL渋谷')
assert boutreview_kick.fighter('○磯谷幸貴 (渡辺ジム/山梨) / INNOVATION・S.ウェルター級9位') == ('w', '磯谷幸貴', '渡辺ジム')
print('BOUTREVIEW の所属のかっこ ok')
# IBJJF のグランドスラム大会の結果ページの読み取り（fetchers/ibjjf_gs.py。作業D 2026-12-15）
import ibjjf_gs as _gs
_l = ('<a target="_blank" class="event-year-result" aria-label="x" data-n="World IBJJF Jiu-Jitsu No-Gi Championship" data-y="2024" href="/events/2538/results">2024</a>'
      '<a target="_blank" class="event-year-result" aria-label="x" data-n="Pan Kids IBJJF Jiu-Jitsu Championship" data-y="2024" href="/events/9/results">2024</a>'
      '<a target="_blank" class="event-year-result" aria-label="x" data-n="Campeonato Brasileiro de Jiu-Jitsu Sem Kimono" data-y="2026" href="https://ibjjf.com/events/3219/results">2026</a>'
      '<a target="_blank" class="event-year-result" aria-label="x" data-n="Asian Jiu-Jitsu IBJJF Championship" data-y="2025" href="/events/2684/results">2025</a>'
      '<a target="_blank" class="event-year-result" aria-label="x" data-n="European IBJJF Jiu-Jtsu Championship" data-y="2012" href="/events/101/results">2012</a>')
assert _gs.events(_l) == [('2538', 'World IBJJF Jiu-Jitsu No-Gi Championship', '2024'), ('9', 'Pan Kids IBJJF Jiu-Jitsu Championship', '2024'), ('3219', 'Campeonato Brasileiro de Jiu-Jitsu Sem Kimono', '2026'),
                          ('101', 'European IBJJF Jiu-Jtsu Championship', '2012')], _gs.events(_l)
_p = ("<div class='title'>Results of academies</div><h3 class=\"category mt-4 mb-3\">Adult Male</h3><td class='place'>1</td><td class='athlete-academy'><div class='athlete-name'>Tri-Force Jiu-Jitsu Academy</div></td>"
      "<span class='category'>by category</span><h3 class=\"category mt-4 mb-3\">Male / Adult / Black / Rooster (57.50kg)</h3><table class='table'><tbody><tr>"
      "<td class='place'>1</td>\n<td class='athlete-academy'>\n<div class='athlete-name'>Joao Silva</div>\n<div class='academy-name'>Atos Jiu-Jitsu</div>\n</td></tr><tr>"
      "<td class='place'>2</td>\n<td class='athlete-academy'>\n<div class='athlete-name'>Chikara Yoshinaga </div>\n<div class='academy-name'>Tri-Force Jiu-Jitsu Academy</div>\n</td></tr><tr>"
      "<td class='place'>3</td>\n<td class='athlete-academy'>\n<div class='athlete-name'>Taro Yamada</div>\n<div class='academy-name'>Splash</div>\n</td></tr><tr>"
      "<td class='place'>3</td>\n<td class='athlete-academy'>\n<div class='athlete-name'>Ken Abe</div>\n<div class='academy-name'>Carpe Diem BJJ Manila</div>\n</td></tr></tbody></table>")
assert _gs.final_date('<p>Final result\n Dec/12/2026 19:02:14 (UTC-08:00)</p>') == '2026-12-12' and _gs.final_date('x') == ''
assert _gs.parse(_p.replace('Ken Abe', 'Ken Abe (repetido 215896)'))[3][2] == 'Ken Abe'
assert _gs.parse(_p)[1] == ['Male / Adult / Black / Rooster (57.50kg)', '2', 'Chikara Yoshinaga', 'Tri-Force Jiu-Jitsu Academy'], _gs.parse(_p)
_T = _gs.load_teams()
_r = _gs.rows_for('2538', 'World IBJJF Jiu-Jitsu No-Gi Championship', '2024', _p, _T, {}, set(), {_gs.name_key('Yamada Taro')}, {})
assert [(x['date'], x['event_name_ja'], x['place'], x['name_en'], x['team']) for x in _r] == [
    ('2024', 'World IBJJF Jiu-Jitsu No-Gi Championship 2024', '2', 'Chikara Yoshinaga', 'Tri-Force Jiu-Jitsu Academy'),
    ('2024', 'World IBJJF Jiu-Jitsu No-Gi Championship 2024', '3', 'Taro Yamada', 'Splash')], _r
assert len(_gs.rows_for('2538', 'x', '2024', _p.replace('Taro Yamada', 'John Smith'), _T, {}, set(), set(), {})) == 1   # 名前が合わなければ入れない
assert _gs.rows_for('2538', 'x', '2024', _p.replace('Chikara Yoshinaga', 'Maurice Goffart'), _T, {}, set(), set(), {})[0]['name_en'] == 'Taro Yamada'   # トライフォースでも名前で確かめる
assert _gs.team_tier('Tri-Force International', _T) == 'B' and _gs.team_tier('Tokyo Yellowmans', _T) == 'A' and _gs.team_tier('Purebred Jiu Jitsu Guam', _T) == ''
assert [_gs.team_tier(x, _T) for x in ('Carpe Diem', 'Carpe Diem Kamakura', 'Carpe Diem BJJ Manila', 'Over Limit BJJ', 'Over Limit BJJ Honjo', 'Tri-Force Belgium Exit Team',
                                       'BJJ Team Marshmallow/Akita-Inu Do e.V.', 'Saitama Jiu-Jitsu Team Portugal', 'Japão Team Jiu-Jitsu', 'Nagoya BJJ Club')] == ['B', 'A', '', 'B', 'A', '', '', '', '', 'B']
assert _gs.romaji_name('Shouichi Kubo') and _gs.romaji_name('Thiago Ueno (repetido 215896)') is False and not _gs.romaji_name('Jiwon Kim') and not _gs.romaji_name('Michael Davis')
_km = {_gs.name_key('Koji Shibamoto'): [('芝本幸司', 'トライフォース柔術アカデミー')], _gs.name_key('Taro Yamada'): [('山田太郎', 'A'), ('山田太朗', 'B')]}
assert _gs.kanji_for('Shibamoto Koji', 'Tri-Force Jiu-Jitsu Academy', _km) == '芝本幸司'
assert _gs.kanji_for('Koji Shibamoto', 'Carpe Diem', _km) == ''      # 所属が違うジムなら漢字にしない
assert _gs.kanji_for('Taro Yamada', 'Tri-Force', _km) == ''          # 漢字が2通りあれば決めない
# 日本の外の大会（パンパシフィック・マスターインターナショナル・アジアとオセアニアのオープン）も読む。日本で開かれた大会とキッズは読まない（作業D 2026-12-16 15回目）
_ov = lambda n: bool(_gs.events(f'<a class="event-year-result" data-n="{n}" data-y="2024" href="/events/1/results">'))
assert [_ov(n) for n in ('Pan Pacific IBJJF Jiu-Jitsu Championship', 'Master International IBJJF Jiu-Jitsu Championship - North America', 'Seoul International Open IBJJF Jiu-Jitsu Championship',
                         'Master International Jiu-Jitsu Championship - Asia', 'Tokyo International Open IBJJF Jiu-Jitsu Championship', 'Dallas International Open IBJJF Jiu-Jitsu Championship', 'Pan Kids IBJJF Jiu-Jitsu Championship', 'Asian Kids IBJJF Jiu-Jitsu Championship')] == [True] * 3 + [False] * 2 + [True, True, False]
assert [_gs.initial_name(x) for x in ('Y. Ozaki', 'N. Song', 'A. Manglona', 'Y. Ha', 'Yuto Ozaki')] == [True, False, False, False, False]
# そのほかの国のオープン：tier B の所属は日本の大会の入賞者の名前のときだけ。海外のジムの日本の選手は japan_athletes.tsv の名前と所属のときだけ（作業D 2026-12-16 16回目）
_c = []
assert [x['name_en'] for x in _gs.rows_for('1', 'Dallas International Open IBJJF Jiu-Jitsu Championship', '2024', _p.replace('Taro Yamada', 'Zeno Sarutobi'), _T, {}, set(), set(), {}, None, None, _c)] == ['Chikara Yoshinaga'] and [x['name_en'] for x in _c] == ['Zeno Sarutobi']
assert [(x['name_ja'], x['name_en']) for x in _gs.rows_for('1', 'Dallas International Open IBJJF Jiu-Jitsu Championship', '2024', _p.replace('Chikara', 'John'), _T, {}, set(), set(), {}, None, {_gs.name_key('Joao Silva'): [('atos', '試験太郎')]})] == [('試験太郎', 'Joao Silva')]
assert [_gs.overseas_ok(*x) for x in (('Koji Shibamoto', 'Tri-Force Jiu-Jitsu Academy'), ('Sieun Kim', 'Tri-Force Jiu-Jitsu Academy'), ('Yoonseo Ha', 'Tri-Force'), ('Michel Goffart', 'Tri-Force Jiu-Jitsu Academy'),
                                      ('Jason Mondigo', 'Over Limit BJJ'), ('Thomas Mietz', 'Carpe Diem'))] == [True, False, False, False, False, True]
# 結果の確定した日を大会の日付に使う条件（作業D 2026-12-16 17回目）：土日・同じ年・道着とノーギかほかの年の大会と合うときだけ
_fd = [dict(zip(('event', 'name', 'year', 'final'), x)) for x in (
    ('1', 'Dallas International Open IBJJF Jiu-Jitsu Championship', '2024', '2024-03-10'), ('2', 'Dallas International Open IBJJF Jiu-Jitsu No-Gi Championship', '2024', '2024-03-09'),
    ('3', 'World Jiu-Jitsu IBJJF Championship', '2024', '2024-06-02'), ('4', 'World Jiu-Jitsu IBJJF Championship', '2026', '2026-09-28'), ('5', 'World Jiu-Jitsu IBJJF Championship', '2023', '2023-06-04'),
    ('6', 'Paris International Open IBJJF Jiu-Jitsu Championship', '2024', '2024-03-10'), ('7', 'World Jiu-Jitsu IBJJF Championship', '2019', '2020-10-17'))]
assert _gs.final_dates(_fd, [{'event': '6', 'date': '2024-03-09'}]) == {'1': '2024-03-10', '2': '2024-03-09', '3': '2024-06-02', '5': '2023-06-04', '6': '2024-03-09'}, _gs.final_dates(_fd)
# 同じ年のノーギ・キッズの部を見る決め方（作業D 20回目）：平日の確定日は2日以内に土日の部があるとき、あとから直された確定日は2つ以上の部の同じ土日に合わせる
_fd = [dict(zip(('event', 'name', 'year', 'final'), x)) for x in (
    ('1', 'Jiu-Jitsu CON International', '2026', '2026-09-03'), ('2', 'Jiu-Jitsu CON No-Gi International', '2026', '2026-09-04'), ('3', 'Jiu-Jitsu CON Kids International', '2026', '2026-09-05'),
    ('4', 'Boston Summer International Open IBJJF Jiu-Jitsu Championship', '2025', '2025-09-23'), ('5', 'Boston Summer International Open IBJJF Jiu-Jitsu No-Gi Championship', '2025', '2025-09-21'), ('6', 'Boston Summer Kids International Open IBJJF Jiu-Jitsu Championship', '2025', '2025-09-21'),
    ('7', 'Rome International Open IBJJF Jiu-Jitsu Championship', '2026', '2026-10-27'))]
assert _gs.final_dates(_fd) == {'1': '2026-09-03', '2': '2026-09-04', '3': '2026-09-05', '4': '2025-09-21', '5': '2025-09-21', '6': '2025-09-21'}, _gs.final_dates(_fd)
print('IBJJF のグランドスラム大会の結果ページの読み取り ok')
# ブラジルブログの記事とローマ字の公式結果の突き合わせ（fetchers/btb_links.py。作業D 2026-12-16 16回目）
import btb_links as _bl
import btbrasil_podium as _bp2
_x = _bl.clean('**■ジュブナイル青帯**  \n[![a](http://x/y.jpg)](http://z)フェザー<br>優　勝　高橋夢羽人 / CARPE DIEM KURUME  \n準優勝　坂口稀成 / CARPE DIEM HOPE')
assert _bp2.parse([f'【{v[1:]}】' if v.startswith('■') else v for v in _x]) == [['ジュブナイル青帯フェザー', '1', '高橋夢羽人', 'CARPE DIEM KURUME'], ['ジュブナイル青帯フェザー', '2', '坂口稀成', 'CARPE DIEM HOPE']], _x
assert _bl.canon('キッド6橙帯ライトフェザー') == _bl.canon('キッズ6オレンジ帯 ライトフェザー級') and _bl.canon('女子キッズ2灰帯 フェザー級')[0]
assert [r[:3] for r in _bl.rows_of({('Kanada Ryan', 'Impacto Bjj Nagoya'): {'ライアン・カナダ': [('u', 1, 'Impacto BJJ')]}, ('A B', 'C'): {'甲': [('u', 1, '')], '乙': [('u', 1, '')]}})] == [['Kanada Ryan', '^impacto', 'ライアン・カナダ']]
print('記事の漢字の名前と公式結果のローマ字の名前の突き合わせ ok')
# BOUTREVIEW の「第N試合」の見出しの無い記事（boutreview_kick.parse_loose、110回目。BOUT・INNOVATION・野良犬祭・STRIKE NEXUS・PRO-KARATEDO達人）
_L = boutreview_kick.body_lines('2019年4月20日(土)新宿フェイス<br>メインイベント キックボクシング 52.5kg契約 3分3R<br>○大﨑孔稀(OISHI GYM/WMC日本&J-NETWORKスーパーフライ級王者/52.5kg)<br>'
                                '×高坂侑弥(エイワスポーツジム/元TENKAICHIフライ級王者/52.4kg)<br>2R 1’12” KO (右ストレート)<br>'
                                'アルティメットボクシング 93kg契約 3分3R<br>○ロッキー川村(パンクラスイズム横浜/87.40kg)<br>×齊藤徹(91.50kg)<br>1R 1’32” TKO<br>'
                                '40kg級タイトルマッチ 2分3R<br>○太田在音(魁塾)<br>×松永空(若獅子会館)<br>判定2-1<br>'
                                '第23試合 NEXUS KICK 3分3R 63.0kg契約<br>○ケースケ(HIDE’S KICK)【判定3-0】× 畑中健太(ELEVEN)<br>'
                                '第6試合 NEXUS JUNIOR KICK 90秒2R<br>○宮嶋航汰(空手道 石島道場)【1R 0:32 TKO】×大久保海璃(BRAVE)<br>'
                                '2nd stageセミファイナル PRO-KARATEDO達人最強王者決定戦バンタム級トーナメント準決勝<br>○角田泰盛(CRAZYWOLFGYM) VS ×武井大樹(勇輝道場) 角田3R 1:18 KO勝利<br>'
                                '2nd stage 第5試合 PRO-KARATEDO達人王者決定戦フェザー級トーナメント準決勝<br>×元義明(誠輪ジム) VS ○松崎亮磨(T.B.NATION) 0-3で松崎の判定勝利')
_b = boutreview_kick.parse_loose(_L)
assert [(x['fighter1'], x['gym1'], x['fighter2'], x['gym2'], x['winner'], x['method'], x['round'], x['time']) for x in _b] == [
    ('大﨑孔稀', 'OISHI GYM', '高坂侑弥', 'エイワスポーツジム', '1', 'KO', '2', '1:12'),
    ('ケースケ', 'HIDE’S KICK', '畑中健太', 'ELEVEN', '1', '判定3-0', '', ''),
    ('角田泰盛', 'CRAZYWOLFGYM', '武井大樹', '勇輝道場', '1', 'KO', '3', '1:18'),
    ('元義明', '誠輪ジム', '松崎亮磨', 'T.B.NATION', '2', '判定3-0', '', '')], _b
print('BOUTREVIEW の見出しの無い記事の読み取り ok')
assert boutreview_kick.skip_title('NEXT☆LEVEL関西48 アマキック大会 7.16') and not boutreview_kick.skip_title('INNOVATION 5.25 山梨県流通センター（結果）：磯谷幸貴、地元メインで1R KO勝ち。山梨選抜は4勝3敗で勝ち越し。アマチュア大会も開催')
print('BOUTREVIEW の記事の題名で飛ばすもの ok')
_kos = [f for rx, f, _, _ in boutreview_kick.PROMOS if re.match(rx, 'KOS 9.21 アクロス福岡（結果）：JOH、スダ456を1R左肘でKO')]
assert _kos[:1] == ['br_kos'], _kos   # 題名が「KOS」で始まる KING OF STRIKERS の記事（111回目）
print('BOUTREVIEW の KOS の題名 ok')
_L = ['第13試合Wメインイベント2', 'KOS JAPAN NEフェザー級タイトルマッチ3分5R', '光太郎(RICE GATE)', '崎野太志(VAINQUER GYM)', '5R判定3-0 勝者 崎野大志',
      '第4試合', 'KOS NEアトム級2分3R', 'BONNIE(MSJ KICK BOXING GYM)', '林 美翔(和術慧舟會畝刈道場)', '3R判定2-0 勝者 林',
      '第2試合', 'KOSバンタム級3分3R', '村松一樹(WSR九州)', '坂本和哉(MSJ KICK BOXING GYM)', '3R判定1-1 ドロー',
      'BOUTキックボクシングルール60kg契約3分3ラウンド', '谷岡雄生(GRABS※プロデビュー戦)', '内田聖那(新宿レフティージム)', '勝者谷岡TKO3R37秒',
      'BOUTキックボクシングルール57.5kg契約3分3ラウンド', '八木田蒼良(HAK GYM※プロデビュー戦)', '勝者八木田判定3-0', 'デビュー戦同士の激突となった。',
      'BOUTキックボクシングルール62.5kg契約3分3ラウンド', '矢吹空也(ザワジム)', '新井雄大(TARGET )', '勝者新井判定3-0']
_b = boutreview_kick.parse_res(_L)
assert [(x['match_no'], x['fighter1'], x['gym1'], x['fighter2'], x['winner'], x['method'], x['round'], x['time']) for x in _b] == [
    ('13', '光太郎', 'RICE GATE', '崎野太志', '2', '判定3-0', '', ''),
    ('4', 'BONNIE', 'MSJ KICK BOXING GYM', '林美翔', '2', '判定2-0', '', ''),
    ('2', '村松一樹', 'WSR九州', '坂本和哉', 'draw', '判定1-1', '', ''),
    ('', '谷岡雄生', 'GRABS', '内田聖那', '1', 'TKO', '3', '0:37'),
    ('', '矢吹空也', 'ザワジム', '新井雄大', '2', '判定3-0', '', '')], _b
print('BOUTREVIEW の「勝者 名字」の行の記事の読み取り ok')
_L = ['第12試合 KPKBインターナショナルスーパーライト級タイトルマッチ 3分3R(延長1R)', '王者 ○中島龍之介(日本/K-1GYM BLOWS/第3代KPKBライト級王者)',
      '挑戦者 ×ジョン・ヒョクジン(韓国/BAEBANG TAO GYM/KTKライト級王者)', '判定3–0 (30–28×2、30–27)',
      '第6試合 バンタム級 3分3R(延長1R)', '―有馬大翔(SHINE SPORTS CLUB)', '―中村優志(フリー)', 'ノーコンテスト',
      '第5試合 KPKBヘビー級 3分3R(延長1R)', '×山下豊 (BOSS GYM)', '判定1−1(30−28.28−29.29−29)延長判定0−3(8−9×3)', '○YASU BRAVELY (BRAVELY GYM)',
      '第4試合 75kg契約 3分3R', '○坂本隆行(岡山ジム)', '[1R3分00秒 TKO]', '×若林信人(理心塾)',
      '第3試合 56kg契約 3分3R', '△北山善(岡山ジム)', '[3Rドロー 0-1 ※29-29(×2)、28-29]', '△嶋津悠介(RIKIX)']
_e, _b = boutreview_kick.parse(_L, loose=False)
assert [(x['fighter1'], x['gym1'], x['fighter2'], x['winner'], x['method'], x['round'], x['time']) for x in _b] == [
    ('中島龍之介', 'K-1GYM BLOWS', 'ジョン・ヒョクジン', '1', '判定3-0', '', ''),
    ('有馬大翔', 'SHINE SPORTS CLUB', '中村優志', 'nc', '無効試合', '', ''),
    ('山下豊', 'BOSS GYM', 'YASU BRAVELY', '2', '延長判定3-0', '', ''),
    ('坂本隆行', '岡山ジム', '若林信人', '1', 'TKO', '1', '3:00'),
    ('北山善', '岡山ジム', '嶋津悠介', 'draw', '判定1-0', '', '')], _b
print('BOUTREVIEW の「王者 ○」「―」「[決まり手]」「本戦と延長が1行」の記事の読み取り ok')
_evp = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '_site', 'data', 'events.json')
if os.path.exists(_evp):   # _site が無いとき（Actions の自己チェックはビルドの前）は見ない（112回目）
    _ev = _json.load(open(_evp, encoding='utf-8'))
    _bad = [e[0] for e in _ev if re.match(r'^(\d{4}年\s*\d{1,2}月\s*\d{1,2}日?\s*[（(]?|次回興行)', e[3] or '') and len(e[3]) > 16]
    assert not _bad, _bad[:10]   # 大会名の頭に公式の一覧の日付・「次回興行」が残っていないこと（111回目）
    print('大会名の頭の日付 ok')
_L = ['第2試合 62kg契約 3分3R', '―阿部(某ジム)', '―HARUTADA(Akira budo school)', '中止 (HARUTADAの負傷)',
      'オープニングファイト スック・ワンキントーン・サマックレンLクラス78kg級タイトルマッチ', '○濱口 裕(スターライトジム/王者)', '×小泉直樹(ラジャサクレックムエタイジム/挑戦者)', '判定3-0']
_e, _b = boutreview_kick.parse(_L, loose=False)
assert [(x['fighter1'], x['fighter2'], x['winner']) for x in _b] == [('濱口裕', '小泉直樹', '1')], _b   # 中止の試合の「―」の2人の後の試合を落とさない
print('BOUTREVIEW の中止の試合の後の試合 ok')
_e, _b = boutreview_kick.parse(['第7試合 スーパーバンタム級 3分5R', '○佐々木 雄汰(尚武会/ルンピニージャパンスーパーバンタム級王者)', '×パン・ボーダム(タイ)', 'TKO 3R1:08 ハイキック'], loose=False)
assert [(x['method'], x['round'], x['time']) for x in _b] == [('TKO', '3', '1:08')], _b
print('BOUTREVIEW の「TKO 3R1:08」 ok')
_L = ['ダブルメインイベント第10試合', '62kg契約3分3RD(延長1RD)', '○MASATO(STRIKEsGYM/静岡県浜松市)', '×鈴木翔也(OGUNI-GYM/東京都)', '2RD、MASATOのKO勝利',
      'ダブルメインイベント第9試合', '57.5kg契約3分3RD(延長1RD)', '◯雅也(T-KIX/静岡県三島市)', '×田渕神太(拳聖塾/大阪府)', '2-0で雅也の判定勝ち',
      '第6試合', '55kg契約3分3RD', '×大澤匡弘(STRIKEsGYM/静岡県浜松市)', '○浅岡竜大(BFA-SEED/三重県)', '1ラウンド、浅岡のKO勝ち',
      '※第12試合:ダブルメインイベント:2', '63kg契約 3分3R・延長無し・肘なし', '×竹市 一樹(二刃会)', 'VS', '○足利 也真登(Fight Club Rush.)', '2R:KO勝ち(2R:2分15秒)',
      '第8試合(決勝戦:10oz:ヘッドギア無し)', '58kg最強決定:1DAYトーナメント:決勝戦 2分2R・延長1R', '○石川滉大(M.T.S.)', 'VS', '×齊田 天(猛者連)', '判定:勝ち 2-0',
      '第3試合68kg 契約', '3分3R・延長無し・肘なし', '×荒井 真人(SFK)', 'VS', '○服部 雅世(COMRADE)', '判定:勝ち 0-3']
_e, _b = boutreview_kick.parse(_L, loose=False)
assert [(x['match_no'], x['fighter1'], x['fighter2'], x['winner'], x['method'], x['round'], x['time']) for x in _b] == [
    ('10', 'MASATO', '鈴木翔也', '1', 'KO', '2', ''), ('9', '雅也', '田渕神太', '1', '判定2-0', '', ''), ('6', '大澤匡弘', '浅岡竜大', '2', 'KO', '1', ''),
    ('12', '竹市一樹', '足利也真登', '2', 'KO', '2', '2:15'), ('3', '荒井真人', '服部雅世', '2', '判定3-0', '', '')], _b
print('BOUTREVIEW の「2RD、名前のKO勝利」「2R:KO勝ち(2R:2分15秒)」「判定:勝ち 0-3」の記事の読み取り ok（112回目）')
import ibjjf_bracket as _ibb
_dv, _ms, _gold = _ibb.parse_category(read('ibjjf_bracket_category.html'))
assert _dv == 'Male / Master 1 / White / Light Feather' and _gold == 'Sanshiro Inoue', (_dv, _gold)
assert sorted((m['no'], m['a'], m['b'], m['winner'], m['final']) for m in _ms) == [
    ('1', 'Jeong Giryong', 'George Sequeira de Almeida', '1', False), ('4', 'George Sequeira de Almeida', 'Sanshiro Inoue', '2', False),
    ('6', 'Jeong Giryong', 'Sanshiro Inoue', '2', True)], _ms
assert _ibb.when_key('Sat 12/05 at 12:05 PM') < _ibb.when_key('Sun 12/06 at 9:50 AM') < _ibb.when_key('Sun 12/06 at 10:24 AM')
_T = [('tri-force', 'A', 'prefix'), ('atos jiu-jitsu', 'B', 'exact')]
_gs = _ibb.gs_filter([dict(a='Taro Yamada', ateam='Tri-Force Shinjuku', b='John Smith', bteam='Alliance'), dict(a='John Smith', ateam='Alliance', b='Bob Lee', bteam='Checkmat'),
                      dict(a='John Smith', ateam='Tri-Force Shinjuku', b='Bob Lee', bteam='Checkmat')], _T, set(), {'taro yamada': [('山田太郎', 'トライフォース新宿')]})
assert [(m['a'], m['b']) for m in _gs] == [('山田太郎', 'John Smith')], _gs
assert _ibb.gs_home_events("<div id='tournament-display-3033'>\n<img alt=\"World IBJJF Jiu-Jitsu No-Gi Championship 2026\" src=''> <div id='tournament-display-9'> <img alt=\"Rome Open 2026\" >") == {'3033'}
print('IBJJF の対戦表（bjjcompsystem.com）の区分のページの読み取り ok（作業G）')
import bjj_reports as _brp
_x = _brp.blocks({'full': 'アダルト黒帯プルーマ１回戦\n○武林祐（G-FREE）\nvs\n×高橋廣輝（MIBURO）\nP6-0\nアダルト黒帯ペナ決勝戦\n中村大輔選手（上・PATO STUDIO）\nvs\n塚田市太郎（DAMM FIGHT JAPAN）\nスイープを決めた中村選手が2-0で勝利！'})
assert [(b['a']['m'], b['a']['n'], b['b']['n'], b['b']['t'], b['lab']) for b in _x] == [('W', '武林祐', '高橋廣輝', 'MIBURO', ['アダルト黒帯プルーマ１回戦']), ('', '中村大輔', '塚田市太郎', 'DAMM FIGHT JAPAN', ['アダルト黒帯ペナ決勝戦'])], _x
assert _brp.strict('中村大輔', '塚田市太郎', _x[1]['txt']) == 1 and _brp.strict('中村大輔', '塚田市太郎', ['好勝負になった。']) == 0
print('柔術の試合レポートの記事（bjj_reports.py）の読み取り ok（作業G）')
# data/bjj_reports の試合の大会番号は、どこかの events.tsv に無いと、ビルドで黙って捨てられる（2026-12-16 に17大会・約860試合で起きた）
import glob as _glob_ev
_known_ev = {l.split('\t', 1)[0] for f in _glob_ev.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', '**', 'events.tsv'), recursive=True) for l in open(f, encoding='utf-8')}
_lost_ev = {l.split('\t', 1)[0] for l in open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'bjj_reports', 'bouts.tsv'), encoding='utf-8')} - _known_ev
assert not _lost_ev, ('data/bjj_reports/events.tsv に大会が無い試合がある', sorted(_lost_ev)[:20])
_brb = [l.rstrip('\n').split('\t') for l in open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'bjj_reports', 'bouts.tsv'), encoding='utf-8')]
assert all(r[_brb[0].index('winner')] in ('1', '2', '', 'draw') for r in _brb[1:] if len(r) > 5), 'data/bjj_reports/bouts.tsv の winner は 1 か 2（引き分けは draw。名前を書くと勝者なしになる）'
print('data/bjj_reports の試合の大会がそろっている ok（作業G）')
import bt_bracket as _btb
_d8 = {'n': 5, 'ent': [(10, 'A', 'x'), (20, 'B', 'x'), (30, 'C', 'y'), (40, 'D', 'y'), (50, 'E', 'z')], 'nodes': [(100, 15), (120, 45), (120, 22.5), (140, 33.75)], 'title': 'アダルト 白帯 Adulto フェザー級 Pena 70.0kg'}
assert _btb.tree(_d8)[1] == (((0, 1), 2), (3, 4)), _btb.tree(_d8)
_rr = _btb.res_rows(['■男子の部 / Masculino', '白帯 アダルト / Branca Adulto フェザー級 / Feather / Pena', '優　勝　山田 太郎  [Yamada Taro] Aジム', '準優勝　Joao Silva Bジム', '３　位　鈴木一郎（Cジム）佐藤次郎（Dジム）'])
assert [r[1:] for r in _rr] == [(1, '山田 太郎 [Yamada Taro] Aジム'), (2, 'Joao Silva Bジム'), (3, '鈴木一郎(Cジム)'), (3, '佐藤次郎(Dジム)')], _rr
_old, _btb.divs = _btb.divs, lambda p: [{'n': 4, 'title': 'アダルト 白帯 Adulto フェザー級 Pena 70.0kg', 'ent': [(10, '山田 太郎 [Yamada Taro]', 'Aジム'), (20, '鈴木 一郎 [Suzuki Ichiro]', 'Cジム'), (30, 'Joao Silva', 'Bジム'), (40, '佐藤 次郎 [Sato Jiro]', 'Bジム')], 'nodes': [(100, 15), (100, 35), (140, 25)]}]
_st, _bs, _bad = _btb.match('', _rr, [])
_btb.divs = _old
assert [(b['a'], b['b'], b['lab']) for b in _bs] == [('山田太郎', 'Joao Silva', '決勝'), ('山田太郎', '鈴木一郎', '準決勝')], (_bs, _bad)   # 同じ所属どうし（Joao Silva と 佐藤次郎）は入れない
print('ブルテリアのトーナメント表と公式結果から試合を入れる（bt_bracket.py）の決まり ok（作業G）')
import kok_bracket as _kok
_kl = _kok.lines("<title>キッズフェスティバル2026 [2026.12.27]【ブラジリアン柔術大会】</title><h2>公式結果</h2><p>女 子</p><p>■ピーウィー２｜灰帯｜ライト級（-30.20kg/3分）</p><p>【優　勝】佐藤 花音 サトウ カノン（Aジム）<br>【準優勝】フェレイラ ジュニオル（Bジム）</p><dt>会場</dt><dd>三郷市総合体育館</dd>")
assert _kok.meta(_kl) == ('キッズフェスティバル2026', '2026-12-27', '三郷市総合体育館'), _kok.meta(_kl)
assert dict(_kok.podium(_kl)) == {(0, '女子ピーウィー2灰帯 ライト級（-30.20kg）'): [(1, '佐藤花音', 'Aジム'), (2, 'フェレイラ・ジュニオル', 'Bジム')]}, _kok.podium(_kl)
_kl = _kok.lines('<p>▼ 女 子 GIRLS</p><p>▼ジュニア１｜白帯｜ヘビー級（-45.30kg/4分）</p><p>WINNERS</p><p>🥇</p><p>女 子</p><p>#046</p><p>土屋 絢</p><p>ツチヤ ジュン</p><p>Cジム</p>')
assert dict(_kok.podium(_kl)) == {(0, '女子ジュニア1白帯 ヘビー級（-45.30kg）'): [(1, '土屋絢', 'Cジム')]}, _kok.podium(_kl)
_ke = [(10, '山田 太郎 ヤマダ タロウ', 'A'), (20, '鈴木 一 スズキ ハジメ', 'B'), (40, '田中 次郎 タナカ ジロウ', 'C'), (50, '佐藤 三 サトウ サン', 'D')]
assert _kok.solve(_ke, None, ('T', ((0, 1), (2, 3))), [(1, '鈴木一', 'B'), (2, '佐藤サン', 'D'), (3, '山田太郎', 'A')]) == ([(1, 0, '準決勝'), (1, 3, '決勝')], '')
assert _kok.solve(_ke, None, ('T', ((0, 1), (2, 3))), [(1, '鈴木一', 'B'), (2, '山田太郎', 'A')])[0] == []   # 同じ山の2人が決勝に出ることはない
assert _kok.solve(_ke[:3], 2, None, [(1, '田中次郎', 'C'), (2, '山田太郎', 'A'), (3, '鈴木一', 'B')]) == ([(0, 1, '1回戦'), (2, 1, '2回戦'), (2, 0, '決勝')], '')
print('KOK（キッズ）の公式結果とトーナメント表の読み取り（kok_bracket.py）ok（作業G）')
import kok_public as _kp
_kph = ('<section class="tournament-content" id="category-gi-2"><span class="category-badge category-badge-gi">柔術部門</span><span class="category-badge category-badge-girls">女子</span>'
        '<h2 class="category-title">ジュブナイル ｜ ジュブナイル青帯 ｜ ライト級（69.00 kg以下）</h2>'
        '<div class="classic-entrant" data-key="g-1:side_a" data-row="0"><b>山田 花子</b><span>Aジム</span></div>'
        '<div class="classic-entrant classic-winning-entrant" data-key="g-1:side_b" data-row="1"><b>鈴木花</b><span>Bジム</span></div>'
        '<div class="classic-match" id="m1" data-key="g-1" data-first="g-1:side_a" data-second="g-1:side_b" data-number="3" data-winning-side="side_b"><b class="classic-number">3<span class="classic-sr-only"> 初戦</span></b></div>'
        '<div class="classic-entrant" data-key="g-2:side_a"><b>山田 花子</b><span>Aジム</span><small>3の敗者</small></div>'
        '<div class="classic-entrant" data-key="g-2:side_b"><b>田中 桜</b><span>Cジム</span></div>'
        '<div class="classic-match" data-key="g-2" data-first="g-2:side_a" data-second="g-2:side_b" data-number="5" data-winning-side="side_a"><b>5<span class="classic-sr-only"> 敗者復活戦</span></b></div>'
        '<div class="classic-match" data-key="g-3" data-first="g-1" data-second="g-2" data-number="9" data-winning-side="side_b"><b>9<span class="classic-sr-only"> 決勝</span></b></div>'
        '<aside class="awards"><ol><li><strong>優勝</strong><span><b>山田 花子</b><small>Aジム</small></span></li><li><strong>準優勝</strong><span><b>鈴木花</b><small>Bジム</small></span></li>'
        '<li><strong>３位</strong><span><b>田中 桜</b><small>Cジム</small></span></li></ol></aside></section>'
        '<section class="tournament-content" id="category-nogi-3"><span class="category-badge category-badge-nogi">ノーギ</span><h2 class="category-title">ピーウィー1 ｜ 白帯 ｜ ヘビー級（36.20 kg以下）</h2>'
        '<div class="classic-entrant" data-key="n-1:side_a"><b>一人 太郎</b><span>Dジム</span></div><aside class="awards"><li><strong>優勝</strong><span><b>一人 太郎</b><small>Dジム</small></span></li></aside></section>')
_kps = _kp.sections(_kph)
assert [(s['nogi'], s['division'], s['awards'], s['bouts']) for s in _kps] == [
    (False, '女子ジュブナイル青帯 ライト級（-69.00kg）', [('1', '山田花子', 'Aジム'), ('2', '鈴木花', 'Bジム'), ('3', '田中桜', 'Cジム')],
     [('3', '初戦', ('鈴木花', 'Bジム'), ('山田花子', 'Aジム')), ('5', '敗者復活戦', ('山田花子', 'Aジム'), ('田中桜', 'Cジム')), ('9', '決勝', ('山田花子', 'Aジム'), ('鈴木花', 'Bジム'))]),
    (True, 'ピーウィー1白帯 ヘビー級（-36.20kg）', [], [])], _kps   # 一人優勝は入賞も試合も出さない
assert _kp.link('<a href="tournament/?view=public">トーナメント結果</a>') and _kok.gk2('BJA NOBUSHI') == _kok.gk2('野武士') == _kok.gk2('BJA野武士')
print('KOK の「トーナメント結果」の公開ページの読み取り（kok_public.py）ok（作業8）')
import jbjjf_old_bracket as _job
assert _job.same('橋本知之 Tomoyuki Hashimoto', '橋本知之', '') and _job.same('Robert Oda DeAndrade', '', 'ROBERT ODA DEANDRADE') and not _job.same('橋本知之介 Tomonosuke Hashimoto', '橋本知之', '')
assert _job.dkey('アダルト 黒帯 フェザー級（-70kg）') == _job.dkey('アダルト黒帯フェザー級') and _job.dkey('ピーウィー1白/灰/黄帯 ライト級') == _job.dkey('ピーウィー1白/灰/黄帯ライト級')
assert all(len(l.split('\t')) == 13 for l in open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'jbjjf_old_bracket', 'bouts.tsv'), encoding='utf-8').read().rstrip('\n').split('\n'))
print('JBJJF の2016〜2021年のトーナメント表（jbjjf_old_bracket.py）ok（作業G）')
import asjjf_bracket as _asb
_dv, _fs, _ch = _asb.parse_view(read('asjjf_bracket_view.html'))
assert _dv == 'Male White Adult 18 Light' and _ch == 'Eiku Kurihara', (_dv, _ch)
assert [(f['no'], f['a'], f['b'], f['winner']) for f in _fs] == [
    ('35', 'Toma Matsura', 'Rikiya Matsumoto', '2'), ('43', 'Rikiya Matsumoto', 'Shuntaro Takemura', '1'),
    ('44', 'Kensho Hamada', 'Eiku Kurihara', '2'), ('49', 'Rikiya Matsumoto', 'Eiku Kurihara', '2')], _fs
_dv, _fs, _ch = _asb.parse_view(read('asjjf_trio_view.html'))   # 3人の区分（1試合目の敗者が残りの1人と戦う形。作業G 4回目）
assert [(f['a'], f['b'], f['winner']) for f in _fs] == [('Kodai Miwa', 'Ryoichi Kudou', '1'), ('Christian Matsuo', 'Ryoichi Kudou', '1'), ('Kodai Miwa', 'Christian Matsuo', '2')], _fs
assert _asb.spell_same('Dai Goto', 'Gotou Dai') and _asb.spell_same('Chris Harrison', 'Harrison Christopher') and not _asb.spell_same('Akari Sekiya', 'Yamashita Akari') and not _asb.spell_same('Kotoha Isa', 'Yamaki Miu')
assert _asb.trio_ok(_fs, 'Miwa Kodai', lambda x, y: _asb.tkey(x) == _asb.tkey(y)) and not _asb.trio_ok(_fs, '', lambda x, y: True)
assert _asb.tkey('Eiku Kurihara') == _asb.tkey('Kurihara  Eiku')
assert _asb.trunc_same('Nikki Marie Gray Mur..', 'Gray Murphy Nikki M..') and not _asb.trunc_same('Taiki Aaron Montalva..', 'Montalva Linares Ta..')
assert _asb.resolve_trunc('Nikki Marie Gray Mur..', ['Gray Murphy Nikki M..', 'Nikki Other']) == 'Gray Murphy Nikki M..'
assert _asb.trunc_same('Luiz Carlos Hiroshi ..', 'Tsukino Luiz Carlos..', loose=True) and _asb.trunc_same('Taiki Aaron Montalva..', 'Montalva Linares Ta..', loose=True)
assert not _asb.trunc_same('Maria Silva Santos..', 'Ana Silva Santos..', loose=True) and not _asb.trunc_same('Maria Silva Santos..', 'Santos Silva Ana..', loose=True)
print('ASJJF の公開のトーナメント表（asjjf.org/public/bracketsView）の読み取り ok（作業G）')
import jbjjf_small as _jsm
_t3 = _jsm.trios(jbjjf_bracket.parse(os.path.join(here, 'tests', 'jbjjf_bracket_20260920.csv')))
assert [(b['match_no'], b['f1'], b['f2'], b['winner'], b['final']) for b in _t3 if b['division'] == 'マスター6茶帯ライト級'] == [
    ('92', '小池孝典', '福井久紀', '1', False), ('99', '福井久紀', '松本良太郎', '2', False), ('105', '小池孝典', '松本良太郎', '2', True)], _t3
assert [(b['match_no'], b['final']) for b in _t3 if b['division'] == 'マスター1紫帯ミドル級'] == [('31', True)], _t3   # 欠場の付いた2試合は入れない
# 1回戦の1試合が欠場（「欠場安田昌平」）で、のこりの1回戦と決勝が同じ2人の再戦（森岡の勝ち→決勝は桑原の勝ち・優勝 桑原）も入れる（作業5 46回目）
assert [(b['match_no'], b['final']) for b in _t3 if b['division'] == 'マスター1紫帯オープンクラス'] == [('96', False), ('108', True)], _t3
print('JBJJF のトーナメント表の参加3人の区分の読み取り ok（作業G）')
# 第14回全日本ノーギ（2026年12月13日）：勝ち上がりの印が空の決勝は表の「優勝」「準優勝」から、準決勝は決勝に書かれた名前から勝者を決める（作業G 10回目）
_p13 = os.path.join(here, 'tests', 'jbjjf_bracket_20261213.csv')
_b13 = jbjjf_bracket.usable(jbjjf_bracket.parse(_p13))
assert [(b['match_no'], b['f1'], b['f2'], b['winner'], b['by']) for b in _b13 if b['by']] == [('29', '堀川椋羽', '浜名海歩', '2', 'podium'), ('65', '牛鉑文', '宮澤朋樹', '2', 'next'),
    ('66', 'ヤマシタドスサントスラファエルユウキ', '平山義訓', '1', 'next'), ('71', '宮澤朋樹', 'ヤマシタドスサントスラファエルユウキ', '2', 'podium')], [b for b in _b13 if b['by']]
assert _jsm.champs(open(_p13, encoding='utf-8').read()) == {'アダルト紫帯フェザー級': '浜名海歩', 'アダルト青帯ライトフェザー級': 'ヤマシタドスサントスラファエルユウキ'}
print('JBJJF のトーナメント表の、印の空いた試合の勝者の読み取り ok（作業G 10回目）')
# DEEP☆KICK 公式の記事で、決まり手の行が無いまま次の見出しが来る形・「※…中止」「※…反則負けとする」（112回目。前は次の見出しが決まり手に入っていた）
_pg = ('<p>▼第3試合 DEEP☆KICK-46kg契約 2分3R<br>○奥村幸美（OISHI GYM）<br>×Sero（健心塾）<br>※Seroが体調不良により計量を行えず中止<br>※前日計量をクリアした奥村幸美の不戦勝となる</p>'
       '<p>第2試合 山本竜輝 vs 高橋颯汰</p><p>▼第2試合 TOP☆RUN40㎏級王座決定戦 2分3R（延長1R）<br>× 西野天翔（KOKUSHI GYM／2位）<br>○ 石田龍大（拳心會舘／1位）<br>※石田が40㎏級新王者に</p>'
       '<p>▼第1試合 TOP☆RUN関西ジュニア-40Kg王座決定戦 1分30秒3R 延長1R<br>◯富山温陽（月心会チーム侍）<br>×赤坂來依（LEGEND GYM）<br>※2R途中、赤坂の顔面ヒザにより富山が続行不可能に、富山の勝利、赤坂の反則負けとする</p>')
_r = deepkick.parse(_pg, 'x', '202603')
_b = _r[1] if isinstance(_r, tuple) else _r
assert [(x['fighter1'], x['fighter2'], x['winner'], x['method']) for x in _b] == [('西野天翔', '石田龍大', '2', ''), ('富山温陽', '赤坂來依', '1', '反則')], _b
print('DEEP☆KICK の決まり手の行の無い試合・中止・反則負け ok（112回目）')
import hoostcup as _hc
assert _hc.old_method('【3R 2:30】TKO(パンチの連打)') == ('TKO', '3', '2:30') and _hc.old_method('【3R】KO(ローキック)') == ('KO', '3', ''), _hc.old_method('【3R 2:30】TKO(パンチの連打)')
print('HOOST CUP の古い結果ページの「【3R 2:30】TKO」 ok（112回目）')

# 作業E：アマチュア修斗（日本修斗協会の試合結果の記事。fetchers/ama_shooto.py）。主催者で違う4つの書き方
import ama_shooto
ev, b, bad = ama_shooto.parse('''<h1>x</h1><p>琉球フリーファイトVol.27<br />【日時】 ２０２６年１２月１３日（日）<br />【会場】 THE BLACK BELT JAPAN NAHA</p>
<p>第一試合　アマチュア修斗　バンタム級<br />×甲野一(BJ MMA SCHOOL)<br />S 2R 2’26”※アームバー<br />○乙山二(NAHA)<br />［ジャッジ］<br />A：畠山1R 9-10</p>
<p>第二試合　ビギナー修斗　フライ級<br />○丙川三(DROP)<br />3-0<br />×丁田四(KOZA)</p>
<p>第十一試合　ビギナー修斗　フェザー級<br />△戊五(A)<br />判定0-0<br />△己六(B)</p>''')
assert ev == {'date': '2026-12-13', 'name': '琉球フリーファイトVol.27', 'venue': 'THE BLACK BELT JAPAN NAHA'} and not bad, (ev, bad)
assert [(x['match_no'], x['fighter1'], x['gym2'], x['winner'], x['method'], x['round'], x['time']) for x in b] == [
    ('1', '甲野一', 'NAHA', '2', '一本（アームバー）', '2', '2:26'), ('2', '丙川三', 'KOZA', '1', '判定3-0', '', ''), ('11', '戊五', 'B', 'draw', '判定0-0', '', '')], b
ev, b, bad = ama_shooto.parse('''<h1>x</h1><p>［大会名］大阪大会<br />［日　程］2026年10月4日（日）<br />［第1試合　ビギナー修斗フライ級2分2R］<br />甲野一（A）<br />判定（0-2）<br />〇乙山二（B）<br />［レフリー］丙</p>
<p>［第2試合　アマチュア修斗 ストロー級3分2R］<br />〇丙川三（C）<br />S（2R1‘33“）<br />丁田四（D）<br />※スリーパーホールド</p>
<p>第3試合<br />【ビギナー修斗】フライ級 56.7kg以下（-125lb）<br />⚪︎戊五（E）<br />TKO 1R 0’16<br />×己六（F）<br />＊ 肩の負傷により</p>
<p>第4試合フェザー級準決勝<br />⚪︎庚七（G）<br />不戦　※辛選手負傷<br />×辛八（H）</p>''')
assert [(x['title'], x['winner'], x['method'], x['round'], x['time']) for x in b] == [('ビギナー修斗フライ級2分2R', '2', '判定2-0', '', ''), ('アマチュア修斗 ストロー級3分2R', '1', '一本（スリーパーホールド）', '2', '1:33'),
    ('ビギナー修斗 フライ級 56.7kg以下(-125lb)', '1', 'TKO（肩の負傷）', '1', '0:16')] and not bad, (b, bad)
ev, b, bad = ama_shooto.parse('''<h1>x</h1><p>［日　程］2026年7月19日（日） 試合開始 11:00　第1試合<br />キッズ柔術ルール 4分<br />○甲野一（A）<br />P7-0<br />△乙山二（B）</p>
<p>第2試合<br />グラップリングルール ライト級(-70.3kg) 3分2R<br />丙川三（C）<br />Draw<br />丁田四（D）</p>
<p>第3試合<br />サブミッション ルール<br />-68.0kgキャッチウエイト 5分2R<br />戊五（E）<br />判定1-0 draw<br />己六（F）</p>
<p>第4試合<br />柔術ルール 5分<br />○庚七（G）<br />レフリー判定<br />△辛八（H）</p>''')
assert [(x['match_no'], x['fighter1'], x['winner'], x['method']) for x in b] == [('1', '甲野一', '1', 'ポイント7-0'), ('2', '丙川三', 'draw', '引き分け'), ('3', '戊五', 'draw', '判定1-0'), ('4', '庚七', '1', '判定')] and not bad, (b, bad)
# 作業A 121回目：読み落としていた書き方（時間のあとに技・KO／ギブアップ・タオル投入／所属の無い「A VS B」／1行に2人／●の見出し／「修斗」という名前の選手／技が次の行）
ev, b, bad = ama_shooto.parse('''<h1>x</h1><p>［日　程］2026年7月19日（日）<br />第1試合 フライ級 3分2R<br />○甲野 修斗（A）<br />1R 2’42” RNC<br />×乙山二（B）</p>
<p>第2試合 フライ級<br />×丙川三（C）<br />K.O 1‘36”<br />○丁田四（D）</p><p>第3試合 フライ級<br />×戊五（E）<br />タオル投入 1R 3’48”<br />○己六（F）</p>
<p>第4試合 バンタム級 4分1R<br />×庚 七(G) VS ◯辛 八(H) 0:3<br />レフリー甲</p><p>第5試合 フェザー級 3分2R<br />○壬九 VS 癸十×<br />2R 1分4秒 S<br />三角締め</p>
<p>第6試合<br />◎ビギナー修斗ワンマッチ2分2R<br />●フェザー級(-65.8kg)<br />×子一（I）<br />判定0-3<br />○丑二（J）</p>
<p>第7試合 フライ級<br />○寅三（K）<br />欠場<br />×卯四（L）</p><p>第8試合 ライト級<br />○辰五（M） 判定 3-0<br />×巳六（N）</p>
<p>第9試合 キッズ2<br />○午七（O）<br />1R s 23′′ 一本勝ち 腕ひしぎ十字固め<br />×未八（P）</p><p>第10試合 フライ級<br />△申九（Q）<br />DRAW 判定 0-1<br />△酉十（R）</p>''')
assert [(x['match_no'], x['fighter1'], x['fighter2'], x['winner'], x['method'], x['round'], x['time']) for x in b] == [
    ('1', '甲野 修斗', '乙山二', '1', '一本（RNC）', '1', '2:42'), ('2', '丙川三', '丁田四', '2', 'KO', '', '1:36'), ('3', '戊五', '己六', '2', 'TKO（タオル投入）', '1', '3:48'),
    ('4', '庚 七', '辛 八', '2', '判定3-0', '', ''), ('5', '壬九', '癸十', '1', '一本（三角締め）', '2', '1:04'), ('6', '子一', '丑二', '2', '判定3-0', '', ''),
    ('8', '辰五', '巳六', '1', '判定3-0', '', ''), ('9', '午七', '未八', '1', '一本（腕ひしぎ十字固め）', '1', '0:23'), ('10', '申九', '酉十', 'draw', '判定0-1', '', '')] and not bad, (b, bad)
print('ama_shooto ok')

# 作業E：アマチュアDEEP公武堂ファイト・KROSS×OVER のアマチュア大会（fetchers/ama_mma.py）
import ama_mma
ev, b, bad = ama_mma.parse('''<div class="entry-content clearfix"><p>アマチュアDEEP公武堂ファイト70／MMA甲子園 中部地区代表決定トーナメント<br />【開催日時】2026年11月22日(日)<br />【開催場所】愛知県名古屋市中区 若宮公園 若宮広場</p>
<p>◆第1試合 72.3kg以下級マスターズ(2分×2R)ルールB<br />○甲野 一(Taisho GYM 半田)<br />×乙山 二(永司格闘技学院)<br />1R 0:23 TKO</p>
<p>◆第2試合 MMA甲子園 バンタム級(61.2kg以下) 準決勝（4分×1R）<br />×丙川 三①(愛知黎明高等学校3年生／寒天ファイトスピリット)<br />○丁田 四①(B)<br />1:43 RNC</p>
<p>◆第3試合 67.8kg以下級レギュラー(3分×2R)ルールA<br />△戊 五(C)<br />△己 六(D)<br />判定 0-0 ドロー</p></div>''', 'kobudo')
assert ev['date'] == '2026-11-22' and ev['name'] == 'アマチュアDEEP公武堂ファイト70／MMA甲子園 中部地区大会' and not bad, (ev, bad)
assert [(x['fighter1'], x['gym1'], x['winner'], x['method'], x['round'], x['time']) for x in b] == [('甲野 一', 'Taisho GYM 半田', '1', 'TKO', '1', '0:23'),
    ('丙川 三', '寒天ファイトスピリット', '2', '一本（RNC）', '1', '1:43'), ('戊 五', 'C', 'draw', '引き分け（判定0-0）', '', '')], b
ev, b, bad = ama_mma.parse('''<title data-react-helmet="true">11/8 KROSS×OVER CAGE.11 アマチュア大会 入賞者・試合結果 | KROSS×OVER</title><script type="application/ld+json">{"datePublished":"2026-11-09T10:00:00"}</script><div id="entryBody">
<p>・第1試合 ジュニアキックボクシングルール -50kg Bクラス 2分1R</p><p>〇☆甲野 一☆(こうのはじめ/リバーサルジム久喜)vs×乙山 二(おつやまじ/レンジャージム千葉)</p><p>1R 1′09″ TKO パンチ連打 ※乙山は左フックにてダウンあり</p>
<p>・第2試合 MMAルール -61.2kg Aクラス 2分2R</p><p>×丙川 三(へいかわさん/KKA)vs〇丁田 四(ていだよん/ALLIANCE)</p><p>※ 0’39” 一本 フロントチョーク</p>
<p>・第3試合 MMAルール -61.2kg Bクラス 3分1R</p><p>×戊 五(ぼご/A)vs〇己 六(きろく/B) 判定0-3</p></div>''', 'kross')
assert ev['date'] == '2026-11-08' and ev['name'] == 'KROSS×OVER CAGE.11 アマチュア大会' and not bad, (ev, bad)
assert [(x['fighter1'], x['gym2'], x['winner'], x['method'], x['round'], x['time']) for x in b] == [('甲野 一', 'レンジャージム千葉', '1', 'TKO（パンチ連打）', '1', '1:09'),
    ('丙川 三', 'ALLIANCE', '2', '一本（フロントチョーク）', '', '0:39'), ('戊 五', 'B', '2', '判定3-0', '', '')], b
assert ama_mma.method('TO 1R2分27秒 ※腕ひしぎ十字固め', False) == ('一本（腕ひしぎ十字固め）', '1', '2:27')
assert ama_mma.method('三角絞め 1R1分53秒', False) == ('一本（三角絞め）', '1', '1:53') and ama_mma.method('TKO 2R2分12秒 ※パウンド', False) == ('TKO（パウンド）', '2', '2:12')
assert ama_mma.method('SUB 1R 2\'29" タップアウト:肩固め', False) == ('一本（肩固め）', '1', '2:29') and ama_mma.method('TKO 2R 2\'16" レフェリーストップ:スタンドパンチ', False) == ('TKO（スタンドパンチ）', '2', '2:16')
assert ama_mma.method('1R 1:58 RNC', False) == ('一本（RNC）', '1', '1:58')   # 「NC」を無効試合と読まない
assert ama_mma.fighter('○木原 彩人(パンクラス大阪/14歳/中3)') == ('w', '木原 彩人', 'パンクラス大阪') and ama_mma.fighter('×小黒 剣政(愛知県立杏和高等学校2年)') == ('l', '小黒 剣政', '')
print('ama_mma ok')

# 作業E：今後の予定に BreakingDown を載せる（キックルールの試合も）
import upcoming
assert upcoming.promo_of('BreakingDown 23') == 'BreakingDown' and upcoming.ev('2027-03-13', 'BreakingDown 23', '', 'BreakingDown', '', [['甲', '乙', 'ライト級 キックルール']])['c']
assert upcoming.ev('2027-03-13', 'DEEP 135', '', 'DEEP', '', [['甲', '乙', 'ライト級 キックルール']])['c'] == []
assert len(upcoming.ev('2027-01-16', 'ONE SAMURAI 7', '', 'ONE Championship', '', [['甲', '乙', 'ONEフライ級 MMA 5分3R'], ['丙', '丁', 'ONEフライ級 キックボクシング 3分3R'], ['戊', '己', 'ONEストロー級 ムエタイ 3分3R']])['c']) == 3   # ONE はキック・ムエタイも載せる（作業5 (cr)）
print('upcoming BreakingDown ok')

# 作業E：二重のかっこ・「パウンドアウト」（methods.tidy）
import methods as _m
assert _m.tidy('TKO（（ドクターストップ）/目の負傷）') == 'TKO（ドクターストップ・目の負傷）' and _m.tidy('TKO（パウンドアウト）') == 'TKO（グラウンドのパンチ）'
assert _m.tidy('KO（左フック）（延長R）') == 'KO（左フック・延長R）' and _m.tidy('一本（アームバー） ※コーナーストップ') == '一本（アームバー）※コーナーストップ'
print('methods 二重のかっこ ok')

# 作業E 10回目：ONE 公式の大会ページと選手のページ（fetchers/one.py）
import one
_e, _b = one.parse(read('one_samurai6.html'), 'https://www.onefc.com/jp/events/one-samurai-6/')
assert (_e['date'], _e['name'], _e['venue'], len(_b)) == ('2026-12-02', 'ONE SAMURAI 6', '横浜BUNTAI', 7), (_e, len(_b))
assert [(x['fighter1'], x['fighter2'], x['winner'], x['method'], x['round']) for x in _b[-2:]] == [('白鳥大珠', '手塚翔太', '1', 'TKO', '2'), ('和島大海', 'モハメド・シアサラニ', '2', '判定3-0', '3')], _b[-2:]
assert _b[3]['method'] == '一本' and _b[3]['title'] == 'ストロー級' and _b[-1]['title'] == 'フェザー級・キック（ONEキックボクシング）', _b[3]
assert one.times(read('one_wajima.html'), 'https://www.onefc.com/jp/events/one-samurai-6/') == [('https://www.onefc.com/jp/athletes/mohammad-siasarani/', '3', '3:00')]
assert one.rotate('拓髙岩', {'髙岩拓'}) == '髙岩拓' and one.rotate('和島大海', {'和島大海'}) == '和島大海'
assert one.weight('フライ級 ムエタイ 世界タイトルマッチ') == 'フライ級・キック（ONEムエタイ）・タイトルマッチ'
print('one ok')

# 作業E 10回目：BOUTREVIEW の記事から MMA の団体（fetchers/boutreview_mma.py）。KROSS×OVER（印）・PFC（vs と「勝者:」）・ACF（「○A(所属)vs B×(所属)」）
import boutreview_mma
import json as _json
_p = {}
for _x in _json.loads(read('boutreview_mma_posts.json')):
    _k, _e, _b, _bad = boutreview_mma.parse(_x)
    _p[_k] = (_e, {x['fighter1']: x for x in _b}, _bad, len(_b))
_e, _b, _bad, _n = _p['krossxover']
assert (_e['date'], _e['name'], _n) == ('2026-11-08', 'KROSS×OVER CAGE.11', 21), (_e, _n)
assert (_b['モリシマン']['winner'], _b['モリシマン']['method'], _b['モリシマン']['time'], _b['モリシマン']['rule']) == ('2', '一本（バックチョーク）', '4:27', 'MMA')
assert _b['神藤宏晃']['rule'] == 'キック' and _b['神藤宏晃']['method'] == '判定3-0' and not any('零芽' in x for x in _b)   # ジュニアの試合は入れない
_e, _b, _bad, _n = _p['pound_4_pound_fighting_championship']
assert _n == 8 and (_b['青木大地']['winner'], _b['青木大地']['method']) == ('2', '延長判定3-0') and _b['池田貴一']['rule'] == 'グラップリング', _b
_e, _b, _bad, _n = _p['atoys_challenge_fight']
assert _n == 15 and (_b['アンドレイ・サジキ']['winner'], _b['アンドレイ・サジキ']['time']) == ('2', '0:47'), (_n, _b)
# THE ACE（2027年1月22日の THE ACE.1 から）の結果の記事は団体 the_ace（大会ごと入れる。作業5 2027-01-02 61回目）
_pk = lambda t: next((k for p_, k in boutreview_mma.PROMOS if re.match(p_, t)), '')
assert _pk('NTTドコモ presents THE ACE.1') == 'the_ace' and _pk('THE ACE.2') == 'the_ace' and _pk('Lemino修斗.10') == 'shooto' and _pk('RISE 204') == '' and 'the_ace' in boutreview_mma.MMA_ONLY
print('boutreview_mma ok')
# 作業E 12回目：週刊ファイトの記事から小さな大会（fetchers/miruhon.py）。スックワンキントーン（●が上で「判定1-2」）・IMPACT（「○A（判定）B●」の1行）・ACF120（○と点が逆）
import miruhon
_p = {}
for _x in _json.loads(read('miruhon_posts.json')):
    _k, _e, _b, _bad = miruhon.parse(_x)
    _p[_k] = (_e, {x['fighter1']: x for x in _b}, _bad, len(_b))
_e, _b, _bad, _n = _p['suk_wankingthong']
assert (_e['date'], _e['venue'], _n) == ('2026-11-23', 'GENスポーツパレス', 8), (_e, _n)
assert [_b['神谷斗夢'][k] for k in ('winner', 'method', 'rule', 'gym2')] == ['2', '判定2-1', 'キック', 'OZジム'] and [_b['須藤雅人'][k] for k in ('winner', 'method', 'round', 'time')] == ['2', 'TKO（ヒザ蹴り）', '1', '0:42'], _b
assert _b['入江紗和子']['rule'] == 'アマチュア（立ち技）'   # サマックレン＝アマチュア
_e, _b, _bad, _n = _p['impact_japan']
assert _n == 6 and (_b['けんたろー']['rule'], _b['けんたろー']['method'], _b['ハルキ']['fighter2']) == ('MMA', '延長判定', '昆虫格闘家パニ'), _b   # 地下プロレスの試合は入れない
_e, _b, _bad, _n = _p['atoys_challenge_fight']
assert _n == 14 and _b['陸刃']['winner'] == '' and (_b['渡部修斗']['rule'], _b['渡部修斗']['method'], _b['渡部修斗']['time']) == ('グラップリング', '一本（マジカルチョーク）', '1:39'), _b
print('miruhon ok')
# 外国人選手のページを海外の記録サイトの選手番号でまとめる・分ける（sdperson.py。117回目）
sys.path.insert(0, os.path.dirname(here))
import sdperson, tempfile
assert sdperson.sim('マイケル・ファルカォン', 'マイケル・ファルカン') > 0.85 and sdperson.sim('ルアナ・ピニェイロ', 'ルアナ・ピニェーロ') > 0.85
assert sdperson.sim('ジョン・ロペス', 'アンデウソン・シウバ') < 0.5
assert sdperson.foreign('ライアン・パーカー') and not sdperson.foreign('井上雄策') and not sdperson.foreign('タケル')
with tempfile.TemporaryDirectory() as _d:
    os.makedirs(os.path.join(_d, 'sherdog'))
    open(os.path.join(_d, 'sherdog', 'bout_map.tsv'), 'w', encoding='utf-8').write('event_id\tmatch_no\tsd_event\tf1_url\tf2_url\tflip\tscore\n' + ''.join(
        f'{e}\t1\t/e/{e}\t{a}\t/f/opp{e}\t\tid\n' for e, a in (('e1', '/f/A-1'), ('e2', '/f/A-1'), ('e3', '/f/A-1'), ('e4', '/f/A-2'))))
    open(os.path.join(_d, 'sherdog', 'fighters.tsv'), 'w', encoding='utf-8').write('url\tname\tnickname\tbirth\tnationality\trecord\n/f/A-1\tMaiquel Falcao\t\t1981-01-01\t\t\n/f/A-2\tMaiquel Falcao\t\t1999-01-01\t\t\n')
    def _rt(p):
        L = open(p, encoding='utf-8').read().rstrip('\n').split('\n'); h = L[0].split('\t')
        return [dict(zip(h, x.split('\t'))) for x in L[1:]]
    _b = {e: [{'match_no': '1', 'fighter1': n, 'fighter1_id': i, 'fighter2': f'相手{e}', 'fighter2_id': '', 'winner': '1'}] for e, n, i in (
        ('e1', 'マイケル・ファルカン', 'f1'), ('e2', 'マイケル・ファルカン', 'f1'), ('e3', 'マイケル・ファルカォン', 'n9'), ('e4', 'マイケル・ファルカン', 'f1'))}
    _r = sdperson.link({e: {'date': '2020-01-01'} for e in _b}, _b, {}, _d, _rt, lambda s: s)
    assert _r[:2] == (1, 1) and _b['e3'][0]['fighter1_id'] == 'f1' and _b['e4'][0]['fighter1_id'] not in ('f1', 'n9'), (_r, _b)
import tzlocal
assert tzlocal.zone_of('Philips Arena') == 'America/New_York' and tzlocal.zone_of('デルタ・センター, ソルトレイクシティ アメリカ合衆国') == 'America/Denver' and tzlocal.zone_of('さいたまスーパーアリーナ') is None
print('sdperson ok')
assert _m.tidy('一本（フロントチョーク ケビンが第2代王者に）') == '一本（フロントチョーク）' and _m.tidy('TKO（佐々木信治がライト級暫定王者に）') == 'TKO' and _m.tidy('TKO（右ストレート（1R））') == 'TKO（右ストレート）'
assert _m.tidy('KO（パンチ連打(星 龍之介が第5代Bigbangヘビー級王者に)）') == 'KO（パンチ連打）'
for _a, _b2 in (('分 SUB(タップアウト:RNC)', '一本（RNC）'), ('N（A）', ''), ('判0-3', '判定0-3'), ("4R 2'04” TK0", 'TKO'), ('グラウンドのパンチ→TKO(レフェリーストップ)', 'TKO（グラウンドのパンチ）'),
                ('終了 TKO', 'TKO'), ('再延長R判定3-0', '再延長判定3-0'), ('一本（RNC） [決勝]', '一本（RNC）'), ('パンチKO', 'KO（パンチ）'), ('3R判定（3-0）', '判定3-0')):
    assert _m.tidy(_a) == _b2, (_a, _m.tidy(_a))   # 出典の書きくずれ（118回目）
for _a, _b2 in (('Krushスーパー・フェザー級/3分3R・延長1R', 'スーパーフェザー級・Krush'), ('スーパー・ライト級・K-1ルール・キック', 'スーパーライト級・K-1ルール・キック'), ('Sフライ級(53Kg)3分3R', 'スーパーフライ級'),
                ('カテゴリーS フェザー級 5分1R', 'フェザー級・カテゴリーS'), ('ミニフライ級 2分3R', 'ミニフライ級'), ('RISING ROOKIES CUPフェザー級(-57.5kg)一回戦 3分3R延長1R', 'フェザー級・RISING ROOKIES CUP・一回戦'),
                ('ライト・ヘビー級 3分3R', 'ライトヘビー級'), ('キックボクシングルール -65kg Aクラス 1分30秒2R ※インターバル30秒', '65kg・キックボクシングルール・Aクラス'), ('ライト級 5分3R', 'ライト級'), ('60kg契約', '60kg契約')):
    assert _m.weight(_a) == _b2, (_a, _m.weight(_a))   # 「スーパー・フェザー級」は1つの階級の名前（118回目）
print('methods 王者に・（1R） ok')
# 同じ名前・同じ所属で分かれている選手ページを1つにつなぐ（gymperson.py。117回目）
import gymperson
_row = lambda i, n, g: [1, i, n, 'x' + i, '相手' + i, '1', '', '', '', '', 0, '', '', '', '', '', g, '']
_ev = [{'event_id': f'e{i}', 'date': f'20{i}-01-01', 'promotion': 'bjj' if i == 13 else 'deep'} for i in (10, 11, 12, 13)]
_rows = {'e10': [_row('f1', '山田太郎', 'AACC')], 'e11': [_row('n1', '山田 太郎', 'ＡＡＣＣ')], 'e12': [_row('n1', '山田太郎', '')], 'e13': [_row('n2', '山田太郎', '別の道場')]}
_k = lambda s: __import__('unicodedata').normalize('NFKC', s).replace(' ', '')
_o, _l = gymperson.link(_ev, _rows, _k, _k, bjj={'bjj'})
assert _o == {('e11', 0, 1): 'f1', ('e12', 0, 1): 'f1'}, _o
assert not gymperson.link(_ev, _rows, _k, _k, {'山田太郎'})[0]   # split_person.tsv で分けた名前は動かさない
assert gymperson.longname('山田太郎') and not gymperson.longname('大貴') and not gymperson.longname('MARI')
_r2 = lambda no, a, b, w, lab: [no, a, a, b, b, w, '', '', '', 'アダルト白帯', 0, '柔術', '', '', '', f'MAT1-{no}・{lab}', '', '']
_x = [_r2(1, 'a', 'b', 1, '決勝'), _r2(5, 'c', 'a', 1, '1回戦'), _r2(8, 'd', 'e', 1, '1回戦'), _r2(9, 'c', 'd', 2, '決勝'), _r2(10, 'f', 'd', 1, '決勝')]
assert gymperson.fix_rounds(_x) == 2 and [r[15] for r in _x] == ['MAT1-1・1回戦', 'MAT1-5・1回戦', 'MAT1-8・1回戦', 'MAT1-9・準決勝', 'MAT1-10・決勝'], _x   # 最初の1試合・ブロックの決勝が「決勝」になっていたもの
assert gymperson.namekey('Saito Akihiko', _k) == gymperson.namekey('Akihiko SAITO', _k) != gymperson.namekey('Saito Akihiro', _k) and gymperson.namekey('山田太郎', _k) == '山田太郎'
print('gymperson ok')
# 静的ページを同じ中身のまま小さくする（htmlslim.py）・公開できる大きさに収める（trim_site.py）（119回目）
from htmlslim import slim
_pg = '<html><head><meta name="a" content="b"></head><body class="x"><table><thead><tr><th class="num">日付</th></tr></thead><tbody><tr><td><a class="u nb" href="../f/n1.html">甲</a></td><td></td></tr></tbody></table><a href="x/">乙</a><script>var a = "<td>b</td></tr>";</script><input value=""></body></html>'
_sl = slim(_pg)
assert '<meta name="a" content="b">' in _sl and 'var a = "<td>b</td></tr>";' in _sl and 'href="x/"' in _sl and 'value=""' in _sl and 'class="u nb" href=../f/n1.html>' in _sl, _sl
assert '<table><thead><tr><th class=num>日付<tbody><tr><td><a' in _sl and '甲</a><td></table>' in _sl, _sl
try:
    import lxml.html as _lh
    assert _lh.tostring(_lh.document_fromstring(_pg)) == _lh.tostring(_lh.document_fromstring(_sl))
except ImportError:
    pass
import trim_site
_ln = '<head><meta name="description" content="甲">\n<link rel="canonical" href="u"><meta property="og:title" content="甲"><meta property="og:description" content="甲">\n<meta property="og:type" content="website"><script type="application/ld+json">{"a":1}</script>\n</head><body><script type="application/ld+json">x</script>本文</body>'
assert trim_site.lean(_ln) == '<head><meta name="description" content="甲">\n<link rel="canonical" href="u"><meta property="og:title" content="甲"></head><body><script type="application/ld+json">x</script>本文</body>' and trim_site.lean('頭の無いページ') == '頭の無いページ'
with tempfile.TemporaryDirectory() as _d:
    os.makedirs(_d + '/data'); os.makedirs(_d + '/f')
    for _p2, _n2 in (('data/bouts.json', 500), ('data/events.json', 100), ('f/f1.html', 50), ('f/n1.html', 60), ('f/n2.html', 90)):
        open(os.path.join(_d, _p2), 'w').write('x' * _n2)
    open(_d + '/sitemap-1.xml', 'w').write('<url><loc>https://a/f/n1.html</loc></url><url><loc>https://a/f/n2.html</loc></url>')
    _t = trim_site.total(_d)
    assert trim_site.trim(_d, 10000)[0] == _t and os.path.exists(_d + '/data/bouts.json')
    _s3, _m3, _g3 = trim_site.trim(_d, _t - 501)
    assert _g3 == {'f/n1.html'} and not os.path.exists(_d + '/data/bouts.json') and os.path.exists(_d + '/f/f1.html') and open(_d + '/sitemap-1.xml').read() == '<url><loc>https://a/f/n2.html</loc></url>'
# 大きすぎるときは、どのページにも同じ部分を h.js にまとめる（126回目）
_hd, _ft, _nt = '<header class=top>見出し</header>', '<footer class=ft>下</footer>', '<p class=sub style=font-size:13px>※日本で開かれた大会の戦績です</p>'
_pg2 = lambda x: f'<html><head><title>{x}</title>\n<link rel="stylesheet" href="https://fonts.googleapis.com/css2?a">\n<link rel="stylesheet" href="../style.css">\n</head><body>{_hd}<main>{x}{_nt}</main>{_ft}</body></html>'
_c = trim_site.parts(_pg2('甲'))
assert _c['top'] == _hd and _c['foot'] == _ft and _c['note'] == _nt and _c['font']
assert trim_site.share(_pg2('乙'), _c) == '<html><head><title>乙</title>\n<link rel="stylesheet" href="../style.css">\n<script src=../h.js></script><main>乙<script>N()</script></main><script>F()</script>'
assert trim_site.share(_pg2('乙').replace('見出し', 'ほか'), _c) == _pg2('乙').replace('見出し', 'ほか')   # 同じでないページはそのまま
with tempfile.TemporaryDirectory() as _d:
    os.makedirs(_d + '/f'); os.makedirs(_d + '/e')
    for _p2 in ('f/n1.html', 'f/f1.html', 'e/e1.html'):
        open(os.path.join(_d, _p2), 'w').write(_pg2('丙' * 400))
    _t = trim_site.total(_d)
    _s4, _m4, _g4 = trim_site.trim(_d, _t - 1)
    assert not _g4 or _g4 == {'f/n1.html'}
    assert os.path.exists(_d + '/h.js') and 'h.js' in open(_d + '/e/e1.html').read() and _s4 == trim_site.total(_d), (_s4, trim_site.total(_d))
# build.py が作る本物のページの形が変わって、まとめられなくなっていないか（いちばん新しい _site があるときだけ）
for _p2 in glob.glob('_site/f/n*.html')[:1]:
    _x = open(_p2, encoding='utf-8').read()
    assert 'h.js' in _x or all(trim_site.parts(_x)[k] for k in ('top', 'foot', 'font')), _p2
# 選手のページの「トップ › 選手」と全試合の表の見出し（126回目）。文字の並びが build.py の形と同じことも、サイトを作ってあれば確かめる
_p7 = '</head><body><header class=top>a</header>' + trim_site._MAIN + '<h1>乙</h1>' + trim_site._HEAD + '<tr><td>勝</table><footer class=ft>b</footer></body></html>'
assert trim_site.share(_p7, trim_site.parts(_p7)) == '<script src=../h.js></script><script>M()</script><h1>乙</h1><script>T()</script><tr><td>勝</table><script>F()</script>'
_fp = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(trim_site.__file__)), '_site', 'f', 'f0000*.html')))
if _fp:
    _x = open(_fp[0], encoding='utf-8').read()
    assert 'h.js' in _x or (trim_site._MAIN in _x and trim_site._HEAD in _x), _fp[0]
print('htmlslim・trim_site ok')
# 今後の予定：Fighting NEXUS 公式の年間スケジュールと対戦カード、ゴング格闘技の大会日程（119回目）
_ns = upcoming.parse_nexus_schedule(read('nexus_schedule.html'))
assert [x[:3] for x in _ns] == [('2026-12-20', 'Fighting NEXUS vol.46', 'GENスポーツパレス'), ('2027-03-20', 'Fighting NEXUS vol.48', '後楽園ホール')], _ns
_nc = upcoming.parse_nexus_cards([l for l in text_lines(read('nexus_event46.html')) if l])
assert _nc[0] == ['荒田敬未', '世界の山ちゃん', 'NEXUS MMA 5分2R（延長1R） ストロー級52.2kg契約'] and len(_nc) == 9 and not any('村元' in x[0] or '岩松' in x[0] for x in _nc), _nc
_gk = upcoming.parse_gonkaku(['MMA', 'Lemino修斗.11', '2027年1月22日(金)', '東京', 'キックボクシング', 'RISE 204', '2027年1月24日(日)', '東京・後楽園ホール', 'MMA', 'MMA甲子園2027 全国大会', '2027年2月14日(日)', 'MMA'])
assert _gk == [('2027-01-22', 'Lemino修斗.11', '東京'), ('2027-02-14', 'MMA甲子園2027 全国大会', '')] and upcoming.promo_of('Lemino修斗.11') == '修斗' and upcoming.promo_of('STRIKE NEXUS 11') == '', _gk
print('upcoming NEXUS・ゴング格闘技 ok')
# NJKF 公式：決まり手が2人のあとの行にある記事・印の抜けた試合のある記事で、次の試合の選手と組にしないこと（119回目）
import njkf as _nj
_na = _json.loads(read('njkf_after_method.json'))
_f = lambda k: [(b['fighter1'], b['fighter2'], b['winner'], b['method'], b['time']) for b in _nj.parse_post('<br>'.join(_na[k]), k)]
_x = _f('13515')
assert _x[0] == ('国崇', 'ジェイソン・トラン', '1', 'TKO', '0:46') and _x[1] == ('MARI', 'ほのか', '1', '判定3-0', '') and ('佐野克海', 'ギャオス', '1', 'TKO', '0:59') in _x and len(_x) == 12, _x
_x = _f('12576')
assert ('雄一', '笹木一磨', '2') not in [y[:3] for y in _x] and ('笹木一磨', '郁弥', '1', 'TKO', '1:42') in _x and ('寺西大輝', '小寺雄太', '1', '判定2-0', '') in _x, _x
_x = _f('2691')
assert ('健太', 'セイサック・エスジム', '1', 'TKO', '0:27') in _x and not any('小宮山' in y[0] + y[1] for y in _x), _x   # エキシビションのあとの試合
assert _nj.find_date(_na['19602'], 'NJKF 2025 west 1st 試合結果', '') == '2025-03-16'
print('njkf 決まり手があとの行 ok')
# 所属の欄の「タイ」だけ・後ろの体重と年齢（build.py の gym_cut。119回目）
_bs = open(os.path.join(_root, 'build.py'), encoding='utf-8').read()
_gi = _bs.index('def gym_cut')
_gn = {'re': re}
exec(_bs[_gi:_bs.index('MERGED = {}', _gi)], _gn)
assert [_gn['gym_cut'](x) for x in ('タイ', '韓国国', 'y-park/22歳', '藤原/50・2kg', 'タイガームエタイ', 'GSB多治見）69.0kg', '正道会館')] == ['', '', 'y-park', '藤原', 'タイガームエタイ', 'GSB多治見', '正道会館']
print('gym_cut ok')
# GitHub は100MB を超えるファイルの保存を断る（自動の取り込みが全部止まる）。近づいたら知らせる（119回目）
for _dp, _dn, _fn2 in os.walk(os.path.join(_root, 'data')):
    for _f2 in _fn2:
        _sz = os.path.getsize(os.path.join(_dp, _f2))
        if _sz > 85_000_000:
            print(f'::warning::注意: {os.path.relpath(os.path.join(_dp, _f2), _root)} が {_sz / 1e6:.0f}MB。100MB を超えると GitHub に保存できなくなる（HANDOVER.md の「ファイルの大きさの上限」）')
print('ファイルの大きさ ok')
import methods as _m119
assert _m119.event_name('X X I I Copa Dumau De Jiu Jitsu 2025') == 'XXII Copa Dumau De Jiu Jitsu 2025' and _m119.event_name('Xxi Dumau International No-gi Championship 2025. (no-gi Event)') == 'XXI Dumau International No-gi Championship 2025'
assert _m119.event_name('Asjjf Asian Open No-gi Championship 2024') == 'ASJJF Asian Open No-gi Championship 2024' and _m119.event_name('2024 Copa De Marianas (no-gi Tournament)') == '2024 Copa De Marianas (no-gi Tournament)'
print('柔術の大会名の書き方 ok')
assert _m119.event_name('RISE ZERO_20180415') == 'RISE ZERO 2018.4.15' and _m119.event_name('RISE WEST ZERO|2023.3.12') == 'RISE WEST ZERO 2023.3.12'
assert _m119.event_name('Fighting NEXUS vol.9 2017.5.21(sun) in SHINJUKU FACE') == 'Fighting NEXUS vol.9' and _m119.event_name('Fighting NEXUS vol.46') == 'Fighting NEXUS vol.46'
print('日付の付いた大会名 ok')
# トーナメント表の試合から優勝・準優勝・3位を出す（build.py の podium_from_bouts）・ジムの大会結果の読み取り（gym_links.py）（作業D 13回目）
import collections as _cl13, datetime as _dt13, gym_links as _gl13
_ns13 = {'collections': _cl13}
_i13 = _bs.index('def podium_from_bouts')
exec(_bs[_i13:_bs.index('\ndef ', _i13 + 5)], _ns13)
_pfb = _ns13['podium_from_bouts']
assert _pfb([('A', 'B', '1'), ('C', 'D', '2'), ('A', 'D', '2')]) == [(1, 'D'), (2, 'A')]   # 1つも勝っていない3位は入れない
assert _pfb([('A', 'X', '1'), ('C', 'D', '2'), ('E', 'F', '1'), ('B', 'G', '1'), ('A', 'E', '1'), ('D', 'B', '1'), ('A', 'D', '1')]) == [(1, 'A'), (2, 'D'), (3, 'E'), (3, 'B')]
assert _pfb([('Y', 'K', '2'), ('E', 'Y', '1'), ('K', 'E', '2')]) == [(1, 'E'), (2, 'K')]   # 3人の組
assert _pfb([('A', 'B', '1')]) == [(1, 'A')] and _pfb([('A', 'B', '1'), ('C', 'D', '1')]) == [] and _pfb([('A', 'B', '')]) == []
assert _gl13.parse('2025年12月6日(土)\n早川 拓德 選手\n白帯 アダルト18 ライトフェザー級 3回戦敗退\n鶴田 直也 選手\n白帯 マスター36 ルースター級 優勝 / オープンクラス 3位') == [
    (_dt13.date(2025, 12, 6), '鶴田 直也', (False, '白', 'マスター2', 'ルースター級', False), '1'), (_dt13.date(2025, 12, 6), '鶴田 直也', (False, '白', 'マスター2', 'オープンクラス', False), '3')]
assert _dj('アダルト茶帯メイオペザード級') == 'アダルト茶帯 ミディアムヘビー級' and _dj('アダルト茶帯スペルペザード級') == 'アダルト茶帯 スーパーヘビー級'
print('トーナメント表からの入賞・ジムの大会結果 ok')
# 取り込みが止まっていないかの確認（health_check.py。120回目）
import datetime as _dt120, health_check as _hc
assert [_hc.limit_days(x) for x in (['15 20 * * *'], ['30 20 * * 2'], ['3 13 * * *', '27 20 * * 1'], ['40 19 1 * *'], ['0 3 1 1 *'])] == [4, 16, 4, 40, None]
_hd = ['2026-01-10', '2026-03-10', '2026-05-10', '2026-07-10', '2026-09-10']
assert _hc.stale(_hd, _dt120.date(2026, 12, 1)) is None and _hc.stale(_hd, _dt120.date(2027, 1, 20)) == ('2026-09-10', 132, 114) and _hc.stale(_hd, _dt120.date(2027, 11, 1)) is None
assert any(f == 'update.yml' for f, _c2 in _hc.workflows(os.path.join(_root, '.github', 'workflows')))
print('health_check ok')
# 無効試合・延長・引き分けの読み落とし（120回目：結果の記事の試合の区切りを全部このサイトと照らして見つけた書き方）
import rise as _r120, nkb as _n120, bigbang as _b120, deepkick as _d120, hoostcup as _h120, knockout as _k120, efight_kick as _e120, boutreview_kick as _bk120
_rp = '<h3 class="p-result__article-title">RISE189</h3><span class="-date">2025年6月29日（日）</span><span class="-location">東京・後楽園ホール</span>' + ''.join(
    f'<div class="p-result__article-heading"><h3 class="g-bar">{a}</h3><h4 class="">{b}</h4></div><p class="c-flex__item -vs-data">{c}</p>' for a, b, c in (
        ('▼第6試合', 'フライ級（-52kg）3分3R延長1R', '<a>Melty輝</a>（team AKATSUKI／同級2位）<br />\n<a>YAYAウィラサクレック</a>（WSRフェアテックス幕張／同級4位）<br />\nノーコンテスト（1R）<br />\n※バッティングによりYAYAが負傷'),
        ('▼第8試合', 'ヘビー級 3分3R', 'ー羅王丸（TARGET／同級2位）<br />vs<br />ー天田ヒロミ（デジタルスピリッツ／同級4位）<br />※無効試合'),
        ('▼第9試合', 'エキシビションマッチ', 'ー甲（A）<br />vs<br />ー乙（B）<br />※エキシビションのため勝敗無し')))
assert [(b['fighter1'], b['fighter2'], b['winner'], b['method']) for b in _r120.parse_event(_rp, 'u')[1]] == [('Melty輝', 'YAYAウィラサクレック', 'nc', '無効試合'), ('羅王丸', '天田ヒロミ', 'nc', '無効試合')]
_x = _n120.parse_post('<p>第5試合 ライト級 3分3R<br>NKBライト級<br>蘭賀 大介<br>(ケーアクティブ)<br>ライト級<br>鷹也<br>(ストライプル茨城)<br>1R偶然のバッティングにより蘭賀大介選手試合続行不能の為ノーコンテスト</p><p>第8試合<br>NKBミドル級4位<br>釼田昌弘▲<br>(テツ)<br>ミドル級<br>▲春野剛士<br>(Maynish KICK BOXING)<br>(判定1-0 ドロー 30-29/30-30/30-30)</p>', 'x')
assert [(b['fighter1'], b['fighter2'], b['winner'], b['method']) for b in _x] == [('蘭賀大介', '鷹也', 'nc', '無効試合'), ('釼田昌弘', '春野剛士', 'draw', '判定1-0')], _x
_x = _b120.parse('<p>第13試合 増井侑輝(王者) vs 加藤港(挑戦者)</p><p>スーパーライト級タイトルマッチ / 3分3R</p><p>引き分け(増井王者初防衛) / 判定0-1</p><p>第10試合 谷山俊樹 vs クリスチャン・スペトゥク</p><p>スーパーライト級 / 3分3R</p><p>勝者 クリスチャン・スペトゥク○ / 判定3-0</p>', 'x')[1]
assert [(b['winner'], b['method']) for b in _x] == [('draw', '判定1-0'), ('2', '判定3-0')], _x
_x = _e120.parse(['甲大会', '2024年6月30日(日)東京・後楽園ホール', '▼第2試合 59kg級 3分3R延長1R', '○スアレック(尚武会)', '延長R 判定2-1 ※9-10、10-9、10-9', '●ペッシィーニン(よみ・がな/B-FAMILY NEO)', '▼第1試合 フェザー級 3分3R', '-三木雄亮(治政館)', '無効試合 1R1分1秒 ※オイル', '-馬場ワタル(太賀)',
                  '▼第3試合 ライト級 3分3R', '○丙(A)', '判定3-0', '▲丙が右ハイキックでダウンを奪った瞬間', '●丁(B)', '▼第4試合 エキシビションマッチ', '-戊(A)', '勝敗なし', '-己(B)'], 'x')[1]
assert [(b['fighter1'], b['fighter2'], b['gym2'], b['winner'], b['method'], b['time']) for b in _x] == [('スアレック', 'ペッシィーニン', 'B-FAMILY NEO', '1', '延長判定2-1', ''), ('三木雄亮', '馬場ワタル', '太賀', 'nc', '無効試合', '1:01'), ('丙', '丁', 'B', '1', '判定3-0', '')], _x
_x = _d120.parse('<p>▼第3試合 DEEP☆KICK-57.5kg契約 3分3R</p><p>-聡一郎(道化倶楽部)</p><p>-山本竜輝(MAX DRAGON GYM)</p><p>※1R1分54秒に山本竜輝が偶発的なローブローを被弾、当試合をノーコンテストとする</p><p>▼第2試合 -55kg契約 3分3R</p><p>○甲(A)</p><p>×乙(B)</p><p>判定3-0</p>', 'x')
_x = _x if isinstance(_x, list) else _x[1]
assert [(b['fighter1'], b['winner'], b['method'], b['round'], b['time']) for b in _x] == [('聡一郎', 'nc', '無効試合', '1', '1:54'), ('甲', '1', '判定3-0', '', '')], _x
assert _bk120.METH.match('延長R 判定3-0') and _bk120.METH.match('延長1R 判定2-1') and _bk120.METH.match('再延長 判定3-0') and not _bk120.METH.match('1Rから攻めた')
print('無効試合・延長の読み取り ok')

# 延長で決まった試合（作業B 14回目）：本戦の「判定1-0」「判定1-1」を勝ちの決まり手にしない。延長の結果と、延長の最終ラウンドを読む
import rise as _r14, knockout as _k14, deepkick as _d14
for _s, _t, _w in (('判定1-0（30-29、29-29、29-29）延長3-0（三者とも10-9）', '3分3R延長1R', ('延長判定3-0', '', '')),
                   ('判定1-0 (30-29 、29-29、29-29) 延長 TKO 1分40秒', '3分3R 延長1R', ('TKO', '4', '1:40')),
                   ('判定1-1 (28-29、29-29、29-28) EX判定2-1', '3分3R(EX1)', ('延長判定2-1', '', '')),
                   ('判定 本戦1-0 延長0-3', '', ('延長判定3-0', '', '')), ('判定 延長3-0', '', ('延長判定3-0', '', '')),
                   ('4R 判定3-0 (10-9/10-9/10-9)', '63.5kg契約 3分3R(延長1R)', ('延長判定3-0', '4', '')),
                   ('3R 判定2-1 (30-29/29-30/30-29)', '3分3R(延長1R)', ('判定2-1', '3', '')), ('5R 判定3-0', '3分5R', ('判定3-0', '5', ''))):
    assert _r14.parse_method(_s, _t) == _w, (_s, _r14.parse_method(_s, _t))
_b14 = _d14.parse('<h1>1.2 DEEP☆KICK</h1><article>2024年 1月2日（火）\n<p>▼第1試合 55kg契約 3分3R 延長1R</p><p>○甲野一郎（Aジム）</p><p>×乙山二郎（Bジム）</p><p>判定1-1（30-29、28-30、30-30）</p><p>延長2-1（10-9、10-9、9-10）</p><p>▼第2試合 60kg契約 3分3R</p><p>○丙田三郎（Cジム）</p><p>×丁川四郎（Dジム）</p><p>判定3-0（30-29、30-29、30-29）</p></article>', 'x', '20240102')[1]
assert [b['method'] for b in _b14] == ['延長判定2-1', '判定3-0'], _b14
import importlib.util as _iu
_src14 = open(os.path.join(ROOT if 'ROOT' in globals() else os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'build.py'), encoding='utf-8').read()
_ns14 = {}
exec('import re, unicodedata\n' + _src14[_src14.index('def dec_full_time'):_src14.index('def dec_kind')], _ns14)
for _t, _m, _w in (('3分3R (EX1)', '延長判定2-1', ('4', '3:00')), ('2分3R 延長1分', '延長判定3-0', ('4', '1:00')), ('3分3R(EX1)', '判定1-0', ('', '')), ('3分3R', '判定3-0', ('3', '3:00'))):
    assert _ns14['dec_full_time'](_t, _m, '1') == _w, (_t, _m, _ns14['dec_full_time'](_t, _m, '1'))
print('延長の判定 ok')

# 1分より前の KO の時間（「KO 1R36秒」「3R 0:03 ドクターストップ」）が落ちないこと（作業B 15回目）
import rise as _rise15
for _x, _w in [('KO 1R36秒', ('KO', '1', '0:36')), ('TKO 2R 41秒 ※レフェリーストップ', ('TKO', '2', '0:41')), ('3R 0:03 ドクターストップ', ('TKO（ドクターストップ）', '3', '0:03')),
               ('1R36秒 KO', ('KO', '1', '0:36')), ('KO 1R2分', ('KO', '1', '2:00')), ('KO［1R 1分35秒］左フック', ('KO（左フック）', '1', '1:35')), ('3R 判定2-1', ('判定2-1', '3', ''))]:
    assert _rise15.parse_method(_x, '3分3R') == _w, (_x, _rise15.parse_method(_x, '3分3R'))
print('1分より前の KO の時間 ok')

# 会場の書き方（venues.py、作業B 15回目）：都道府県はほかの大会に書かれているものだけ付ける。「市民体育館」やほかの県にもある名前には付けない
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import venues as _ven
_ve = [{'venue': x} for x in ('東京・後楽園ホール', '後楽園ホール', '東京都・後楽園ホール', '後楽園ホール(NIGHT TIME)', '愛知県半田市・市民体育館', '市民体育館', '大阪府・大阪府立体育会館 第2競技場',
                              '大阪府立体育会館第二競技場', '岡山県倉敷市・FIGHT CLUB', '岡山・FIGHT CLUB', 'York Hall（英国ロンドン）', '新宿フェイス', '東京・新宿FACE')]
_ven.unify(_ve, [('新宿フェイス', '新宿FACE')])
_vo = [x['venue'] for x in _ve]
assert _vo[:4] == ['東京・後楽園ホール'] * 4 and _vo[4:6] == ['愛知県半田市・市民体育館', '市民体育館'] and _vo[6] == _vo[7] and _vo[8:] == ['岡山県倉敷市・FIGHT CLUB'] * 2 + ['York Hall（英国ロンドン）'] + ['東京・新宿FACE'] * 2, _vo
_ve2 = [{'venue': '青森県八戸市・'}, {'venue': '北海道立総合体育センター北海道きたえーる武道場/'}]   # 末尾の区切りを外す（作業5 2026-12-26）
_ven.unify(_ve2)
assert [x['venue'] for x in _ve2] == ['青森県八戸市', '北海道立総合体育センター北海道きたえーる武道場'], _ve2
print('会場の書き方 ok')

# 同じ大会の中で同じ人が2つのページに分かれていた（1日に2試合以上するアマチュアの大会）のをつなぐ（gymperson.one_event）と、二重に入った試合を探す道具（dup_events.py）（作業B 14回目）
_row14 = lambda a, an, b, bn, ga, gb, r=1: [0, a, an, b, bn, 1, '判定3-0', '1', '3:00', '', 0, '', '', '', '', '', ga, gb]
_ev14 = [{'event_id': 'x1', 'date': '2016-10-09', 'promotion': 'shooto_ama'}, {'event_id': 'x2', 'date': '2017-12-03', 'promotion': 'shooto'}]
_rs14 = {'x1': [_row14('n1', '石川慎之介', 'n5', '甲', 'Zジム', ''), _row14('f1', '石川慎之介', 'n6', '乙', 'Zジム', ''), _row14('n2', '田中一郎', 'n7', '丙', 'Aジム', ''), _row14('f2', '田中一郎', 'n8', '丁', 'Bジム', '')],
         'x2': [_row14('f1', '石川慎之介', 'n9', '戊', 'Zジム', ''), _row14('f2', '田中一郎', 'n9', '戊', 'Aジム', '')]}
_o14, _l14 = gymperson.link(_ev14, _rs14, _k, _k)
assert _o14 == {('x1', 0, 1): 'f1'}, _o14   # 同じ大会で所属も同じ人だけ。同じ大会で所属が違う2人は別の人
import dup_events as _du14
_b1, _b2, _b3 = [1, 'f1', '光', 'f2', '根津瑞希', 1, 'TKO（パンチ）', '1', '1:06', '', 0, ''], [20, 'n1', '光', 'n2', '根津瑞樹', 1, 'TKO', '1', '1:06', '', 0, ''], [3, 'f1', '光', 'f9', '大山太郎', 1, '判定3-0', '3', '3:00', '', 0, '']
_x = _du14.across([['a', '2014-09-21'], ['b', '2014-09-21'], ['c', '2015-09-21']], {'a': [_b1, _b3], 'b': [_b1], 'c': [_b1]})
assert [(e[0], f[0], len(v)) for e, f, v in _x] == [('a', 'b', 1)], _x
import seiiki, go_one   # 聖域・聖域チャレンジ（宮城）の年ごとの結果のページと、剛腕（GO-ONE、大阪）の結果のページ（作業E 14回目）
_r = seiiki.build([read('seiiki_2026.txt').split('\n'), read('seiiki_2015.txt').split('\n')])
_d = {e['date']: (e, b) for e, b in _r}
assert len(_d['2026-11-29'][1]) == 22 and _d['2026-11-29'][0]['name'] == '聖域チャレンジ51' and _d['2026-11-29'][0]['venue'] == '宮城・聖域コロシアム', _d['2026-11-29'][0]
_b = [b for b in _d['2026-11-29'][1] if b['fighter1'] == '布施英汰'][0]
assert _b['winner'] == 'draw' and _b['fighter2'] == '大西塁斗', _b   # 「○布施」「判定0-0 引き分け」は王者の引き分け防衛
assert not any('佐藤快飛' in (b['fighter1'], b['fighter2']) for b in _d['2026-11-29'][1])   # 不戦勝は入れない
_b = _d['2015-03-29'][1][0]   # 「判定　○　３-０　×」の形
assert len(_d['2015-03-29'][1]) == 17 and (_b['fighter1'], _b['gym1'], _b['winner'], _b['method']) == ('青沼怜', '笹羅ジム', '1', '判定3-0'), _b
_b = [b for b in _d['2015-11-22'][1] if b['fighter1'] == '岩城悠介'][0]
assert (_b['winner'], _b['method'], _b['round'], _b['time'], _b['rule']) == ('1', 'KO', '3', '1:49', 'キック'), _b
_d, _b = go_one.parse(read('go_one_2026.txt'))
assert _d == '2026-03-29' and len(_b) == 28 and _b[0]['fighter2'] == '槙永吏紡' and _b[0]['winner'] == '2' and _b[0]['method'] == '判定2-0' and _b[6]['winner'] == 'draw' and _b[9]['method'] == 'TKO', _b[0]
import mondomuyou, okinawa_kick   # 問答無用（大阪）の結果のページ（最初の10試合ほど）と、琉球かきだみし86・全沖縄アマの表のますの分け方（作業E 14回目）
_g = mondomuyou.parse(read('mondomuyou_87.txt').split('\n'), 'x')
assert len(_g) == 1 and _g[0][0]['date'] == '2026-06-21' and _g[0][0]['name'] == '問答無用 第87回' and _g[0][0]['venue'] == '大阪・176BOX', _g[0][0]
_b = _g[0][1]
assert (_b[0]['fighter1'], _b[0]['winner'], _b[0]['method']) == ('出原吉', 'draw', '引き分け（判定1-1）') and (_b[1]['fighter2'], _b[1]['winner'], _b[1]['method'], _b[1]['round']) == ('川野優', '2', 'TKO', '2') and _b[2]['method'] == '判定2-1', _b[:3]
_b = {b['no']: b for b in okinawa_kick.rka(read('rka86.txt').split('\n'))}
assert len(_b) == 9 and (_b[9]['fighter1'], _b[9]['winner'], _b[9]['method'], _b[9]['round']) == ('KJヒロシ', '1', 'KO', '3') and _b[3]['winner'] == '2' and _b[2]['winner'] == 'draw', _b
assert okinawa_kick.split_kana('神谷 一扇 カミヤ ヒトミ') == '神谷一扇' and okinawa_kick.split_kana('石 家豪 SHIH CHIA-HAO') == '石家豪' and okinawa_kick.split_kana('MICHAEL VASQUEZ') == 'Michael Vasquez'
assert okinawa_kick.cell('野原 秀太 ノハラ シュウタ\nDROP/166/70//3戦3勝') == ('野原 秀太 ノハラ シュウタ', 'DROP')
assert okinawa_kick.verdict('×', '2-0 ○') == ('2', '判定2-0', '') and okinawa_kick.verdict('△ 1-0', '△')[0] == 'draw' and okinawa_kick.verdict('◎', '×')[1] == 'KO'
import nicemiddle, njkf_explosion   # NICE MIDDLE 81 のページと、NJKF EXPLOSION.55 の PDF の文字（作業E 14回目）
_e, _b = nicemiddle.parse(read('nicemiddle_81.txt').split('\n'), 208)
assert _e['name'] == 'NICE MIDDLE 81' and _e['date'] == '2026-11-08' and _e['venue'] == '東京・新木場ファーストリング' and len(_b) == 14, (_e, len(_b))
assert (_b[0]['fighter1'], _b[0]['gym1'], _b[0]['winner'], _b[0]['method'], _b[0]['round'], _b[0]['time']) == ('たくちゃん', 'ビクトリージム川越オヤジーズ', '1', 'KO', '1', '0:38') and _b[1]['method'] == '引き分け（判定1-0）', _b[:2]
_e, _b = njkf_explosion.parse(read('njkf_explosion_55.txt'))
assert _e['date'] == '2025-11-23' and _e['name'] == 'NJKF EXPLOSION.55' and _e['venue'] == '東京・GENスポーツパレス' and len(_b) == 77, (_e, len(_b))
assert (_b[0]['fighter1'], _b[0]['gym1'], _b[0]['fighter2'], _b[0]['winner']) == ('北上弘海', "Refre'K", '小林星空', '1') and _b[2]['fighter2'] == '松本丈' and _b[2]['winner'] == '2', _b[:3]
import rise_nova   # RISE Nova（アマチュア）の大会のページ（作業E 14回目）
assert rise_nova.links('https://rise-rc.com/rise-nova/result/feed/ https://rise-rc.com/rise-nova/result/261206-tokyo/ https://rise-rc.com/rise-nova/result/resultyear/year2024/') == ['https://rise-rc.com/rise-nova/result/261206-tokyo/']   # 新着の配信（feed）を大会と読み違えない
_l = read('rise_nova_20250914.txt').split('\n')
_e, _b = rise_nova.parse(_l[1:], _l[0])
assert _e['date'] == '2025-09-14' and _e['venue'] == '北海道・北ガスアリーナ札幌46' and len(_b) == 46, (_e, len(_b))
assert (_b[0]['fighter1'], _b[0]['gym1'], _b[0]['fighter2'], _b[0]['winner'], _b[0]['method']) == ('秋田桜輝', 'S-ROUND', '池田壮摩', '1', 'KO') and (_b[1]['winner'], _b[1]['method']) == ('2', 'ポイント判定7-4') and _b[2]['winner'] == 'draw', _b[:3]
# 「第39.5試合」（当日に足された試合）と、KAMINARIMON（RISE Nova の前の名前）・ギーラームエ・アマチュアREBELS の昔の書き方（作業A 126回目）
_q = rise_nova.parse(['2022年10月9日 東京・大森ゴールドジム大会', '▼第39試合 Cクラス -60㎏', '○甲山 太郎（Aジム）', '【判定 3-0】', '×乙川 次郎（Bジム）', '▼第39.5試合 Bクラス -60㎏', '×丙田 三郎（Cジム）', '【1R TKO】', '○丁野 四郎（Dジム）', '▼第40試合 Bクラス -60㎏', '△甲山 太郎（Aジム）', '【判定 1-0】', '△丁野 四郎（Dジム）'], 'x/y20221009/')[1]
assert [(x['match_no'], x['winner'], x['method']) for x in _q] == [('39', '1', '判定3-0'), ('5039', '2', 'TKO'), ('40', 'draw', '引き分け（判定1-0）')], _q
import jgrow_blog as _jg   # noqa: E402
_r, _b = _jg.parse([_jg.norm(x) for x in ['第1試合 Bリーグ 1分30秒2R フェザー級', '○長倉 秀和［JTクラブ］ VS ×※神谷 寛貴［ジャンジラ］', '判定3-0', '第2試合 女子Bリーグ 1分2R -46kg級', '◯所 仁翔［Refre'+"'k］ VS ×野﨑 大珠[MONSTAR GYM]", '判定1-1、延長3-0',
                 '第3試合 男子Cリーグ 1分×2R フェザー級', '×伊藤 誠二 [ブレイブ大門]', '○中塚 巧 [サバーイ町田]', '1RTKO 0\'15"', '◆男子Bリーグ', '第4試合 ‐67㎏ TKO', '×福田 昂平［空手部］ VS 玉井 光邦［アカデミア］〇', '第5試合 Aリーグ 2分2R', '※中止']])
assert [(x['winner'], x['method'], x['round'], x['time'], x['title']) for x in _r] == [('1', '判定3-0', '2', '1:30', 'Bリーグ フェザー級'), ('1', '延長判定3-0', '', '', '女子Bリーグ -46kg級'), ('2', 'TKO', '1', '0:15', '男子Cリーグ フェザー級'), ('2', 'TKO', '', '', '男子Bリーグ -67kg')] and len(_b) == 1, (_r, _b)
import kaminarimon as _km, killamuay as _kl, rebels_ama as _ra   # noqa: E402
assert [_km.full_time(*_x) for _x in (('2015-06-07', 'アマチュア トライアルBクラス -60kg', '判定3-0'), ('2015-06-07', 'アマチュア 女子Cクラス +57kg', 'ポイント判定8-7'), ('2012-07-08', 'アマチュア Cクラス -60kg', 'ポイント判定9-2'),
        ('2012-07-08', 'アマチュア Cクラス 重量級', 'KO'), ('2018-02-25', 'アマチュア Bクラス -60kg', '判定3-0'), ('2019-02-24', 'アマチュア Bクラス女子 -50kg', '判定3-0'), ('2014-04-20', 'アマチュア Aクラストーナメント -65kg 2回戦', '判定3-0'), ('2014-04-20', 'アマチュア Bクラス -65kg', 'TKO'))] == [
        ('1', '3:00'), ('1', '3:00'), ('1', ''), ('1', ''), ('', ''), ('2', '1:30'), ('', ''), ('', '')]
assert [_km.full_time(*_x) for _x in (('2019-08-04', 'アマチュア JAPAN CUP選抜 -60kg 決勝戦', '判定2-0'), ('2019-08-04', 'アマチュア JAPAN CUP選抜 -70kg 決勝戦', '延長判定2-1'),
        ('2019-08-04', 'アマチュア JAPAN CUP選抜 -60kg 一回戦1', 'KO'), ('2019-02-24', 'アマチュア ジュニアCクラストーナメント -35kg 準決勝2', 'ポイント判定3-2'))] == [('2', '2:00'), ('', ''), ('1', ''), ('1', '1:30')]
_e, _q = _km.parse(['≪試合結果≫2009.4.26(sun) ゴールドジムサウス東京アネックス', '▼第1試合 中学生Bクラス -46kg', '× 甲山一磨（AGYM） 【判定 0-3】 乙川翔吾（総合格闘技道場B） ○', '▼Cクラス -60㎏', '○丙田 剛（C）※', 'P 4-2', '×丁野 宏（D）', 'RISE Nova TOP'], 'x/')
assert _e['date'] == '2009-04-26' and [(x['fighter1'], x['winner'], x['method']) for x in _q] == [('甲山一磨', '2', '判定3-0'), ('丙田剛', '1', 'ポイント判定4-2')], (_e, _q)
_e, _q = _kl.parse(['ギーラームエ 7', '2022年11月20日（日）ゴールドジムサウス東京アネックス', '第1試合 25kg契約 Bクラス', '甲山 元暉（YKジム） VS 乙川 愛唯（TSK Japan）○', '1RKO', '第2試合 -24kg 1回戦', '○丙田 大空（Cジム）', '丁野 知樹（Dジム）', '3-0'], 'x')
assert _e['name'] == 'ギーラームエ 7' and [(x['fighter1'], x['winner'], x['method'], x['round']) for x in _q] == [('甲山元暉', '2', 'KO', '1'), ('丙田大空', '1', '判定3-0', '')], (_e, _q)
assert _ra.result('判定0-0 延長0-3', '2') == ('2', '延長判定3-0', '', '') and _ra.result("KO 2R 1'16", '1') == ('1', 'KO', '2', '1:16') and _ra.result('判定1-0 延長0-0', 'draw')[1] == '引き分け（延長判定0-0）'
import saenchai_ama as _sa0   # noqa: E402
assert _sa0.bout(['甲山拓(AGYM) VS 乙川也(BGYM)', '反則負け ○'])[2:] == ('2', '反則') and _sa0.bout(['甲山拓(AGYM) VS 乙川也(BGYM)', '○ 判定 ×'])[2:] == ('1', '判定')
assert rise_nova.fighter('○大家 晴人 おおや はると KKC越谷 ※') == ('○', '大家晴人', 'KKC越谷') and rise_nova.fighter('×廣瀬龍臣　TSK japan　※') == ('×', '廣瀬龍臣', 'TSK japan')
import nmf_brave   # 東北格闘技連合会 BRAVE-57 の PDF（左右に分けて読んだ文字）と、BRAVE-28 のブログの本文（作業E 14回目）
_b = nmf_brave.parse_pdf(read('nmf_brave_57.txt').split('\f==\n'), '57')
assert len(_b) == 38 and (_b[0]['fighter1'], _b[0]['gym1'], _b[0]['fighter2'], _b[0]['gym2'], _b[0]['winner'], _b[0]['method']) == ('佐藤麻衣', 'スタートゲート24ジム', '古舘梓', '仙台青葉ジム岩手', '1', '判定3-0'), (len(_b), _b[0])
assert [(r['method'], r['round'], r['rule']) for r in _b if r['match_no'] == '25'] == [('一本（三角締め）', '2', 'グラップリング')], _b[24]
_b = nmf_brave.parse_text(read('nmf_brave_28.txt').split('\n'), '28')
assert len(_b) == 24 and (_b[2]['fighter2'], _b[2]['gym2'], _b[2]['winner'], _b[2]['method'], _b[2]['round']) == ('今野憂麻', '笹羅ジム', '2', 'KO', '1') and _b[6]['winner'] == 'draw', _b[2]
print('同じ大会の同じ人・二重の試合 ok')
# パラエストラのブログの「試合結果/MMA」の記事（fetchers/paraestra_mma.py。作業A 121回目）
import paraestra_mma as _pm
_L = """［大会名］第16回MMA西日本アマチュア大会
［日時］2026年3月15日（日）
［会場］大阪府大阪市 / 西成区民センター
【第9試合】男子ハイクラス 77.1kg 以下
\x08○郄松　大空（パラエストラ天満）
判定 3-0
×堀田 大智（M3A FIT）
【第20試合】男子スタンダード 61.2 kg以下
×久保 幸稔（パンクラス大阪）
判定 0-3 ○茅野 一真（大阪/パラエストラ天満）
【第21試合】アマ修斗/ライト級 3分2R
△山田 太郎（A）
ドロー 1-1
△田中 次郎（B）
【第22試合】アマ修斗/ライト級 3分2R
○山田 太郎（A）
S　1R 1'05"
×田中 次郎（B）
※スリーパーホールド
【第23試合】アマ修斗/ライト級 3分2R
○山田 太郎（A）
不戦
×田中 次郎（B）
※田中選手の負傷棄権""".split('\n')
_n, _d, _v, _b = next(_pm.arts(_L, '2026-03-16', '［結果］3/15 MMA西日本アマチュア大会、試合結果。'))
assert (_n, _d, len(_b)) == ('第16回MMA西日本アマチュア大会', '2026-03-15', 5), (_n, _d, _b)
assert _b[0][:5] == ('9', '男子ハイクラス 77.1kg 以下', ('髙松大空', 'パラエストラ天満'), ('堀田大智', 'M3A FIT'), '1') and _b[1][3] == ('茅野一真', 'パラエストラ天満') and _b[1][4] == '2', _b
assert [_pm.method(x[5], x[6], x[4]) for x in _b] == [('判定3-0', '', ''), ('判定3-0', '', ''), ('引き分け（判定1-1）', '', ''), ('一本（スリーパーホールド）', '1', '1:05'), None], _b
assert _pm.method("TKO　1R 2'52\"", ['※レフェリーストップ（跳び膝蹴り）'], '1') == ('TKO（跳び膝蹴り）', '1', '2:52') and _pm.method('P 2-10 / A 0-0', [], '2')[0] == 'ポイント10-2・アドバンテージ0-0'
print('パラエストラのブログの MMA の記事 ok')
# 柔術：決勝の勝ち負けと優勝・準優勝の突き合わせ、途中で切れた所属（bjjsame.finals・full_gyms。作業H 2026-12-16 7回目）
import bjjsame as _bjs
from divja import div_ja as _divja7
assert _bjs.romaji('クレイグ・ハッチソン') == 'kureigu・hacchison' and _bjs.alike('ケヴィン・キムラ', 'Keviim Kimuura') > 0.9 and _bjs.alike('Takiguchi Akira', 'Takiguchi Haruki') == 0 and _bjs.alike('山田太郎', 'Taro Yamada') == 0
_row = lambda i, a, an, b, bn, w, ga, gb, lab='決勝': [i, a, an, b, bn, w, '', '', '', 'アダルト茶帯 フェザー級', 0, '柔術', '', '', '', lab, ga, gb]
_bo = {'e1': [_row(1, 'n1', 'ホブソン・タンノ', 'n2', '三浦傑', 1, 'INFIGHT JAPAN', 'GSB')]}
_po = {'e1': [['アダルト茶帯 フェザー級', '1', 'Robson Tanno', 'INFIGHT JAPAN', '', 'n3'], ['アダルト茶帯 フェザー級', '2', '三浦傑', 'ボンサイ柔術', '', 'n4']]}
_pf = {'n3': [['2016-01-01', 'e1', 'アダルト茶帯 フェザー級', '1', 'INFIGHT JAPAN']], 'n4': [['2016-01-01', 'e1', 'アダルト茶帯 フェザー級', '2', 'ボンサイ柔術']]}
_nm = {'n1': 'ホブソン・タンノ', 'n2': '三浦傑', 'n3': 'Robson Tanno', 'n4': '三浦傑'}
_same, _out = _bjs.finals(_bo, _po, _pf, _nm, str.lower, {'e1': '2016-01-01'})
assert _same == {('e1', 0, 3): 'n4'} and _out == {'n3': 'n1'}, (_same, _out)
_at, _best = _bjs.full_gyms({'e1': [_row(1, 'n3', 'A', 'n9', 'B', 1, 'Infight Jap..', 'Infight Jap..')]}, _po, {'e1': '2016-01-01'}, lambda x: x, str.lower)
assert _at == {('e1', 0, 16): 'INFIGHT JAPAN', ('e1', 0, 17): 'INFIGHT JAPAN'}, _at
assert _divja7('グラップリング プレビギナーウェルター級') == 'グラップリングプレビギナー ウェルター級'   # ビギナーの部とまざっていた
_bo2 = {'e1': [_row(1, 'n3', 'A', 'n4', 'B', 1, '', ''), _row(2, 'n3', 'A', 'n4', 'B', 1, '', '')]}
_bo2['e1'][0][9], _bo2['e1'][1][9] = '茶帯 フェザー級', '紫帯 フェザー級'
assert _bjs.divisions(_bo2, _po, {'e1': '2016-01-01'}) == {('e1', 0): 'アダルト茶帯 フェザー級'}   # 帯の違う区分にはそろえない
# 同じ読みのローマ字・同じジムの小さいページは日本語名のページへ。ジムが違う・帯が合わないときはつながない（作業H 2026-12-16 7回目）
_rp = {'e1': [['アダルト青帯 フェザー級', 1, 'Miura Kentaro', 'X', '', 'n1'], ['アダルト青帯 ライト級', 1, 'Oono Ryuji', 'X', '', 'n4']],
       'e2': [['アダルト青帯 フェザー級', 1, 'Kentarou Miura', 'X', '', 'n2'], ['アダルト青帯 ライト級', 1, 'Ryuji Ono', 'Y', '', 'n3']]}
_rn = {'n1': '三浦健太郎', 'n2': 'Kentarou Miura', 'n3': 'Ryuji Ono', 'n4': '大野龍二'}
assert _bjs.by_reading({}, _rp, {}, _rn, str.lower, {'e1': '2016-01-01', 'e2': '2016-05-01'}) == {'n2': 'n1'}
assert _bjs.by_reading({}, _rp, {}, _rn, str.lower, {'e1': '2016-01-01', 'e2': '2016-05-01'}, {'n2'}) == {}
# 同じ名前・同じ所属で、試合のページ（f…）と入賞のページ（n…）に分かれている人は1つに。分けた名前・所属の違う人・帯の下がる人はそのまま（作業H 2026-12-16 9回目）
_bo3 = {'e2': [['', 'f1', '甲山太郎', 'f2', '乙川次郎', 1, '', '', '', 'フライ級', 0, '', '', '', '', '', 'X道場', 'Y道場']]}
_pf3 = {'n1': [['2016-01-01', 'e1', 'アダルト青帯 フェザー級', '1', 'X道場']], 'n2': [['2016-01-01', 'e1', 'アダルト青帯 ライト級', '1', 'Z道場']]}
_nm3 = {'f1': '甲山 太郎', 'n1': '甲山太郎', 'f2': '乙川次郎', 'n2': '乙川次郎'}
_dt3 = {'e1': '2016-01-01', 'e2': '2017-01-01'}
assert _bjs.finals(_bo3, {}, _pf3, _nm3, str.lower, _dt3)[1] == {'n1': 'f1'}
assert _bjs.finals(_bo3, {}, _pf3, _nm3, str.lower, _dt3, splitnames=['甲山太郎'])[1] == {}
print('柔術の決勝と入賞者の突き合わせ・切れた所属 ok')
# アマチュアのキックの公式の結果2（ama_kick.yml。作業E 15回目）：SMASHERS・FIRSTMATCH・KNOCK OUT アマチュア・KPKB アマチュアの記事の書き方の見本
import smashers as _sm, firstmatch as _fm, knockout_ama as _ka, kpkb_ama as _kp
_e, _b = _sm.parse(['2099/11/01（日）第270回JAKF定期戦SMASHERS　東京・大森大会　試合結果', '開催日時：2099年11月1日（日）', '会場：ゴールドジムサウス東京ANNEX',
                    '第1試合　Kクラス　25㎏級　P.Kﾙｰﾙ　1RKO　0\'39"', '◎甲山 太郎（橋本道場/113cm/小2） ※1', '✕乙川 次郎（Refre\'K/112cm/小2）', '第2試合 Kクラス 28㎏級 2R判定0-1', '△丙田 三郎（AXGYM）', '△丁野 四郎（TORNADO）',
                    '第3試合 Kクラス 30㎏級', '中止', '« BACK'], 's1', 'u')[0]
assert (_e['date'], _e['name'], _e['venue'], len(_b)) == ('2099-11-01', '第270回 SMASHERS 東京・大森大会', '東京・ゴールドジムサウス東京アネックス', 2), (_e, _b)
assert [_b[0][k] for k in ('fighter1', 'gym1', 'fighter2', 'gym2', 'winner', 'method', 'round', 'time')] == ['甲山太郎', '橋本道場', '乙川次郎', "Refre'K", '1', 'KO', '1', '0:39'] and _b[1]['winner'] == 'draw', _b
assert _sm.who('×田畑華依哉\xa0マイウェイジム') == ('×', '田畑華依哉', 'マイウェイジム') and _sm.side("Refre'K　二見　竜丞◎", True) == ('◎', '二見竜丞', "Refre'K")
_e, _b = _fm.fm(['大会ページに戻るFIRSTMATCH & THEFIGHTDAYジム大会', '2026年9月6日（日） / パラエストラ東大阪', '第1試合FIRSTMATCH', 'イエロー', '甲山 太郎', 'JOE GYM', 'VS62kg契約', 'グリーン', '大輝', '勝者: 大輝 — 判定'], 'x')[0]
assert (_e['date'], _e['venue'], _b[0]['fighter2'], _b[0]['gym2'], _b[0]['winner'], _b[0]['title']) == ('2026-09-06', '大阪・パラエストラ東大阪', '大輝', '', '2', 'アマチュア FIRSTMATCH 62kg'), (_e, _b)
assert _ka.method('KO 1R 0\'37"') == ('KO', '1', '0:37') and _ka.method('延長判定2-1')[0] == '延長判定2-1' and _ka.fighter('○ 甲山 太郎/橋本道場') == ('W', '甲山太郎', '橋本道場')
assert _kp.who('○　※岡本　空来オカモト　ソラ') == ('W', '岡本空来') and _kp.who('×ミコト ミコト') == ('L', 'ミコト')
_b = _kp.bout(5, '小学生 -25kg Bクラス 90秒x1R 12oz', ('L', '甲山太郎'), '(Reaf)', ('W', '乙川次郎'), 'MSKC', '(判定:0-3)', 'x')
assert (_b['winner'], _b['method'], _b['title']) == ('2', '判定3-0', 'アマチュア 小学生 -25kg Bクラス'), _b
assert _kp.bout(5, '', ('W', '甲山太郎'), '', ('L', '乙川次郎'), '', '判定:0-3', 'x')['winner'] == ''   # 印と点が逆なら勝者を空にする
print('アマチュアのキックの公式の結果2 ok')
# 学生キック・スック・ワンキントーンのアマチュア（ama_kick.yml。作業E 16回目）
import gakusei_kick as _gk, suk_ama as _su   # noqa: E402
_P = lambda i, d, t, c: {'id': i, 'date': d, 'title': {'rendered': t}, 'link': 'u', 'content': {'rendered': '<br>'.join(c)}}
_e, _b = _gk.parse(_P(1, '2099-05-30T00:00:00', '第86回大会/チャンピオン決定戦', ['2099年11月14日（土）', '後楽園ホール', '＜第1試合＞　フライ級', '○甲山 太郎（國學院大学２年）　vs　乙川次郎（拓殖3年）●', '判定２－0（20－19、20-19、20-20）',
                    '＜第2試合＞　ミドル級', '△丙田三郎(東海2年)ー丁野四郎(明治4年)△', '引き分け1-0(30-30、30-29、30-30)', '※優勢判定により丙田が決勝進出', '＜第3試合＞ ライト級', '○戊(創価)　vs　己(東洋)●', '不戦勝',
                    '第4試合 ライト級', '〇庚野五郎（日本1年）', 'X辛川六郎 (専修2年)', '1R 2’36” KO（レフェリーストップ）', '第5試合 ライト級U-2ルール 3分2R', '☆壬（中央大学4年） vs 癸（日本大学1年）']))
assert (_e['date'], _e['name'], _e['venue'], len(_b)) == ('2099-11-14', '第86回全日本学生キックボクシング選手権大会・2099年度チャンピオン決定戦', '東京・後楽園ホール', 3), (_e, _b)
assert [_b[0][k] for k in ('fighter1', 'gym1', 'gym2', 'winner', 'method', 'round')] == ['甲山太郎', '國學院大學', '拓殖大学', '1', '判定2-0', '2'] and (_b[1]['winner'], _b[1]['method'], _b[1]['round']) == ('draw', '引き分け（判定1-0）', '3'), _b
assert [_b[2][k] for k in ('fighter2', 'winner', 'method', 'round', 'time')] == ['辛川六郎', '1', 'KO', '1', '2:36'], _b
_G = {_su.key(g): g for g in ('市原ジム', 'ノーナクシン東京', 'D-BLAZE', '3RD Place', 'HIDE GYM')}
_e, _b = _su.parse(_P(2, '2099-05-26T00:00:00', '【試合結果】5月23日（日）スックワンキントーンアマチュア大会', ['1 松本大地ﾀﾞｲﾁ 市原ジム VS 島村和宏 ﾉｰﾅｸｼﾝ東京 3-0赤', '2 川本ｴｽﾃﾙ HIDE GYM VS 赤坂辰斗ﾄｷﾄ 3RD Place B 26kg 青2RKO',
                    '3武内太陽ﾀｲﾖｳD-BLAZEVS奥田瑛太3RDPlaceA 57kg赤3ｰ0', '4 中止', '5 甲 市原ジム VS 乙 HIDE GYM 青　不戦勝', '1 ｼﾞｬｯｸ･ｼﾞｮﾝｿﾝ HIDE GYM VS 丁野四郎 市原ジム ﾄﾞﾛｰ']), _G)
assert (_e['date'], [(x['match_no'], x['fighter1'], x['gym1'], x['fighter2'], x['gym2'], x['title'], x['winner'], x['method'], x['round']) for x in _b]) == ('2099-05-23', [
    ('1', '松本大地', '市原ジム', '島村和宏', 'ノーナクシン東京', '', '1', '判定3-0', ''), ('2', '川本エステル', 'HIDE GYM', '赤坂辰斗', '3RD Place', 'B 26kg', '2', 'KO', '2'),
    ('3', '武内太陽', 'D-BLAZE', '奥田瑛太', '3RD Place', 'A 57kg', '1', '判定3-0', '2'), ('201', 'ジャック・ジョンソン', 'HIDE GYM', '丁野四郎', '市原ジム', '', 'draw', '引き分け', '')]), _b
print('学生キック・スック・ワンキントーンのアマチュア ok')

# MuayThaiOpen のアマチュア・オヤジキック（ama_kick.yml。作業E 16回目）
import saenchai_ama as _sa, oyazikick as _oy   # noqa: E402
_t = _sa.text('<p>MuayThaiOpen９９　２０９９年５月２４日（日）GENスポーツパレス</p><p>少年Bクラス</p><p>２５Kg</p><p>第１試合　甲山太郎（TSKJapan）　VS　乙川　次郎（HIDEGYM)<br>　〇　×</p><p>第２試合　丙（尚武会） VS 丁（HEAT)<br>× TKO 〇</p>'
              '<p>一般Cクラス</p><p>第３試合<br>ミドル級<br>戊野（フリー） VS 己（STS）<br>ドロー</p><p>第４試合　庚（STS） VS 辛（STS）<br>勝敗なし</p><p>タイトルマッチ</p><p>LPNJ３０Kg</p><p>第５試合　壬（STS） VS 癸（KNOCK OUTクロスポイント大泉）<br>×　〇</p>')
(_e, _b), = _sa.parse(_t)
assert (_e['date'], _e['name'], _e['venue']) == ('2099-05-24', 'MuayThaiOpen99 アマチュア大会', '東京・GENスポーツパレス'), _e
assert [(x['match_no'], x['title'], x['fighter1'], x['gym1'], x['fighter2'], x['gym2'], x['winner'], x['method']) for x in _b] == [
    ('1', '少年Bクラス 25kg', '甲山太郎', 'TSK JAPAN', '乙川次郎', 'HIDE GYM', '1', ''), ('2', '少年Bクラス 25kg', '丙', '尚武会', '丁', 'HEAT', '2', 'TKO'), ('3', '一般Cクラス ミドル級', '戊野', 'フリー', '己', 'STS', 'draw', '引き分け'),
    ('5', 'タイトルマッチ ルンピニージャパン 30kg', '壬', 'STS', '癸', 'KNOCK OUTクロスポイント大泉', '2', '')], _b
_m = '<div class="mbm"><div class="number">%s<span class="tar">%s</span></div><div class="flex tac"><div><p>%s<br><small>%s</small></p><p class="%s">%s</p></div><div><p><strong>%s</strong><br><small>%s</small></p><p class="%s"><small>%s</small></p></div></div></div>'
_b = _oy.bouts(_m % ('第1試合', 'オヤジライト級（65kg以下）', '<small>地獄の拳</small>甲山　太郎②', 'Aジム', 'lose', '×', '「必殺」乙川', 'Bジム', 'win', '◎<br>2RKO') + _m % ('第2試合', 'オナゴ', '丙', 'A', 'win', '◯ 3-0判定勝利', '丁', 'B', 'lose', '×')
               + _m % ('第3試合', '', '戊', 'A', 'draw', '△', '己', 'B', 'draw', '△') + _m % ('第4試合', '', '庚', 'A', 'win', '◯不戦勝', '辛', 'B', 'lose', '×'), 'x')
assert [(x['match_no'], x['title'], x['fighter1'], x['gym1'], x['fighter2'], x['winner'], x['method'], x['round']) for x in _b] == [
    ('1', 'オヤジライト級(65kg以下)', '甲山太郎', 'Aジム', '乙川', '2', 'KO', '2'), ('2', 'オナゴ', '丙', 'A', '丁', '1', '判定3-0', ''), ('3', '', '戊', 'A', '己', 'draw', '引き分け', '')], _b
assert _oy.when('<p>マーシャルワールドpresents</p>第18回オヤジ・オナゴキック 関東大会(大森ゴールドジム) 2099年11月8日（日）') == ('2099-11-08', '東京・ゴールドジムサウス東京アネックス')
print('MuayThaiOpen アマチュア・オヤジキック ok')

# BRIDGE（名古屋）（ama_kick.yml。作業E 16回目）
import bridge_getover as _br   # noqa: E402
_A = _br.articles(['2099年12月03日\nBRIDGE one match challenge EX-99 対戦カード ⟨http://bridge.getover.jp/article/1.html⟩\n"2099.12.6(SUN)\n1\tst.\tジュニア　Bクラス　22.0kg契約\n甲山　太郎\t9歳\tK-style\t1分30秒2R\t乙川　次郎\t9歳\tGETOVER\nposted by bridge at 12:00\n'
                   '2099年12月08日\nBRIDGE one match challenge EX-99結果　MVP ⟨http://bridge.getover.jp/article/2.html⟩\n1\tst.\tジュニア　Bクラス　22.0kg契約\n×甲山　太郎①\t9歳\tK-style\t1分30秒2R\t乙川　次郎\t9歳\tGETOVER○\nコウヤマ　タロウ\n'
                   '2\tnd.\t一般Aクラス　ヘビー級\n1RTKO◎丙田　三郎\t20歳\tTEIKOKU GYM\t2分2R\t丁野　四郎　　　16歳　　西田☆キックボクシングジム×\n3rd.Bクラスライト級\t\t△戊（west-o）　ドロー　己（ＧＳＢ)△\n4th. 女子\n庚　花\t20歳\tGETOVER\t1分30秒2R\t辛　月\t20歳\tGETOVER\n'
                   '5th. 一般\n○壬野　五郎 GET OVER 判定 癸川　六郎 中島道場×\nposted by bridge at 12:00\n'])
(_e, _b, _x), = _br.build(_A)
assert (_e['sb_id'], _e['date'], _e['name']) == ('2', '2099-12-06', 'BRIDGE one match challenge EX-99') and not _x, (_e, _x)
assert [(x['match_no'], x['title'], x['fighter1'], x['gym1'], x['fighter2'], x['gym2'], x['winner'], x['method'], x['round']) for x in _b] == [
    ('1', 'ジュニア Bクラス 22.0kg契約', '甲山太郎', 'K-style', '乙川次郎', 'GET OVER', '2', '', ''), ('2', '一般Aクラス ヘビー級', '丙田三郎', 'TEIKOKU GYM', '丁野四郎', '西田☆キックボクシングジム', '1', 'TKO', '1'),
    ('3', 'Bクラスライト級', '戊', 'west-o', '己', 'GSB', 'draw', '引き分け', ''), ('5', '一般', '壬野五郎', 'GET OVER', '癸川六郎', '中島道場', '1', '判定', '')], _b
print('BRIDGE ok')

# ファイターズスピリッツの大会レポート（ama_kick.yml。作業E 16回目）
import k1_ama as _k1a   # noqa: E402  K-1アマチュア（作業E 17回目）
_ls = [x for x in read('k1_ama_30.txt').split('\n') if x]
_m, (_b, _bad) = _k1a.meta(_ls, '30'), _k1a.parse_text(_ls)
assert _m[:3] == ('第19回K-1アマチュア～全日本大会予選トーナメント(キッズ・ジュニア)&交流大会～', '2017-10-22', '東京・GENスポーツパレス') and len(_b) >= 19 and not _bad, (_m, len(_b), _bad)
assert _k1a.method('0-3', '2') == '判定3-0' and _k1a.method('P1-0', '1') == 'ポイント判定1-0' and _k1a.method('不戦勝', '1') is None and _k1a.method('2-2', 'draw') == '引き分け（ポイント判定2-2）'
assert _k1a.DASH.match('×香村一吹－○斎須清春')
try:
    import pdfplumber   # noqa: F401  PDF を読む道具が無い所（ふだんの公開のテスト）では飛ばす
except ImportError:
    pdfplumber = None
if pdfplumber:
    _b, _bad = _k1a.parse_pdf(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'k1_ama_165_4.pdf'), 'rb').read())
    assert [(x['fighter1'], x['gym1'], x['fighter2'], x['winner'], x['method']) for x in _b][:2] == [('佐藤有希', 'テツジム', '松尾千歳', '1', 'KO'), ('本郷浩司', 'K-1ジム五反田', '韋奕明', '1', '判定2-1')] and not _bad, (_b, _bad)
    _b, _bad = _k1a.parse_pdf(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'k1_ama_120_8.pdf'), 'rb').read())
    assert [(x['title'][-2:], x['fighter1'], x['fighter2'], x['winner']) for x in _b] == [('決勝', '陰山徠也', '西脇櫂', '2'), ('決勝', '石原蓮琉弥', '西脇櫂', '1')], _b
assert _k1a.full_time('2024-05-05', 'チャレンジ（一般） Cクラス -60kg ワンマッチ', 'ポイント判定3-1') == ('2', '1:00')
assert _k1a.full_time('2024-05-05', 'キッズ（小学生） Bクラス5～6年生 軽量級 ワンマッチ', '引き分け（判定1-1）') == ('2', '1:30')
assert _k1a.full_time('2024-05-05', 'チャレンジ（一般） Aクラス-60kg トーナメント 決勝', '判定3-0') == ('', '')
assert _k1a.full_time('2024-05-05', 'THE MASTERS Cクラス -60kg ワンマッチ', '判定3-0') == ('', '')
assert _k1a.full_time('2022-05-05', 'チャレンジ（一般） Cクラス -60kg ワンマッチ', '判定3-0') == ('2', '1:00')
assert _k1a.full_time('2017-05-05', 'チャレンジ（一般） Cクラス -60kg ワンマッチ', '判定3-0') == ('', '')
assert [_k1a.full_time(*_x) for _x in (('2021-12-11', 'チャレンジ（一般） Cクラス -60kg ワンマッチ', 'ポイント判定4-3'), ('2018-02-25', 'Cクラス マスターズ女子 -60kg ワンマッチ', 'KO'), ('2021-09-12', 'ジュニア（中学生） Cクラス 2年生 -50kg ワンマッチ', '判定3-0'), ('2018-04-08', 'Cクラス 小学生1-2年生軽量級 ワンマッチ', '判定3-0'), ('2020-03-15', 'チャレンジ（一般） Aクラス トーナメント -60kg 準決勝', '判定3-0'), ('2020-03-15', 'チャレンジ（一般） Aクラス トーナメント -60kg 決勝', '判定3-0'), ('2020-03-15', 'チャレンジ（一般） Aクラス トーナメント -60kg 決勝', '延長判定3-0'), ('2019-09-08', 'チャレンジBクラス -60kg トーナメント 決勝', '判定3-0'))] == [('1', '3:00'), ('1', ''), ('1', '2:00'), ('2', '1:00'), ('1', '2:00'), ('1', '3:00'), ('', ''), ('', '')]
assert _k1a.full_time('2024-05-05', 'チャレンジ（一般） Cクラス -60kg ワンマッチ', 'ポイント先取（5ポイント）') == ('', '')
assert _k1a.full_time('2024-05-05', 'チャレンジ（一般） Cクラス -60kg ワンマッチ', 'ポイント判定5-1') == ('', '')
assert _k1a.full_time('2024-05-05', 'キッズ（小学生） Bクラス 軽量級 ワンマッチ', '判定3-0') == ('', '')
assert _k1a.full_time('2026-07-05', 'キッズ（小学生） Bクラス 軽量級 ワンマッチ', '判定3-0') == ('2', '1:30')
print('k1_ama ok')
import jmmaf as _jm   # noqa: E402  アマチュアパンクラスの PDF（作業E 17回目）
assert _jm.method('2R0:26 TKO') == ('TKO', '2', '0:26') and _jm.method('2R UD') == ('判定3-0', '2', '') and _jm.method('0:46 RNC') == ('一本（リアネイキッドチョーク）', '', '0:46') and _jm.method('WO') is None
_b, _bad = _jm.onematch([(0, 0, 1 * 20, 'YouthCルール'), (300, 0, 20, '3分1R'), (0, 0, 40, '44kg'), (0, 0, 60, '河合晴太（禅道会横浜）1:22アームバー◯栗田渉結（R-BLOOD）'), (0, 0, 80, '福原陽万（THE BLACKBELT JAPAN）◯判定3-0吳宗修（Koculture）')], {})
assert [(x['fighter1'], x['fighter2'], x['gym2'], x['winner'], x['method'], x['round'], x['time']) for x in _b] == [('河合晴太', '栗田渉結', 'R-BLOOD', '2', '一本（アームバー）', '1', '1:22'), ('福原陽万', '吳宗修', 'Koculture', '1', '判定3-0', '1', '')] and not _bad, (_b, _bad)
print('jmmaf ok')
import fighters_spirits as _fs   # noqa: E402
_d, _v, _b, _x = _fs.parse('\n'.join(['■日時：2099年3月3日（日）', '■会場：ソフィア・堺', '■住所：大阪府堺市中区深井清水町1426', 'メインイベント1 AJKN日本ウェルター級（-67.5kg）3分3R 延長1R', '×狂介（M-BLOW／初代Ｗclutchウェルター級王者）', '〇ヤコブ・フォン・ゼンガー（Brazilian Thai Chile）', '1R TKO（レフェリーストップ）', '1ラウンド狂介は圧を掛ける。',
                                   '第2試合 AJKNヘビー級王座決定戦 3分3R 延長1R', '×甲山つよし（COMRADE）', '〇乙川 豊（BOSS GYM）', '判定0-1（28-29、29-29、29-29）、延長0-3（7-10、7-10、7-10）', '第1試合 -55kg', '△丙（A）', '△丁(B)', '判定1-1', 'オープニング', '-戊（A）', '-己（B）', '※エキシビションマッチにより勝敗なし。']), '', '')
assert (_d, _v) == ('2099-03-03', '大阪・ソフィア・堺') and [(x['title'], x['fighter1'], x['gym1'], x['fighter2'], x['winner'], x['method'], x['round']) for x in _b] == [
    ('-55kg', '丙', 'A', '丁', 'draw', '引き分け（判定1-1）', ''), ('AJKNヘビー級王座決定戦', '甲山つよし', 'COMRADE', '乙川豊', '2', '延長判定3-0', ''), ('メインイベント1 AJKN日本ウェルター級(-67.5kg)', '狂介', 'M-BLOW', 'ヤコブ・フォン・ゼンガー', '2', 'TKO', '1')], _b
assert _fs.evname('2024年5月26日株式会社神聖運輸presents AJKN 2024 SERIES AJKN.7レポート') == 'AJKN.7'
print('ファイターズスピリッツ ok')

# 決まり手の欄に残ったラウンド・時間・かっこ書き（作業A 122回目）
for _m, _w in (('3R3分00秒 判定3-0 Ref:梅木 J:小池29-26, 金子30-29', '判定3-0'), ('3Ｒ判定3-0', '判定3-0'), ('1R 2分12秒', ''), ('（不戦勝）', '不戦勝'),
               ('（ドクターストップによる不戦勝）', '不戦勝（ドクターストップ）'), ('ローブローによる反則', '反則（ローブロー）'), ('47秒 KO', 'KO'), ('3R終了（勝敗無し）', '勝敗なし'),
               ('判定3-0', '判定3-0'), ('一本（腕ひしぎ十字固め）', '一本（腕ひしぎ十字固め）')):
    assert _methods.tidy(_m) == _w, (_m, _methods.tidy(_m), _w)
# 大会の出典の住所のあとに、調べたときのメモ（「（会場の書き方。118回目）」など）が付いたままだと、サイトのリンクが切れる（約110大会。122回目）。_site が無いときは見ない
_ev122 = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '_site', 'data', 'events.json')
if os.path.exists(_ev122):
    _E122 = _json.load(open(_ev122, encoding='utf-8'))
    _bad = [(e[0], u) for e in _E122 for u in e[5] if '（' in u and not u.endswith('.pdf')] + [(e[0], '同じ住所が2回') for e in _E122 if len(set(e[5])) < len(e[5])]
    assert len(_bad) < 5, ('出典の住所にメモが付いている・同じ住所が何回もある', _bad[:10])
assert '73.5kg' in _methods.weight('ST373.5kg契約 3分×2R') and '373.5' not in _methods.weight('ST373.5kg契約 3分×2R')
print('決まり手の書き方・出典の住所 ok')

# 手で動かす見つける道具：時間の照らし合わせ・二重の試合・年齢の合わない選手ページ（作業A 122回目）
import age_check as _age   # noqa: E402
import cross_event_dup as _ced   # noqa: E402
import same_event_dup as _sed   # noqa: E402,F401
import page_time_check as _ptc   # noqa: E402,F401
assert _age.age('女子マスター3白帯 フェザー級') == (39, 99) and _age.age('ジュニア2白帯') == (9, 14) and _age.age('小学3・4年') == (8, 10) and _age.age('一般-70kg') is None
_ae = {'e1': ['e1', '2007-02-05', '', 'K-1 MAX'], 'e2': ['e2', '2025-01-13', '', 'KOK'], 'e3': ['e3', '2025-01-20', '', 'KOK 2']}
_ab = [1, 'n1', 'A', 'n2', 'B', 1, '', '', '', 'ジュニア2白帯', 0, '柔術', '', '', '', '', 'X', 'Y']
_ao = {'e1': [_ab[:9] + ['', 0, 'キック'] + _ab[12:]], 'e2': [_ab], 'e3': [_ab[:1] + ['n2', 'B', 'n1', 'A', 2] + _ab[6:]]}
assert [x[:2] for x in _age.find(_ae, _ao)] == [(18, 'n1'), (18, 'n2')], _age.find(_ae, _ao)
_aw = lambda w, g: [1, 'n1', 'A', 'n2', 'B', 1, '', '', '', w, 0, 'キック', '', '', '', '', g, '']
assert [x[0] for x in _age.weights(_ae, {'e2': [_aw('25kg・アマチュア', 'X')], 'e3': [_aw('65kg契約', 'Y')]})] == ['n1'] and _age.weights(_ae, {'e1': [_aw('25kg', 'X')], 'e3': [_aw('65kg契約', 'Y')]}) == []
assert _ced.pairs(_ae, {k: _ao[k] * 3 for k in ('e2', 'e3')}) == [] and _ced.pairs({**_ae, 'e3': ['e3', '2025-01-13', '', 'KOK']}, {k: _ao[k] for k in ('e2', 'e3')}) == [(1, 1.0, 0, 'e2', 'e3')]
# 1つの記事に2日分の結果がある JBJJF の大会で、同じ試合が両方の日に入らないこと（8大会・265試合が二重だった。122回目）
_bo122 = os.path.join(os.path.dirname(_ev122), 'bouts.json')
if os.path.exists(_bo122):
    _EV = {e[0]: e for e in _E122 if e[2] == 'jbjjf'}
    _dup = [(c, x, y) for c, r, dd, x, y in _ced.pairs(_EV, {k: v for k, v in _json.load(open(_bo122, encoding='utf-8')).items() if k in _EV}, 70) if _EV[x][3] == _EV[y][3] and c >= 5]
    assert not _dup, ('同じ名前の2日の大会に同じ試合がある', _dup)
print('二重の大会・年齢の合わない選手ページを見つける道具 ok')

# 決まった時刻に動かなかった取り込みを代わりに動かす見張り番（watchdog.yml。作業A 123回目）
import watchdog as _wd   # noqa: E402
import datetime as _dt123
_W = lambda *a: _dt123.datetime(*a, tzinfo=_dt123.timezone.utc)
_now = _W(2026, 12, 16, 18, 0)   # 水曜
assert _wd.last_due('41 21 * * 2', _now) == _W(2026, 12, 15, 21, 41) and _wd.last_due('0 3 1 1 *', _now) == _W(2026, 1, 1, 3, 0)
assert _wd.last_due('53 20 * * 1,4', _now) == _W(2026, 12, 14, 20, 53) and _wd.last_due('10 */6 * * *', _now) == _W(2026, 12, 16, 12, 10) and _wd.last_due('17 20 * * 0', _now) == _W(2026, 12, 13, 20, 17)
assert _wd.judge(['41 21 * * 2'], [(_W(2026, 12, 9, 3, 0), 'success')], _now)                                     # 先週から動いていない
assert not _wd.judge(['41 21 * * 2'], [(_W(2026, 12, 16, 9, 0), 'success')], _now)                                 # 遅れて動いた
assert not _wd.judge(['41 21 * * 2'], [(_W(2026, 12, 9, 3, 0), 'success')], _W(2026, 12, 16, 5, 0))                # まだ遅れているだけかもしれない
assert not _wd.judge(['41 21 * * 2'], [(_W(2026, 12, 16, 9, 0), None)], _now)                                      # いま動いている
assert _wd.judge(['41 21 * * 2'], [(_W(2026, 12, 16, 1, 0), 'failure')], _now) and not _wd.judge(['41 21 * * 2'], [(_W(2026, 12, 16, 1, 0), 'failure'), (_W(2026, 12, 16, 3, 0), 'failure')], _now)
assert not _wd.judge(['41 21 * * 2'], [], _now, _W(2026, 12, 16, 1, 0))                                           # 作ったばかり
assert _wd.judge(['15 20 * * *'], [(_W(2026, 12, 15, 5, 0), 'success')], _now) and not _wd.judge(['15 20 * * *'], [(_W(2026, 12, 15, 15, 0), 'success')], _now)
import glob as _g123
import re as _re123
for _p in _g123.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.github', 'workflows', '*.yml')):
    for _c in _re123.findall(r"^\s*- cron:\s*'([^']+)'", open(_p, encoding='utf-8').read(), _re123.M):
        assert _wd.last_due(_c, _now), (_p, _c)   # どの予定の書き方も読めること
print('動かなかった取り込みの見張り番 ok')

# 日本の選手の海外の総合・キックの試合（build.py の add_sherdog_overseas・add_overseas_kick、fetchers/enwiki_overseas.py。作業A 124回目）
import datetime as _dt124
import collections as _co124
import io as _io124
import contextlib as _cl124
import tempfile as _tf124
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build as _b124   # noqa: E402
import enwiki_overseas as _eo   # noqa: E402
_T = '''|-  style="background:#cfc;"
| 2016-11-19 || Win ||align=left| {{flagicon|FRA}} [[Eddy Nait Slimani]] || Nuit Des Champions, Final || [[Marseille]], France || KO (knee) || 3 || 2:51
|-
! style=background:white colspan=9 |
|-  style="background:#fbb;"
| 2022-08-20
| Loss
|align=left| {{flagicon|FRA}} [[Dennis Wosik (kickboxer)|Dennis Wosik]]
| [[Glory 81|Glory 81: Ben Saddik vs. Adegbuyi 2]]<ref>{{cite web|x}}</ref>
| [[Düsseldorf]], Germany
| Decision (unanimous)
| 3 || 3:00'''
assert _eo.parse(_T) == [['2016-11-19', 'win', 'Eddy Nait Slimani', 'Eddy Nait Slimani', 'Nuit Des Champions, Final', 'Marseille, France', 'KO (knee)', '3', '2:51'],
                         ['2022-08-20', 'loss', 'Dennis Wosik', 'Dennis Wosik (kickboxer)', 'Glory 81: Ben Saddik vs. Adegbuyi 2', 'Düsseldorf, Germany', 'Decision (unanimous)', '3', '3:00']], _eo.parse(_T)
_s = lambda n, sc: ['e1', n, '/events/A', '/f/a', '/f/b', '', sc]
assert sherdog_match.drop_stray([_s(1, 1.9), _s(2, 1.8), ['e1', 3, '/events/B', '/f/c', '/f/d', '', 1.37]])[1] == [['e1', 3, '/events/B', '/f/c', '/f/d', '', 1.37]]
assert sherdog_match.drop_stray([['e2', 3, '/events/B', '/f/c', '/f/d', '', 1.37]])[1] == []
import overseas_news as _on   # noqa: E402
assert _on.side('カイト・ウォーワンチャイ', '=福田海斗/キングムエ/プロムエタイ協会フライ級王者') == ('福田海斗', 'キングムエ', True)
assert _on.side('オーサキ・オオイシジム', '21=大崎一貴/OISHI GYM') == ('大崎一貴', 'OISHI GYM', True) and _on.side('フォン・レイ', '24=中国') == ('フォン・レイ', '', False)
_lo = _on.loose(['『スックワンギントン』', '2019年7月21日(日・現地時間)タイ・ラジャダムナンスタジアム', '▼第4試合 123P契約', '〇ユウ・ウォーワンチャイ(44・ユウ/REVAIVAL-GYM/スック・ワンキントーン スーパーバンタム級王者)', 'TKO 4R', '●ガンペン・ワンパイリン', '本文。'], 'u', '2019-07-25', '【海外ムエタイ】44・ユウがTKO勝利')
assert [(r['date'], r['event'], r['venue'], r['fighter1'], r['gym1'], r['fighter2'], r['winner'], r['method'], r['round']) for r in _lo] == [('2019-07-21', 'スックワンギントン', 'タイ・ラジャダムナンスタジアム', '齋藤祐希', 'REVAIVAL-GYM', 'ガンペン・ワンパイリン', '1', 'TKO', '4')], _lo
_lo = _on.loose(['2019年10月9日(火) タイ・バンコク・ラジャダムナンスタジアム', '147ポンド契約 3分5R', '×エークンスック・モーンクルンテープ(タイ)', '○誠(レンジャージム/日本王者)', '4R TKO', '本文。'], 'u', '2019-10-10', 'ムエタイ 10.9 ラジャダムナン：誠、4Rに肘で逆転')
assert [(r['fighter2'], r['gym2'], r['winner'], r['method'], r['round']) for r in _lo] == [('誠', 'レンジャージム', '2', 'TKO', '4')], _lo
assert _on.loose(['2019年10月9日(火) タイ・バンコク', '×A(タイ)', '○誠(レンジャージム)', '4R TKO'], 'u', '2019-10-10', 'ONE 10.9 ルンピニー') == []
assert _on.side('健太', '30=E.S.G/WBCムエタイ日本ウェルター級王者') == ('健太', 'E.S.G', True) and _on.side('ゴンナパー・シリモンコン', 'タイ/ラジャダムナン王者')[2] is False
_AR = {'link': 'https://efight.jp/result-20180311_281523', 'date': '2018-03-11T20:00:00', 'content': {'rendered': '<p>「Kunlun Fight 70」<br />2018年3月11日(日・現地時間)中国・三亜(サンヤ)マングローブツリーリゾートホテル</p><p>▼第10試合 Super Fight -66kg Kickboxing 3分3R<br />'
                                                                                                           '〇健太(30=E.S.G/WBCムエタイ日本ウェルター級王者)<br />判定2-1 ※30-29、30-29、29-30<br />●フォン・レイ(24=中国)</p>'}}
_ro = _on.rows_of(_AR)
assert [(r['date'], r['event'], r['fighter1'], r['gym1'], r['fighter2'], r['winner'], r['method']) for r in _ro] == [('2018-03-11', 'Kunlun Fight 70', '健太', 'E.S.G', 'フォン・レイ', '1', '判定2-1')], _ro
assert _on.rows_of(dict(_AR, content={'rendered': _AR['content']['rendered'].replace('中国・三亜(サンヤ)マングローブツリーリゾートホテル', '東京・後楽園ホール')})) == []   # 日本の大会は入れない
assert _on.TITLE.search('【海外ムエタイ】福田海斗がラジャダムナンで') and not _on.TITLE.search('【RISE】原口健飛が勝利')
_keep124 = _b124.DATA
with _tf124.TemporaryDirectory() as _td:
    def _w(p, head, *rows):
        os.makedirs(os.path.dirname(os.path.join(_td, p)), exist_ok=True)
        open(os.path.join(_td, p), 'w', encoding='utf-8').write('\n'.join(['\t'.join(head)] + ['\t'.join(r) for r in rows]) + '\n')
    _rec = lambda *a: '¦'.join(a)
    _w('sherdog/fighters.tsv', ['url', 'name', 'nickname', 'birth', 'nationality', 'record'],
       ['/fighter/Taro-1', 'Taro Yamada', '', '', 'Japan', _rec('2010-05-01|win|/fighter/Bob-2|Bob Smith|/events/KOTC-9|TKO (Punches)|1|1:00', '2011-01-01|loss|/fighter/Bob-2|Bob Smith|/events/DEEP-5|Decision (Split)|3|5:00',
                                                                  '2012-01-01|win|/fighter/Jim-3|Jim Doe|/events/PXC-7|Draw|3|5:00', '2099-01-01|win|/fighter/Jim-3|Jim Doe|/events/PXC-8|KO|1|1:00')],
       ['/fighter/Bob-2', 'Bob Smith', '', '', 'United States', '2010-06-01|win|/fighter/Jim-3|Jim Doe|/events/PXC-6|KO|1|1:00'])
    _w('sherdog/events.tsv', ['url', 'date', 'name', 'org', 'location'], ['/events/KOTC-9', '2010-05-01', 'KOTC 9', '/o/1', 'Soboba Casino, San Jacinto, California, United States'],
       ['/events/DEEP-5', '2011-01-01', 'DEEP 5', '/o/2', 'Korakuen Hall, Tokyo, Japan'], ['/events/PXC-7', '2012-01-01', 'PXC 7', '/o/3', 'Mangilao, Guam'], ['/events/PXC-8', '2099-01-01', 'PXC 8', '/o/3', 'Mangilao, Guam'])
    _w('sherdog/bout_map.tsv', ['event_id', 'match_no', 'sd_event', 'f1_url', 'f2_url', 'flip', 'score'])
    _w('sherdog/fighter_map.tsv', ['fighter_id', 'url', 'votes'], ['f1', '/fighter/Taro-1', '3'])
    _w('sb_wiki/rows.tsv', ['page', 'section', 'result', 'opponent', 'method', 'event', 'date', 'date_raw'],
       ['山田太郎 (キックボクサー)', 'キックボクシング', '×', 'デニス・ウォシク（英語版）', '3R終了 判定0-3', 'GLORY 81 【GLORY世界ライト級タイトルマッチ】', '2022-08-20', ''],
       ['山田太郎 (キックボクサー)', 'キックボクシング', '○', '佐藤次郎', '1R 1:00 KO', 'RISE 100', '2021-08-20', ''], ['山田太郎 (キックボクサー)', 'プロ総合格闘技', '○', 'ボブ', '1R 1:00 KO', 'GLORY 1', '2020-08-20', ''])
    _w('enwiki_kick/overseas.tsv', _eo.COLS, ['Taro Yamada', '山田太郎 (キックボクサー)', '2022-08-20', 'loss', 'Dennis Wosik', '', 'Glory 81', 'Düsseldorf, Germany', 'Decision (unanimous)', '3', '3:00'],
       ['Taro Yamada', '山田太郎 (キックボクサー)', '2016-11-19', 'win', 'Eddy Nait Slimani', '', 'Nuit Des Champions, Final', 'Marseille, France', 'KO (knee)', '3', '2:51'],
       ['Taro Yamada', '山田太郎 (キックボクサー)', '2015-11-19', 'win', '10-7-1', '', 'Mark Hunt', 'K-1 in Melbourne', 'KO', '3', '2:51'])
    try:
        _b124.DATA = _td
        _ev, _bt = {}, _co124.defaultdict(list)
        with _cl124.redirect_stdout(_io124.StringIO()):
            _r1 = _b124.add_sherdog_overseas(_ev, _bt, {'f1': '山田太郎'}, None, _dt124.date(2026, 12, 16))
            _r2 = _b124.add_sherdog_overseas(dict(_ev), _bt, {'f1': '山田太郎'}, None, _dt124.date(2026, 12, 16))   # もう入っていれば足さない
        assert _r1 == (2, 2) and _r2 == (0, 0), (_r1, _r2)
        assert (_ev['sd9']['promotion'], _ev['sd9']['venue'], _ev['sd7']['venue']) == ('overseas_mma', 'アメリカ Soboba Casino, San Jacinto', 'グアム Mangilao'), _ev
        assert [(b['fighter1_id'], b['fighter1'], b['winner'], b['round']) for b in _bt['sd9']] == [('f1', '山田太郎', '1', '1')], _bt['sd9']
        with _cl124.redirect_stdout(_io124.StringIO()):
            _r3 = _b124.add_overseas_kick(_ev, _bt)
        assert {k: (e['venue'], [(b['fighter1'], b['fighter2'], b['winner'], b['method'], b['round'], b['title']) for b in _bt[k]]) for k, e in _ev.items() if k.startswith('ovk')} == {
            'ovk20161119': ('フランス Marseille', [('山田太郎', 'Eddy Nait Slimani', '1', 'KO', '3', '')]), 'ovk20220820': ('ドイツ Düsseldorf', [('山田太郎', 'デニス・ウォシク', '2', '判定0-3', '3', 'GLORY世界ライト級タイトルマッチ')])}, _ev
    finally:
        _b124.DATA = _keep124
print('日本の選手の海外の試合 ok')
# IBJJF の日本の大会の公式の全入賞者のうち、サイトに足りないもの（fetchers/ibjjf_japan.py・ibjjfjp.py。作業D 2026-12-16）
import ibjjf_japan as _ijf
import jbjjf_auto as _jra   # トーナメント表の「漢字 ローマ字」（作業2 2026-12-17）
assert _jra.romaji('1,※　斉藤晶 Sho Saito,,キャンセル柳朝海 Asami Yanagi\n,CARPE DIEM MITA,ねわざワールド,山田 太郎 Taro Yamada,集合時間') == [('斉藤晶', 'sho saito'), ('柳朝海', 'asami yanagi'), ('山田太郎', 'taro yamada')]
import ibjjfjp as _ijc   # 公式の重複登録の印を名前から外す（作業2 2026-12-17）
assert [_ijc.clean(x) for x in ('SEIJI II (repetido 194023)', 'brogan walker (repetido 65427) (DUPLICATED 65427)', 'Edd Lacuata(REPETIDO 187927)', 'Heiva AH-MIN (Repetido: 219718)', 'Ken Abe', '')] == ['SEIJI II', 'brogan walker', 'Edd Lacuata', 'Heiva AH-MIN', 'Ken Abe', '']
import ibjjfjp as _ijm
from divja import div_ja as _ijd
_pg = ("<span class='category'>by category</span><h3 class=\"category mt\">Male / Juvenile / Blue / Feather (64.00kg)</h3><table>"
       + ''.join(f"<tr><td class='place'>{p}</td><td class='athlete-academy'><div class='athlete-name'>{n}</div><div class='academy-name'>{t}</div></td></tr>"
                 for p, n, t in ((1, 'K. Iketani', 'Starta'), (2, 'S. Nonaka', 'Ebetsu Jiu-Jitsu'), (3, 'H. Oda', 'Paraestra'))) + '</table>')
_of = _ijf.rows('3164', 'Japanese National', '2026', _pg)
assert [(r['division'], r['place'], r['name_en'], r['team']) for r in _of][0] == ('Male / Juvenile / Blue / Feather (64.00kg)', '1', 'K. Iketani', 'Starta') and len(_of) == 3, _of
_bt = [('ジュブナイル青帯 フェザー級', 'Keiichi Iketani', 'Shimpei Nonaka')]
assert _ijm.missing(_of, [], _bt, _ijd) == [['ジュブナイル青帯 フェザー級（64.00kg）', '1', 'Keiichi Iketani', 'Starta'], ['ジュブナイル青帯 フェザー級（64.00kg）', '2', 'Shimpei Nonaka', 'Ebetsu Jiu-Jitsu'],
                                            ['ジュブナイル青帯 フェザー級（64.00kg）', '3', 'H. Oda', 'Paraestra']]
assert _ijm.missing(_of, [['ジュブナイル青帯 フェザー級', '1', '池谷馨一'], ['ジュブナイル青帯 フェザー級', '2', 'Shimpei Nonaka'], ['ジュブナイル青帯 フェザー級', '3', 'H. Oda']], _bt, _ijd) == []
print('IBJJF の日本の大会の公式の全入賞者 ok')

# IBJJF の公式の大会ページの日付と会場（fetchers/ibjjf_pages.py。作業D 2026-12-16）
import ibjjf_pages as _gp
assert _gp.dates('August 29th - 30th, 2024') == ('2024-08-29', '2024-08-30') and _gp.dates('October 25th, 2024') == ('2024-10-25', '2024-10-25')
assert _gp.dates('May 31st - June 3rd, 2018') == ('2018-05-31', '2018-06-03') and _gp.dates('December 31st - January 2nd, 2020') == ('2019-12-31', '2020-01-02') and _gp.dates('Registration until June 3rd, 2018') is None
assert _gp.slugs('Master International Jiu-Jitsu IBJJF Championship \u2013 North America', '2024') == ['master-international-jiu-jitsu-ibjjf-championship-north-america-2024', 'master-international-ibjjf-jiu-jitsu-championship-north-america-2024', 'master-international-jiu-jitsu-championship-north-america-2024']
assert _gp.slugs('São Paulo International Open IBJJF Jiu-Jitsu Championship', '2023')[0] == 'sao-paulo-international-open-ibjjf-jiu-jitsu-championship-2023'
assert _gp.parse('<h1>x</h1><p>June 28th - 30th, 2024</p><b>3</b><h3>Location</h3><p>Chiba Port Arena</p><p>1-20 Tonyacho, Chuo Ward</p><p>Chiba</p><p>260-0025</p><p>Japan</p><h3>RELEVANT DATES</h3><p>June 1st, 2024</p>') == ('2024-06-28', '2024-06-30', 'Chiba Port Arena（Chiba, Japan）')
assert _gp.targets([('1', 'London Open', '2025'), ('2', 'Rio Open', '2026'), ('3', 'Asian X', '2026')], {'1'}, 2026) == [('London Open', '2026'), ('London Open', '2027'), ('Asian X', '2027')]
assert _gp.find('Asian Jiu-Jitsu IBJJF Championship', '2024', {'asian-jiu-jitsu-championship-2024': {'start': 'a'}}) == {'start': 'a'} and _gp.find('Asian', '2024', {}) is None
print('IBJJF の大会ページの日付と会場 ok')
import ibjjf_old as _go
assert _go.old_events('<a class="event-year-result" data-n="Pan Jiu-Jitsu IBJJF Championship" data-y="2003" href="/events/results/2003-pan-jiu-jitsu-ibjjf-championship">2003</a><a class="event-year-result" data-n="x" data-y="2024" href="/events/9/results">2024</a>') == [('2003-pan-jiu-jitsu-ibjjf-championship', '2003')]
_op = ("<h3 class=\"category mt-4\">Adult / Blue / Male / Light</h3><td class='place'>1</td> <td class='athlete-academy'> <div class='athlete-name'>Taro Yamada</div> <div class='academy-name'>Claudio Franca BJJ</div></td>"
       "<td class='place'>2</td> <td class='athlete-academy'> <div class='athlete-name'>John Smith</div> <div class='academy-name'>Gracie Barra</div></td>")
assert [(r['name_en'], r['why'], r['have']) for r in _go.rows('s', '2003', _op, [], set(), set())] == [('Taro Yamada', 'romaji', '')]
print('IBJJF の昔の結果ページの候補 ok')
# BJJ Heroes の選手のページの戦績表（fetchers/bjjheroes.py。作業G 2026-12-16）
import bjjheroes as _bh   # noqa: E402
_tr = lambda *c: '<tr>' + ''.join(f'<td>{x}</td>' for x in c) + '</tr>'
_bp = {'id': 7, 'title': {'rendered': 'Taro &#8220;Tiger&#8221; Yamada'}, 'content': {'rendered': '<table>' + _tr('ID', 'Opponent', 'W/L', 'Method', 'Competition', 'Weight', 'Stage', 'Year')
       + _tr('1', '<a href="x">Bob Smith</a><span>Bob Smith</span>', 'W', 'Choke from back', 'Asian Open', '76KG', 'SF', '2026') + _tr('2', 'Carlos Pereira', 'L', 'Pts: 4x2', 'Asian Open', '76KG', 'F', '2026')
       + _tr('3', 'Carlos Pereira', 'L', 'Points', 'Polaris 99', 'ABS', 'SPF', '2026') + _tr('4', 'Old Man', 'W', 'Points', 'Asian Open', '76KG', 'F', '2019') + '</table>'}}
assert _bh.parse(_bp)[:2] == [('Taro Yamada', 'Bob Smith', 'W', 'Choke from back', 'Asian Open', '76KG', 'SF', '2026'), ('Taro Yamada', 'Carlos Pereira', 'L', 'Pts: 4x2', 'Asian Open', '76KG', 'F', '2026')], _bh.parse(_bp)
assert [_bh.method(x) for x in ('Pts: 2x2, Adv', 'Armbar', 'なにか', 'DQ')] == ['ポイント2-2（アドバンテージ差）', '一本（腕ひしぎ十字固め）', '', '反則']
assert [_bh.division('76KG', '', '柔術', 0), _bh.division('ABS', '女子', '柔術', 0), _bh.division('O100KG', '', 'グラップリング', 0)] == ['アダルト黒帯 ライト級', '女子アダルト黒帯 オープンクラス', '+100kg級']
_bn = _bh.Names([{'name_en': 'Taro Yamada', 'name': '山田太郎', 'sex': '男', 'kind': '日本'}])
assert _bn.same('山田太郎', 'Yamada Taro') and _bn.same('Lucas Lepri', 'ルーカス・レプリ') and not _bn.same('山田太郎', 'Carlos Pereira')
_be = {'j1': {'promotion': 'ibjjf', 'date': '2026-10-01', 'name': 'Asian Jiu-Jitsu IBJJF Championship 2026', 'source': 'u'}, 'j2': {'promotion': 'ibjjf', 'date': '2026-10-01', 'name': 'Asian Jiu-Jitsu IBJJF No-Gi Championship 2026', 'source': 'u'}}
_br, _bs = _bh.build([_bp], {'2026'}, _bn, _be, {})
assert [(k, d['w'], d['l'], d['m'], dv, d['st']) for k, e, d, dv, ru in _br] == [('j1', '山田太郎', 'Bob Smith', '一本（バックチョーク）', 'アダルト黒帯 ライト級', 'SF'), ('j1', 'Carlos Pereira', '山田太郎', 'ポイント4-2', 'アダルト黒帯 ライト級', 'F')], _br
assert len(_bh.build([_bp], {'2026'}, _bn, _be, {'j1': [('Carlos Pereira', '山田太郎')]})[0]) == 1 and dict(_bs) == {('Polaris 99', '2026'): 1}   # もう入っている試合は足さない
_bo = {k: {'promotion': 'ibjjf', 'date': '2026', 'name': n, 'source': ''} for k, n in (('a', 'San Jose International Open IBJJF Jiu-Jitsu Championship 2026'), ('b', 'San Jose Spring International Open IBJJF Jiu-Jitsu Championship 2026'),
                                                                                          ('c', 'Houston Fall International Open IBJJF Jiu-Jitsu No-Gi Championship 2026'))}
assert [_bh.find(c, '2026', _bo) for c in ('SJose Open', 'SJose SPO', 'Houston FNGO', 'Houston FO', 'Polaris 33')] == [(['a'], 0), (['b'], 0), (['c'], 1), ([], 0), ([], 0)]   # 季節とノーギまで同じ大会だけ
print('BJJ Heroes の戦績表 ok')

# 作業A 125回目：BOM 公式の結果ページ（fetchers/bom.py）
import bom as _bom
_e, _b = _bom.parse(read('bom_52.html'))
assert _e == {'date': '2026-12-13', 'name': 'Shimizu presents BOM 52', 'venue': '横浜大さん橋ホール'} and len(_b) == 16, (_e, len(_b))
assert [(_x['fighter1'], _x['gym1'], _x['winner'], _x['fighter2'], _x['method'], _x['round'], _x['time']) for _x in _b[-3:]] == [
    ('藤原乃愛', '尚武会フジワラムエタイジム', '1', 'マフィア・ペットノンキー', '判定3-0', '', ''), ('佐野天馬', 'K-1 GYM SAGAMI-ONO KREST', '1', '林京平', 'KO', '3', '1:21'),
    ('羅向', 'ZERO', '2', 'ダウサヤーム・ウォーワンチャイ', 'KO', '3', '2:00')], _b[-3:]
for _s, _w in (('TKO　4R42秒　※ドクターストップ', ('TKO（ドクターストップ）', '4', '0:42')), ('判定　延長1R 判定 0-3 (9-10,10-9,9-10)', ('延長判定3-0', '', '')), ('判定 KO 2R 28秒 肘打ち', ('KO', '2', '0:28')),
               ('ドロー　判定0-1 ※47-48、48-48×2', ('判定1-0', '', '')), ('3-0(29-28,29-28,30-28)', ('判定3-0', '', '')), ("3R 1,34\" TKO 肘打ちによるカット", ('TKO', '3', '1:34')), ('KO 延長R20秒 ※左ヒジ', ('KO', '', ''))):
    assert _bom.method_of(_s)[1:] == _w, (_s, _bom.method_of(_s))

# 作業A 125回目：INNOVATION 公式の結果ページ（fetchers/innovation.py）
import innovation as _inn
_e, _b = _inn.parse(read('innovation_178.html'), '178')
assert (_e['date'], _e['name'], _e['venue'], _e['cls']) == ('2026-12-06', 'UNRIVALED-6', '品川インターシティホール', 'innovation') and len(_b) == 9, (_e, len(_b))   # 第5試合は不戦勝なので入れない
assert [(_x['fighter1'], _x['gym1'], _x['winner'], _x['fighter2'], _x['gym2'], _x['method'], _x['round'], _x['rule']) for _x in (_b[0], _b[2], _b[-1])] == [
    ('清水律', 'ストライフキックボクシングジム', '1', '乃美遥斗', 'BANG BANG GYM', '判定3-0', '', 'アマチュア（立ち技）'), ('上野玲雄', 'LEO GYM', '2', '洸冴', '拳伸ジム', 'TKO', '3', 'キック'),
    ('吉角綾真', 'マイウェイジム', '2', 'マグナムカンタ', '直心会', 'KO', '3', 'キック')], _b
_e, _b = _inn.parse(read('innovation_61.html'), '61')
assert _e['date'] == '2015-06-14' and (_b[2]['fighter1'], _b[2]['gym1'], _b[2]['winner'], _b[2]['fighter2'], _b[2]['gym2'], _b[2]['method'], _b[2]['round'], _b[2]['time']) == (
    '櫻井嵐', '橋本道場', '1', '五十嵐悠斗', 'ウルフキックボクシングジム', 'TKO', '1', '1:30'), _b[2]
_e, _b = _inn.parse(read('innovation_15.html'), '15')
assert [(_x['fighter1'], _x['gym1'], _x['winner'], _x['method']) for _x in _b[-2:]] == [('中務幸信', '多田ジム', '2', '延長判定3-0'), ('TARO', '月心会', '1', '判定3-0')], _b[-2:]
for _s, _w in (('KO 2R 1分7秒', ('KO', '2', '1:07')), ('判定 3-0(28-30・29-30・28-29)', ('判定3-0', '', '')), ("2R 2'20\" KO", ('KO', '2', '2:20')), ('2Rテクニカル判定3-0(3者共20-18)', ('負傷判定3-0', '', '')),
               ('1R1分12秒TKO(ドクターストップ、ヒジによるカット)', ('TKO（ドクターストップ）', '1', '1:12'))):
    assert _inn.method_of(_s) == _w, (_s, _inn.method_of(_s))

# 作業A 125回目：PFC 公式の結果ページ（fetchers/pfc.py）
import pfc as _pfc
_d, _n, _v, _b = _pfc.parse(read('pfc_42.html'))
assert (_d, _n, _v, len(_b)) == ('2026-10-11', 'PFC.42 / STONES＆ROOKIES', '北海道・札幌PODアリーナ', 18), (_d, _n, _v, len(_b))
assert [(_x['fighter1'], _x['gym1'], _x['winner'], _x['fighter2'], _x['method'], _x['round'], _x['time'], _x['rule']) for _x in (_b[1], _b[-1], _b[-2])] == [
    ('青木大地', 'POD GYM', '2', '中西テツオ', '延長判定3-0', '', '', 'MMA'), ('松田空', 'アルバトロス', '1', '田森公貴', 'TKO', '1', '0:54', 'MMA'),
    ('SHA-MAN', 'オウプネス札幌', 'draw', '石垣優', '引き分け（時間切れ）', '', '', 'MMA')], _b
assert _pfc.method_of('2:09 三角絞め', '', False) == ('一本（三角絞め）', '', '2:09') and _pfc.method_of('2R判定3-0', '', False) == ('判定3-0', '', '')

# 作業A 125回目：主催者のブログの試合結果（fetchers/shuken_blog.py・kos_blog.py。手で一度だけ）
import shuken_blog as _skb
_r = _skb.parse('2017-10-28\n第２試合 ７０ｋｇ Ｃクラス \n山口選手、KO勝利おめでとうございます\n◯山口 仁大 （エスジム上野）\n1RKO勝利\n✖️田中 広幸 （ラジャサクレック）\n第３試合 60kg\n斉藤 敬真\n（A）\n判定 0-3\n○山嵐\n（佳子会）\n第3試合勝者\n×下山 一成')
assert [(x['fighter1'], x['gym1'], x['winner'], x['fighter2'], x['method'], x['round']) for x in _r][0] == ('山口仁大', 'エスジム上野', '1', '田中広幸', 'KO', '1'), _r
import kos_blog as _kos
_r = _kos.parse('第1試合 ライト級 3分3R\n原田直樹(Booch Beat)○ VS 矢野真也(REALDEAL) 3-0\nメインイベント フェザー級\n田中康行(錬成塾) VS KING皇兵(SFK)\n5R判定 勝者 KING皇兵 *KINGが初代KOSフェザー級王者となる。', 'pro')
assert [(x['fighter1'], x['winner'], x['fighter2'], x['method']) for x in _r] == [('原田直樹', '1', '矢野真也', '判定3-0'), ('田中康行', '2', 'KING皇兵', '判定')], _r
print('主催者のブログの試合結果（蹴拳・KOS）ok')

# 作業A 125回目：NEXT☆LEVEL 公式（fetchers/next_level_official.py）
import next_level_official as _nlo
_r = _nlo.parse('NEXT☆LEVEL関西 13\n2014年3月16日（日）\n会場：堺市・大浜体育館\n■ジュニアAクラス 2分×2R（10:30）\n第1試合 25kg\n× 関本 滝（隆拳塾）\n○ 高尾愛心（TIA辻道場）\n判定1-2（20-19/19-20/19-20）\n第2試合 ３０Kg以下\n◎ 中村 琉亜（一心会）\n× 今川 晴（NJKF誠輪ジム）\nTKO 1R 1分00秒')
assert _r[:3] == ('NEXT☆LEVEL関西 13', '2014-03-16', '大阪・堺市立大浜体育館') and [(x['fighter1'], x['gym1'], x['winner'], x['fighter2'], x['method'], x['round'], x['time']) for x in _r[3]] == [
    ('関本滝', '隆拳塾', '2', '高尾愛心', '判定2-1', '2', '2:00'), ('中村琉亜', '一心会', '1', '今川晴', 'TKO', '1', '1:00')], _r
_r = _nlo.parse('NEXT☆LEVEL中四国 1\n2010年 4月25（日）\n▼ジュニア Cクラス 1分2R 【 赤コーナー／青コーナー 】 【 階級 】\n第2試合 ○（拳之会）畑 祐真 VS 中山 渉（拳之会）× -40kg ex 3-0')[3]
assert [(x['fighter1'], x['winner'], x['fighter2'], x['method'], x['title']) for x in _r] == [('畑祐真', '1', '中山渉', '延長判定3-0', 'ジュニア Cクラス 1分2R -40kg')], _r
assert _nlo.key('/kansai/2026/next-level%E9%96%A2%E8%A5%BF-114/') == 'k114' and _nlo.key('/chushikoku/2010/1/') == 'c1' and _nlo.key('/kansai/2026/') == ''
# 作業A 125回目：THE TEMPEST（fetchers/tempest.py）・IMSA（fetchers/windy.py）
import tempest as _tmp
_r = _tmp.parse([('第1試合 U15キックCクラス -30.0kg', ''), ("[赤]○大浪 航聖(T'sキックボクシングジム)", ''), ('[青]×猪野 蓮人(WIVERN)', ''), ('第2試合 一般 -60kg', ''), ('亀井 皇月 (FORTUNA) VS 有岡 澪音 (Be cool) [○]', ''),
                 ('第3試合 一般', ''), ('[赤] 廣井 幸生/ヒロイ コウセイ(KAGAYAKI/カガヤキ)', 'red'), ('[青] 有岡 澪音/アリオカ レイン(Be cool/ビークール)', '')])
assert [(x['fighter1'], x['winner'], x['fighter2'], x['gym2']) for x in _r] == [('大浪航聖', '1', '猪野蓮人', 'WIVERN'), ('亀井皇月', '2', '有岡澪音', 'Be cool'), ('廣井幸生', '1', '有岡澪音', 'Be cool')], _r
import windy as _win
_r = _win.parse('<p>2025.03.30</p><p>第3回</p><p>『IMSA+</p><p>SUKWANCHAI』</p><p>第七試合 IMSA バンタム級タイトルマッチ 3分5Ｒ</p><p>🟥🇹🇭 ●ヌアシラーS.R.K（TeamS.R.K）</p><p>VS</p><p>🟦🇯🇵 ○桂 英慈（クレイン）</p>')
assert [(e['date'], e['name'], [(x['title'], x['fighter1'], x['winner'], x['fighter2'], x['gym2']) for x in r]) for e, r in _r] == [('2025-03-30', 'IMSA+SUKWANCHAI vol.3', [('IMSA バンタム級タイトルマッチ 3分5R', 'ヌアシラーS.R.K', '2', '桂英慈', 'クレイン')])], _r
print('NEXT☆LEVEL 公式・THE TEMPEST・IMSA ok')

# 作業A 127回目：直心会・KAKUMEI・BORDER 公式（fetchers/chokushinkai.py。年で違う記事の形）
import chokushinkai as _cks
def _ckp(title, body, day='2026年05月27日'):
    return _cks.parse('<p>%s</p><p>%s</p>%s<p>一覧に戻る</p>' % (day, title, ''.join('<p>%s</p>' % x for x in body.split('|'))))
_r = _ckp('5.24直心会アマキック試合結果', '2026年5月24日（日）大阪市立平野区民ホール|直心会アマチュアキックボクシング交流大会|≪ジュニアDクラス：1分2R≫|■|第1試合|-25kg|○|柳田 大志|やなぎた たいし|龍生塾ファントム道場|×|辻本 叶喜|つじもと とき|KOKUSHI GYM|判定3-0(20-19/20-18/20-19)'
          '|■|第2試合|-30kg|△|芦谷 亮太朗|あしたに りょうたろう|達磨道場|△|吉田 煌基|よしだ おうき|KOKUSHI GYM|ドロー1-0(20-20/20-19/19-19)|■|第3試合|30kg|× 大山 美思① おおやま みこと MKHG|◎ 渡邊 柑希 わたなべ ゆずき KIWAMI kickboxing team|2R0:34KO')
assert (_r['date'], _r['venue'], _r['pro']) == ('2026-05-24', '大阪・平野区民ホール', False), _r
assert [(b['label'], b['f1'], b['f2'], b['w'], b['m'], b['r'], b['t']) for b in _r['bouts']] == [
    ('ジュニアDクラス -25kg', ('柳田大志', '龍生塾ファントム道場'), ('辻本叶喜', 'KOKUSHI GYM'), '1', '判定3-0', '2', '1:00'),
    ('ジュニアDクラス -30kg', ('芦谷亮太朗', '達磨道場'), ('吉田煌基', 'KOKUSHI GYM'), 'draw', '引き分け（判定1-0）', '2', '1:00'),
    ('ジュニアDクラス 30kg', ('大山美思', 'MKHG'), ('渡邊柑希', 'KIWAMI kickboxing team'), '2', 'KO', '2', '0:34')], _r['bouts']
_r = _ckp('9.20[KAKUMEI]直心会アマチュアキックボクシング交流大会：ジュニア試合結果', '2015年9月20日（日）＠ファイティングスポーツジムTK68|直心会アマチュアキックボクシング交流大会|第 1 試合　Cクラス　52kg級　1分　2R|◎|木島 蓮(ｷｼﾞﾏ ﾚﾝ)[VERSUS]|【1R0:51KO】|吉田 遥(ﾖｼﾀﾞ ﾊﾙｶ)[若獅子松原]|×|＊|2ノックダウン：共に連打'
          '|第 2 試合　Bクラス　25kg級　1分30秒　2R|小堀 厳咲(ｺﾎﾞﾘ ｲｯｻ)[月心会]|【ﾄﾞﾛｰ1-0】|成尾 歩斗(ﾅﾙｵ ﾎｸﾄ)[KOKUSHI GYM]', '2015年09月28日')
assert [(b['label'], b['f1'][0], b['f2'][0], b['w'], b['m'], b['r'], b['t']) for b in _r['bouts']] == [('Cクラス 52kg級', '木島蓮', '吉田遥', '1', 'KO', '1', '0:51'), ('Bクラス 25kg級', '小堀厳咲', '成尾歩斗', 'draw', '引き分け（判定1-0）', '2', '1:30')], _r['bouts']
_r = _ckp('5.12BORDER-KICKBOXING試合結果', '2018年5月12日（日）コミュニティプラザ平野|BORDER–KICKBOXING|■第16試合　65kg契約　3分3R|◎大石智斗（無名塾/元MA日本Sライト級4位）|×MASATO（NJKF新日本拳法同志会）|3R1:20　TKO　ドクターストップ', '2019年05月13日')
assert (_r['date'], _r['pro'], _r['bouts'][0]['f1'], _r['bouts'][0]['m'], _r['bouts'][0]['t']) == ('2019-05-12', True, ('大石智斗', '無名塾'), 'TKO', '1:20'), _r
assert _cks.wanted('10.11　【試合結果】直心会アマキック') and not _cks.wanted('8.31 RISE EVOL OSAKA：上野コウキ1RKO勝ち') and not _cks.wanted('6.11直心会アマキック：試合動画')
print('直心会・KAKUMEI・BORDER 公式 ok')

# 作業A 127回目：KYOKEN AMATEUR KICK（fetchers/kyoken.py）
import kyoken as _ky
_b, _bad = _ky.parse('  Dクラス １分２Ｒ  グローブ面\n 1  D  25  中田斗紀  男  小３  Ares  × 0 - 3 〇 石井怜音  女  小３  誠剛館\n 2  A  40  ⼭本伊織①  男  年長  BLACK☆Jr  ○  ２RTKO × 藤原仁  男  TEAM LIGHT  小2\n 3  中止\n', 26)
assert [x[3:11] for x in _b] == [['中田斗紀', 'Ares', '石井怜音', '誠剛館', '2', '判定3-0', '2', '1:00'], ['山本伊織', 'BLACK☆Jr', '藤原仁', 'TEAM LIGHT', '1', 'TKO', '2', '']] and not _bad, (_b, _bad)
assert _ky.entry('  2026年11月23日(月)開催   2026年11月2日（月）申込書必着\n  会場   住之江舞昆ホール    大阪市住之江区御崎3丁目1-17', '2026-11-30') == ('2026-11-23', '大阪・住之江舞昆ホール')
assert _ky.entry('2026年9月23日(水)開催', '2026-08-24') is None
print('KYOKEN の表の読み取り ok')
import tbnation_off as _tb
assert _tb.result('赤KO勝利') == ('KO', '', None, None, '1') and _tb.result('0-3')[2:4] == (0, 3) and _tb.fighter('× 上村寵維 うえむらるい ☆2 ( reliable )', True) == ('×', '上村寵維', 'reliable')
print('T.B.NATION の表の読み取り ok')
# 作業A 127回目：オープンワンマッチ（堺。fetchers/onematch.py）
import onematch as _omt
_r = _omt.parse('<p>第３６回オープンワンマッチ格闘技大会</p><p>2025年4月6日</p><p>読了時間: 4分</p><p>更新日：2025年10月24日</p><p>２０２５年７月１３日</p><p>堺市立鴨谷体育館</p>'
                '<p>第１試合　 ＪｒキックＣクラス２５ｋｇ以下男女混合１分２Ｒ　グローブ面　８オンス</p><p>〇中田柚仁（ＭＡ二刃会）</p><p>×岡田明咲（レジェンドドラゴンジム）②</p><p>判定3-0</p>'
                '<p>第２試合　フルコンＤクラス２４ｋｇ以下男女混合１分２Ｒ</p><p>〇古川 輝（啓道館）</p><p>×楠本蒼太（山内道場）</p><p>判定3-0</p>'
                '<p>第３試合　Ｄクラス４０ｋｇ以下男子１分２Ｒ　グローブ面</p><p>☓森田有乙夢2p（二刃会）ｖｓ○大湾拓弥14p（小猿道場）</p><p>判定0-3(19-20/17-19/18-20）</p>')
assert (_r[0]['date'], _r[0]['name'], _r[0]['venue']) == ('2025-07-13', '第36回 オープンワンマッチ格闘技大会', '大阪・堺市立鴨谷体育館'), _r
assert [(b['match_no'], b['label'], b['fighter1'], b['gym2'], b['winner'], b['method'], b['round'], b['time']) for b in _r[1]] == [
    ('1', 'JrキックCクラス25kg以下男女混合', '中田柚仁', 'レジェンドドラゴンジム', '1', '判定3-0', '2', '1:00'), ('3', 'Dクラス40kg以下男子', '森田有乙夢', '小猿道場', '2', '判定3-0', '2', '1:00')], _r[1]
print('オープンワンマッチ ok')

# 作業A 125回目：大和〜YAMATO〜 公式（fetchers/yamato.py）
import yamato as _ymt
_r = _ymt.parse(['▼第2試合', '【セミプロ・大和KICK70kg級・3分2R】', '浜崎晟希(SUNCOSMO GYM)', 'VS', '池野海斗(Striker.Fist.Gym)', '※選手欠場のため試合中止', '▼第4試合', '【大和KICK68kg契約・3分3R】', '✕ ニシローランドゴリラ(Omura Fight/Fit Base)', '1R 2’20” KO', '◎ 林正翔(和術慧舟會畝刈道場)',
                 '▼第5試合', '【大和KICK QUEEN52kg契約・3分3R】', '△ 愛梨(真正會館/大和KICK QUEEN52.5kg級3位)', '0-1', '△ 双葉(OU-BU GYM)'])
assert [(x['label'], x['fighter1'], x['gym1'], x['winner'], x['fighter2'], x['method'], x['round'], x['time']) for x in _r] == [
    ('第4試合', 'ニシローランドゴリラ', 'Omura Fight', '2', '林正翔', 'KO', '1', '2:20'), ('第5試合', '愛梨', '真正會館', 'draw', '双葉', '判定1-0', '', '')], _r
print('大和〜YAMATO〜 ok')
# 作業B 19回目：判定・引き分けの R・時間（NFF は「延長なし」と書かれた試合だけ。KPKB アマは見出しの試合時間から）
import nff as _nff
assert _nff.full_time('1分30秒×2R（延長なし）', '判定3-0') == ('2', '1:30') and _nff.full_time('1分30秒×2R（延長1R）', '判定3-0') == ('', '') and _nff.full_time('2分×2R（延長なし）', 'TKO') == ('', '')
_x = _kp.bout(1, '90秒x1R', ('W', '選手あ'), 'A', ('L', '選手い'), 'B', '勝者:選手あ 判定3-0', 'テスト')
assert (_x['winner'], _x['method'], _x['round'], _x['time']) == ('1', '判定3-0', '1', '1:30'), _x
# トイカツファイトの公式結果の読み取り（fetchers/toikatsu.py。作業F 2026-12-16）
import toikatsu as _tk
_pg = ('<title>トイカツファイト.27対戦結果のお知らせ | トイカツ道場</title><time datetime="2026-09-24"></time><p>1試合<br>キックボクシング Cクラス 男子60kg以下<br>○半崎躍然/門前仲町 vs 野田貴仁/大宮 KO</p>'
       '<p>2試合<br>ボクシング Cクラス 男子60kg以下<br>○甲野太郎/中野 vs 乙野次郎/大宮 判定</p><p>3試合<br>グラップリング プレビギナー 65.8kg<br>△王辰小沢/荻窪 vs △田中 誠人/吉祥寺 ドロー</p>'
       '<p>4試合<br>キックボクシング Cクラス 男子60kg以下<br>○ヒロシ/北千住 vs 胡桃孝哉/下北沢 判定</p><p>5.キック男子55kg以下トーナメント1回戦<br>谷川 昌行/中野×<br>VS<br>TKO 井場 雄一/高田馬場駅前〇 1R1分42秒</p><p>関連記事</p>')
_r = _tk.parse(_tk.lines(_pg))
assert [x[1:8] for x in _r] == [('キックボクシング Cクラス 男子60kg以下', '半崎躍然', 'トイカツ道場 門前仲町', '野田貴仁', 'トイカツ道場 大宮', 1, 'KO'),
                                ('グラップリング プレビギナー 65.8kg', '王辰小沢', 'トイカツ道場 荻窪', '田中誠人', 'トイカツ道場 吉祥寺', 'draw', '引き分け'),
                                ('キックボクシング 男子55kg以下トーナメント1回戦', '谷川昌行', 'トイカツ道場 中野', '井場雄一', 'トイカツ道場 高田馬場駅前', 2, 'TKO')], _r   # ボクシング・リングネームは入れない
assert _r[2][8:] == ('1', '1:42', 'アマチュア（立ち技）') and _r[1][10] == 'グラップリング', _r
_ls = '9/12(土)ファイティングラボ大宮東口トイカツファイトvol.27 対戦カード'
assert _tk.event_of(_tk.title_of(_pg), _pg, _ls) == ('2026-09-12', 'トイカツファイト VOL.27', '埼玉・ファイティングラボ大宮東口')
assert _tk.event_of(_tk.title_of(_pg), _pg, '') is None   # 大会の日が分からなければ入れない
print('トイカツファイトの公式結果の読み取り ok')
assert _nlo.result('判定3-0', '1', 'ジュニアA 1分半2R') == ('判定3-0', '2', '1:30') and _nlo.result('判定3-0', '1', '1分2R')[2] == '1:00'
import suk_ama as _suk, mondomuyou as _mdm
assert [_suk.full_time(*_x) for _x in (('B 38kg', '判定3-0'), ('少年A 35kg', '引き分け'), ('B 38kg', '延長判定3-0'), ('65kgトーナメント', '判定3-0'), ('L 64kg', '判定3-0'), ('A 60kg', 'KO'))] == [('2', '1:30'), ('2', '2:00')] + [('', '')] * 4
assert [_mdm.full_round(*_x) for _x in (('20240212', 'アマチュア キッズ ライト級', '判定3-0'), ('20251221', 'アマチュア キッズ フェザー級', '判定3-0'), ('20251221', 'アマチュア 一般 フェザー級', '引き分け'), ('20990101', 'アマチュア 一般 ライト級', '判定3-0'))] == ['2', '', '2', '']

# 作業E 19回目：新空手の公式ブログ（fetchers/shinkarate.py）と空道連盟の大会結果（fetchers/kudo.py。shinkarate_kudo.yml）
import shinkarate as _sk, kudo as _kd
_r = _sk.parse(read('shinkarate_12657888276.html'))
assert (_r[0], _r[1], len(_r[3]), len(_r[4])) == ('2021-02-20', 'ジュニア新空手交流大会', 17, 8), _r
assert _r[4][0] == ('1', '新空手ルーキー 幼年部', (True, '趙 乙森', '悟心塾'), (False, '福澤 陽太', '優弥道場'), '判定'), _r[4][0]
_r = _kd.parse(read('kudo_2016tairyoku.html'))
assert (_r[0], len(_r[3]), _r[3][0]) == ('2016-05-04', 12, ('女子の部 -215クラス', 1, '渡邊富紀恵', '', '大道塾神戸')), _r
_r = _kd.parse(read('kudo_2013onematch.html'), {'大道塾草加支部'})
assert (_r[0], len(_r[4]), _r[4][0]) == ('2013-07-07', 27, ('U13ルール', ('平原隆之介', '大道塾江東'), ('岩崎龍之介', '大道塾大宮西'), '2', '判定', '')), _r
_r = _kd.parse(read('kudo_2026ota.html'))
assert (_r[0], len(_r[3]), _r[3][1]) == ('2026-02-01', 30, ('ジュニアA', 2, '江上 漆', '', '大道塾新宿西支部')), _r
import standup_ama as _su
_r = _su.parse('<h2><span class="event_cat">試合結果</span>11/29(日)第29回Stand upアマチュアin東京　結果</h2><p>2026年11月29日(日)</p><p>会場：サウス東京ANNEX</p><p>◆Stand upワンマッチ</p><p>Cクラス小学生部-30㎏</p><p>松本 中（TARGET）判定勝ち</p><p>◆Stand upトーナメント</p><p>Bクラス中学生部-55㎏</p><p>優勝 山田 太郎（TARGET）</p><p>準優勝 鈴木 次郎（BAURO）</p></section>', 'https://standup-kick.com/amanews/result/2026/12/01/4904/')
assert _r[1:4] == ('2026-11-29', '第29回Stand upアマチュアin東京', '東京・ゴールドジムサウス東京アネックス') and [x[1:] for x in _r[4]] == [(1, '山田 太郎', 'TARGET'), (2, '鈴木 次郎', 'BAURO')] and _r[4][0][0] == 'Stand up Bクラス 中学生部-55kg', _r
# 作業E 20回目：ワンマッチ＝「対戦表」の画像の組み合わせ＋「ワンマッチ勝利者」の一覧（fetchers/shinkarate_card.py。画像の読み取りそのものは rapidocr が要るのでここでは試さない）
import shinkarate_card as _sc
_w = _sc.winners('<h2>結果</h2><p>◆ワンマッチ勝利者</p><p>Cクラス小学生部-25kg</p><p>加藤 憬城（天野道場）判定勝ち</p><p>土幸 賢心（HAWK GYM）判定勝ち髙橋 零（HAYATO GYM）KO勝ち</p><p>Bクラス一般部-60kg</p><p>中島 瑠花（X-PLOSIONジム）判定勝ち/KO勝ち</p><p>◆トーナメント</p><p>優勝 山本 龍輝（龍生塾）</p><footer>')
assert _w == [('Cクラス小学生部-25kg', '加藤 憬城', '天野道場', ['判定勝ち']), ('Cクラス小学生部-25kg', '土幸 賢心', 'HAWK GYM', ['判定勝ち']), ('Cクラス小学生部-25kg', '髙橋 零', 'HAYATO GYM', ['KO勝ち']),
              ('Bクラス一般部-60kg', '中島 瑠花', 'X-PLOSIONジム', ['判定勝ち', 'KO勝ち'])], _w
_c = lambda a, b, c, g='', h='', ok=False: {'n': [[a, a], [b, b]], 'g': [[g, g], [h, h]], 'c': c, 'ok': [ok, ok]}
_cs = [_c('加藤憬城', '土幸賢心', 'Cクラス小学生部-25 kg', '天野道場', 'HAWK GYM'), _c('土幸賢心', '畑中咲我', 'Cクラス小学生部-25 kg', 'HAWK GYM', '士心館'), _c('高橋零', '富田快斗', 'Cクラス小学生部-25 kg', 'HAYATO GYM', '源松館'),
       _c('中島瑠花', '多賀伊吹', 'Bクラスー般部-60 kg', 'X-PLOSIONジム', 'BLACK Jr', True), _c('佐藤一', '中島瑠花', 'Bクラス一般部-60kg', 'フリー', 'X-PLOSIONジム')]
_r, _t = _sc.build(_w, _cs, {_sc.fold('畑中 咲我'): '畑中 咲我', _sc.fold('土幸 賢心'): '土幸 賢心'}, {_sc.fold('佐藤一'): ('佐藤一', {'ふりー'})}, {_sc.fold('士心館'): '士心館'})
assert [(x['fighter1'], x['fighter2'], x['winner'], x['method']) for x in _r] == [('加藤 憬城', '土幸 賢心', '1', '判定'), ('土幸 賢心', '畑中 咲我', '1', '判定'), ('中島 瑠花', '多賀伊吹', '1', '判定')], _r
assert [_sc.full_time(*x) for x in (('Aクラス一般部-60kg', '判定'), ('Bクラス一般部-60kg', '判定'), ('チャレンジBクラス一般部-60kg', '判定'), ('Cクラス一般部-60kg', 'KO'), ('Bクラス一般部-60kg', 'KO'), ('K-4ルーキー小学生部', '判定'))] == [('2', '2:00'), ('2', '1:30'), ('1', ''), ('1', ''), ('', ''), ('', '')]
assert [x['loser_read'] for x in _t] == ['富田快斗', '佐藤一'], _t   # 冨/富 のように字体の違いのある名前・所属の合わない名前は、画像の読みだけでは決めない
print('新空手・空道・Stand up の公式の結果 ok')
# アマチュア修斗・修斗グラップリングの入賞者だけの記事（fetchers/shooto_podium.py。作業F 2026-12-16）
import shooto_podium as _sp
_r = _sp.parse('<h1>HOME</h1><p>［大会名］山口07<br>［日　程］2026年10月2日（日）<br>［会　場］武道場〒1</p><p>◎第8回山口オープントーナメント</p><p>■フライ級/6名参加<br>優勝　甲野 一（福岡/A道場）<br>準優勝　乙山 二（沖縄/THEジム）<br>第３位　丙川 三（Cジム）<br>第三位　丁田 四（Dジム）</p>'
               '<p>◎第11回グラップリングトーナメント</p><p>■フライ級（ビギナー）/2名参加<br>優勝　戊井五（熊本/Eジム）</p><p>■バンタム級/1名参加<br>優勝　己村六（Fジム）</p><p>■ライト級<br>優勝　山田七（G）<br>優勝　山田八（H）</p>')
assert _r[:3] == ('山口07', '2026-10-02', '武道場') and _r[3] == [('オープントーナメント フライ級', 1, '甲野一', 'A道場', '6'), ('オープントーナメント フライ級', 2, '乙山二', 'THEジム', '6'),
       ('オープントーナメント フライ級', 3, '丙川三', 'Cジム', '6'), ('オープントーナメント フライ級', 3, '丁田四', 'Dジム', '6'), ('グラップリング フライ級(ビギナー)', 1, '戊井五', 'Eジム', '2')], _r
print('アマチュア修斗の入賞者 ok')
# 柔術：同じ名前の別の人（bjjsame.kidborn・merge_map・full_gyms。作業H 2026-12-16 13回目）
assert [_bjs.kidborn('2026-12-06', _x) for _x in ('女子ピーウィー1灰帯 ミドル級（30.20kg）', 'ティーン2灰帯 ヘビー級', 'ジュブナイル1青帯 フェザー級', 'アダルト白帯 フェザー級')] == [2019, 2012, 2010, None]
_g = lambda x: re.sub(r'\W', '', (x or '').lower())
_pg = {'n1': [['2024-07-28', 'a', 'アダルト青帯 フェザー級', '1', 'Gym One']], 'n2': [['2024-10-26', 'b', 'アダルト青帯 フェザー級', '1', 'Gym One']]}
assert _bjs.merge_map(_pg, {'n1': 'Yamada Tarou', 'n2': 'Tarou Yamada'}, _g) and not _bjs.merge_map(_pg, {'n1': 'Yamada Tarou', 'n2': 'Yamada Tarou'}, _g, None, {'n1'})   # 分けた人は、同じつづりのページとまとめない
print('柔術の同じ名前の別の人 ok')
# ボクシングの日本人の世界タイトルマッチ（fetchers/boxing_wiki.py。作業J 2026-12-17）：選手の記事の戦績表・英語版の表・会場
import boxing_wiki as _bx
_r = _bx.bouts_of('甲野一', '{{Fightstatscont|1|1976年10月10日|{{Yes2}}☆|7R 0:32|KO|[[乙山二 (ボクサー)|乙山二]]|{{DOM}}|[[世界ボクシング協会|WBA]]世界ライトフライ級タイトルマッチ}}\n'
                  '{{Fightstatscont|2|1977年1月30日|{{Yes2}}☆|15R|判定2-1|丙川三|{{PAN}}|WBA防衛1}}\n{{Fightstatscont|3|1977年3月30日|{{Yes2}}☆|10R|判定|丁田四|{{JPN}}|WBOアジア太平洋フライ級タイトルマッチ}}\n'
                  '{{Fightstatscont|4|1977年5月22日|{{No2}}★|9R 終了|TKO|戊井五|{{VEN}}|WBA陥落}}\n{{Fightstatscont|5|1978年5月22日|{{No2}}★|12R|判定0-3|己村六|{{VEN}}|WBC世界フライ級挑戦者決定戦}}')
assert [(x['date'], x['res'], x['round'], x['time'], x['end'], x['opp'], x['T']['orgs'], x['T']['div'], x['defs'], x['lost']) for x in _r] == [
    ('1976-10-10', '1', '7', '0:32', False, '乙山二', ['WBA'], 'ライトフライ', {}, False), ('1977-01-30', '1', '15', '', False, '丙川三', ['WBA'], 'ライトフライ', {'WBA': '1'}, False),
    ('1977-05-22', '2', '9', '', True, '戊井五', ['WBA'], 'ライトフライ', {}, True)], _r
_r = _bx.entable('{|class="wikitable"\n|-\n!{{abbr|No.|Number}}\n!Result\n!Record\n!Opponent\n!Type\n!Round, time\n!Date\n!Location\n!Notes\n|-\n|1\n|{{yes2}}Win\n|1–0\n|align=left|[[Taro Yamada (boxer)|Taro Yamada]]\n|TKO\n|1 (12), {{small|1:47}}\n|1994-09-18\n'
                 '|align=left|{{small|[[Ryōgoku Kokugikan|Kokugikan]], Tokyo, Japan}}\n|{{small|Won WBC title}}\n|}')
assert [(x['date'], x['res'], x['type'], x['round'], x['time'], x['loc']) for x in _r] == [('1994-09-18', 'Win', 'TKO', '1', '1:47', 'Kokugikan, Tokyo, Japan')], _r
assert [_bx.enloc(*x) for x in (('Kokugikan, Tokyo, Japan', '1994-09-18'), ('Kokugikan, Tokyo, Japan', '1978-02-01'), ('Central Gym, Osaka, Japan', ''), ('Royal Albert Hall, London, England, U.K.', ''))] == [
    '東京・両国国技館', '東京・蔵前国技館', '大阪・大阪市中央体育館', 'イギリス・Royal Albert Hall, London']
assert _bx.prose_venue(['、大田区総合体育館で王者と対戦']) == '大田区総合体育館' and _bx.prose_venue(['に王者に挑戦し敗れた']) == ''
assert _bx.mname('判定 0-3', '2', None) == '判定3-0' and _bx.mname('判定', '1', {'type': 'SD'}) == '判定2-1' and _bx.mname('負傷引分', 'draw', None) == '引き分け（負傷判定）'
print('ボクシングの世界戦 ok')

# 作業6：ボクシングの世界戦の所属（data/boxing/gyms.tsv → bouts.tsv の gym1・gym2。fetchers/boxing_gyms.py）
import boxing_gyms as _bg
_g = _bg.gym_map()
assert _g.get(('1952-05-19', '白井義男')) and _g.get(('1952-05-19', 'ダド・マリノ')) == 'アメリカ', 'boxing gyms'
_b = _bg.apply([{'sb_id': 'x', 'date': '1952-05-19'}], [{'sb_id': 'x', 'fighter1': '白井義男', 'fighter2': 'ダド・マリノ'}])
assert _b[0]['gym2'] == 'アメリカ' and _b[0]['gym1'], _b
_hdr = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'boxing', 'bouts.tsv'), encoding='utf-8').readline().rstrip('\n').split('\t')
assert 'gym1' in _hdr and 'gym2' in _hdr, _hdr
print('ボクシングの世界戦の所属 ok')

# ボクシングの所属（fetchers/boxing_gym.py。作業5 2026-12-19）：相手の記事の戦績表の「名前（ジム）」・国籍の欄・王者一覧・記事の頭の「〇〇ジム所属」
import boxing_gym as _bgy
assert _bgy.split_cell('[[柴田明雄]]（[[ワタナベボクシングジム|ワタナベ]]）') == ('柴田明雄', '柴田明雄', 'ワタナベ')
assert _bgy.split_cell('[[佐藤修 (ボクサー)|佐藤修]]（協栄）') == ('佐藤修', '佐藤修 (ボクサー)', '協栄') and _bgy.split_cell('乙山二')[2] == ''
assert _bgy.country('{{PHI}}') == 'フィリピン' and _bgy.country('アメリカ') == 'アメリカ' and _bgy.gname('帝拳ジム') == '帝拳' and _bgy.gname('E&Jカシアス・ボクシングジム') == 'E&Jカシアス'
_P = {'甲野一': "'''甲野一'''は日本のプロボクサー。\n{{Fightstatscont|1|2001年1月1日|{{Yes2}}☆|10R|判定3-0|[[乙山二]]（三迫）|{{JPN}}|日本フライ級タイトルマッチ}}\n"
                 "{{Fightstatscont|2|2001年5月1日|{{Yes2}}☆|5R|KO|丙川三|{{PHI}}|OPBF東洋太平洋フライ級タイトルマッチ}}\n{{Fightstatscont|3|2001年9月1日|{{Yes2}}☆|5R|KO|丁田四（大橋）|{{PHI}}|}}",
      '乙山二': "'''乙山二'''は日本のボクサー。三迫ボクシングジム所属。\n{{Fightstatscont|1|2001年1月1日|{{No2}}★|10R|判定0-3|[[甲野一]]（[[帝拳ボクシングジム|帝拳]]）|{{JPN}}|日本フライ級タイトルマッチ}}",
      '戊井五': "'''戊井五'''は日本のボクサー。ワタナベボクシングジム所属。のちに大橋ジムへ移籍。"}
_I = _bgy.index(_P)
assert _bgy.gym_of(_I, '2001-01-01', ['甲野一'], 'japan') == '帝拳' and _bgy.gym_of(_I, '2001-01-02', ['乙山二'], 'japan') == '三迫'
assert _bgy.gym_of(_I, '2001-05-01', ['丙川三'], 'opbf') == 'フィリピン' and _bgy.gym_of(_I, '2001-05-01', ['丙川三'], 'japan') == ''
assert _bgy.gym_of(_I, '2001-09-01', ['丁田四'], 'opbf') == 'フィリピン'   # 「大橋」は日本の国旗の相手に書かれていないのでジムと読まず、国名にする
assert _bgy.own_gym('乙山二', _P['乙山二'], _I) == '三迫' and _bgy.own_gym('戊井五', _P['戊井五'], _I) == ''   # ジムを移った人は記事の頭の所属を使わない
print('ボクシングの所属 ok')

# 作業K：極真会館・新極真会の公式の記録（fetchers/kyokushin.py。kyokushin.yml）
import kyokushin as _kk
_r = _kk.kpage(['u', '第57回全日本空手道選手権大会 入賞者', '2025.12.28', '第57回全日本空手道選手権大会 入賞者', '第57回オープントーナメント全日本空手道選手権大会', '2025年12月27日（土）28日（日）／日本空手道会館', '■男子',
                '優勝 1st Place／コバレンコ コンスタンティン　KOVALENKO KONSTANTIN（総本部道場）', '4位 4th Place／ベロフ マクシム　BELOV MAKSIM（I.K.O.RUSSIA）', '試割賞／ゴリウシキン ダニル　GORIUSHKIN DANIL （I.K.O.RUSSIA＝28枚）',
                '■女子', '準優勝 2nd Place／宮本　神　MIYAMOTO JIN（本部直轄浅草道場）', '■今大会にご協賛いただいた各社様（順不同）', '株式会社 大松'], '第57回全日本空手道選手権大会 入賞者')
assert _r[:3] == ('2025-12-28', '第57回全日本空手道選手権大会', '日本空手道会館'), _r
assert [x[:3] for x in _r[3]] == [('男子オープン', '1', 'コバレンコ・コンスタンティン'), ('男子オープン', '4位', 'ベロフ・マクシム'), ('男子オープン', '試割り賞', 'ゴリウシキン・ダニル'), ('女子オープン', '2', '宮本神')], _r[3]
assert [_kk.gym(x[4], 'k') for x in _r[3]] == ['極真会館総本部道場', '極真会館（ロシア）', '極真会館（ロシア）', '極真会館本部直轄浅草道場'], _r[3]
_r = _kk.results(['◆軽量級', '優勝／大賀雅裕　準優勝／中江辰美　3位／中島春夫　4位／千葉信吾', '◆重量級', '優勝／七戸康博　準優勝／西山芳隆　3位／外舘慎一　4位／金山裕文'])
assert len(_r) == 8 and _r[3][:3] == ('男子軽量級', '4位', '千葉信吾') and _r[4][:3] == ('男子重量級', '1', '七戸康博'), _r
_r = _kk.spage(['第58回全日本大会', '第58回全日本空手道選手権大会', '2026年10月10日（土）・11日（日）', '東京体育館', '男子', '優　勝：渡辺和志（世田谷・杉並支部）', '第3位：髙橋耕介（世田谷・杉並支部）', '女子', '優　勝：鈴木未紘（厚木・赤羽支部）', '■型・男子', '優　勝　山﨑一平（熊本中央支部）'], '全日本空手道選手権大会')
assert _r[0][:3] == ('2026-10-11', '第58回全日本空手道選手権大会', '東京体育館') and [x[:3] for x in _r[0][3]] == [('男子オープン', '1', '渡辺和志'), ('男子オープン', '3', '髙橋耕介'), ('女子オープン', '1', '鈴木未紘'), ('型男子', '1', '山﨑一平')], _r
assert _kk.entry('岡本徹（30）城西三和') == ('岡本徹', '', '城西三和') and _kk.gym('城西三和', 's') == '新極真会（城西三和）' and _kk.gym('日本', 's') == ''
assert _kk.dates('1992年10月31日～11月1日＝東京体育館') == '1992-11-01' and _kk.dates('1984年1月20～22日＝日本武道館') == '1984-01-22' and not _kk.ktitle_ok('2025国際親善大会入賞者')
print('極真会館・新極真会 ok')

# 新人王戦（JBC の試合報告書。作業2 2026-12-20）
import boxing_shinjinou_jbc as _sj
assert _sj.method_of(['TKO 2R2\'41"'], '2', []) == ('TKO', '2', '2:41') and _sj.method_of(['TKO 6R終了'], '1', []) == ('TKO（6R終了）', '6', '')
assert _sj.method_of(['判定'], '1', [(48, 47), (48, 47), (49, 46)]) == ('判定3-0', '', '') and _sj.method_of(['判定'], '2', [(47, 48), (48, 47), (47, 48)]) == ('判定2-1', '', '')
assert _sj.method_of(['判定'], 'draw', [(38, 38), (39, 37), (37, 39)]) == ('引き分け（判定1-1）', '', '') and _sj.method_of(['判定'], '1', [(37, 39)] * 3) is None
assert _sj.nk('江﨑 由') == _sj.nk('江崎由') and _sj.nk('栁田優希') == _sj.nk('柳田優希') and _sj.clean_name('※ 佐藤 志有') == '佐藤志有' and _sj.clean_gym('DAN※GAN') == 'DANGAN'
assert _sj.ven_of('堺市産業振興センター（11時15分開始）') == '大阪・堺市産業振興センター' and _sj.ven_of('後楽園ホール') == '東京・後楽園ホール'
print('新人王戦（JBC） ok')
# 公式の取り込み（data/auto）の R・時間の埋め直し（作業5 2026-12-23）
import auto_refill
assert auto_refill.refill({'method': '2R 4分42秒 リアネイキッドチョーク', 'round': '', 'time': '', 'weight': 'DEEPフライ級 5分2R'})[('method')] == 'リアネイキッドチョーク'
assert auto_refill.refill({'event_id': 'a-deep-x', 'method': '腕十字', 'round': '1', 'time': '1:00'})['method'] == '一本（腕ひしぎ十字固め）'
assert auto_refill.refill({'event_id': 'a-pancrase-x', 'method': 'TO/RNC', 'round': '1', 'time': '1:00'})['method'] == '一本（RNC）'
from common import sub_head
assert [sub_head(m) for m in ('リアネイキッドチョーク', '反則勝ち', 'TKO', '判定3-0', '洗濯バサミ')] == ['一本（RNC）', '反則勝ち', 'TKO', '判定3-0', '洗濯バサミ']
assert [auto_refill.refill({'method': '1R 57秒 TKO', 'round': '', 'time': ''})[k] for k in ('round', 'time')] == ['1', '0:57']
assert auto_refill.refill({'method': '判定3-0', 'round': '2', 'time': '', 'weight': 'ライト級 5分2R 延長1R'})['time'] == '5:00'   # GRACHAN 87
assert not auto_refill.refill({'method': '判定3-0', 'round': '', 'time': '', 'weight': 'ライト級 5分2R 延長1R'}).get('time')   # R の無い延長ありのルールは入れない
assert not auto_refill.refill({'method': '判定3-0', 'round': '3', 'time': '', 'weight': 'ライト級 5分2R 延長1R'}).get('time')   # 延長の R は入れない
import official_rt   # 公式の結果ページで R・時間の空きを埋める道具（作業5 2026-12-23）
assert official_rt.site_of('https://pancrase.co.jp/data/result/2026/1220.html')[0] == 'pancrase' and official_rt.site_of('https://example.com/') is None
assert official_rt.nm('ロドリゲス リヨウマ') == official_rt.nm('ロドリゲスリヨウマ') and official_rt.fname('https://a.jp/x?id=1') == 'https_a_jp_x_id_1'
print('公式の取り込みの R・時間の埋め直し ok')
assert official_rt.rule_only('<p>試合時間：5分1R特別ルール</p><p>判定0-3</p>') == ('1', 300)   # RIZIN甲子園のトライアウトの表
assert official_rt.rule_only('<p>5分2R 延長1R</p>') is None and official_rt.rule_only('<p>5分2R</p><p>3分2R</p>') is None
# bjj_same_page.tsv の「名前@所属」の行は、同じ名前の別の人（キッズ）の試合までまとめ先のページにつながないこと（Sasaki Takuto@CARPE DIEM KURUME → 佐々木拓斗。作業5 2026-12-24）。_site が無いときは見ない
if os.path.exists(_bj):
    _ids = {}
    for _k, _v in _B.items():
        for _b in _v:
            for _n in (1, 3):
                if _b[_n + 1] in ('佐々木拓斗', 'Sasaki Takuto') and len(_b) > 17:
                    _ids.setdefault(_b[16 if _n == 1 else 17], set()).add(_b[_n])
    if _ids.get('CARPE DIEM KURUME') and _ids.get('アラバンカ柔術アカデミー'):
        assert len(_ids['CARPE DIEM KURUME']) == 1 and not (_ids['CARPE DIEM KURUME'] & _ids['アラバンカ柔術アカデミー']), _ids
    print('「名前@所属」の手で確かめた組のまとめ ok')
# bjj_same_page.tsv の手の行で、所属の書き方が「SAW本部」と「SAW」のように片方がもう片方を含むだけ違う組もまとめる（濱本健司 → 浜本健司、渡邊智史 → 渡辺智史。作業5 2026-12-25）
if os.path.exists(_bj):
    def _fid(k, nm):
        for _b in _B.get(k, ()):
            for _n in (1, 3):
                if _b[_n + 1] == nm:
                    return _b[_n]
    _a, _b2 = _fid('e29330', '濱本健司'), _fid('e29329', '浜本健司')
    if _a and _b2:
        assert _a == _b2, (_a, _b2)
    _a, _b2 = _fid('e19785', '渡邊智史'), _fid('e00115', '渡辺智史')
    if _a and _b2:
        assert _a == _b2, (_a, _b2)
    print('手の組の所属の書き方の違い ok')
# ボクシングの表彰（新人王の MVP など）と試合が同じ選手ページになること（試合が世界戦の大会 bx… に入ったユーリ阿久井政悟、「ジョージ・橋本」と「ジョージ橋本」）、
# bjj_same_page.tsv の同じ名前の行で、試合のページの名前がまだローマ字の f…（山本啓介・東條裕）と、まとめ先の名前のページが2つある行（Seiji Kitagawa → 北川成二）がまとまること（作業5 2026-12-25）。_site が無いときは見ない
_fj = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '_site', 'data', 'fighters.json')
if os.path.exists(_fj):
    _F = _json.load(open(_fj, encoding="utf-8"))
    _byn = {}
    for _i, _v in _F.items():
        _byn.setdefault(_v[0], []).append(_i)
    for _n in ('ユーリ阿久井政悟', '橋詰将義', '山本啓介', '東條裕', '宮浦琉'):
        assert len(_byn.get(_n, [])) == 1, (_n, _byn.get(_n))
    assert 'ジョージ・橋本' not in _byn and 'Seiji Kitagawa' not in _byn, (_byn.get('ジョージ・橋本'), _byn.get('Seiji Kitagawa'))
    print('ボクシングの表彰・同じ名前の手の組のまとめ ok')
# 新しいルールの値「アマチュア（MMA）」「特別ルール」（作業5 2026-12-25。build.py の RULE_FIX の上の説明）
import build as _b125   # noqa: E402
assert _b125.rule_fix({'field': 'rule', 'value': 'アマチュア(MMA)'})['value'] == 'アマチュア（MMA）' and _b125.rule_fix({'field': 'rule', 'value': 'MIXルール'})['value'] == '特別ルール'
assert _b125.rule_fix({'field': 'round', 'value': 'MMA'})['value'] == 'MMA'
_jsx = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'template', 'app.js'), encoding='utf-8').read()
assert "const cnt = !b[11] && !ama;" in _jsx and not re.search('キック|ムエタイ|ボクシング', 'アマチュア（MMA）特別ルール')   # どちらも MMA にもキックにも数えない
_rv = {r['value'] for r in _csv.DictReader(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'fixes.tsv'), encoding='utf-8'), delimiter='\t') if r['field'] == 'rule'}
_rv = {_b125.rule_fix({'field': 'rule', 'value': v})['value'] for v in _rv}
assert _rv <= {'', 'キック', 'グラップリング', '空道・その他', 'プロレス', 'ラウェイ', 'スタンディング', 'ボクシング', 'エキシビション', 'アマチュア（立ち技）', '柔術', 'UWF', '異種格闘技戦', 'シュートボクシング', 'ムエタイ', 'アマチュア（MMA）', '特別ルール'}, _rv   # 書き違いの値（「アマチュア(総合)」など）を見つける
print('ルールの値（アマチュア（MMA）・特別ルール） ok')
# JBC の報告書の所属の欄に選手の名前が入っている行は所属にしない（fetchers/boxing_japan_jbc.py。作業5 2026-12-25）
import boxing_japan_jbc as _bjj125   # noqa: E402
assert _bjj125._gym_not_name('廣本 江瑠香', '廣本江瑠香') == '' and _bjj125._gym_not_name('泉北', '吉川梨優那') == '泉北'
print('JBC の所属の欄の選手の名前 ok')
# 階級の欄の末尾に「:」が残らないこと（「RIZIN MMA特別ルール：5分2R」の R を外した残り。RIZIN 57・アマ修斗 147試合など。作業5 2026-12-25）
for _w, _o in (('RIZIN MMA特別ルール：5分2R（57.0kg）', 'RIZIN MMA特別ルール'), ('ビギナー修斗ワンマッチ: 3分2R バンタム級', 'バンタム級・ビギナー修斗ワンマッチ'),
               ('第5試合: ミドル級 3分3R', 'ミドル級'), ('48kg契約: 3分3R', '48kg契約')):
    assert _methods.weight(_w) == _o, (_w, _methods.weight(_w), _o)
print('階級の欄の末尾の「:」 ok')
# 海外の記録サイトにしか無い大会（sd…）の英字の選手を、同じ団体のカタカナの選手ページに、読みと戦績の日で当てる（build.py の _sd_kana_matcher。作業5 2026-12-25）
import tempfile as _tf125   # noqa: E402
with _tf125.TemporaryDirectory() as _td:
    with open(os.path.join(_td, 'fighters.tsv'), 'w', encoding='utf-8') as _fp:
        _fp.write('url\tname\tnickname\tbirth\tnationality\trecord\n')
        _fp.write('/fighter/Marcin-Wrzosek-1\tMarcin Wrzosek\t\t\tPoland\t2026-12-01|win|/x|X|/e|KO|1|1:00¦2024-05-10|loss|/y|Kenta Tanaka|/e2|Decision|3|5:00\n')
        _fp.write('/fighter/Jan-Kowal-2\tJan Kowal\t\t\tPoland\t2024-05-10|win|/y|Y|/e2|Decision|3|5:00\n')
    _ev = {'k1': {'promotion': 'ksw', 'date': '2024-05-10'}, 'k2': {'promotion': 'ksw', 'date': '2024-05-10'}}
    _bo = {'k1': [{'fighter1': 'マルチン・ヴゾセク', 'fighter1_id': '', 'fighter2': 'ケンタ・タナカ', 'fighter2_id': '', 'winner': '2'}],
           'k2': [{'fighter1': 'ヤン・コヴァル', 'fighter1_id': 'f99999', 'fighter2': 'サトウ', 'fighter2_id': '', 'winner': '2'}]}
    _pk = _b125._sd_kana_matcher(_ev, _bo, {'f99999': 'ヤン・コヴァル'}, _td)
    assert _pk('ksw', '/fighter/Marcin-Wrzosek-1', 'Marcin Wrzosek', '2026-12-01') == ('', 'マルチン・ヴゾセク')
    assert _pk('ksw', '/fighter/Jan-Kowal-2', 'Jan Kowal', '2026-12-01') is None   # 戦績では勝ち、カタカナの選手はその日に負け
    assert _pk('oktagon', '/fighter/Marcin-Wrzosek-1', 'Marcin Wrzosek', '2026-12-01') is None   # 別の団体
    _bo['k1'][0]['fighter2'] = 'ジロウ・ヤマダ'
    assert _b125._sd_kana_matcher(_ev, _bo, {'f99999': 'ヤン・コヴァル'}, _td)('ksw', '/fighter/Marcin-Wrzosek-1', 'Marcin Wrzosek', '2026-12-01') is None   # 相手の名前が違う
print('sd の大会の英字の選手をカタカナのページに当てる ok')
# 大会の出典の欄は住所と「海外の記録サイト」だけ（venues.tsv などの住所のあとのメモの切れ端を出さない。build.py の src_tokens。作業5 2026-12-26）
assert _b125.src_tokens('https://a.jp/x（「Venue: Gold Coast」。作業7） 海外の記録サイト https://en.wikipedia.org/wiki/Masato_(kickboxer) https://a.jp/x （戦績表 2026-12-26） Tapology') == ['https://a.jp/x', '海外の記録サイト', 'https://en.wikipedia.org/wiki/Masato_(kickboxer)']
print('大会の出典の住所だけ ok')
assert _b125.pub_note('臼田育男が優勝（GBR の速報も同じ。作業15 2026-12-26）') == '臼田育男が優勝（GBR の速報も同じ）' and _b125.pub_note('時田隆成の初防衛戦（作業12 2026-12-26）') == '時田隆成の初防衛戦' and _b125.pub_note('王座獲得（初防衛は2010年）') == '王座獲得（初防衛は2010年）'
print('タイトルの欄のメモ ok')
import boutreview_old_kick as _bok   # noqa: E402
assert _bok.head_info('<html><body><p>全日本キックボクシング連盟 ALL JAPAN KICKBOXING 2003 2nd.BOUT RED ZONE</p><p>2003年2月7日(金) 後楽園ホール 【→大会前のカード紹介記事】 [→掲示板・キックスレッド]</p></body></html>')[2] == '後楽園ホール'
print('BOUTREVIEW の昔のキックの会場のリンクの文字 ok')
# 階級の欄のかっこの片方だけ残ったもの（「キック(キックボクシングルール 88kg契約」「ライト級・3回戦)」。約720試合。作業5 2026-12-26）
for _w, _o in (('キック（キックボクシングルール 88kg契約 2分3R）', 'キック(キックボクシングルール 88kg契約)'),
               ('ウェルター級・セミファイナル ランキング戦・5回戦)', 'ウェルター級・セミファイナル・ランキング戦・5回戦'),
               ('無差別級 グラップリング(SGG公式ルール 4分2R)', '無差別級・グラップリング(SGG公式ルール)')):
    assert _methods.weight(_w) == _o, (_w, _methods.weight(_w), _o)
assert _methods._paren_bal('SB公式戦(2m×3r)(−') == 'SB公式戦(2m×3r)' and _methods._paren_bal('a)b(c') == 'ab(c)'
print('階級の欄のかっこの片方 ok')
# 海外の記録サイトとの突き合わせ（fetchers/sherdog_match.py）は「アマチュア（MMA）」「特別ルール」の試合も MMA として比べる（作業5 2026-12-26）
import sherdog_match as _smt126   # noqa: E402
assert _smt126._mma('') and _smt126._mma('アマチュア（MMA）') and _smt126._mma('特別ルール') and not _smt126._mma('キック')
print('突き合わせの MMA のルール ok')
# 決まり手のかっこの片方だけのもの（「TKO（（鼻骨骨折）」など。作業5 2026-12-26）
assert _methods.tidy('TKO（（鼻骨骨折）') == 'TKO（鼻骨骨折）' and _methods.tidy('KO（左フック）') == 'KO（左フック）'
print('決まり手のかっこの片方 ok')
# 引き分けの試合の決まり手「延長判定1-0」などは「引き分け（延長判定1-0）」に（build.py。作業5 2026-12-26）。_site が無いときは見ない
if os.path.exists(_bj):
    _bjd = _json.load(open(_bj, encoding='utf-8'))
    _bad = [(k, x[0]) for k, bs in _bjd.items() for x in bs if x[5] == 'd' and re.fullmatch(r'延長判定[01]-[01]', x[6] or '')]
    assert not _bad, _bad[:5]
print('引き分けの延長判定 ok')
# 階級の欄の「・・」（かっこの中の区切りが並んだもの。作業5 2026-12-26）
assert _methods.weight('全日本フェザー級ランキング戦 サドンデスマッチ(3分3R・延長2R)') == 'フェザー級・全日本ランキング戦・サドンデスマッチ・延長2R'
print('階級の欄の「・・」 ok')
# 見出しのルールが1ラウンドだけの試合の KO などは 1R（build.py の one_round_only。作業5 2026-12-26）
assert _b125.one_round_only('KICKBOXING BOUT 3分1R ウェルター級') and _b125.one_round_only('NGM キックボクシング特別ルール 72kg以下契約 90秒1R')
assert not _b125.one_round_only('3分3R') and not _b125.one_round_only('3分1R 延長1R') and not _b125.one_round_only('サバイバルマッチ 3分1R')
print('1ラウンドだけの試合 ok')
# data/records/remap.tsv：海外の記録サイトの戦績を出す選手番号（build.py の records_owner。作業1 の4行を作業5 が見た 2026-12-26）
assert _b125.records_owner('f1', {}, {'f1': 'n2'}) == 'n2' and _b125.records_owner('f1', {}, {'f1': ''}) == ''
assert _b125.records_owner('f1', {'f1': 'f9'}, {}) == 'f9' and _b125.records_owner('f1', {'f1': 'f9'}, {'f9': 'n2'}) == 'n2'
assert _b125.records_owner('f1', {'n2': 'n3'}, {'f1': 'n2'}) == 'n3' and _b125.records_owner('f5', {}, {'f1': 'n2'}) == 'f5'
print('戦績の付け替え（records/remap.tsv） ok')
# 見出しの「・王座・次期挑戦者決定戦」の「王座」だけをタイトルマッチにしない（build.py の title_of。作業12 から・作業5 2026-12-26）
assert _b125.title_of('ウェルター級・王座・次期挑戦者決定戦') == 'ウェルター級王座次期挑戦者決定戦'
assert _b125.title_of('ライト級・王座決定戦') == 'ライト級王座決定戦' and _b125.title_of('ライト級・タイトルマッチ') == 'ライト級タイトルマッチ'
print('次期挑戦者決定戦の見出し ok')
# 所属の「フリー」「無所属」は書き出すときに空にする（build.py の gym_show。リーダー 27回目・作業5 2026-12-26）・「Golleta?柔術」の「?」
for _g in ('フリー', '無所属', 'FREE', 'Free', 'ﾌﾘｰ', '無所属orフリー', ' フリー ', '--', '不明'):
    assert _b125.gym_show(_g) == '', _g
for _g in ('FREE & FREE', 'Freedom@oz', 'FREE STYLE 柔術', 'フリースタイル・アカデミー', 'パラエストラ東京', ''):
    assert _b125.gym_show(_g) == _g, _g
assert _b125.gym_cut('Golleta?柔術') == 'Golleta柔術' and _b125.gym_cut('ゴロッタ?柔術') == 'ゴロッタ柔術'
if os.path.exists(_bj):
    _bjd = _json.load(open(_bj, encoding='utf-8'))
    _bad = [(k, x[0]) for k, bs in _bjd.items() for x in bs for g in x[16:18] if isinstance(g, str) and g and not _b125.gym_show(g)]
    assert not _bad, _bad[:5]
print('所属の「フリー」 ok')
# いたずらの行がある Wikipedia の記事（data/wiki_ng_pages.tsv）の戦績表の行は使わない（build.py の wiki_rows。作業14 から・作業5 2026-12-26）
assert not [r for r in _b125.wiki_rows() if r.get('page') == 'YUSHI (格闘家)']
print('いたずらの記事の行 ok')
# 「セコンドによるタオル投入」が「セコンドによるセコンドのタオル」になっていたもの（methods.tidy。作業12 から・作業5 2026-12-26）
assert _methods.tidy('TKO（セコンドによるセコンドのタオル）') == 'TKO（セコンドのタオル）' and _methods.tidy('TKO（セコンドがタオル投入）') == 'TKO（セコンドのタオル）'
assert _methods.tidy('TKO（負傷によるセコンドのタオル）') == 'TKO（負傷によるセコンドのタオル）'
print('セコンドのタオルの重なり ok')
assert _methods.tidy('ノーコンテスト（ノーコンテスト）') == 'ノーコンテスト'
print('かっこの中が外と同じ決まり手 ok')
assert _methods.tidy('合わせ一本（技）中段突き技中段回し蹴り') == '合わせ一本（中段突きの技あり・中段回し蹴りの技あり）'
print('新極真会の合わせ一本 ok')
assert _methods.tidy('一本（RNC（RNC））') == '一本（RNC）' and _methods.tidy('KO（?レフェリーストップ?）') == 'KO（レフェリーストップ）'
# かっこの頭に残る「・」（作業3 の受け箱 664）。空手の「一本（本戦・…）」の本戦は残す（決め事(ax)。作業5 2026-12-31）
assert _methods.tidy('一本（本戦・中段突き）') == '一本（本戦・中段突き）' and _methods.tidy('一本（延長2回・上段廻し蹴り）') == '一本（延長2回・上段廻し蹴り）' and _methods.tidy('TKO（・パンチ）') == 'TKO（パンチ）'
assert _methods.tidy('一本（RNC、）') == '一本（RNC）' and _methods.tidy('一本（、RNC）') == '一本（RNC）'
# 全体が1つのかっこの決まり手・アマ修斗の表の字の残り・かっこの中の2つ以上の空白（作業5 2027-01-01）
assert _methods.tidy('（レフェリーストップ 肩固め）') == 'レフェリーストップ（肩固め）' and _methods.tidy('（ペナルティ差）') == 'ペナルティ差' and _methods.tidy('（2-5）') == '（2-5）'
assert _methods.tidy('KO（s  KO ミドルキック）') == 'KO（ミドルキック）' and _methods.tidy('TKO（s   ハイキック）') == 'TKO（ハイキック）' and _methods.tidy('反則（失格  スラム）') == '反則（失格・スラム）'
print('決まり手の二重の言葉・字化けの「?」 ok')
assert _b125.gym_show('???') == '' and _b125.gym_show('one-two 新?太郎 gym/HEAT') == 'one-two 新?太郎 gym/HEAT'
print('所属の「???」 ok')
# 階級の欄の、前の区切りの終わりと同じ言葉だけの区切り（methods.weight。作業5 2026-12-26）
assert _methods.weight('フェザー級・Aクラスルールトーナメント・トーナメント') == 'フェザー級・Aクラスルールトーナメント' and _methods.weight('異種格闘技戦・格闘技戦') == '異種格闘技戦'
print('階級の欄の重なった言葉 ok')
# 中止になって行われなかった試合（勝者が空で「試合中止」）は出さない（build.py。リーダー 27回目の決まり・作業5 2026-12-26）。_site が無いときは見ない
if os.path.exists(_bj):
    _bjd = _json.load(open(_bj, encoding='utf-8'))
    _bad = [(k, x[0]) for k, bs in _bjd.items() for x in bs if not x[5] and re.search(r'試合中止|^中止', str(x[6]))]
    assert not _bad, _bad[:5]
print('中止の試合 ok')
# titles.tsv の note の出典のメモ（「（出典表記: …）」「（公式の結果ページの…（PANCRASE 263）…）」「。別出典では…と記載」）はサイトに出さない（作業15 から・作業5 2026-12-26）
assert _b125.pub_note('キャプテン ☆ アフリカ（出典表記: Shutaro Debana）が王座獲得') == 'キャプテン ☆ アフリカが王座獲得'
assert _b125.pub_note('レッツ豪太の初防衛戦（公式の結果ページの「ウェルター級」、「○近藤有己（PANCRASE 263）」。作業12 2026-12-26）') == 'レッツ豪太の初防衛戦'
assert _b125.pub_note('大島沙緒里の2度目の防衛戦（DEEP女子ミクロ級）。別出典ではDEEP JEWELSミクロ級王座獲得と記載') == '大島沙緒里の2度目の防衛戦（DEEP女子ミクロ級）'
assert _b125.pub_note('無効試合（3R 0:31 偶然のバッティング。王座は空位のまま。作業12 2026-12-26）') == '無効試合（3R 0:31 偶然のバッティング。王座は空位のまま）'
assert _b125.pub_note('タクミ（第3代王者）の防衛戦（引き分け）') == 'タクミ（第3代王者）の防衛戦（引き分け）'
print('タイトルの欄の出典のメモ ok')
# 作業11 の修斗の新人王の行の「（修斗クロニクルの試合の見出し「…」。リングネームの違いは…で合わせた）」も外す（作業8 2026-12-27）
assert _b125.pub_note('作業11 2026-12-26（修斗クロニクルの同じ大会・同じ試合番号の見出し「新人王1回戦」。リングネームの違いは試合番号と相手で合わせた）') == ''
assert _b125.pub_note('作業11 2026-12-26（修斗クロニクルの試合の見出し「2008年度新人王決定トーナメント1回戦」）') == ''
# 「60kg未満級」の「未満」は消さない（methods.weight。旧 作業12 から・作業8 2026-12-27）
assert _methods.weight('60kg未満級・一回戦') == '60kg未満級・一回戦' and _methods.weight('82kg未満契約') == '82kg未満契約' and _methods.weight('-60kg級・一回戦') == '60kg・一回戦'
# 決まり手の欄の調べたメモのかっこはサイトに出さない（build.method_show。作業8 2026-12-27）
assert _b125.method_show('判定3-0 (30-28,30-27,30-27)（記事表記は内田側から0-3）') == '判定3-0 (30-28,30-27,30-27)' and _b125.method_show('エキシビション（結果記載なし）') == 'エキシビション'
assert _b125.method_show('結果記載なし') == '' and _b125.method_show('KO（右ハイキック）') == 'KO（右ハイキック）'
# ボクシングの日本王座・OPBF・世界戦の判定の時間は 1ラウンドの長さ（男子 3:00・女子 2:00）。女子の試合に 3:00 が入っていない（build.py。作業5 2026-12-26）
if os.path.exists(_bj):
    _bjd = _json.load(open(_bj, encoding='utf-8'))
    _bad = [(k, x[2], x[4]) for k, bs in _bjd.items() for x in bs if x[11] == 'ボクシング' and '女子' in x[13] and str(x[6]).startswith(('判定', '引き分け')) and x[8] == '3:00']
    assert not _bad, _bad[:5]
print('ボクシングの判定の時間 ok')
# 見出しの「3分3回戦(延長1ラウンド)」「3分2ラウンド延長1ラウンド」も延長1R として読む（build.py の dec_full_time。作業5 2026-12-26）
assert _b125.dec_full_time('60kg契約・3分3回戦(延長1ラウンド)', '延長判定2-1', '2') == ('4', '3:00')
assert _b125.dec_full_time('バンタム級・決勝3分2ラウンド延長1ラウンド', '延長判定3-0', '1') == ('3', '3:00')
assert _b125.dec_full_time('-65kg（4分2R）', '判定2-1', '1') == ('2', '4:00')
print('延長1ラウンドの見出し ok')
# event_fixes の merge で、後で作られる大会（海外の記録サイトにしか無い sd…）も、まとめ先の大会にまとめる（作業7 から・作業5 2026-12-26）。_site が無いときは見ない
_ev = os.path.join(ROOT, '_site', 'data', 'events.json') if 'ROOT' in globals() else '_site/data/events.json'
if os.path.exists(_ev):
    _eids = {e[0] for e in _json.load(open(_ev, encoding='utf-8'))}
    assert 'sd307' not in _eids and 'sd385' not in _eids and 'e27307' in _eids
print('sd の大会の merge ok')
# 会場の欄に調べたメモのかっこ（「（CDF2記事の告知による）」など）が出ていない（build.py。作業5 2026-12-26）
if os.path.exists('_site/data/events.json'):
    _bad = [e[0] for e in _json.load(open('_site/data/events.json', encoding='utf-8')) if re.search(r'（[^（）]*(?:記事|出典|告知|による)[^（）]*）\s*$', e[4] or '')]
    assert not _bad, _bad[:5]
print('会場のメモのかっこ ok')
# 「キング・オブ・パンクラス」を団体名として消さない・「ネオブラッド・トーナメント決勝戦」を「トーナメント決勝戦」だけにしない（作業12 から・作業5 2026-12-26）
import methods as _m126
assert _m126.weight('ライトヘビー級・キング・オブ・パンクラス・タイトルマッチ') == 'ライトヘビー級・キング・オブ・パンクラス・タイトルマッチ'
assert _m126.weight('パンクラス・ライト級') == 'ライト級'
assert _b125.title_of('ライトヘビー級・キング・オブ・パンクラス・タイトルマッチ') == 'キング・オブ・パンクラスライトヘビー級タイトルマッチ'
assert _b125.title_of('ウェルター級・ネオブラッド・トーナメント決勝戦') == 'ネオブラッド・トーナメント決勝戦'
assert _b125.title_of('ウェルター級・王座・次期挑戦者決定戦') == 'ウェルター級王座次期挑戦者決定戦'
# 手で入れた「3R 0:00」（ラウンドの始まる前の TKO）を空にしない（作業12 から）
if os.path.exists(_bj):
    _r = [x for x in _json.load(open(_bj, encoding='utf-8')).get('e00316', []) if x[2] == '廣中克至']
    assert _r and _r[0][8] == '0:00', _r
print('キング・オブ・パンクラス・3R 0:00 ok')
# 階級の欄の試合の番号・中身の無いかっこ、title_of の試合時間の残りのかっこ・「:」（作業5 2026-12-26）
assert _m126.weight('フェザー級・オープニングファイト第1試合') == 'フェザー級・オープニングファイト'
assert _m126.weight('フェザー級・126ポンド()契約') == 'フェザー級・126ポンド契約'
assert '第9試合' not in _m126.weight('メインイベント(第9試合)・日本ライト級タイトルマッチ')
assert _b125.title_of('ライトヘビー級・異種格闘技戦・AWA世界選手権試合(60分1本勝負)') == 'ライトヘビー級AWA世界選手権試合'
assert _b125.title_of('アトム級・J-GIRLS次期王座挑戦者決定トーナメント準決勝:2分3+1R') == 'J-GIRLS次期王座挑戦者決定トーナメント準決勝'
print('階級の欄の試合の番号・タイトルのかっこ ok')
# 英語のまま残った決まり手（作業5 2026-12-26）
assert _m126.tidy('DQ (Illegal Elbow)') == '失格（反則の肘打ち）'
assert _m126.tidy('TKO（Ankle Injury）') == 'TKO（足首の負傷）'
if os.path.exists(_bj):
    _bad = [x[6] for bs in _json.load(open(_bj, encoding='utf-8')).values() for x in bs if x[6] in ('一本（Bulldog Choke）', 'DQ (Illegal Elbow)')]
    assert not _bad, _bad
print('英語の決まり手 ok')
# 判定の票の数は勝った選手の側を先に（延長判定・かっこで始まる形も。作業5 2026-12-26）
if os.path.exists(_bj):
    _bad = [(k, x[6]) for k, bs in _json.load(open(_bj, encoding='utf-8')).items() for x in bs
            if x[5] in (1, 2) and '表記' not in str(x[6]) and re.match(r'^(?:延長|再延長|負傷|本戦)?判定[（(]?\s*(\d)\s*[-－]\s*(\d)(?=[\s/／）)]|$)', str(x[6]))
            and int(re.match(r'^\D*(\d)\s*[-－]\s*(\d)', str(x[6]))[1]) < int(re.match(r'^\D*(\d)\s*[-－]\s*(\d)', str(x[6]))[2])]
    assert not _bad, _bad[:5]
print('判定の票の向き ok')
assert _m126.weight('80kg契約・総合格闘技ファイト(80kgContract Mixed Martial Arts Fight)') == '80kg契約・総合格闘技ファイト'
assert '(MMA)' in _m126.weight('エキシビション(MMA)')
# 小数点を「・」で書いた体重・「(65-69kg)」の体重の幅（「5kg契約・55」「ライト級・KICK BOXING BOUT・65」に崩れていた。作業5 2026-12-26）
assert _m126.weight('55・5kg契約 3分3R') == '55.5kg契約'
assert _m126.weight('アトム級(-46kg) NEXT QUEENトーナメント 2021 3分3R延長2R') == 'アトム級・NEXT QUEENトーナメント 2021' and _m126.weight('PRIDE GRANDPRIX 2000 1回戦') == 'PRIDE GRANDPRIX 2000・1回戦'
assert _m126.weight('57,5kg契約 3分3R(延長1R)').startswith('57.5kg契約')
assert '未確認' not in _m126.weight('フェザー級 Pルール(Pルールの内容未確認)')
assert _m126.tidy('一本（Choke）') == '一本（チョーク）' and _m126.tidy('失格（Illegal Low Blow）') == '失格（反則のローブロー）'   # 作業2 の英語の決まり手の一覧（作業5 2026-12-26）
assert _m126.weight('アマチュアDEEP ルールD 2分2ラウンド 59・0kg以下級').startswith('59')
assert _m126.weight('KICK BOXING BOUT 3分1R ライト級(65-69kg)') == 'ライト級・KICK BOXING BOUT'
assert ':' not in _m126.weight('キッズ修斗 キッズ4:32.0kg以下 3分1R')
# ジャッジごとの採点も勝った側を先に（作業5 2026-12-26）
assert _m126.winner_first_scores('延長判定（3-0 9:10/9:10/9:10）') == '延長判定（3-0 10:9/10:9/10:9）'
assert _m126.winner_first_scores('判定3-0（18-20・18-20・18-20）') == '判定3-0（20-18・20-18・20-18）'
assert _m126.winner_first_scores('延長判定（2-1 9:10/10:9/10:9）') == '延長判定（2-1 9:10/10:9/10:9）'
assert _m126.winner_first_scores('判定3-0（18-20・19-19・19-19）') == '判定3-0（20-18・19-19・19-19）' and _m126.winner_first_scores('テクニカル判定3-0（18-19・18-20・17-20）') == 'テクニカル判定3-0（19-18・20-18・20-17）'
assert _m126.winner_first_scores('延長判定3-0（本戦判定0-1(19-20、20-20、20-20)、延長マスト）') == '延長判定3-0（本戦判定0-1(19-20、20-20、20-20)、延長マスト）' and _m126.winner_first_scores('判定3-0（「30-28,29-30,28-30」）') == '判定3-0（「30-28,29-30,28-30」）'   # 作業5 53回目
assert _m126.tidy('判定 20-19 19-20 20-19') == '判定2-1（20-19・19-20・20-19）' and _m126.tidy('判定 20-18 20-18 20-20') == '判定2-0（20-18・20-18・20-20）' and _m126.tidy('判定 19-20 20-19 19-20') == '判定 19-20 20-19 19-20'
assert _m126.winner_first_scores('判定3-0（30-27・30-27・30-28）') == '判定3-0（30-27・30-27・30-28）'
assert _m126.winner_first_scores('判定0-3（28-29・28-29・28-29）') == '判定3-0（29-28・29-28・29-28）'
print('階級の欄の英語の訳 ok')
# ASJJF の大会の案内ページの「Venue」の欄の読み取り（fetchers/asjjf_venues.py。作業8 2026-12-27）
import asjjf_venues as _asv   # noqa: E402
_asvt = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tests', 'asjjf_eventinfo_venue.html'), encoding='utf-8').read().split('<!-- empty -->')
assert _asv.parse(_asvt[0]) == ('基山町総合体育館\u3000Kiyama Taikukan', '基山町宮浦666 三養基郡 佐賀県') and _asv.parse(_asvt[1]) == ('', '')
assert _asv.show('基山町総合体育館\u3000Kiyama Taikukan') == '基山町総合体育館' and _asv.show('Soyjoy Budokan') == 'Soyjoy Budokan'
print('ASJJF の案内ページの会場: 正常')

# 試合ごとの冠スポンサー「【… PRESENTS】」が階級・タイトルの欄に出ない（K-1・Krush 公式。作業5 2026-12-30）。
# アマチュアのボクシング（決め事(n)。DEAD HEAT AMATEUR・アマチュアBOXFIGHT など）は出さない。_site が無いときは見ない
if os.path.exists('_site/data/bouts.json') and os.path.exists('_site/data/events.json'):
    _bj30 = _json.load(open('_site/data/bouts.json', encoding='utf-8'))
    _ev30 = {e[0]: e for e in _json.load(open('_site/data/events.json', encoding='utf-8'))}
    _sp = [(k, x[9]) for k, L in _bj30.items() for x in L if re.search(r'【[^】]*presents', (x[9] or '') + ' '.join(str(y) for y in x[12:16]), re.I)]
    assert not _sp, _sp[:5]
    _ab = [(k, x[2], x[4]) for k, L in _bj30.items() for x in L if x[11] == 'ボクシング' and k in _ev30
           and (_ev30[k][2] == 'dead_heat_amateur' or re.search('アマチュア', (x[9] or '') + _ev30[k][3]))]
    assert not _ab, _ab[:5]
    print('冠スポンサーの【… PRESENTS】・アマチュアのボクシング ok')

# 階級の欄のすみつきかっこ（「【キッズ修斗】」「延長1R】」「【】」「【→ルール説明】」）と TENKAICHI の「Fight・5」（作業5 2026-12-30）
import methods as _m30   # noqa: E402
assert _m30.weight('60kg・Fight・延長1R】') == '60kg', _m30.weight('60kg・Fight・延長1R】')
assert _m30.weight('ウェルター級・【】') == 'ウェルター級'
assert _m30.weight('バンタム級・全日本ランキング戦・サドンデスマッチ【→ルール説明】') == 'バンタム級・全日本ランキング戦・サドンデスマッチ'
assert _m30.weight('アトム級・Fight・4【ミネルヴァ公式戦・ファイト】') == 'アトム級・ミネルヴァ公式戦・ファイト'
assert '【' not in _m30.weight('28kg・【キッズ修斗】キッズ3') and '】' not in _m30.weight('28kg・【キッズ修斗】キッズ3')
print('階級の欄のすみつきかっこ ok')

# K-1・Krush の歴代王者の階級の書き方をそろえる（「ライト級K-1 WORLD GP」「K-1 WORLD GPライト級」「ライト級」が別の階級に分かれ防衛が数えられていなかった。作業5 2026-12-30）
import build as _b30   # noqa: E402
assert _b30.kick_div('k1', 'ライト級K-1 WORLD GP', '2026-12-29') == ('k1', 'K-1 WORLD GPライト級')
assert _b30.kick_div('k1_max', 'ライト級', '2026-09-12') == ('k1', 'K-1 WORLD GPライト級')
assert _b30.kick_div('k1', 'フェザー級第7代K-1 WORLD GP', '2026-05-31') == ('k1', 'K-1 WORLD GPフェザー級')
assert _b30.kick_div('k1', 'ヘビー級', '2007-03-04') == ('k1', 'ヘビー級')   # 昔の K-1 の階級だけの書き方はそのまま
assert _b30.kick_div('krush', 'スーパーウェルター級第7代Krush', '2026-12-13') == ('krush', 'Krushスーパー・ウェルター級')
assert _b30.kick_div('k1', 'ウェルター級ISKA', '2000-11-01') == ('k1', 'ウェルター級ISKA')
assert _b30.kick_div('deep', 'ライト級', '2026-01-01') == ('deep', 'ライト級')
assert _b30.title_of('ウェルター級WKBA世界王座決定戦(10回戦') == 'ウェルター級WKBA世界王座決定戦(10回戦)'
print('K-1・Krush の歴代王者の階級・タイトルのかっこ ok')
assert _m30.weight('63kg・Krush・Fight') == '63kg・Krush'
assert _m30.weight('フライ級・ビギナー修斗ワンマッチ・−') == 'フライ級・ビギナー修斗ワンマッチ'
assert _m30.weight('バンタム級・Aクラスルール・3m×2R+EX1R') == 'バンタム級・Aクラスルール'
print('階級の欄の「Fight」「−」「3m×2R+EX1R」 ok')
assert _m30.weight('ライト級・※ヒジ打ちなし') == 'ライト級・ヒジなし' and _m30.weight('フェザー級・肘無し)') == 'フェザー級・ヒジなし'
assert _m30.weight('REBELSルール(肘有り') == 'REBELSルール・ヒジあり' and _m30.weight('蹴拳ムエタイ肘なしルール') == '蹴拳ムエタイ肘なしルール'
print('ヒジの有無の書き方 ok')
assert _m30.weight('[ライト級3分×2') == 'ライト級・3分×2' and _m30.weight('ライト級[3分×2R]') == 'ライト級'
assert _b30.title_of('フェザー級・「SHOOT BOXING CENTRAL・ワンデートーナメント」次期挑戦者決定トーナメント決勝戦') == '「SHOOT BOXING CENTRAL・ワンデートーナメント」次期挑戦者決定トーナメント決勝戦'
print('片方だけの角かっこ・かぎかっこの中の区切り ok（作業5 35回目）')
assert _bx.enloc('Coca-Cola Arena, Dubai', '2026-12-24') == 'アラブ首長国連邦・Coca-Cola Arena, Dubai'
assert _bx.enloc('Changchung Gymnasium, Seoul South Korea') == '韓国・Changchung Gymnasium, Seoul' and _bx.enloc('City Gymnasium, Moriguchi') == '大阪・守口市'
assert _bx.enloc('MGM Grand, Las Vegas, Nevada, U.S.') == 'アメリカ・MGM Grand, Las Vegas' and _bx.enloc('South Point Hotel Casino, Las Vegas') == 'アメリカ・South Point Hotel Casino, Las Vegas'
assert _bx.enloc('Hong Kong Convention and Exhibition Centre, Wan Chai, Hong Kong, China') == '香港・Hong Kong Convention and Exhibition Centre, Wan Chai'
print('ボクシングの英語版の会場の国の抜け ok（作業5 35回目）')
assert _bx.prose_venue(['、1戦1勝後に大阪府立体育会館で古川明裕と日本スーパーウェルター級王座決定戦を行い']) == '大阪府立体育会館'
print('ボクシングの本文の会場の頭の「1戦1勝後に」 ok（作業5 35回目）')
assert _b30.kick_div('bellator', 'Bellatorバンタム級', '2014-05-03') == ('bellator', 'Bellator世界バンタム級')
assert _b30.kick_div('bigbang', 'ウェルター級Bigbang', '2024-09-29') == ('bigbang', 'ウェルター級')
print('Bellator・Bigbang の歴代王者の階級 ok')
assert _b30.kick_div('one', 'フライ級', '2026-12-19', 'フライ級・グラップリング(ONEサブミッション・グラップリング)・タイトルマッチ') == ('one', 'ONEフライ級（グラップリング）')
print('ONE の取り込みの王座の階級 ok')
assert _b30.kick_div('grachan', 'GRACHAN バンタム級', '2016-10-10') == ('grachan', 'GRACHANバンタム級')
# Boxing Timeline の索引・選手ページ（sns_boxingtimeline.py。作業9 2026-12-30）：索引の名前・かな・所属・次のページと、選手ページの「アカウント」の欄だけ
import sns_boxingtimeline as _btl
_bi, _bn = _btl.parse_index('<a href="/aikawa-gaku/"><img src=x></a><div><span>名前</span><a href="/aikawa-gaku/">相川 学己</a><span>(</span><span>あいかわ がく</span><span>)</span></div><dt>所属</dt><dd>三迫ボクシングジム</dd><a href="/search/?kana=%E3%81%82&amp;next=ao-tadashi">もっと見る</a>')
assert _bi == [('aikawa-gaku', '相川 学己', 'あいかわ がく', '三迫ボクシングジム')] and _bn.endswith('&next=ao-tadashi'), (_bi, _bn)
assert _btl.parse_boxer('<a href="https://twitter.com/intent/tweet?text=x">t</a><h3>アカウント</h3><dt>Instagram</dt><a href="https://www.instagram.com/takahashi_world/">i</a><a href="https://twitter.com/BoxingTimeline">s</a>') == ('', 'takahashi_world')
print('Boxing Timeline の索引・選手ページ ok')
# シュートボクシングの大会の中の SB アマチュアの試合は消さずに「アマチュア（立ち技）」にする（受け箱 340・341 行。作業5 36回目）
if os.path.exists(_bj):
    _sbj = _json.load(open(_bj, encoding='utf-8'))
    _sbr = {(x[2], x[4]): x[11] for k in ('e10052', 'e10051', 'e10054') for x in _sbj.get(k, [])}
    if _sbr:
        assert _sbr.get(('清水楓眞', '高杉魁')) == 'アマチュア（立ち技）' and _sbr.get(('高杉魁', '近藤大晟')) == 'アマチュア（立ち技）', _sbr
        assert _sbr.get(('小松巌', '大林久志')) == 'アマチュア（立ち技）' and _sbr.get(('玉川和輝', 'ヤン・ジウ')) == 'キック', _sbr
    print('シュートボクシングの大会の中の SB アマチュアの試合 ok（作業5 36回目）')
import methods as _m36
assert _m36.weight('第3試合 ライト級級') == 'ライト級' and _m36.weight('ミニマム（48kg）級・2分3+1R') == 'ミニマム級・2分3+1R'
assert _m36.weight('スーパーフライ級級3回戦') == 'スーパーフライ級・3回戦' and _m36.weight('ライト級・級') == 'ライト級'
print('階級の欄の「級級」「ミニマム（48kg）級」 ok（作業5 36回目）')
assert _m36.weight('80kg契約 総合格闘技ファイト(80kgContract Mixed Martial Arts Fight') == '80kg契約・総合格闘技ファイト'
print('階級の欄の閉じかっこの無い英語の訳 ok（作業5 36回目）')
import build as _b36
assert _b36._sdloc('Budokan HallTokyo, Tokyo, Japan') == 'Budokan Hall, Tokyo, Japan'
assert _b36._sdloc('TroccaderosGold Coast, Australia') == 'Troccaderos, Gold Coast, Australia'
assert _b36._sdloc('BankAtlantic Center, Sunrise, Florida, United States') == 'BankAtlantic Center, Sunrise, Florida, United States'
print('海外の記録サイトの会場名と町の名前のつながり ok（作業5 36回目）')
assert _m36.weight('級フライ級決勝') == 'フライ級・決勝' and _m36.weight('バンタム級(61.2kg級)') == 'バンタム級'
print('階級の欄の頭の「級」・「(61.2kg級)」 ok（作業5 36回目）')
# BOUTREVIEW のキックの取り込みが、手で足した大会（BOUTREVIEW でない出典）を消さないこと（br_prince が止まっていた件。作業5 36回目）
import tempfile as _tf36, boutreview_kick as _brk36
_d36 = _tf36.mkdtemp()
open(os.path.join(_d36, 'events.tsv'), 'w', encoding='utf-8').write('sb_id\tdate\tname\tvenue\turl\n20220227\t2022-02-27\tPRINCE REVOLUTION 27\t大分\thttps://princekickboxing.com/2022/02/10194/\n20211114\t2021-11-14\tPRINCE REVOLUTION 26\t大分\thttps://www.boutreview.com/3/reports/item_63982.html\n')
open(os.path.join(_d36, 'bouts.tsv'), 'w', encoding='utf-8').write('sb_id\tmatch_no\tlabel\ttitle\tfighter1\tgym1\tfighter2\tgym2\twinner\tmethod\tround\ttime\tvideo\n20220227\t1\t\t\tA\t\tB\t\t1\tKO\t1\t1:00\t\n20211114\t1\t\t\tC\t\tD\t\t1\tKO\t1\t1:00\t\n')
_e36, _bb36 = _brk36.keep_manual(_d36, [], [])
assert [e['sb_id'] for e in _e36] == ['20220227'] and [b['fighter1'] for b in _bb36] == ['A'], (_e36, _bb36)
print('BOUTREVIEW のキックの取り込みで手で足した大会を残す ok（作業5 36回目）')
# キックの認定団体の王座は興行の団体が違っても1本の歴代（決め事(u)。kick_title_bodies.tsv。作業5 36回目）
_cj36 = os.path.join(_root, '_site', 'data', 'champs.json')
if os.path.exists(_cj36) and os.path.exists(os.path.join(_root, 'data', 'team', 'work', 'kick_title_bodies.tsv')):
    _c36 = _json.load(open(_cj36, encoding='utf-8'))
    _w36 = [c[0] for c in _c36 if c[1] == 'WBCムエタイ日本スーパーライト級']
    assert len(_w36) == 1 and not any(c[1] == 'スーパーライト級WBCムエタイ日本' for c in _c36), _w36
    print('キックの認定団体の王座の歴代のまとめ ok（作業5 36回目）')
# 新人王戦の同じ日・同じ大会名で、会場の書き方だけ違う大会は1つ（大阪府立体育会館＝ボディメーカーコロシアム＝エディオンアリーナ大阪。作業5 36回目）
_ej36 = os.path.join(_root, '_site', 'data', 'events.json')
if os.path.exists(_ej36):
    _bs36 = [e[0] for e in _json.load(open(_ej36, encoding='utf-8')) if e[2] == 'boxing_shinjinou' and e[1] == '2014-09-14']
    assert len(_bs36) == 1, _bs36
    print('新人王戦の会場の書き方違いの大会のまとめ ok（作業5 36回目）')
# 公式記録は引き分けで王座を得た選手（fixes.tsv の champ_holder）を歴代王者に入れる（受け箱 462 行。作業5 37回目）
if os.path.exists(_cj36):
    _c37 = _json.load(open(_cj36, encoding='utf-8'))
    _h37 = {(c[1], c[3]) for p, d, l in _c37 for c in l if len(c) > 7 and c[7] == '引き分け・王座獲得'}
    assert ('nj10655', '梅沢武彦') in _h37 and ('nk5075', '乱牙') in _h37, _h37
    print('引き分けで王座を得た選手の歴代王者 ok（作業5 37回目）')
# 「セミプロ」のキックの試合は外さない・プロに数える（決め事(s)）。ジュニアセミプロは外す（作業5 37回目）
_ab37 = re.compile(r'アマチュア|アマキック|サマックレン|(?:ジュニア|キッズ|Jr\.?\s*)セミプロ')
_src37 = open(os.path.join(_root, 'build.py'), encoding='utf-8').read()
assert '|セミプロ|' not in _src37 and '(?:ジュニア|キッズ|Jr\\.?\\s*)セミプロ' in _src37
assert not _ab37.search('セミプロキックボクシング 70kg契約 2分3R') and _ab37.search('ジュニアセミプロキックボクシング 40.5kg契約')
print('セミプロの試合を残す ok（作業5 37回目）')
if os.path.exists(_cj36):
    _c37b = _json.load(open(_cj36, encoding='utf-8'))
    assert not any(c[1] == 'アトム級ミネルヴァ' for c in _c37b)
    print('階級と王座の名前の順だけ違う歴代王者のまとめ ok（作業5 37回目）')
# タイトルマッチの引き分けは王者の防衛に数える（ローリー・マクドナルド 2018-05-12 ジョン・フィッチ戦〔引き分け〕。作業5 37回目）
if os.path.exists(_cj36):
    _r37 = [c for p, d, l in _c37b if p == 'bellator' and d == 'Bellator世界ウェルター級' for c in l if c[3] == 'ローリー・マクドナルド']
    assert _r37 and _r37[0][6] >= 2, _r37
    print('タイトルマッチの引き分けの防衛 ok（作業5 37回目）')
# 決まり手の欄の「（延長戦で大沢が勝者扱い）」から王座を得た選手（e20515 全日本キック協会 1971 大沢昇。作業5 37回目）
if os.path.exists(_cj36):
    assert any(c[1] == 'e20515' and c[3] == '大沢昇' for p, d, l in _c37b for c in l), 'e20515'
    print('決まり手の「勝者扱い」から歴代王者 ok（作業5 37回目）')
# 「王座戦」「王者決定戦」「王座認定試合」の勝者も歴代王者に・王者のいない空の歴代は出さない（作業5 37回目）
if os.path.exists(_cj36):
    assert all(l for p, d, l in _c37b), [d for p, d, l in _c37b if not l][:5]
    assert any(c[1] == 'e05120' and c[3] == '森興二' for p, d, l in _c37b for c in l), 'ZST 王者決定戦'
    print('王座戦・王者決定戦の歴代王者と空の歴代 ok（作業5 37回目）')
# 同じ選手が別の日の「王座決定戦」で取り直したのは新しい戴冠（淵上誠 OPBF ミドル級 2011-12-12 と 2012-10-12。作業5 38回目）
if os.path.exists(_cj36):
    _fc = [c for p, d, l in _c37b if p == 'boxing_opbf' and d == 'OPBF東洋太平洋ミドル級' for c in l if c[3] == '淵上誠']
    assert [c[0] for c in _fc] == ['2011-12-12', '2012-10-12'], _fc
    print('王座決定戦で取り直した同じ王者 ok（作業5 38回目）')
# 同じ暫定王者の暫定の防衛は1行にまとめて防衛に数える（クレイジー・キム 日本スーパーウェルター級 2003-04-14 からの暫定。作業5 38回目）
if os.path.exists(_cj36):
    _ck = [c for p, d, l in _c37b if p == 'boxing_japan' and d == '日本スーパーウェルター級' for c in l if c[3] == 'クレイジー・キム' and c[5] == 1]
    assert len(_ck) == 1 and _ck[0][6] >= 5, _ck
    print('暫定王者の暫定の防衛 ok（作業5 38回目）')
# 王座統一戦の引き分けは正規の王者の防衛（末吉大 日本スーパーフェザー級 2017-10-07 からの防衛 4。作業5 38回目）
if os.path.exists(_cj36):
    _sy = [c for p, d, l in _c37b if p == 'boxing_japan' and d == '日本スーパーフェザー級' for c in l if c[3] == '末吉大']
    assert _sy and _sy[0][6] == 4, _sy
    print('王座統一戦の引き分けの防衛 ok（作業5 38回目）')
# 階級の欄の別の王座の名前（RISE世界・S1・WMC日本）を王座に付け、団体の自分の王座の歴代に混ぜない（RISE世界 バンタム級 志朗 2023-03-26 が RISE の王座の歴代に混ざっていた。作業5 38回目）
if os.path.exists(_cj36):
    _sr = [c for p, d, l in _c37b if p == 'rise' and d == 'RISE世界バンタム級' for c in l if c[3] == '志朗']
    assert _sr and _sr[0][0] == '2023-03-26', _sr
    print('階級の欄の別の王座の名前 ok（作業5 38回目）')
# キックの認定団体の歴代の見出しは認定団体の名前（決め事(aa)。KICK_BODY_KEY。表に無い「階級＋認定団体」も。作業5 39回目）
if os.path.exists(_cj36):
    _c39 = _json.load(open(_cj36, encoding='utf-8'))
    _k39 = {(c[0], c[1]) for c in _c39}
    assert ('wbc_muaythai', 'WBCムエタイ日本スーパーライト級') in _k39 and ('minerva', 'ミネルヴァアトム級') in _k39, sorted(k for k in _k39 if 'ミネルヴァ' in k[1] or 'WBCムエタイ日本スーパーライト' in k[1])
    assert not any(c[0] != 'wmc_japan' and c[1] == 'WMC日本ウェルター級' for c in _c39)
    if os.path.exists(os.path.join(_root, '_site', 'data', 'meta.json')):
        _pl39 = _json.load(open(os.path.join(_root, '_site', 'data', 'meta.json'), encoding='utf-8')).get('plabel', {})
        assert _pl39.get('minerva') == 'ミネルヴァ' and _pl39.get('wbc_muaythai') == 'WBCムエタイ', (_pl39.get('minerva'), _pl39.get('wbc_muaythai'))
    print('キックの認定団体の歴代の見出し ok（作業5 39回目）')
# 所属の名前のくらべで「–」「—」も「-」と同じ（作業10 の頼み。作業5 39回目）
_src39 = open(os.path.join(_root, 'build.py'), encoding='utf-8').read()
assert "[\\s.．・･\\-‐‑‒–—―−/]" in _src39
# same_person.tsv の名前の組（sp_group）。fixes・gyms の名前の行の当て方に使う（作業4 の頼み。作業5 39回目）
sys.path.insert(0, _root)
import build as _b39
_sp39 = [(r['name'], r['to']) for r in _b39.read_tsv(os.path.join(_root, 'data', 'same_person.tsv')) if r.get('name') and r.get('to') and r['name'].replace(' ', '') != r['to'].replace(' ', '')]
if _sp39:
    _a39, _t39 = _sp39[0]
    assert _t39.replace(' ', '').replace('　', '') in _b39.sp_group(_a39) and _a39.replace(' ', '').replace('　', '') in _b39.sp_group(_t39)
print('所属の「–」・same_person の名前の組 ok（作業5 39回目）')
# 「…タイトルマッチ前哨戦」「ノンタイトルマッチ」の勝者は歴代王者に入れない（作業5 39回目）
if os.path.exists(_cj36):
    _c39b = _json.load(open(_cj36, encoding='utf-8'))
    assert not any('前哨' in x[1] or x[1].endswith('ノン') or '準決勝' in x[1] or 'ブロック' in x[1] for x in _c39b), [x[:2] for x in _c39b if '前哨' in x[1] or x[1].endswith('ノン')]
    print('前哨戦・ノンタイトルマッチを歴代王者に入れない ok（作業5 39回目）')
    _h39 = [c for p, d, l in _c39b if p == 'heat' and d == 'ライト級キックルール' for c in l if c[3] == '皇治']
    assert _h39 and _h39[0][6] >= 1, _h39   # 2015-11-29「キックルールタイトルマッチ・ISKAライト級世界前哨戦」は防衛
    assert not any(c[3] == '隆聖' for p, d, l in _c39b if p == 'krush' and d == 'Krush -53kg' for c in l)   # 「王座決定戦・出場者決定戦」
# MMA とほかの競技の王座がまざっていた歴代を競技で分ける（GLADIATOR のウェルター級のグラップリングの王者。作業5 39回目）
if os.path.exists(_cj36):
    _c39c = {(p, d): l for p, d, l in _json.load(open(_cj36, encoding='utf-8'))}
    assert ('gladiator', 'ウェルター級（グラップリング）') in _c39c and not any(c[3] == '森戸新士' for c in _c39c.get(('gladiator', 'ウェルター級'), [])), [k for k in _c39c if k[0] == 'gladiator']
    print('MMA とほかの競技の王座の歴代を分ける ok（作業5 39回目）')
# 歴代王者の見出しに冠スポンサー（「…presents」）を入れない。KNOCK OUT-RED ライト級は1本（作業1 の受け箱 565行・作業5 40回目）
if os.path.exists(_cj36):
    _c40 = _json.load(open(_cj36, encoding='utf-8'))
    assert not any('presents' in d.lower() for p, d, l in _c40), [d for p, d, l in _c40 if 'presents' in d.lower()]
    _k40 = [c[3] for p, d, l in _c40 if p == 'knockout' and d == 'ライト級KNOCK OUT-RED' for c in l]
    assert 'ゴンナパー・ウィラサクレック' in _k40 and '重森陽太' in _k40, _k40
    print('歴代王者の冠スポンサー ok（作業5 40回目）')
# 入賞の空の所属を、同じ大会の同じ選手の試合の所属で入れる（作業8 の頼み・作業5 40回目）
assert '入賞の空の所属を、同じ大会の同じ選手の試合の所属で入れた' in open(os.path.join(_root, 'build.py'), encoding='utf-8').read()
_pd40 = os.path.join(_root, '_site', 'pd')
if os.path.isdir(_pd40) and os.path.exists(os.path.join(_root, '_site', 'data', 'bouts.json')):
    _bo40 = _json.load(open(os.path.join(_root, '_site', 'data', 'bouts.json'), encoding='utf-8'))
    _n40 = 0
    for _f40 in os.listdir(_pd40)[:3000]:
        _rows40 = _bo40.get(_f40[:-5]) or []
        if not _rows40:
            continue
        _g40 = {}
        for _r in _rows40:
            for _i, _j in ((1, 16), (3, 17)):
                if len(_r) > _j and _r[_i] and (_r[_j] or '').strip():
                    _g40.setdefault(_r[_i], set()).add(_r[_j].strip())
        for _p in _json.load(open(os.path.join(_pd40, _f40), encoding='utf-8')):
            if len(_p) > 5 and _p[5] and not (_p[3] or '').strip() and len(_g40.get(_p[5], ())) == 1:
                _n40 += 1
    assert _n40 < 50, _n40
    print('入賞の所属を同じ大会の試合の所属で ok（作業5 40回目）')
# fixes.tsv の champ_holder の「名前（暫定）」は暫定王者として歴代に（英雄伝説 2014 佐藤嘉洋。作業3 の頼み・作業5 40回目）
if os.path.exists(_cj36):
    _s40 = [c for p, d, l in _json.load(open(_cj36, encoding='utf-8')) for c in l if c[1] == 'ovk20140517' and c[3] == '佐藤嘉洋']
    assert _s40 and _s40[0][5] == 1, _s40
    print('champ_holder の暫定 ok（作業5 40回目）')
# アマの MMA の入賞の区分は podium.tsv のまま（JMMAF の「フェザー級 MainTournament A」などが「フェザー級」に縮まない。受け箱 584 行・作業5 41回目）
assert 'PODIUM_RAW_MMA' in open(os.path.join(_root, 'build.py'), encoding='utf-8').read()
if os.path.isdir(_pd40):
    _jm41 = [x[0] for f in os.listdir(_pd40) for x in (_json.load(open(os.path.join(_pd40, f), encoding='utf-8')) if f.startswith('e0989') else [])]
    if _jm41:
        assert any('MainTournament' in d or 'OpenTournament' in d or 'トーナメント' in d for d in _jm41), _jm41[:10]
    print('アマの MMA の入賞の区分 ok（作業5 41回目）')
# 新人王戦の予選の別の夜を1つの大会にまとめない（1965-09-06 と 09-09、2007-04-02 と 04-03。作業5 41回目）
_ej41 = os.path.join(_root, '_site', 'data', 'events.json')
if os.path.exists(_ej41):
    _ids41 = {e[0] for e in _json.load(open(_ej41, encoding='utf-8'))}
    assert {'bs1965-09-06', 'bs1965-09-09', 'bs2007-04-03'} <= _ids41, [k for k in ('bs1965-09-06', 'bs1965-09-09', 'bs2007-04-03') if k not in _ids41]
    print('新人王戦の別の夜を分ける ok（作業5 41回目）')
# パラエストラのブログの入賞：同じ大会・同じ区分の優勝・準優勝に、同じ所属の英字の名前の人がもういれば足さない（JHOOD 2024 田中亮＝Tanaka Ryou。作業8 39回目）
_hv39 = {'spot': {(_pn._divk('Male Blue Master 4 Feather'), '1', _pn.gkey('Paraestra Kawasaki'))}}
assert _pn._divk('男性マスター4青帯フェザー級') == _pn._divk('Male Blue Master 4 Feather'), (_pn._divk('男性マスター4青帯フェザー級'), _pn._divk('Male Blue Master 4 Feather'))
assert _pn.same_spot({'spot': {(_pn._divk('マスター4青帯 フェザー級'), '1', _pn.gkey('パラエストラ川崎'))}}, ('男性マスター4青帯フェザー級', '1', '田中亮', 'パラエストラ川崎'))
assert not _pn.same_spot({'spot': {(_pn._divk('マスター4青帯 フェザー級'), '3', _pn.gkey('パラエストラ川崎'))}}, ('男性マスター4青帯フェザー級', '3', '田中亮', 'パラエストラ川崎'))
print('パラエストラのブログの入賞の二重（英字の名前） ok（作業8 39回目）')
# data/gyms.tsv の行のボクシングの海外の選手の国名（女子の世界戦の相手 イタリア・メキシコ）も所属に出す（作業5 41回目）
_bj41 = os.path.join(_root, '_site', 'data', 'bouts.json')
if os.path.exists(_bj41):
    _b41 = _json.load(open(_bj41, encoding='utf-8')).get('bx2026-12-24') or []
    assert any(len(b) > 17 and b[4] == 'ステファニー・シルバ' and b[17] == 'イタリア' for b in _b41), [b[:5] + b[16:18] for b in _b41]
    print('ボクシングの海外の選手の国名（gyms.tsv の行） ok（作業5 41回目）')
# 所属の頭の年齢「27=タイ」を外してから国名だけの所属を空にする・ポルトガル・ベラルーシ・ニュージーランド・ブルガリアも国名（作業7 の気づき・作業5 43回目）。
# ボクシングの大会（bx・bj・bo・bs）の海外の選手の国名はそのまま（上の 41回目）
if os.path.exists(_bj41):
    _b43 = _json.load(open(_bj41, encoding='utf-8'))
    _c43 = re.compile(r'(?:タイ|ポルトガル|ベラルーシ|ニュージーランド|ブルガリア|フランス|韓国|中国|ブラジル|オランダ|アメリカ|ロシア|イギリス)')
    _x43 = [(k, g) for k, L in _b43.items() if not re.match(r'b[xjos]\d', k) for b in L for g in b[16:18] if isinstance(g, str) and _c43.fullmatch(g)]
    assert not _x43, _x43[:10]
    print('ボクシング以外の国名だけの所属を出さない（「27=タイ」） ok（作業5 43回目）')
# venue_aliases の name がそろえたあとの書き方の行・市区の名前の要る会場の行もそのまま to にする（2回通しても変わらない。作業5 43回目）
_ev43 = [{'venue': '大阪府大阪市・阿倍野区民センター大ホール'}, {'venue': '東京・中央区立総合スポーツセンター'}]
_al43 = [('大阪府大阪市・阿倍野区民センター大ホール', '大阪・阿倍野区民センター'), ('東京・中央区立総合スポーツセンター', '東京・中央区総合スポーツセンター')]
_ven.unify(_ev43, _al43)
assert [e['venue'] for e in _ev43] == ['大阪・阿倍野区民センター', '東京・中央区総合スポーツセンター'], _ev43
assert _ven.unify(_ev43, _al43) == 0, _ev43
print('会場のそろえの別名（そろえたあとの書き方・市区の要る会場） ok（作業5 43回目）')
# HOOST CUP の票の読み違い：「判定-3-0 (30-27/…)」・【ドロー】「3R 判定 本戦1-0 (…) 延長1-0」（作業1 の受け箱 643・作業5 44回目）
import hoostcup as _hc44
from rise import parse_method as _pm44
assert _pm44('判定-3-0 (30-27/30-27/30-27)')[0] == '判定3-0'
assert _pm44(_hc44.norm_mt('3R 判定 本戦1-0 (30-30/29-29/30-29) 延長1-0'), '51Kg契約3分3R(延長1R)')[:2] == ('延長判定1-0', '4')
assert _pm44(_hc44.norm_mt('判定3-0 (30-27/30-26/30-26)'))[0] == '判定3-0'
print('HOOST CUP の「判定-3-0」・本戦と延長の票 ok（作業5 44回目）')
# 今後の予定のカードの名前の頭の「1: 」「2: 」（赤・青の番号）を外す（PANCRASE BLOOD. 13。作業5 45回目）
assert upcoming.clean_fighter('1: 猿魔') == '猿魔' and upcoming.clean_fighter('2：小沼 魁成') == '小沼 魁成' and upcoming.clean_fighter('1. 甲') == '甲'
print('予定のカードの名前の番号 ok（作業5 45回目）')
# JBJJF の小さな区分の取り込みの区分の鍵：「(No-Gi)」「ノーギ(No-Gi)」はノーギの区分（道着の区分と同じ鍵にしない。作業5 46回目）
assert _jsm.divk('(No-Gi)マスター2紫帯フェザー級（-67.5kg）・柔術') == _jsm.divk('ノーギ(No-Gi)マスター2紫帯フェザー級（-67.5kg）') == 'ノーギマスター2紫帯フェザー級'
assert _jsm.divk('マスター2紫帯フェザー級（-70kg）・柔術') == 'マスター2紫帯フェザー級'
# 階級の「126ポンド(フェザー級)契約」の階級を取ったあとの「()」（作業5 46回目）
assert _methods.weight('126ポンド(フェザー級)契約 3分5R') == 'フェザー級・126ポンド契約'
print('JBJJF の区分の鍵のノーギ・階級の空のかっこ ok（作業5 46回目）')
# JBJJF の3人の区分で1回戦の1試合が欠場：のこりの1回戦と決勝（同じ2人の再戦）を入れる（e08497。作業8 の受け箱 659。作業5 46回目）
_mk46 = lambda no, a, b, w, r: {'division': 'D', 'n': 3, 'match_no': no, 'f1': a, 'f2': b, 'winner': w, 'round': r}
assert [(b['match_no'], b['final']) for b in _jsm.trios([_mk46(37, '大石', '加藤', '2', '1回戦'), _mk46(38, '吉永（欠場）', '大石', '', '1回戦'), _mk46(47, '加藤', '大石', '2', '決勝')])] == [(37, False), (47, True)]
assert [(b['match_no'], b['final']) for b in _jsm.trios([_mk46(1, 'A', 'B', '1', '1回戦'), _mk46(2, 'B', 'C', '2', '1回戦'), _mk46(3, 'A', 'C', '1', '決勝')])] == [(1, False), (2, False), (3, True)]
assert _jsm.trios([_mk46(1, 'A', 'B', '1', '1回戦'), _mk46(2, 'C欠場', 'D欠場', '', '1回戦'), _mk46(3, 'A', 'C', '1', '決勝')]) == []
print('JBJJF の3人の区分の欠場と再戦 ok（作業5 46回目）')
# 決め事(bf)：ほかの人の build.py の直し（作業5 2027-01-01）
# ①静的ページの入賞の所属も GNAME（所属の書き方のそろえ）を通す（build.py の podium_html。作業7 40回目）
_g0 = _b125.GNAME
_b125.GNAME = lambda x: 'そろえた' + x if x else x
try:
    _ph = _b125.podium_html([['Adult Blue Light', '1', '山田太郎', 'ジムA', '', '']])
    assert '<td>そろえたジムA</td>' in _ph and '優勝' in _ph, _ph
finally:
    _b125.GNAME = _g0
# ②記事から毎日読む JBJJF の入賞（data/auto/jbjjf/podium.tsv）にも data/matchlog/podium_fix.tsv の順位を当てる（作業8 2027-01-01）。
#   podium_fix の行の大会（tid の公式の住所）が毎日の入賞にあるのに、区分・名前の行が無い（黙って当たらない）ことが無いこと
_d0 = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')
_rdq = lambda p: list(_csv.DictReader(open(p, encoding='utf-8'), delimiter='\t', quoting=_csv.QUOTE_NONE))
_tid0 = {(t.get('official_url') or '').strip(): t.get('tid') for t in _rdq(os.path.join(_d0, 'matchlog', 'tournaments.tsv')) if (t.get('official_url') or '').strip()}
import collections as _col0   # noqa: E402
_ajk = _col0.defaultdict(set)
for _r in _rdq(os.path.join(_d0, 'auto', 'jbjjf', 'podium.tsv')):
    if _tid0.get((_r.get('source_url') or '').strip()):
        _ajk[_tid0[(_r.get('source_url') or '').strip()]].add((_r.get('division'), _r.get('name_ja') or _r.get('name_en')))
_pfm = [(r['tid'], r['division'], r['name']) for r in _rdq(os.path.join(_d0, 'matchlog', 'podium_fix.tsv')) if r['tid'] in _ajk and (r['division'], r['name']) not in _ajk[r['tid']]]
assert not _pfm, _pfm
# ③data/en_links_manual.tsv の手の行の所属（正規表現）が読めること（読めない行は build.py が黙って飛ばす。作業10 2026-12-31 31回目）
for _m in _rdq(os.path.join(_d0, 'en_links_manual.tsv')):
    re.compile(_m.get('team') or '.')
print('ほかの人の build.py の直し（入賞の所属のそろえ・毎日の入賞の順位の直し・つなぐ表の手の行） ok（決め事(bf)。作業5）')
# data/podium_ids.tsv の行（入賞を選手番号のページへ付ける手の表）が、作ったサイトの大会の入賞（_site/pd/大会.json）でその番号に付いていること（作業5 2027-01-01。_site が無いときは見ない）
_pdd = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '_site', 'pd')
if os.path.isdir(_pdd):
    for _r in _rdq(os.path.join(_d0, 'podium_ids.tsv')):
        _pf = os.path.join(_pdd, (_r.get('event_id') or '').strip() + '.json')
        if (_r.get('event_id') or '').strip() and os.path.exists(_pf):
            import json as _jpd   # noqa: E402
            _ps = [p for p in _jpd.load(open(_pf, encoding='utf-8')) if p[2] == _r['name']]
            assert _ps and all(len(p) > 5 and p[5] == _r['fighter_id'] for p in _ps if _r['division'] in p[0]), (_r, _ps)
print('入賞を選手番号のページへ付ける表（podium_ids.tsv） ok（作業5）')
# RIZIN の結果一覧に「YYYY年M月D日」が無く「12月31日(木)に…にて開催される『大会名』」だけのとき、記事の公開日と曜日で年を決める。
# 「第N試合」の無い見出し（RIZIN甲子園の決勝・狼煙三番勝負）も読む（超RIZIN.6。作業5 2027-01-01）
_rz = ('<h1>『X presents 超RIZIN.6 祭り』試合結果一覧</h1><div data-href="https://jp.rizinff.com/_ct/1"\n\t\tdata-pubdate="2027-01-01"></div>'
       '<p>第1試合／A vs. B</p><p>RIZIN MMAルール：5分 3R（61.0kg）</p><p>（LOSE）梅野源治   vs. 井原良太郎  （WIN）</p><p>3R 判定（0-3）</p>'
       '<p>DELiGHTWORKS presents RIZIN甲子園 2026 決勝戦／松尾 vs. 金子</p><p>RIZIN甲子園 MMA特別ルール：5分2R（61.0kg）</p>'
       '<p>（LOSE）松尾クリスチャンアキラ   vs. 金子蒼空  （WIN）</p><p>2R 判定（0-3）</p>'
       '<p>12月14日（月）8時よりチケット販売『X presents 超RIZIN.6 祭り』</p>'
       '<p>12月31日(木)にバンテリンドーム ナゴヤにて開催される『X presents 超RIZIN.6 祭り』のPPV</p>')
ev, b = rizin.parse(_rz, 'https://jp.rizinff.com/_ct/1')
assert ev and ev['date'] == '2026-12-31' and ev['venue'] == 'バンテリンドーム ナゴヤ', ev
assert len(b) == 2 and b[1]['match_no'] == '' and b[1]['weight'] == '61.0kg・RIZIN甲子園2026 決勝戦・RIZIN甲子園 MMA特別ルール：5分2R' and b[0]['weight'] == '61.0kg・RIZIN MMAルール：5分 3R' and b[1]['time'] == '5:00', b
assert rizin.parse(_rz.replace('(木)', '(金)'), 'https://jp.rizinff.com/_ct/1')[0] is None   # 曜日が合わなければ取り込まない
print('RIZIN の年の無い日付・第N試合の無い見出し ok（作業5）')
_rz2 = _rz.replace('<p>第1試合／A vs. B</p>', '<p>第1試合／RIZINフェザー級タイトルマッチ A vs. B</p><p>フェザー級タイトルマッチ</p>')
assert rizin.parse(_rz2, 'https://jp.rizinff.com/_ct/1')[1][0]['weight'] == '61.0kg・RIZINフェザー級タイトルマッチ RIZIN MMAルール：5分 3R'   # 歴代王者を前からの RIZIN の王座につなぐ
print('RIZIN のタイトルマッチの見出し ok（作業5）')
_rz3 = _rz.replace('<p>3R 判定（0-3）</p>', '<p>3R終了（ノーコンテスト：体重超過）</p>', 1).replace('（LOSE）梅野源治   vs. 井原良太郎  （WIN）', '（-）梅野源治   vs. 井原良太郎  （-）')
_b3 = rizin.parse(_rz3, 'https://jp.rizinff.com/_ct/1')[1][0]
assert (_b3['winner'], _b3['method']) == ('nc', 'ノーコンテスト（体重超過）'), _b3
print('RIZIN の「3R終了（ノーコンテスト：体重超過）」 ok（作業5）')
import tempfile as _tf5
_p5 = os.path.join(_tf5.mkdtemp(), 'x.tsv')
open(_p5, 'w', encoding='utf-8').write('a\tb\n村上\x08彗\tX\x7fY\n')
assert _b30.read_tsv(_p5) == [{'a': '村上彗', 'b': 'XY'}], _b30.read_tsv(_p5)
print('read_tsv が見えない制御文字を外す ok（受け箱 729・作業5）')
import boxing_meikan_gym as _bmg5
assert (_bmg5.part_gym('東京に移住したワタナベジムに'), _bmg5.part_gym('親和ジムと改称した'), _bmg5.part_gym('協栄')) == ('ワタナベ', '親和', '協栄')
print('名鑑の移籍の文の所属の切れ端 ok（作業5）')

# ボクシングの自動の取り込みで、前の表に手で足した出典の住所・票・R・KO の時間を残す（fetchers/boxing_japan.py keep_old。作業5 2027-01-01 51回目）
import boxing_japan as _bj51   # noqa: E402
_o51 = [{'date': '2000-04-02', 'fighter1': '中野博', 'fighter2': '姜必求', 'winner': '1', 'method': '判定', 'round': '', 'time': '', 'url': 'https://ja.wikipedia.org/wiki/a'},
        {'date': '2000-04-03', 'fighter1': 'A', 'fighter2': 'B', 'winner': '1', 'method': 'KO', 'round': '3', 'time': '', 'url': 'u'}]
_q51 = [{'date': '2000-04-02', 'fighter1': '姜必求', 'fighter2': '中野博', 'winner': '2', 'method': '判定3-0', 'round': '12', 'time': '', 'url': 'https://ja.wikipedia.org/wiki/a https://boxinglib.com/x'},
        {'date': '2000-04-03', 'fighter1': 'A', 'fighter2': 'B', 'winner': '2', 'method': '判定3-0', 'round': '10', 'time': '1:00', 'url': 'v'}]
assert _bj51.keep_old(_o51, _q51) == 1
assert _o51[0]['method'] == '判定3-0' and _o51[0]['round'] == '12' and _o51[0]['url'].endswith('boxinglib.com/x')
assert _o51[1]['method'] == 'KO' and _o51[1]['url'] == 'u' and _o51[1]['time'] == ''   # 勝者が違う前の行は使わない
_o51b = [{'date': '1973-06-17', 'fighter1': '花形進', 'fighter2': '中田三喜雄', 'winner': '1', 'method': '判定3-0', 'round': '10', 'time': '', 'url': 'u', 'venue': '富山', 'tnote': '', 'gym1': '', 'gym2': ''}]
_q51b = [{'date': '1973-06-17', 'fighter1': '花形進', 'fighter2': '中田三喜雄', 'winner': '1', 'method': '判定3-0', 'round': '10', 'time': '', 'url': 'u', 'venue': '富山・富山市体育館', 'tnote': '花形進が初防衛', 'gym1': '所属ジム不明', 'gym2': '船橋'}]
assert _bj51.keep_old(_o51b, _q51b) == 1 and _o51b[0]['venue'] == '富山・富山市体育館' and _o51b[0]['tnote'] == '花形進が初防衛' and _o51b[0]['gym1'] == '' and _o51b[0]['gym2'] == ''
print('ボクシングの自動の取り込みで前の表の住所・票・詳しい会場・備考を残す ok（作業5）')
# JBJJF の参加3人の区分で決勝が表から読めない形（1試合目の敗者の欄に「3rd Place」）に決勝を足す jbjjf_small.trios_nofinal（作業8 2027-01-01。決め事(bf)で作業5 がテストを足した）
import jbjjf_small as _js
_l = [dict(division='D', n=3, f1='A', f2='B', winner='1', match_no='1', champ='A', second='C'), dict(division='D', n=3, f1='B', f2='C', winner='2', match_no='2', champ='A', second='C')]
assert [(x['match_no'], x['f1'], x['f2'], x['winner'], x['final']) for x in _js.trios_nofinal(_l)] == [('1', 'A', 'B', '1', False), ('2', 'B', 'C', '2', False), ('2F', 'A', 'C', '1', True)]
assert _js.trios_nofinal([dict(x, champ='') for x in _l]) == [] and _js.trios_nofinal([dict(x, second='B') for x in _l]) == []   # 見出しの優勝・準優勝が無い・2試合の勝者と違うときは足さない
print('JBJJF の3人の区分の決勝（trios_nofinal） ok（作業8・作業5）')
# data/cancelled_bouts.tsv の中止の試合に、今後の予定のカードでも【中止】を付ける（build.py の cancel_upcoming。作業5 2027-01-01 53回目）
_bs53 = open(os.path.join(_root, 'build.py'), encoding='utf-8').read()
_i53 = _bs53.index('def cancel_upcoming')
_ns53 = {'re': re}
exec(_bs53[_i53:_bs53.index('\ndef ', _i53 + 5)], _ns53)
_u53 = [{'d': '2027-01-16', 'c': [['若松 佑弥', 'A'], ['B', 'C', '3R'], ['D', 'E', '【中止】x']]}, {'d': '2027-02-01', 'c': [['若松佑弥', 'A', '']]}]
assert _ns53['cancel_upcoming'](_u53, [{'event_id': 'a-one-20270116-x', 'fighter1': 'A', 'fighter2': '若松佑弥'}, {'event_id': 'k1g1', 'fighter1': 'C', 'fighter2': 'B'},
                                       {'event_id': 'k1g2', 'fighter1': 'D', 'fighter2': 'E'}], {}) == 2
assert _u53[0]['c'] == [['若松 佑弥', 'A', '【中止】'], ['B', 'C', '【中止】3R'], ['D', 'E', '【中止】x']] and _u53[1]['c'] == [['若松佑弥', 'A', '']]   # 日付の違う大会には付けない
print('中止の試合を今後の予定のカードに（cancel_upcoming） ok（作業5）')
# 判定の数字を勝った側を先に（build.py の winner_first_votes）。採点が3つ並ぶ形は全部の組をそろえて入れ替える（作業5 2027-01-01 53回目）
_i53b = _bs53.index('def winner_first_votes')
exec(_bs53[_i53b:_bs53.index('\ndef ', _i53b + 5)], _ns53)
_wv = _ns53['winner_first_votes']
assert [_wv(x) for x in ('判定 19-20 18-20 18-19', '判定 20-18 20-18 20-19', '判定 20-19 19-20 20-19', '判定0-3', '判定3-0（18-20・18-20・18-20）', '判定 30-27', '判定2-1 (19-19 x3)', '一本')] == \
    ['判定20-19 20-18 19-18', '判定 20-18 20-18 20-19', '判定 20-19 19-20 20-19', '判定3-0', '判定3-0（18-20・18-20・18-20）', '判定30-27', '判定2-1 (19-19 x3)', '一本']
print('判定の数字を勝った側を先に（winner_first_votes） ok（作業5）')

# 柔術・グラップリングの「ポイントx-y」は勝った側を先に（build.py の最後の段。作業8 2027-01-01）：作ったサイトに、勝者がいて負けた側の数が先の試合が無いこと。
# 区分名に英語の残り（bjj.space の写しの「(30+) / Blue / Feather」）が無いこと
_p = os.path.join(here, '..', '_site', 'data', 'bouts.json')
if os.path.exists(_p):
    import json as _json
    _B = _json.load(open(_p, encoding='utf-8'))
    _bad = [(_k, _b0[0], _b0[6]) for _k, _bl in _B.items() for _b0 in _bl if len(_b0) > 11 and _b0[11] in ('柔術', 'グラップリング') and _b0[5] in (1, 2)
            and (_m0 := re.fullmatch(r'ポイント(\d+)-(\d+)(?:[・ ]アドバンテージ ?\d+-\d+)?(?:（延長）)?', str(_b0[6]))) and int(_m0[1]) < int(_m0[2])]
    assert not _bad, _bad[:5]
    _bad = [(_k, _b0[0], _b0[9]) for _k, _bl in _B.items() for _b0 in _bl if len(_b0) > 11 and _b0[11] in ('柔術', 'グラップリング') and re.search(r'\(\d+\+\) / [A-Z]', _b0[9] or '')]
    assert not _bad, _bad[:5]
    print('柔術のポイントの数を勝った側を先に・区分名の英語の残り ok（作業8）')
sys.path.insert(0, os.path.join(here, '..'))
from divja import div_ja as _dj8
assert _dj8('Juvenile boys / -69 kg (Light) / White / Juvenile 1 & 2') == 'ジュブナイル白帯 ライト級' and _dj8('Male / Master 1 (30+) / Blue / Feather') == 'マスター1青帯 フェザー級'
print('区分名のかっこの中の階級（div_ja） ok（作業8）')
# 判定の採点の書き方の揺れをそろえる（methods.judge_shape。ビルドの最後の段で勝者のいる試合に。作業5 2027-01-01 55回目）
import methods as _m55
assert _m55.judge_shape('判定3-0 (30-28,30-29,30-27)') == '判定3-0（30-28・30-29・30-27）'
assert _m55.judge_shape('ポイント判定6-11') == 'ポイント判定11-6' and _m55.judge_shape('判定30-25') == '判定（30-25）' and _m55.judge_shape('判定1-2') == '判定1-2'   # 作業5 59回目
assert _m55.judge_shape('判定25-30') == '判定（30-25）' and _m55.judge_shape('判定3-0') == '判定3-0' and _m55.judge_shape('ポイント判定11-6') == 'ポイント判定11-6'   # 作業5 62回目
assert _m55.draw_shape('引き分け（判定・負傷1-1）') == '引き分け（負傷判定1-1）' and _m55.draw_shape('負傷引き分け') == '引き分け（負傷）' and _m55.draw_shape('負傷引き分け（反則打）') == '引き分け（負傷・反則打）'   # 作業5 62回目
assert _m55.judge_shape('延長2回判定3-0') == '延長判定3-0（延長2回）' and _m55.judge_shape('延長5回判定') == '延長判定（延長5回）'
assert _m55.judge_shape('延長判定（2-1 10:9/9:10/10:9）') == '延長判定2-1（10-9・9-10・10-9）'
assert _m55.judge_shape('延長判定（3-0 10:9/10:9/10:9/）') == '延長判定3-0（10-9・10-9・10-9）'
assert _m55.judge_shape('判定3-0（A:20-18 B:20-18 C:20-18）') == '判定3-0（20-18・20-18・20-18）'
assert _m55.judge_shape('判定 A:10-9 B:10-9 C:10-9') == '判定3-0（10-9・10-9・10-9）'
assert _m55.judge_shape('判定3-0 ※3者とも20－18') == '判定3-0（三者とも20-18）'
assert _m55.judge_shape('判定3-0 ※30-27.29-28.29-28.') == '判定3-0（30-27・29-28・29-28）'
assert _m55.judge_shape('判定2-0 (岩永30-29/中川30-30/井上30-29)') == '判定2-0（岩永30-29・中川30-30・井上30-29）'
assert _m55.judge_shape('本戦判定（0-3(ジャッジ判定)）') == _m55.judge_shape('ジャッジ判定（本戦判定3-0）') == '判定3-0（ジャッジ判定）'
assert _m55.judge_shape('ポイント0-0・レフェリー判定') == 'レフェリー判定（ポイント0-0）'  # 作業5 56回目
assert _m55.judge_shape('判定（本戦0-2）') == '判定2-0（本戦）'
assert _m55.judge_shape('判定3-0 (20-18・19-19マスト関原)') == '判定3-0（20-18・19-19マスト関原）'   # かっこだけ全角に
for _s55 in ('判定3-0 (30-28,30-28,30-27.5)', '判定（20-17、20-18、18-19）', '判定2－0 ※10－9、10－9、10－10（AD江川）',
             '延長判定（3-0 本戦29:29/29:29/29:29 延長10:9/10:9/10:9）', '判定3-0（30-28・30-28・29-28）', '判定3-0', 'KO（パンチ）'):
    assert _m55.judge_shape(_s55) == _s55, _s55
assert _m55.judge_shape('延長2回 判定3-0') == '延長判定3-0（延長2回）' and _m55.judge_shape('判定 エキストラポイント 1－0') == 'エキストラポイント1-0'
assert _m55.judge_shape('延長判定勝ち') == '延長判定' and _m55.judge_shape('延長判定3-0 ※三者とも10-9（本戦29-29、29-30、29-28）') == '延長判定3-0（三者とも10-9。本戦29-29・29-30・29-28）'
assert _m55.judge_shape('判定（28-26・28-25・28-25）') == '判定（28-26・28-25・28-25）'   # 票を外した行に票を作らない（作業1 の頼み）
assert _m55.judge_shape('テクニカル判定20-17 20-18 20-17') == 'テクニカル判定3-0（20-17・20-18・20-17）' and _m55.judge_shape('判定 延長２－１') == '延長判定2-1' and _m55.judge_shape('レフェリー判定 0-0 adv. 0-0') == 'レフェリー判定（ポイント0-0・アドバンテージ0-0）'
assert _m55.judge_shape('判定R延長3-0') == '延長判定3-0' and _m55.judge_shape('判定 延長R') == '延長判定'
print('判定の採点の書き方の揺れ（judge_shape） ok（作業5）')
# 会場の分からない日本王座・OPBF の試合を、同じ日の海外の会場の大会に入れない（build.py の BX_ABROAD。作業5 2027-01-01 54回目）
_p54 = os.path.join(_root, '_site', 'data', 'events.json')
if os.path.exists(_p54):   # サイトを作る前の自己チェック（Actions）では飛ばす
    import json as _json
    _ev54 = {e[0]: e for e in _json.load(open(os.path.join(_root, '_site', 'data', 'events.json'), encoding='utf-8'))}
    _bo54 = _json.load(open(os.path.join(_root, '_site', 'data', 'bouts.json'), encoding='utf-8'))
    _JT54 = re.compile(r'^(?:OPBF東洋太平洋・)?日本')
    for _k54, _e54 in _ev54.items():
        if _k54[:2] in ('bx', 'bo') and _e54[4] and re.match(r'(韓国|タイ|アメリカ|アルゼンチン|インドネシア|メキシコ|フィリピン)', _e54[4]):
            assert not any(_JT54.match(r[13] or '') for r in _bo54.get(_k54, [])), _k54   # 日本王座の試合は海外の大会に無い
    assert [r[2] for r in _bo54['bo1984-10-07']] == ['亀田昭雄'] and _ev54['bo1984-10-07-2'][4].startswith('インドネシア')
    print('会場の分からない日本王座・OPBF の試合を海外の大会に入れない（BX_ABROAD） ok（作業5）')

# キックの取り込みの階級の読み方（build.kick_weight。作業1 2027-01-01 の直し。テストは作業5 2027-01-02 56回目）
import build as _b56   # noqa: E402
assert _b56.kick_weight('69Kg契約3分3R', '') == '69kg契約3分3R'
assert _b56.kick_weight('3分3R', '58.5kg契約') == '58.5kg契約'
assert _b56.kick_weight('', 'オープニングファイト第1試合 【64kg契約 / 3分3R・延長1R】') == '64kg契約 / 3分3R・延長1R'
assert _b56.kick_weight('', 'オープニングファイト第1試合&lt;br&gt;Krush -53kg Fight') == 'Krush -53kg Fight'
assert _b56.kick_weight('', 'プレリミナリーファイト第1試合◎Krush -53kg Fight') == 'Krush -53kg Fight'
assert _b56.kick_weight('', 'メインイベント[第11試合] 57kg契約') == '57kg契約'
assert _b56.kick_weight('', '(第9試)/フェザー級') == ''
assert _b56.kick_weight('', 'オープニングファイト253kg契約') == ''
assert _b56.kick_weight('?Kg契約・?分3R', '') == ''
print('キックの取り込みの階級の読み方（kick_weight） ok（作業5）')

# bout_ids で入賞だけのページに試合を付けたときのページ名（build.bidname。作業4 の受け箱 786・814。作業5 2027-01-02 57回目）
import build as _b57   # noqa: E402
_fo57 = {'n1': ['IdaTakeshi', '', 1], 'n2': ['掛須颯', '', 1], 'n3': ['RowlandLee', '', 1], 'n4': ['XY', '', 1]}
_b57.BIDNEW.update({'n1', 'n2', 'n3'})
_b57.bidname(_fo57, 'n1', '井田 武')
_b57.bidname(_fo57, 'n2', 'Kakesu Hayate')
_b57.bidname(_fo57, 'n3', 'Rowland  Lee')
_b57.bidname(_fo57, 'n3', 'Lee Rowland')
_b57.bidname(_fo57, 'n4', '別の名前')
assert _fo57['n3'][0] == 'Rowland Lee'
_b57.bidname(_fo57, 'n3', 'ローランド・リー')
_b57.bidname(_fo57, 'n3', 'Rowland Lee')
_fo57['n5'] = ['武尊', '', 1]
_b57.BIDNEW.add('n5')
_b57.bidname(_fo57, 'n5', '永留武尊')
assert [_fo57[k][0] for k in ('n1', 'n2', 'n3', 'n4', 'n5')] == ['井田武', '掛須颯', 'ローランド・リー', 'XY', '武尊'], _fo57
assert not _b57.BIDNEW
_b57.BIDNEW.clear()
print('bout_ids で入賞だけのページに付けたときのページ名（bidname） ok（作業5）')

# 日本語の選手ページの名前の姓と名のあいだの空白（build.space_names。作業4 の受け箱 828。作業5 2027-01-02 58回目）
_fo58 = {'f1': ['塩津 奏太', '', 1], 'f2': ['植松　直哉', '', 1], 'f3': ['イム ドンジュ', '', 1], 'f4': ['駒津 純二', '', 1], 'f5': ['駒津純二', '', 1],
         'f6': ['内田　ノボル', '', 1], 'f7': ['John Smith', '', 1], 'f8': ['TOMO 太郎', '', 1], 'f9': ['武尊', '', 1]}
_d58 = _b57.space_names(_fo58)
assert [_fo58[k][0] for k in sorted(_fo58)] == ['塩津奏太', '植松直哉', 'イム・ドンジュ', '駒津 純二', '駒津純二', '内田ノボル', 'John Smith', 'TOMO 太郎', '武尊'], _fo58
assert len(_d58) == 4
print('日本語の選手ページの名前の空白（space_names） ok（作業5）')
# 引き分けの判定の書き方（methods.draw_shape。作業5 2027-01-02 61回目）
import methods as _m61
assert _m61.draw_shape('負傷判定ドロー') == '引き分け（負傷判定）' and _m61.draw_shape('引き分け（負傷判定0-0 20:20/20:20/19:19）') == '引き分け（負傷判定0-0・20-20・20-20・19-19）'
assert _m61.draw_shape('引き分け（判定1-1・29-28・28-29・29-29）') == '引き分け（判定1-1・29-28・28-29・29-29）' and _m61.draw_shape('判定3-0') == '判定3-0'
print('引き分けの判定の書き方（draw_shape） ok（作業5）')
# 決まり手の半角かっこを全角に（methods.paren_shape。作業5 2027-01-02 61回目）
assert _m61.paren_shape('反則勝ち(金的)') == '反則勝ち（金的）' and _m61.paren_shape('判定3-0 (30-28,30-28,30-27.5)') == '判定3-0（30-28・30-28・30-27.5）'
assert _m61.paren_shape('一本（(判定42-42)）') == '一本（判定42-42）' and _m61.paren_shape('失格（反則による失格(判定後の映像確認による)）') == '失格（反則による失格（判定後の映像確認による））'
assert _m61.paren_shape('ポイント 0-(-1)') == 'ポイント 0-(-1)' and _m61.paren_shape('判定（2-1(1R') == '判定（2-1(1R'
print('決まり手の半角かっこ（paren_shape） ok（作業5）')
