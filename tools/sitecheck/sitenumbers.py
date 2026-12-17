"""Every number the site shows (page text and the Compare table's data) looked up in docs/FACT_SHEET.md,
docs/LAB_NOTEBOOK.md and README.md, written the same way. Prints the numbers found in none of them, with their
context, for a person to check against outputs/tables/. Usage: sitenumbers.py"""
import html, pathlib, re, collections
import os; os.chdir(os.path.dirname(os.path.abspath(__file__)))
ROOT = pathlib.Path('../..').resolve()
page = ' '.join((ROOT / 'site' / p).read_text() for p in ('index.html', 'deeper.html', 'story.html', 'model.html', 'results.html', 'beyond.html', 'specs.html'))   # all seven pages
text = re.sub(r'<style.*?</style>|<script type="importmap".*?</script>', ' ', page, flags=re.S)
text = re.sub(r'<[^>]+>', ' ', text); text = html.unescape(text).replace('⁠', '').replace('−', '-')
docs = ' '.join((ROOT / f).read_text() for f in ('docs/FACT_SHEET.md', 'docs/LAB_NOTEBOOK.md', 'README.md')).replace('−', '-').replace('⁠', '')
text = re.sub(r'(?<![\w.])\.(\d)', r'0.\1', text)   # script data writes 0.85 as .85
TOK = re.compile(r'(?<![\w.#-])-?\d[\d,]*(?:\.\d+)?(?:\s?(?:M|B|k|GB|km|cm|m|%))?(?![\w])')
miss = collections.OrderedDict()
for m in TOK.finditer(text):
    t = m.group(0).strip()
    core = re.sub(r'\s?(M|B|k|GB|km|cm|m|%)$', '', t).lstrip('-')
    if (re.fullmatch(r'\d{1,2}', core) and not t.endswith('%')) or re.fullmatch(r'(19|20)\d\d', core) or len(core) < 2: continue   # small counts, days, years
    if re.search(r'[a-z]\(|=>|setTimeout|setInterval', text[max(0, m.start() - 30): m.start()]): continue   # code, not content
    forms = {t, core, t.replace(' ', ''), core.replace(',', '')}
    if any(f in docs for f in forms): continue
    ctx = ' '.join(text[max(0, m.start() - 60): m.end() + 40].split())
    miss.setdefault(t, ctx)
print(len(miss), 'numbers not written the same way in the fact sheet, lab notebook or README:')
for t, c in miss.items(): print(f'  {t:>10}  | {c}')
