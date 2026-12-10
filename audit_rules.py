"""Every doc_numbers rule against the document it names: does its pattern match exactly one line?"""
import sys, re
sys.path.insert(0, 'pipeline')
import doc_numbers as DN

by_doc = {}
for e in DN.SPEC:
    by_doc.setdefault(e['doc'], []).append(e)

for doc, rules in by_doc.items():
    text = open(doc, encoding='utf-8').read()
    print('==', doc)
    for e in rules:
        n = len(list(re.compile(e['pattern']).finditer(text)))
        flag = 'OK ' if n == 1 else 'ZERO' if n == 0 else 'MANY'
        print('  %-5s %-3d %s' % (flag, n, e['name']))
