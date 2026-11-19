import asyncio


class BroadcastHub:
    def __init__(self):
        self._subscribers: set[tuple[asyncio.Queue, asyncio.AbstractEventLoop, str]] = set()

    def subscribe(self, language: str):
        queue = asyncio.Queue()
        loop = asyncio.get_running_loop()
        subscriber = (queue, loop, language.casefold())
        self._subscribers.add(subscriber)
        return queue, subscriber

    def unsubscribe(self, subscriber) -> None:
        self._subscribers.discard(subscriber)

    def publish(self, announcement: dict) -> int:
        delivered = 0
        target_language = str(announcement.get("language") or "English").casefold()
        for queue, loop, language in tuple(self._subscribers):
            if language not in {"all", target_language}:
                continue
            try:
                loop.call_soon_threadsafe(queue.put_nowait, announcement)
                delivered += 1
            except RuntimeError:
                self._subscribers.discard((queue, loop, language))
        return delivered


broadcast_hub = BroadcastHub()
