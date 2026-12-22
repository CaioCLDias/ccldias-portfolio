from enum import StrEnum


class Locale(StrEnum):
    PT = "pt"
    EN = "en"

    @property
    def counterpart(self) -> "Locale":
        """The other supported locale: the translation target for content written in this one."""
        return Locale.EN if self is Locale.PT else Locale.PT


DEFAULT_LOCALE = Locale.PT
