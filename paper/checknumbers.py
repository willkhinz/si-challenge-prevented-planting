"""Every number in the paper's text (main.tex, without comments) looked up in docs/FACT_SHEET.md, docs/LAB_NOTEBOOK.md
and README.md, written the same way (as tools/sitecheck/sitenumbers.py does for the website). Prints the numbers found in
none of them, with their context, for a person to check against outputs/tables/ or the cited source.
Usage: python3 paper/checknumbers.py"""
import pathlib, re, collections
ROOT = pathlib.Path(__file__).resolve().parents[1]
tex = (ROOT / 'paper/main.tex').read_text()
tex = re.sub(r'(?<!\\)%.*', '', tex)                                    # comments
tex = tex.split('\\begin{document}', 1)[1]
tex = re.sub(r'\\(cite|ref|label|includegraphics|todo)(\[[^\]]*\])?\{[^}]*\}', ' ', tex)
tex = tex.replace('\\%', '%').replace('--', '-').replace('$-', '-').replace('\\,', '').replace('$', '')
text = ' '.join(tex.split())
docs = ' '.join((ROOT / f).read_text() for f in ('docs/FACT_SHEET.md', 'docs/LAB_NOTEBOOK.md', 'README.md'))
docs = docs.replace('−', '-').replace('–', '-').replace('⁠', '')
TOK = re.compile(r'(?<![\w.#-])-?\d[\d,]*(?:\.\d+)?(?:\s?(?:M|B|k|GB|km|cm|m|%))?(?![\w])')
miss = collections.OrderedDict()
checked = 0
for m in TOK.finditer(text):
    t = m.group(0).strip().rstrip(',')
    core = re.sub(r'\s?(M|B|k|GB|km|cm|m|%)$', '', t).lstrip('-')
    if (re.fullmatch(r'\d{1,2}', core) and not t.endswith('%')) or re.fullmatch(r'(19|20)\d\d', core) or len(core) < 2: continue
    checked += 1
    forms = {t, core, t.replace(' ', ''), core.replace(',', '')}
    if re.fullmatch(r'\d{1,3}(,\d{3})+', core):                            # 185,000 -> 185k, 1,660,000 -> 1.66M
        n = int(core.replace(',', ''))
        forms |= {f'{n // 1000}k', f'{n / 1e6:g}M', f'{round(n / 1000)}k'}
    if any(f in docs for f in forms): continue
    miss.setdefault(t, ' '.join(text[max(0, m.start() - 70): m.end() + 30].split()))
print(checked, 'numbers checked;', len(miss), 'numbers not written the same way in the fact sheet, lab notebook or README:')
for t, c in miss.items(): print(f'  {t:>10}  | {c}')
