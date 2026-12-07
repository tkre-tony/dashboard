#!/usr/bin/env python3
"""S471 v9.9.99e - ROOT index.html: crawlable "Projects" link to /project/ (internal links for the
2,949 project pages). Desktop top bar (before Terms) + mobile menu (before About).
Base md5 447037b2181f...  Usage: python3 S471_patch_v9999e.py path/to/index.html"""
import sys, hashlib
p = sys.argv[1] if len(sys.argv) > 1 else 'index.html'
s = open(p, encoding='utf-8').read()
md5 = lambda t: hashlib.md5(t.encode('utf-8')).hexdigest()
assert md5(s).startswith('447037b2181f'), 'base md5 mismatch: ' + md5(s)[:12]
def rep(old, new):
    global s
    assert s.count(old) == 1, ('anchor count', s.count(old), old[:80])
    s = s.replace(old, new)
rep('''Tour</span></a>
    <a href="/terms.html">Terms</a>''',
    '''Tour</span></a>
    <a href="/project/" title="Every condo, apartment and EC project page">Projects</a>
    <a href="/terms.html">Terms</a>''')
rep('''  <a href="/about.html" class="pa-mnav-item pa-mnav-sub">About</a>''',
    '''  <a href="/project/" class="pa-mnav-item pa-mnav-sub">Projects</a>
  <a href="/about.html" class="pa-mnav-item pa-mnav-sub">About</a>''')
open(p, 'w', encoding='utf-8').write(s)
print('patched ->', md5(s)[:12])
