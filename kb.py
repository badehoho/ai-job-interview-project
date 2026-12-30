"""Validate the private notes before atomically building an interview deck."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'private'

def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def require(ok, label):
    if not ok:
        raise ValueError(f'Check {label}')

def load():
    sources = read(ROOT / 'sources.json')
    require(len(sources) == 26 and 'course' in sources, 'source count')
    rows = ['# Selected evidence only — not full transcripts or verified Coursera text',
            'ASR means automatic captions; possible ASR means the selected track is uncertain.']
    count = cues = 0
    for key, source in sources.items():
        if key == 'course':
            continue
        require(source['url'] == 'https://www.youtube.com/watch?v=' + key, key)
        card = read(DB / 'cards' / (key + '.json'))
        index = read(DB / 'cues' / (key + '.json'))
        times = [t for t, terms in index if type(t) is int and t >= 0 and isinstance(terms, list)]
        require(times and times == sorted(times) and len(times) == len(index), key)
        require(card['id'] == key and card['notes'] and card['track'] in ('ASR','possible ASR','no ASR flag'), key)
        cues += len(times)
        rows.append(f"\n## {source['topic']} · {key} · {card['track']}")
        for note in card['notes']:
            t = note['at']
            require(type(t) is int and t in times and note['point'].strip(), key)
            count += 1
            rows.append(f"- [{t//3600}:{t//60%60:02}:{t%60:02}]({source['url']}&t={t}s) {note['point']}")
    rows.append('\n## Claude Academy · public counterpart only')
    for n in range(1,14):
        card = read(DB / 'cards' / f'L{n:02}.json')
        require(card['id']=='course' and card['lesson']==n and card['point'].strip() and
                card['url'].startswith('https://academy.claude.com/courses/ai-capabilities-and-limitations/'), n)
        rows.append(f"- [L{n:02} {card['title']}]({card['url']}) {card['point']}")
    extra = DB / 'coursera.json'
    if extra.exists():
        additions = read(extra)
        require(isinstance(additions,list) and additions, 'Coursera list')
        rows.append('\n## Coursera · locally reviewed notes')
        for item in additions:
            require(item.get('verified') is True and type(item.get('module')) is int and
                    1 <= item['module'] <= 6 and item['section'].strip() and item['point'].strip(), 'course evidence')
            rows.append(f"- [Module {item['module']} · {item['section']}]({sources['course']['url']}) {item['point']}")
    return '\n'.join(rows)+'\n', f'25 videos; {cues} cue starts; {count} video notes; 13 public lessons'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['check','build','find'])
    parser.add_argument('term',nargs='?')
    args = parser.parse_args()
    text, status = load()
    dest = DB / 'DECK.md'
    if args.action == 'build':
        with tempfile.NamedTemporaryFile('w',dir=DB,delete=False,encoding='utf8') as f:
            f.write(text)
        Path(f.name).replace(dest)
    require(dest.is_file() and dest.read_text('utf8') == text, 'missing or stale deck: run kb.py build')
    print('OK:',status)
    if args.action == 'find':
        if not args.term: parser.error('provide one keyword')
        for key, src in read(ROOT/'sources.json').items():
            if key == 'course': continue
            hits = [t for t, words in read(DB/'cues'/(key+'.json')) if args.term.lower() in words]
            for t in hits[:3]: print(src['topic'],src['url']+f'&t={t}s')

if __name__ == '__main__':
    try: main()
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as err:
        sys.exit(f'NOT READY: {err}. See README.md; do not grade from an old deck.')
