from src.graph.checkpointer import HybridSaver


class DummySaver:
    def __init__(self):
        self.data = {}
        self.writes = []

    def get_tuple(self, key):
        return self.data.get(key)

    def put(self, key, value):
        self.data[key] = value
        return value

    def put_writes(self, key, value):
        self.writes.append((key, value))
        return value

    def list(self):
        return list(self.data.items())


def test_hybrid_put_and_get():
    mem = DummySaver()
    sql = DummySaver()
    saver = HybridSaver(mem, sql)

    saver.put("k1", "v1")
    assert mem.get_tuple("k1") == "v1"
    assert sql.get_tuple("k1") == "v1"


def test_hybrid_get_fallback():
    mem = DummySaver()
    sql = DummySaver()
    sql.put("k2", "v2")
    saver = HybridSaver(mem, sql)

    assert saver.get_tuple("k2") == "v2"


def test_clear_memory_for_thread():
    mem = DummySaver()
    sql = DummySaver()
    mem.storage = {
        ("t1", "ns", "c1"): "v1",
        ("t2", "ns", "c2"): "v2",
    }
    saver = HybridSaver(mem, sql)
    removed = saver.clear_memory_for_thread("t1")
    assert removed == 1
    assert ("t1", "ns", "c1") not in mem.storage
