"""Text normalisation and n-gram hashing.

Everything that decides "are these two pieces of text the same?" lives here,
so the matching rules are easy to read and easy to change.
"""

import re
import unicodedata

# A "word" is any run of letters or digits, in any script. Punctuation,
# whitespace, markup and casing are ignored, so "The cat—sat." and
# "the cat sat" produce identical tokens.
_WORD = re.compile(r"[^\W_]+")


def tokens(text: str) -> list[str]:
    """Lowercase, Unicode-normalised word tokens."""
    return _WORD.findall(unicodedata.normalize("NFKC", text).casefold())


def gram_hashes(toks: list[str], n: int):
    """Yield a hash for every contiguous n-token window in `toks`.

    Hashes (not strings) are stored so the index stays small; Python's
    64-bit string hash makes accidental collisions negligible within a run.
    """
    for i in range(len(toks) - n + 1):
        yield hash(" ".join(toks[i:i + n]))
