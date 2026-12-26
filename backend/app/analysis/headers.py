"""Is a ``.h`` file C or C++? Decided from its text, outside comments and literals.

Both regular expressions are linear: this runs in the worker on hostile input.
"""

import re

_NOISE = re.compile(
    rb"//[^\n]*"
    rb"|/\*[^*]*\*+(?:[^/*][^*]*\*+)*/"  # a closed comment
    rb"|/\*.*\Z"  # an unclosed one takes the rest, once
    rb'|"(?:[^"\\\n]|\\.)*"?'
    rb"|'(?:[^'\\\n]|\\.)*'?",
    re.DOTALL,
)
# Things C cannot say. Each alternative starts at a line start and stays on that line.
_CPP = re.compile(
    rb"^[ \t]*(?:class[ \t]+\w+[ \t]*(?:final[ \t]*)?(?:\{|:(?!:)|;|\r?$)"
    rb"|namespace\b|template[ \t]*<"
    rb"|(?:public|private|protected)[ \t]*:|using[ \t]+\w+"
    rb"|#[ \t]*include[ \t]*<\w+>)"
    rb"|\w::\w",
    re.MULTILINE,
)


def is_cpp(source: bytes) -> bool:
    return _CPP.search(_NOISE.sub(b" ", source)) is not None
