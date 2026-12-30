"""Checks README.md: local files exist, images have alt text, anchors resolve. Run from the repo root."""
import os, re, sys

path = sys.argv[1] if len(sys.argv) > 1 else 'README.md'
page = open(path, encoding='utf8').read()
base = os.path.dirname(os.path.abspath(path))
page = re.sub(r'```.*?```', '', page, flags=re.S)
errors = []

links = re.findall(r'(?:src|href)="([^"]+)"', page) + re.findall(r'\]\(([^)\s]+)\)', page)
anchors = set(re.findall(r'<a id="([^"]+)"', page))
for heading in re.findall(r'^#{1,6}\s+(.+)$', page, flags=re.M):
    anchors.add(re.sub(r'[^\w\- ]', '', heading.strip().lower()).replace(' ', '-'))

for link in links:
    if re.match(r'[a-z]+:', link):
        continue
    if link.startswith('#'):
        if link[1:] not in anchors:
            errors.append(f'anchor missing: {link}')
    elif not os.path.exists(os.path.join(base, link.split('#')[0])):
        errors.append(f'file missing: {link}')

for tag in re.findall(r'<img\b[^>]*>', page):
    if not re.search(r'alt="[^"]+"', tag):
        errors.append(f'no alt text: {tag[:80]}')
errors += [f'no alt text: {m}' for m in re.findall(r'!\[\]\(([^)]+)\)', page)]

print('\n'.join(errors) or 'README OK')
sys.exit(1 if errors else 0)
