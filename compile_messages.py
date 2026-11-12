"""
Kompilon locale/en/LC_MESSAGES/django.po -> django.mo pa nevojë për GNU gettext.

Përdorimi (nga folderi ku është manage.py):
    python compile_messages.py

Kur shton një tekst të ri me {% trans "..." %} ose _("..."), shto edhe çiftin
msgid/msgstr te django.po, ekzekuto këtë skript dhe rindiz serverin.
"""
import ast
import struct
import sys
from pathlib import Path


def parse_po(text):
    messages, msgid, msgstr, section, fuzzy = {}, None, None, None, False
    def flush():
        if msgid is not None and msgstr is not None and (msgid or msgstr) and not fuzzy and msgstr:
            messages[msgid] = msgstr
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith('#,') and 'fuzzy' in line:
            fuzzy = True
            continue
        if line.startswith('#') or not line:
            if not line and section == 'str':
                flush(); msgid = msgstr = section = None; fuzzy = False
            continue
        if line.startswith('msgid '):
            if section == 'str':
                flush(); fuzzy = False
            msgid, msgstr, section = ast.literal_eval(line[6:]), None, 'id'
        elif line.startswith('msgstr '):
            msgstr, section = ast.literal_eval(line[7:]), 'str'
        elif line.startswith('"'):
            piece = ast.literal_eval(line)
            if section == 'id': msgid += piece
            elif section == 'str': msgstr += piece
    if section == 'str':
        flush()
    return messages


def write_mo(messages, path):
    keys = sorted(messages)
    ids = strs = b''
    offsets = []
    for k in keys:
        kb, vb = k.encode('utf-8'), messages[k].encode('utf-8')
        offsets.append((len(ids), len(kb), len(strs), len(vb)))
        ids += kb + b'\0'
        strs += vb + b'\0'
    n = len(keys)
    keystart = 7 * 4 + 16 * n
    valuestart = keystart + len(ids)
    koffsets, voffsets = [], []
    for o1, l1, o2, l2 in offsets:
        koffsets += [l1, o1 + keystart]
        voffsets += [l2, o2 + valuestart]
    out = struct.pack('Iiiiiii', 0x950412de, 0, n, 7 * 4, 7 * 4 + n * 8, 0, 0)
    out += struct.pack('%di' % len(koffsets + voffsets), *(koffsets + voffsets))
    out += ids + strs
    Path(path).write_bytes(out)


if __name__ == '__main__':
    root = Path(__file__).resolve().parent / 'locale'
    count = 0
    for po in root.glob('*/LC_MESSAGES/django.po'):
        msgs = parse_po(po.read_text(encoding='utf-8'))
        write_mo(msgs, po.with_suffix('.mo'))
        print(f'{po.relative_to(root.parent)}: {len(msgs)} përkthime -> {po.with_suffix(".mo").name}')
        count += 1
    if not count:
        sys.exit('Nuk u gjet asnjë django.po')
