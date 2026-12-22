from collections.abc import Callable

from fastapi import BackgroundTasks

from app.services.translation_jobs import TranslationJob


class BackgroundTranslationQueue:
    """`TranslationQueue` that runs each job after the response is sent."""

    def __init__(self, tasks: BackgroundTasks, runner: Callable[[TranslationJob], None]) -> None:
        self._tasks = tasks
        self._runner = runner

    def enqueue(self, job: TranslationJob) -> None:
        self._tasks.add_task(self._runner, job)
