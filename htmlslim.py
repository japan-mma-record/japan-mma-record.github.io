#!/usr/bin/env python3
"""静的ページ（_site/e・f・p）の HTML を、ブラウザーでの見え方も中身（DOM）もまったく同じまま小さくする（119回目）。
GitHub Pages で公開できる大きさ（1GB）に近づいたため。HTML の決まりで「書かなくてよい」とされているものだけを省く。
  ・表の </td> </th> </tr>、</table> の直前の </tbody>、<tbody> の直前の </thead>
  ・空白や記号の無い属性の値を囲む " （class="num" → class=num）
<head> の中（題名・説明・検索エンジン向けの情報）と <script> の中は触らない。"""
import re

_CELL = re.compile(r'</t[dh]>(?=<(?:t[dhr]\b|/t(?:r|head|body|foot|able)>))')
_ROW = re.compile(r'</tr>(?=<(?:tr\b|/t(?:head|body|foot|able)>))')
_BODY = re.compile(r'</tbody>(?=</table>)|</thead>(?=<tbody>)')
_TAG = re.compile(r'<[a-z][^<>]*"[^<>]*>')
_ATTR = re.compile(r'( [a-z-]+=)"([^\s"\'=<>`]*[^\s"\'=<>`/])"(?=[ >])')
_SCRIPT = re.compile(r'(<script\b.*?</script>)', re.S)


def _part(s):
    s = _CELL.sub('', s)
    s = _ROW.sub('', s)
    s = _BODY.sub('', s)
    return _TAG.sub(lambda m: _ATTR.sub(r'\1\2', m[0]), s)


def slim(page):
    i = page.find('</head>')
    if i < 0:
        return page
    parts = _SCRIPT.split(page[i:])
    return page[:i] + ''.join(p if k % 2 else _part(p) for k, p in enumerate(parts))
