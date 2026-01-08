from __future__ import annotations

from typing import Any, Iterable
import asyncio


class HybridSaver:
    """
    混合检查点：
    - 写入：MemorySaver + SqliteSaver
    - 读取：优先 MemorySaver，未命中再读 SqliteSaver
    """

    def __init__(self, memory_saver: Any, sqlite_saver: Any):
        self.memory = memory_saver
        self.sqlite = sqlite_saver

    def get_tuple(self, *args, **kwargs):
        result = self.memory.get_tuple(*args, **kwargs)
        if result is None:
            return self.sqlite.get_tuple(*args, **kwargs)
        return result

    def put(self, *args, **kwargs):
        result = self.memory.put(*args, **kwargs)
        self.sqlite.put(*args, **kwargs)
        return result

    def put_writes(self, *args, **kwargs):
        result = self.memory.put_writes(*args, **kwargs)
        self.sqlite.put_writes(*args, **kwargs)
        return result

    def list(self, *args, **kwargs) -> Iterable:
        try:
            return self.sqlite.list(*args, **kwargs)
        except Exception:
            return self.memory.list(*args, **kwargs)

    def clear_memory(self) -> None:
        """
        尝试清空 MemorySaver 内存缓存。
        具体实现依赖 MemorySaver 内部结构，尽量安全处理。
        """
        if hasattr(self.memory, "clear"):
            self.memory.clear()
            return
        if hasattr(self.memory, "storage"):
            self.memory.storage = {}
            return
        if hasattr(self.memory, "_storage"):
            self.memory._storage = {}

    def clear_memory_for_thread(self, thread_id: str) -> int:
        """
        仅清理指定 thread_id 的内存检查点（尽量兼容内部结构）。

        返回删除的条目数（无法判断时返回 0）。
        """
        storage = None
        if hasattr(self.memory, "storage"):
            storage = getattr(self.memory, "storage")
        elif hasattr(self.memory, "_storage"):
            storage = getattr(self.memory, "_storage")

        if not isinstance(storage, dict):
            return 0

        keys_to_delete = []
        for key in storage.keys():
            if _match_thread_id(key, thread_id):
                keys_to_delete.append(key)

        for key in keys_to_delete:
            storage.pop(key, None)

        return len(keys_to_delete)

    def __getattr__(self, item: str):
        # 兜底：优先 sqlite，缺失再读 memory
        if hasattr(self.sqlite, item):
            return getattr(self.sqlite, item)
        return getattr(self.memory, item)


class AsyncCompatSaver:
    """
    为同步 Saver 提供异步接口，兼容 LangGraph 的 async 执行路径。
    """

    def __init__(self, saver: Any):
        self._saver = saver

    def __getattr__(self, item: str):
        return getattr(self._saver, item)

    async def aget_tuple(self, *args, **kwargs):
        return await asyncio.to_thread(self._saver.get_tuple, *args, **kwargs)

    async def aput(self, *args, **kwargs):
        return await asyncio.to_thread(self._saver.put, *args, **kwargs)

    async def aput_writes(self, *args, **kwargs):
        return await asyncio.to_thread(self._saver.put_writes, *args, **kwargs)

    async def alist(self, *args, **kwargs):
        return await asyncio.to_thread(self._saver.list, *args, **kwargs)

    async def adelete_thread(self, thread_id: str) -> None:
        if hasattr(self._saver, "delete_thread"):
            await asyncio.to_thread(self._saver.delete_thread, thread_id)
            return
        if hasattr(self._saver, "clear_memory_for_thread"):
            await asyncio.to_thread(self._saver.clear_memory_for_thread, thread_id)


def _match_thread_id(key: Any, thread_id: str) -> bool:
    if key is None:
        return False
    if isinstance(key, tuple) and key:
        return str(key[0]) == thread_id
    if isinstance(key, dict):
        return str(key.get("thread_id", "")) == thread_id
    if hasattr(key, "thread_id"):
        return str(getattr(key, "thread_id")) == thread_id
    return False
