# AJP 公式（ajptour.com）の結果をユーザーの Chrome で読んだもの

2026-12-18、会話の Claude がユーザーの Chrome から ajptour.com の公式の結果（各大会の results ページが内部で使う getResults）を読み、そのまま保存した。
- 1ファイル＝1大会。列：group（公式の区分の英語表記。読みやすく短くしたものがある：M=男子、W/F=女子、B=男の子、G=女の子）、place（順位）、name（公式の表記のまま。ローマ字）、country（国コード）、club（所属の公式の表記）。
- 出典 URL は https://ajptour.com/en/event/<ajptour_id>/results 。
- 一覧は events.tsv。日付は公式の開始日（日本時間）。
- 名前はローマ字のまま。漢字は、ほかの出典（JBJJF の結果など）で確かめたときだけ使う（推測しない）。Chrome の自動翻訳でカタカナ・漢字になった名前は使っていない。
- 取り込み（data/podium.tsv への反映、すでにある一部だけの入賞者との重なりの整理、サイトの大会との対応）は作業員がやる。
- 2026-12-18 作業4 が fetchers/ajp_official_import.py で data/podium.tsv に入れた（1〜3位のみ。突き合わせの結果は data/ajp_progress.tsv）。
