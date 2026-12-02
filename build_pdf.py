import markdown,subprocess,glob
files=sorted(glob.glob('01-analysis-and-design/*.md'))+['02-build-phases/phase_plan_v2.md','02-build-phases/phase_writeups_v2.md','02-build-phases/phase_addendum_v2.md','03-data-dictionary.md','02-build-phases/quality_gate_results_v2.md']
body=''.join(markdown.markdown(open(f).read(),extensions=['tables','fenced_code']).replace('<h1>','<h1 class="pb">') for f in files)
css="""body{font-family:'DejaVu Sans',Arial,sans-serif;font-size:10.5pt;color:#1b2a3a;line-height:1.45}
h1{color:#12355b;font-size:19pt;border-bottom:2px solid #12355b;padding-bottom:4px;page-break-before:always}
h2{color:#1f5f99;font-size:13.5pt;margin-top:18px}
table{border-collapse:collapse;width:100%;font-size:8.6pt;margin:10px 0;page-break-inside:auto}
tr{page-break-inside:avoid}th{background:#12355b;color:#fff;text-align:left;padding:5px}
td{border:1px solid #c9d3de;padding:5px;vertical-align:top}tr:nth-child(even) td{background:#f3f6fa}
pre{background:#f3f6fa;border:1px solid #c9d3de;padding:8px;font-size:8.5pt}code{font-size:9pt}
.title{text-align:center;margin-top:230px}.title h1{border:0;page-break-before:avoid;font-size:30pt}
.title p{font-size:13pt;color:#445}"""
title="""<div class='title'><h1>Data skills gap dashboard</h1><p>Data skills gap: what data jobs ask for vs what free courses teach</p><p>github.com/AdhamrEDA11/data-skills-gap-dashboard | adhamreda11.github.io/data-skills-gap-dashboard</p>
<p>Analysis, source register, dashboard design and phase plan (v2)</p><p>Prepared 2 December 2026 for Adham Reda</p></div>"""
open('docs-pdf/plan.html','w').write(f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{title}{body}</body></html>")
subprocess.run(['wkhtmltopdf','-q','--footer-center','[page]','--footer-font-size','8','-s','A4','--zoom','1.3','docs-pdf/plan.html','docs-pdf/Skills-Gap-Plan-v2.pdf'])
