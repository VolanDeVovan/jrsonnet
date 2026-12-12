"""Minimal SCIP (protobuf) reader: no dependencies.

Yields documents as dicts:
  {path, occurrences: [{range, symbol, roles, enclosing}], symbols: [{symbol, kind, display, enclosing, rels}]}
"""
import sys


def _varint(buf, i):
    shift = 0
    out = 0
    while True:
        b = buf[i]
        i += 1
        out |= (b & 0x7F) << shift
        if not b & 0x80:
            return out, i
        shift += 7


def _fields(buf):
    i = 0
    n = len(buf)
    while i < n:
        key, i = _varint(buf, i)
        num, wt = key >> 3, key & 7
        if wt == 0:
            v, i = _varint(buf, i)
        elif wt == 2:
            ln, i = _varint(buf, i)
            v = buf[i:i + ln]
            i += ln
        elif wt == 1:
            v = buf[i:i + 8]
            i += 8
        elif wt == 5:
            v = buf[i:i + 4]
            i += 4
        else:
            raise ValueError(f"wire type {wt}")
        yield num, wt, v


def _packed(v, wt):
    if wt == 0:
        return [v]
    out = []
    i = 0
    while i < len(v):
        x, i = _varint(v, i)
        out.append(x)
    return out


def _occ(buf):
    o = {"range": [], "symbol": "", "roles": 0, "enclosing": []}
    for num, wt, v in _fields(buf):
        if num == 1:
            o["range"] += _packed(v, wt)
        elif num == 2:
            o["symbol"] = v.decode()
        elif num == 3:
            o["roles"] = v
        elif num == 7:
            o["enclosing"] += _packed(v, wt)
    r = o["range"]
    if len(r) == 3:
        o["range"] = [r[0], r[1], r[0], r[2]]
    e = o["enclosing"]
    if len(e) == 3:
        o["enclosing"] = [e[0], e[1], e[0], e[2]]
    return o


def _sym(buf):
    s = {"symbol": "", "kind": 0, "display": "", "enclosing": "", "rels": []}
    for num, wt, v in _fields(buf):
        if num == 1:
            s["symbol"] = v.decode()
        elif num == 5:
            s["kind"] = v
        elif num == 6:
            s["display"] = v.decode()
        elif num == 8:
            s["enclosing"] = v.decode()
        elif num == 4:
            rel = {"symbol": "", "impl": False, "ref": False, "typedef": False}
            for n2, w2, v2 in _fields(v):
                if n2 == 1:
                    rel["symbol"] = v2.decode()
                elif n2 == 2:
                    rel["ref"] = bool(v2)
                elif n2 == 3:
                    rel["impl"] = bool(v2)
                elif n2 == 4:
                    rel["typedef"] = bool(v2)
            s["rels"].append(rel)
    return s


def documents(path):
    buf = memoryview(open(path, "rb").read())
    for num, wt, v in _fields(buf):
        if num != 2:
            continue
        d = {"path": "", "occurrences": [], "symbols": []}
        for n2, w2, v2 in _fields(v):
            if n2 == 1:
                d["path"] = bytes(v2).decode()
            elif n2 == 2:
                d["occurrences"].append(_occ(bytes(v2)))
            elif n2 == 3:
                d["symbols"].append(_sym(bytes(v2)))
        yield d


if __name__ == "__main__":
    for d in documents(sys.argv[1]):
        if len(sys.argv) > 2 and sys.argv[2] not in d["path"]:
            continue
        print("==", d["path"], len(d["occurrences"]), len(d["symbols"]))
        for o in d["occurrences"][:int(sys.argv[3]) if len(sys.argv) > 3 else 40]:
            print(o)
        for s in d["symbols"][:15]:
            print(s)
