# JBJJF のトーナメント表の自動取り込み（fetchers/jbjjf_auto.py）を試す（66回目）
git clone -q --depth 1 https://github.com/japan-mma-record/japan-mma-record.github.io.git /tmp/site && cd /tmp/site && rm -rf data/auto/jbjjf && JBJJF_AUTO_FROM=2026-11-01 python3 fetchers/jbjjf_auto.py; mkdir -p $GITHUB_WORKSPACE/probe/jb && cp -r data/auto/jbjjf/. $GITHUB_WORKSPACE/probe/jb/ 2>/dev/null; ls -la $GITHUB_WORKSPACE/probe/jb
