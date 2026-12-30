import logging
import re
import sys

REDACTION_PATTERNS = [
    (re.compile(r"(Bearer\s+)[A-Za-z0-9\-_\.=]+", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"(sk-[A-Za-z0-9\-_]{8,})"), "[REDACTED_API_KEY]"),
    (re.compile(r"(ps_session=)[^;\s]+"), r"\1[REDACTED]"),
    (re.compile(r'("password"\s*:\s*")[^"]*(")', re.IGNORECASE), r"\1[REDACTED]\2"),
]


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        redacted = msg
        for pattern, replacement in REDACTION_PATTERNS:
            redacted = pattern.sub(replacement, redacted)
        if redacted != msg:
            record.msg = redacted
            record.args = ()
        return True


def configure_logging(debug: bool = False) -> None:
    level = logging.DEBUG if debug else logging.INFO
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    )
    handler.addFilter(RedactingFilter())

    root = logging.getLogger("productsignal")
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(handler)
    root.propagate = False


logger = logging.getLogger("productsignal")
