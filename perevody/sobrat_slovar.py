"""Собирает perevody.json из простого списка «русский | қазақша | english». Запуск: python3 sobrat_slovar.py список.txt"""
import json, sys
d = {}
for n, l in enumerate(open(sys.argv[1], encoding="utf-8"), 1):
    if l.strip():
        p = [x.strip() for x in l.rstrip("\n").split(" | ")]
        assert len(p) == 3, (n, l)
        assert p[0] not in d, ("повтор", p[0])
        for x in p[1:]:
            assert {c for c in __import__("re").findall(r"\{\w\}", p[0])} == {c for c in __import__("re").findall(r"\{\w\}", x)}, (n, l)
        d[p[0]] = p[1:]
json.dump(d, open("perevody.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print(len(d), "фраз")
