"""Bounded local scientific note retrieval with deterministic source references."""
import hashlib
import json
import re
import unicodedata
from collections import Counter


def _tokens(text):
    folded = unicodedata.normalize('NFKD', text.casefold())
    return re.findall(r'[^\W_]+', ''.join(c for c in folded if not unicodedata.combining(c)), re.UNICODE)


def _field(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError('invalid text field')
    try:
        value.encode('utf-8')
    except UnicodeError as exc:
        raise ValueError('invalid Unicode') from exc
    return value


def knowledge_search(documents, query, limit=10):
    """Rank supplied notes by all-term lexical match; never fetch sources."""
    if not isinstance(documents, list) or not 1 <= len(documents) <= 32:
        raise ValueError('invalid document count')
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError('invalid result limit')
    terms = set(_tokens(_field(query, 128)))
    if not 1 <= len(terms) <= 16:
        raise ValueError('invalid query terms')
    seen, hits, total = set(), [], 0
    for doc in documents:
        if not isinstance(doc, dict) or set(doc) != {'id', 'title', 'text', 'source'}:
            raise ValueError('invalid document schema')
        item = {key: _field(doc[key], cap) for key, cap in
                (('id',64), ('title',128), ('text',4096), ('source',256))}
        if item['id'] in seen:
            raise ValueError('duplicate document id')
        seen.add(item['id'])
        raw = json.dumps(item, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
        total += len(raw)
        if total > 24576:
            raise ValueError('document byte budget exceeded')
        title, body = Counter(_tokens(item['title'])), Counter(_tokens(item['text']))
        if not all(title[t] or body[t] for t in terms):
            continue
        score = sum(3*min(title[t], 3) + min(body[t], 5) for t in terms)
        hits.append({'id': item['id'], 'title': item['title'], 'source': item['source'],
                     'source_sha256': hashlib.sha256(raw).hexdigest(),
                     'score': score, 'excerpt_start': item['text'][:240]})
    hits.sort(key=lambda h: (-h['score'], h['id']))
    return {'method':'local-lexical-v1', 'query_terms':sorted(terms), 'document_count':len(documents),
            'match_count':len(hits), 'matches':hits[:limit], 'source_truth_verified':False}
