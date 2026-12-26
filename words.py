"""Which word the cat may eat. Shared by the helpers of both systems."""
import re


def last_word(before):
    """(start, end) of the last finished word in the text before the caret, or None when it is not worth it."""
    words = list(re.finditer(r"\S+", before))
    if before and not before[-1].isspace():
        words = words[:-1]  # still being typed: take the finished one before it
    if len(words) < 4 or not 2 <= len(words[-1].group()) <= 30:
        return None
    return words[-1].span()
