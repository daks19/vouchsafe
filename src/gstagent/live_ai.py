"""Live AI for the public, fictional demo. The scripted sentences and recorded translations stay recorded; anything
else may go to the AI, inside a daily budget. Any AI failure falls back to the recorded path and says so, so a busy
or exhausted free tier never breaks a click. Real client data never comes here (that is `--real`, with a paid key)."""

import concurrent.futures
import datetime
import os
import threading
from collections.abc import Callable

from gstagent import language, llm
from gstagent.agent import demo, reply

TIMEOUT = 8  # seconds a live call may take before the recorded path answers instead
_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=4)


def today() -> datetime.date:
    return datetime.datetime.now(datetime.timezone.utc).date()


def has_key() -> bool:
    """A free-tier key to use, and a free-tier provider chosen (never the paid Claude or Lyzr key)."""
    llm.load_dotenv()
    return os.environ.get("LLM_PROVIDER", "gemini").strip().lower() in ("gemini", "groq") and bool(
        os.environ.get("GEMINI_API_KEY") or os.environ.get("GROQ_API_KEY"))


def enabled() -> bool:
    """LIVE_AI=1 on the host, and a free-tier key to use."""
    return os.environ.get("LIVE_AI") == "1" and has_key()


class Budget:
    """Live calls allowed a day (UTC) for the whole demo and for each client workspace."""

    def __init__(self, daily: int = 200, per_client: int = 25):
        self.daily, self.per_client = daily, per_client
        self.day, self.used, self.by = today(), 0, {}
        self.lock = threading.Lock()

    def _roll(self) -> None:
        if (d := today()) != self.day:
            self.day, self.used, self.by = d, 0, {}

    def take(self, client: object) -> bool:
        with self.lock:
            self._roll()
            if self.used >= self.daily or self.by.get(client, 0) >= self.per_client:
                return False
            self.used += 1
            self.by[client] = self.by.get(client, 0) + 1
            return True

    def left(self) -> int:
        with self.lock:
            self._roll()
            return self.daily - self.used


BUDGET = Budget()


class Live:
    """One workspace's reply reader and translator. `who` says what handled the last call."""

    def __init__(self, budget: Budget, client: object, offline_classify: Callable[[str, str], str],
                 offline_translate: Callable[[str, str], str],
                 live_classify: Callable[[str, str], str] | None = None,
                 live_translate: Callable[[str, str], str] | None = None):
        self.budget, self.client = budget, client
        self.offline_classify, self.offline_translate = offline_classify, offline_translate
        # looked up at call time, so the real readers can be swapped (tests) after the workspace exists
        self.live_classify = live_classify or (lambda q, r: reply.classify(q, r))
        self.live_translate = live_translate or (lambda t, lang: language.translate(t, lang))
        self.who = "recorded rules"
        self._translated: dict[tuple[str, str], str] = {}

    @staticmethod
    def _run(fn: Callable, *args):
        fut = _POOL.submit(fn, *args)
        try:
            return fut.result(timeout=TIMEOUT)
        except concurrent.futures.TimeoutError as e:
            fut.cancel()  # still queued behind slow calls: never make a call nobody will see
            raise llm.Busy(f"no answer in {TIMEOUT} s") from e

    def classify(self, question: str, text: str) -> str:
        if text in demo.SCRIPTED:  # the guided path never waits for, or spends, the AI
            self.who = "recorded rules"
            return self.offline_classify(question, text)
        if not self.budget.take(self.client):
            self.who = "recorded rules (AI limit reached)"
            return self.offline_classify(question, text)
        try:
            out = self._run(self.live_classify, question, text)
        except llm.LLMError:
            self.who = "recorded rules (AI busy)"
            return self.offline_classify(question, text)
        self.who = llm.LAST or "the AI"
        return out

    def translate(self, text: str, lang: str) -> str:
        try:
            return self.offline_translate(text, lang)
        except llm.LLMError:
            pass  # not recorded: try the AI
        if (text, lang) in self._translated:
            return self._translated[text, lang]
        if not self.budget.take(self.client):
            raise llm.LLMError("AI limit reached for today")
        out = self._run(self.live_translate, text, lang)
        self._translated[text, lang] = out
        return out
