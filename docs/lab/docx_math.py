"""Native Word equations (OMML) generated from LaTeX.

python-docx can only write plain runs, so formulas used to be centred text in
Cambria Math.  This helper converts LaTeX -> MathML (latex2mathml) -> OMML
(mathml2omml), which Word stores as a real equation object that can be edited
in the equation editor.

Both packages are build-time only dependencies:

    pip install latex2mathml mathml2omml

If they are missing, `add_equation` falls back to centred Cambria Math text so
the report can still be generated.
"""
from __future__ import annotations

import re

from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Pt

_CACHE: dict[str, str | None] = {}

# Spacing commands are normalised to plain "\ " runs: mathml2omml turns
# <mspace> into an empty run, which LibreOffice silently drops.
_SPACING = [
    (r"\qquad", r"\ \ \ \ "),
    (r"\quad", r"\ \ \ "),
    (r"\;", r"\ "),
    (r"\,", r"\ "),
]
# Upright operator names.  \max becomes an italic run and looks like a variable.
_OPERATORS = [
    (r"\bmod", r"\ \text{mod}\ "),
    (r"\max", r"\text{max}"),
    (r"\min", r"\text{min}"),
]


def _normalise(latex: str) -> str:
    for old, new in _SPACING:
        latex = latex.replace(old, new)
    for old, new in _OPERATORS:
        latex = latex.replace(old, new)
    return latex


def latex_to_omml(latex: str) -> str | None:
    """Return an ``<m:oMathPara>`` XML string, or None if conversion fails."""
    latex = _normalise(latex)
    if latex in _CACHE:
        return _CACHE[latex]
    try:
        import latex2mathml.converter as l2m
        import mathml2omml
    except ImportError:
        _CACHE[latex] = None
        return None
    try:
        mathml = l2m.convert(latex)
        omml = mathml2omml.convert(mathml)
        if not (omml.startswith("<m:oMath") and omml.endswith("</m:oMath>")):
            raise ValueError("unexpected OMML payload")
        # mathml2omml emits <m:rad> without radPr/deg, which Word needs in
        # order to keep the radicand. Add the square-root form explicitly.
        omml = omml.replace(
            "<m:rad>",
            '<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/>',
        )
        # \quad / \qquad arrive as <mspace>, which mathml2omml turns into an
        # empty run.  LibreOffice drops empty runs, so put real spaces back
        # (xml:space="preserve" keeps them in Word).
        omml = omml.replace(
            "<m:r><m:t></m:t></m:r>",
            '<m:r><m:t xml:space="preserve">    </m:t></m:r>',
        )
        # \sum without an upper bound leaves an empty <m:sup>, which Word and
        # LibreOffice draw as a placeholder box.  Hide it explicitly.
        omml = re.sub(
            r"(<m:naryPr>.*?)(</m:naryPr>)",
            r'\1<m:supHide m:val="1"/>\2',
            omml,
        )
        inner = omml[len("<m:oMath>"):-len("</m:oMath>")]
        xml = (
            f'<m:oMathPara {nsdecls("m")}>'
            f"<m:oMath>{inner}</m:oMath>"
            "</m:oMathPara>"
        )
        _CACHE[latex] = xml
        return xml
    except Exception:
        _CACHE[latex] = None
        return None


def add_equation(paragraph, latex: str, fallback: str | None = None, size: float = 12) -> bool:
    """Append a real Word equation to ``paragraph``.

    Returns True when OMML was written, False when the plain-text fallback was
    used.  The paragraph should not contain other runs (Word treats an
    ``m:oMathPara`` as its own paragraph payload).
    """
    xml = latex_to_omml(latex)
    if xml is None:
        run = paragraph.add_run(fallback or latex)
        run.font.name = "Cambria Math"
        run.font.size = Pt(size)
        run.italic = True
        return False
    paragraph._p.append(parse_xml(xml))
    return True
