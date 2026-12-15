# データの利用について

## 記録（data/ フォルダ）

試合の結果（だれがだれに、いつ、どう勝ったか）は事実であり、それ自体はだれのものでもありません。
このデータベースとしてまとめた記録は、次の条件で自由に使えます。

- **クリエイティブ・コモンズ 表示 4.0 国際（CC BY 4.0）**
  https://creativecommons.org/licenses/by/4.0/deed.ja
- 使うときは「日本格闘技戦績録（https://japan-mma-record.github.io/）」と出典を書いてください。
- 各大会の元の出典（団体の公式サイトや報道）は `data/core/events.tsv` の `sources` 列にあります。

### 例外

出典が「海外の記録サイト」だけの大会の記録は、海外の記録サイトの記録を日本語に直したものです。
この部分については上の利用許諾の対象外とし、利用する場合は各自の判断でお願いします。
日本の資料で確かめられたものから、順に置き換えています。

`data/name_readings.tsv`・`data/kanji_readings.tsv`（漢字の読み）は、JMnedict と KANJIDIC（The Electronic Dictionary Research and Development Group、
https://www.edrdg.org/ ）の読みから作ったもので、CC BY-SA 4.0 です。

## プログラム（build.py、fetch.py、fetchers/、template/）

MIT ライセンス。自由に使い、直し、配ってかまいません。
