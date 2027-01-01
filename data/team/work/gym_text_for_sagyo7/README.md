# 作業7 の所属の出典の本文（決め事(bl)。作業3 が Actions の textdump で読んだ）
- 元：data/team/work/gym_blank_sources_sagyo7.tsv・gym_blank_mma_sagyo7.tsv の大会の出典のうち、BOUTREVIEW・GBR・eFight・MMAPLANET・grachan.jp・miruhon・battle-news・DEEP・パンクラス・修斗（j-shooto・shooto-mma）・fighting-nexus・next-fight、2回目に RIZIN 公式・平島の記録・巌流島・KROSS×OVER・combatreg・ブログ（livedoor・ameblo）・atwiki。
- 大会id.txt：その大会の出典のページを「### 住所」で区切って並べた本文（サイトの見出し・広告など、同じサイトの6割以上のページに出る行は外した）。
- index.tsv：event_id・日付・団体・空きの数・住所・読めた／読めない（理由）・ファイル。空きの多い大会が上。
- 所属は入れていない（入れるのは作業7）。
- 平島の記録（hirashima-igs.com の修斗の結果 75ページ）は文字コードの印が無いので、HTML のまま取り直して Shift_JIS で文字にした（選手ごとに「所属 Gym 所属」の行がある）。next-fight.com の 118ページは Actions で 403（読めない）。
