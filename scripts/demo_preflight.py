#!/usr/bin/env python3
"""Check a running demo site without calling Gemini or changing saved reviews."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from redflag import capture, reader, review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('url', nargs='?', default='http://127.0.0.1:8765/demo/')
    args = parser.parse_args()
    files, urls, problems, logo = capture.capture(args.url)
    docs = []
    for path, raw in files:
        doc, why = reader.read_file(path, raw)
        if not doc:
            raise SystemExit('Unreadable page: %s (%s)' % (path, why))
        doc['url'] = urls[path]
        docs.append(doc)
    selected = review.default_docs({'documents': docs, 'url': args.url})
    expected = json.loads((Path(__file__).resolve().parents[1] / 'demo-site' / 'expected-issues.json').read_text())
    text = '\n'.join(p['text'] for doc in docs for p in doc['paragraphs'])
    missing = [item for item in expected if item['quote'] not in text]
    if problems or missing or len(docs) != 10 or not logo:
        raise SystemExit('FAIL: %d pages; %d missing planted quotes; %s' % (len(docs), len(missing), problems))
    print('PASS: 10 readable pages, logo captured, all %d planted issue passages present.' % len(expected))
    print('Default review: ' + ', '.join(docs[i]['path'] for i in selected))
    print('Model availability is tested separately in Clarity Settings.')


if __name__ == '__main__':
    main()
