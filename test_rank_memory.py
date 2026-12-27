"""Asset-free regression for the real rank method; not a retrieval benchmark."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from memory_limits import title_memory

def build(source, fixtures=None):
    tree=ast.parse(source)
    # Avoid catalog/model I/O; exercise Search.rank itself with frozen fixtures.
    tree.body=[n for n in tree.body if not (
        isinstance(n,ast.ImportFrom) and n.module in ("e5","rapidfuzz")
        or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="RETAIL" for t in n.targets))]
    ns={"__name__":"rank_fixture", "__file__":str(Path("search.py").resolve()),
        "RETAIL":{"usd_uzs":12000,"rate_date":"fixture"},
        "process":SimpleNamespace(extractOne=lambda *a,**k: None),
        "fuzz":SimpleNamespace(ratio=None)}
    exec(compile(tree,"search.py","exec"),ns)
    engine=ns["Search"].__new__(ns["Search"])
    if fixtures is None:
        fixtures = [
        ("fit","MacBook Air 16GB/512GB",8000000),
        ("smallram","MacBook Air 8GB/512GB",6000000),
        ("smalldisk","MacBook Air 16GB/256GB",6000000),
        ("overbudget","MacBook Air 32GB/1TB",13000000),
        ("unknown","MacBook Air 512GB",4000000),
        ("case","MacBook Air case 16GB/512GB",100000),
        ]
    engine.items=[{"id":i,"title":t,"price":p} for i,t,p in fixtures]
    engine.prices=np.array([i["price"] for i in engine.items])
    engine.titles=[ns["clean"](i["title"]) for i in engine.items]
    engine.tokens=[set(t.split()) for t in engine.titles]
    engine.postings={}
    for i,words in enumerate(engine.tokens):
        for token in words: engine.postings.setdefault(token,[]).append(i)
    engine.terms=sorted(engine.postings)
    engine.word=TfidfVectorizer()
    engine.char=TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5))
    engine.words=engine.word.fit_transform(engine.titles)
    engine.chars=engine.char.fit_transform(engine.titles)
    engine.vocab=sorted(engine.word.vocabulary_)
    engine.vectors=np.full((len(engine.items),1),.9)
    engine.encoder=SimpleNamespace(encode=lambda *a,**kw:np.ones((1,1)))
    return engine

QUERIES=["MacBook Air 16/512 1000 USD","MacBook Air 16GB RAM 512GB SSD 1000 USD",
         "макбук air ОЗУ 16 ГБ SSD 512 ГБ до 1000 долларов",
         "mackbook air 16GB/512GB 1000 dollargacha"]

class ConstraintTests(unittest.TestCase):
    def test_evidence(self):
        self.assertEqual(title_memory("MacBook Air 16GB/1TB"),(16,1024))
        self.assertEqual(title_memory("RAM 16GB SSD 512GB"),(16,512))
        self.assertEqual(title_memory("MacBook Air 512GB"),(None,512))
        self.assertEqual(title_memory("GPU VRAM 16GB"),(None,None))
    def test_real_rank(self):
        eng=build(Path("search.py").read_text())
        for q in QUERIES:
            for mode in ("keyword","semantic","hybrid","rerank"):
                with self.subTest(query=q,mode=mode):
                    result=eng.rank(q,mode)
                    self.assertEqual([x["id"] for x in result["results"]],["fit"])
                    self.assertEqual((result["ram_min_gb"],result["storage_min_gb"],result["cap"]),(16,512,12000000))

if __name__=="__main__": unittest.main()
