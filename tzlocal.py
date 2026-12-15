"""海外で開かれた大会の日付を日本時間に直すための、開催地のタイムゾーン（IANA 名）。

大会の会場（venue）に書かれた地名から開催地のタイムゾーンを決める。柔術などで会場が空のときは、英語の大会名に入った地名を見る。
日本時間の日付は、MMA などの大会は現地の19時、柔術の大会は現地の9時に始まるものとして換算する
（海外の大会の始まる時刻の目安。アメリカの夜の大会は日本では翌日の昼になる）。
"""
import re

# 前にあるものほど細かい地名。日本語は会場の欄だけで見る（「タイトル」「中国地方」などに当たらないよう、まぎらわしい短い語は入れない）
ZONES = [
    # 地名が書かれていない会場名（よく使われる海外の会場）
    ('America/Los_Angeles', r'Save Mart|Virgin Hotels|Cox Pavil|UNLV|MGM Grand|Mandalay Bay|The Pearl|Palms Casino|T-Mobile Arena|UFC Apex|The Joint|Pechanga|SAP Center|The Forum|Honda Center|Staples Center|Crypto\.com Arena|Golden 1 Center|Chumash|Viejas|Tachi Palace|Thomas & Mack|Hard Rock Hotel & Casino Las Vegas|Cosmopolitan|Caesars Palace|Virgin Hotels Las Vegas|Resorts World Las Vegas|Climate Pledge|KeyArena|Moda Center|ザ・パール|MGMグランド|マンダレイ・ベイ'),
    ('Pacific/Honolulu', r'Blaisdell'),
    # 2026-12-15（117回目）：地名の書かれていない会場名を足した（UFC・Bellator・WSOF・PFL の大会の日付が現地のままだった約200大会。海外の記録サイトの日付と比べて確かめた）
    ('America/Denver', r"McNichols Arena|Mammoth Gardens|Independence Arena|Casper Events Center|Broomfield Event Center|Maverik Center|Delta Center|デルタ・センター|Jon M\. Huntsman Center|ファースト・バンク・センター|ボール・アリーナ|Rio Rancho"),
    ('America/Los_Angeles', r"Bellagio|Rose Garden|General Motors Place|PNE Agrodome|Oracle Arena|ARCO Arena|Citizens Business Bank|Bren Events Center|Planet Hollywood|Orleans (?:Convention|Arena)|Visalia Convention|Sam Boyd Stadium|McClellan Conference|Valley View Casino|Xfinity Arena|Emerald Queen|Kia Forum|Hard Rock Hotel (?:and|&) Casino"),
    ('America/Phoenix', r"Grand Canyon University Arena|Footprint Center"),
    ('America/New_York', r"Buffalo Memorial Auditorium|Cobo Arena|Continental Airlines Arena|米国キシミー|Crown Coliseum|Sun Dome|Hara Arena|Wachovia Center|Wang Theatre|Liacouras Center|Palace of Auburn Hills|Canton Memorial|Verizon Center|I-X Center|IZOD Center|Bank Atlantic Center|BB&T Center|Mountaineer Casino|Reading Eagle|Nutter Center|Ryan Center|Soaring Eagle|Arena at Gwinnett|Androscoggin Bank|Sands Casino|Ocean Center|Cross Insurance Center|Compuware Arena|Next Level Sports Complex|Times Union Center|Turning Stone|KeyBank Center|Daytona International|NYCB Live|Bristol Motor Speedway|Ted Constant|Chartway Arena|Georgia World Congress|Charles E\. Smith Center|Entertainment and Sports Arena|Avenir Centre|Blue Cross Arena|Bon Secours Wellness|Webster Bank Arena|UBS Arena|UPMC Events Center|The White House|CareFirst Arena|Benchmark International Arena|The Anthem|Hulu Theater|Philips Arena|Revel Casino|Bojangles.? Coliseum|Fourth Street Live|Caesar.?s Resort|Caesars Hotel and Casino"),
    ('America/Chicago', r"Expo Square Pavilion|State Fair Arena|Five Seasons Events|Dothan Civic|Mobile Civic|Lake Front Arena|Centurytel Center|CenturyLink Arena|Hangar 1|Sommet Center|Lloyd Noble|Aragon Ballroom|Cox Convention|Verizon Theater|Mahalia Jackson Theater|The Rave$|^Central Pavilion Arena$|^Memorial Hall$|^Municipal Auditorium$|Ruben Rodriguez|Nicaragua National|Shreveport|L'Audberge|Buffalo Run Hotel|Horseshoe Casino|The Venue at Horseshoe|Horseshoe Riverdome|^The Horseshoe$|First Council Casino|Laredo Energy|U\.S\. Cellular Center|Convention and Entertainment Center|Fort Campbell|Landers Center|H-E-B Center|Cedar Park|Mid-America Center|Family Arena|FedEx ?Forum|Majestic Theatre|4 Bears|Boeing Center at Tech Port|INTRUST Bank Arena|ウェルズ・ファーゴ・アリーナ|T-Mobileセンター|BOK Hall|Moody Center|Ernest N\. Morial|Talladega|SaskTel Centre|Pharaoh.s Casino"),
    ('Europe/London', r"Royal Albert Hall|Odyssey Arena|Metro Radio Arena|^The O2$|The NIA|Resorts World Arena|Vertu Motors Arena|OVO Hydro"),
    ('Europe/Paris', r"Lanxess Arena|AccorHotels Arena|Accor Arena|LDLC Arena|ING Arena|Pala Alpitour|Nelson Mandela Forum|RDS Stadium|Foro Italico|Verti Music Hall|Z[ée]nith Nantes|Palacio Vistalegre"),
    ('Europe/Moscow', r"^VTB Arena$"),
    ('Asia/Riyadh', r"^Kingdom Arena$|Boulevard City|^The Mayadeen$|King Saud University Stadium|^Dhahran Expo$|ルサイル・スポーツ・アリーナ|^ABHA Arena$|^ANB Arena$"),
    ('America/Sao_Paulo', r"Antel Arena"),
    ('Africa/Johannesburg', r"GrandWest Arena|SunBet Arena|^BK Arena$|^Big Top Arena$|^Sofitel Dome$|^Eko Convention Center$|^Mohammed V Sports Complex$"),
    ('Asia/Dubai', r"^Mubadala Arena$"),
    ('America/Denver', r'Santa Ana Star'),
    ('America/Phoenix', r'Comerica Theatre|Cocopah'),
    ('Asia/Riyadh', r'Green Halls'),
    ('Europe/Paris', r'Allianz Cloud'),
    ('Europe/Athens', r'Menora'),
    ('America/Chicago', r'Scottrade|Esports Stadium Arlington|Lake Charles|Pontchartrain|L.Auberge du Lac|Monroe Civic|Boutwell|Casino Magic|Harrah.s Tunica|Lucky Star|WinStar|Wintrust Arena|Sanford Pentagon|Allstate Arena|United Center|American Airlines Center|Toyota Center|Target Center|Xcel Energy|Sprint Center|T-Mobile Center|Bridgestone Arena|Enterprise Center|Fiserv Forum|Smoothie King|BOK Center|Hinkle'),
    ('America/New_York', r'Patriot Center|Trump Taj|Boardwalk Hall|US Bank Arena|Centre Bell|Caesars Windsor|Augusta Civic|Seminole Hard Rock|Nassau Coliseum|Madison Square Garden|Barclays Center|Prudential Center|Ocean Casino|Ocean Resort Casino|Borgata|Mohegan Sun|Foxwoods|Overtime Elite|Casino Rama|TD Garden|Wells Fargo Center|Amalie Arena|Kaseya Center|FTX Arena|American Airlines Arena|Bell Centre|Scotiabank Arena|Air Canada Centre|Capital One Arena|State Farm Arena|Little Caesars Arena|Nationwide Arena|Rocket Mortgage|Quicken Loans|Spectrum Center|PNC Arena|KFC Yum'),
    ('Asia/Dubai', r'Coca-Cola Arena|Etihad Arena|Du Arena|Flash Forum'),
    ('Europe/Dublin', r'3Arena'),
    ('Europe/London', r'M\.E\.N|SSE Arena|O2 Arena|Wembley|Utilita|Motorpoint|M&S Bank|AO Arena|York Hall|Copper Box'),
    ('Asia/Shanghai', r'Mall of Asia|Singapore Indoor|Axiata|Stadium Negara|Cotai Arena|Venetian Macao|モール・オブ・アジア|シンガポール・インドア|アクシアタ|ネガラ・スタジアム|コタイ・アリーナ|ベネチアン'),
    ('Asia/Bangkok', r'Impact Arena|Lumpinee|Rajadamnern|インパクト・アリーナ|ラジャダムナン|ルンピニー|Istora|イストラ'),
    ('Pacific/Honolulu', r'Honolulu|Hawaii|ホノルル|ハワイ'),
    ('America/Phoenix', r'Phoenix|Arizona|Glendale|フェニックス|アリゾナ'),
    ('America/Denver', r'Denver|Colorado|Utah|Salt Lake|Albuquerque|New Mexico|Boise|デンバー|コロラド|ユタ|ソルトレイク|アルバカーキ|ニューメキシコ'),
    ('America/Edmonton', r'Calgary|Edmonton|カルガリー|エドモントン'),
    ('America/Vancouver', r'Vancouver|バンクーバー'),
    ('America/Los_Angeles', r'Las Vegas|Nevada|Reno|California|Los Angeles|Anaheim|San Jose|Sacramento|San Diego|Inglewood|Lemoore|Fresno|Ontario, CA|Long Beach|Irvine|Seattle|Washington State|Portland|Oregon|ラスベガス|ネバダ|カリフォルニア|ロサンゼルス|アナハイム|サンノゼ|サクラメント|サンディエゴ|イングルウッド|レムーア|フレズノ|ロングビーチ|シアトル|ポートランド|オレゴン'),
    ('America/Chicago', r'Texas|Dallas|Houston|Austin|San Antonio|Fort Worth|Chicago|Illinois|Rosemont|Hoffman Estates|Minnesota|Minneapolis|Prior Lake|Kansas|Park City|Oklahoma|Shawnee|Tulsa|Iowa|Des Moines|Nebraska|Omaha|Lincoln|Missouri|St\. Louis|Kansas City|Nashville|Tennessee|Memphis|Wisconsin|Milwaukee|Louisiana|New Orleans|South Dakota|Sioux Falls|North Dakota|Fargo|Winnipeg|Alabama|Birmingham, AL|Mississippi|Biloxi|Arkansas|テキサス|ダラス|ヒューストン|オースティン|サンアントニオ|シカゴ|イリノイ|ミネソタ|ミネアポリス|プライアーレイク|カンザス|パークシティ|オクラホマ|ショーニー|タルサ|アイオワ|ネブラスカ|オマハ|ミズーリ|セントルイス|ナッシュビル|テネシー|メンフィス|ウィスコンシン|ミルウォーキー|ルイジアナ|ニューオーリンズ|サウスダコタ|スーフォールズ|ウィニペグ|アラバマ|ミシシッピ|ビロクシ'),
    ('America/New_York', r'New York|Brooklyn|Newark|New Jersey|Atlantic City|Boston|Massachusetts|Philadelphia|Pennsylvania|Pittsburgh|Florida|Miami|Orlando|Tampa|Jacksonville|Hollywood, FL|Fort Lauderdale|Atlanta|Georgia, US|Washington, D\.C|Fairfax|Virginia|North Carolina|Charlotte|Raleigh|Greensboro|South Carolina|Detroit|Michigan|Ohio|Columbus|Cincinnati|Cleveland|Indianapolis|Indiana|Connecticut|Uncasville|Mohegan|Hartford|Rhode Island|Providence|Maryland|Baltimore|Kentucky|Louisville|Toronto|Montreal|Ottawa|Quebec|Ontario|Halifax|ニューヨーク|ブルックリン|ニューアーク|ニュージャージー|アトランティックシティ|ボストン|マサチューセッツ|フィラデルフィア|ペンシルベニア|ピッツバーグ|フロリダ|マイアミ|オーランド|タンパ|ジャクソンビル|アトランタ|ジョージア州|ワシントンD\.?C|バージニア|ノースカロライナ|シャーロット|サウスカロライナ|デトロイト|ミシガン|オハイオ|コロンバス|シンシナティ|クリーブランド|インディアナ|コネチカット|アンキャスヴィル|モヒガン|ボルチモア|メリーランド|ケンタッキー|ルイビル|トロント|モントリオール|オタワ|ケベック|オンタリオ'),
    ('America/Mexico_City', r'Mexico|メキシコ'),
    ('America/Manaus', r'Manaus|マナウス'),
    ('America/Sao_Paulo', r'Brazil|Brasil|Rio de Janeiro|São Paulo|Sao Paulo|Belo Horizonte|Curitiba|Bras[ií]lia|Fortaleza|Barueri|Porto Alegre|Salvador|Recife|Florian[óo]polis|Goi[âa]nia|ブラジル(?!アン)|リオデジャネイロ|サンパウロ|ベロオリゾンテ|クリチバ|ブラジリア|フォルタレザ|バルエリ|ポルトアレグレ'),
    ('America/Argentina/Buenos_Aires', r'Argentina|Buenos Aires|アルゼンチン|ブエノスアイレス'),
    ('America/Santiago', r'Chile|Santiago de Chile|チリ共和国|サンティアゴ'),
    ('America/Lima', r'Peru|Lima, |ペルー|リマ'),
    ('America/Bogota', r'Colombia|Bogot[áa]|コロンビア|ボゴタ'),
    ('Europe/Lisbon', r'Lisbon|Lisboa|Portugal|リスボン|ポルトガル'),
    ('Europe/Dublin', r'Dublin|Ireland|ダブリン|アイルランド'),
    ('Europe/London', r'United Kingdom|England|London|Manchester|Liverpool|Newcastle|Birmingham|Nottingham|Sheffield|Coventry|Leeds|Cardiff|Wales|Scotland|Glasgow|Edinburgh|Belfast|英国|イギリス|イングランド|ロンドン|マンチェスター|リバプール|ニューカッスル|バーミンガム|ノッティンガム|シェフィールド|コヴェントリー|リーズ|カーディフ|ウェールズ|スコットランド|グラスゴー|ベルファスト'),
    ('Europe/Moscow', r'Moscow|Russia|Saint Petersburg|St\. Petersburg|Grozny|Krasnodar|Sochi|Kazan|Minsk|Belarus|Istanbul|Turkey|モスクワ|ロシア|サンクトペテルブルク|グロズヌイ|クラスノダール|ソチ|カザン|ミンスク|ベラルーシ|イスタンブール|トルコ'),
    ('Europe/Athens', r'Helsinki|Finland|Athens|Greece|Bucharest|Romania|Sofia|Bulgaria|Kyiv|Kiev|Ukraine|Riga|Latvia|Vilnius|Lithuania|Tallinn|Estonia|Tel Aviv|Israel|Cairo|Egypt|ヘルシンキ|フィンランド|アテネ|ギリシャ|ブカレスト|ルーマニア|ソフィア|ブルガリア|キエフ|キーウ|ウクライナ|リガ|ラトビア|ヴィリニュス|リトアニア|タリン|エストニア|テルアビブ|イスラエル|カイロ|エジプト'),
    ('Asia/Amman', r'Amman|Jordan|アンマン|ヨルダン'),
    ('Europe/Paris', r'Paris|France|Berlin|Germany|Frankfurt|Hamburg|Cologne|Köln|Düsseldorf|Munich|Amsterdam|Netherlands|Rotterdam|Brussels|Belgium|Antwerp|Stockholm|Sweden|Copenhagen|Denmark|Oslo|Norway|Warsaw|Poland|[ŁL][óo]d[źz]|Gda[ńn]sk|Krak[óo]w|Gliwice|Wroc[łl]aw|Prague|Czech|Brno|Ostrava|Bratislava|Slovakia|Vienna|Austria|Zagreb|Croatia|Ljubljana|Slovenia|Rome|Italy|Milan|Barcelona|Madrid|Spain|Switzerland|Zurich|Geneva|Budapest|Hungary|Belgrade|Serbia|Luxembourg|パリ|フランス|ベルリン|ドイツ|フランクフルト|ハンブルク|ケルン|デュッセルドルフ|ミュンヘン|アムステルダム|オランダ|ロッテルダム|ブリュッセル|ベルギー|アントワープ|ストックホルム|スウェーデン|コペンハーゲン|デンマーク|オスロ|ノルウェー|ワルシャワ|ポーランド|ウッチ|グダニスク|クラクフ|グリヴィツェ|ヴロツワフ|プラハ|チェコ|ブルノ|オストラヴァ|ブラチスラバ|スロバキア|ウィーン|オーストリア|ザグレブ|クロアチア|リュブリャナ|スロベニア|ローマ|イタリア|ミラノ|バルセロナ|マドリード|スペイン|スイス|チューリッヒ|ジュネーブ|ブダペスト|ハンガリー|ベオグラード|セルビア'),
    ('Asia/Yekaterinburg', r'Yekaterinburg|Ufa|エカテリンブルク|ウファ'),
    ('Asia/Almaty', r'Almaty|Astana|Kazakhstan|アルマトイ|アスタナ|カザフスタン'),
    ('Asia/Tashkent', r'Tashkent|Uzbekistan|タシケント|ウズベキスタン'),
    ('Asia/Bishkek', r'Bishkek|Kyrgyzstan|ビシュケク|キルギス'),
    ('Asia/Dubai', r'Abu Dhabi|Dubai|United Arab Emirates|UAE|Yas Island|アブダビ|ドバイ|アラブ首長国連邦|ヤス島'),
    ('Asia/Riyadh', r'Riyadh|Saudi|Bahrain|Manama|Qatar|Doha|Kuwait|リヤド|サウジアラビア|バーレーン|マナーマ|カタール|ドーハ|クウェート'),
    ('Asia/Kolkata', r'India|Mumbai|Delhi|New Delhi|インド|ムンバイ|デリー'),
    ('Asia/Bangkok', r'Bangkok|Thailand|Lumpinee|Jakarta|Indonesia|Bali|Vietnam|Hanoi|Ho Chi Minh|Phnom Penh|Cambodia|バンコク|タイ王国|ルンピニー|ジャカルタ|インドネシア|バリ島|ベトナム|ハノイ|ホーチミン|プノンペン|カンボジア|スナヤン'),
    ('Asia/Seoul', r'Seoul|Korea|Busan|Suwon|Incheon|Daegu|ソウル|韓国|釜山|水原|仁川|大邱'),
    ('Australia/Perth', r'Perth|パース'),
    ('Australia/Adelaide', r'Adelaide|アデレード'),
    ('Australia/Brisbane', r'Brisbane|Gold Coast|ブリスベン|ゴールドコースト'),
    ('Australia/Sydney', r'Sydney|Melbourne|Australia|Canberra|シドニー|メルボルン|オーストラリア|キャンベラ'),
    ('Pacific/Auckland', r'Auckland|New Zealand|オークランド|ニュージーランド'),
    ('Asia/Ulaanbaatar', r'Ulaanbaatar|Mongolia|ウランバートル|モンゴル'),
    ('Asia/Shanghai', r'Singapore|Kuala Lumpur|Cyberjaya|Malaysia|Manila|Philippines|Pasay|Shanghai|Beijing|Shenzhen|Guangzhou|Macau|Macao|Hong Kong|Taipei|Taiwan|Cotai|シンガポール|クアラルンプール|マレーシア|マニラ|フィリピン|パサイ|上海|北京|深セン|広州|マカオ|香港|台北|台湾|コタイ'),
]
def _guard(r):
    # カタカナの地名は、前後にカタカナが続くもの（「スパリゾート」の「パリ」など）に当たらないようにする
    return '|'.join(f'(?<![ァ-ヶー]){a}(?![ァ-ヶー])' if re.search(r'[ァ-ヶ]', a) else a for a in r.split('|'))


_RX = [(z, re.compile(_guard(r), re.I)) for z, r in ZONES]
_EN = [(z, re.compile(re.sub(r'\|?[^|]*[぀-ヿ一-鿿][^|]*', '', r) or '(?!)')) for z, r in ZONES]


def zone_of(venue, name=''):
    """開催地のタイムゾーン。日本・分からないときは None"""
    v = venue or ''
    if re.search(r'日本|Japan|JAPAN|Tokyo|東京|大阪|愛知|神奈川|埼玉|千葉|兵庫|福岡|北海道|沖縄|京都|[都道府県]$|[都道府県][・ ]', v):
        return None
    for z, rx in _RX:
        if rx.search(v):
            return z
    if not v.strip():
        for z, rx in _EN:   # 会場が空のときは英語の大会名の地名だけ見る
            if rx.search(name or ''):
                return z
    return None
