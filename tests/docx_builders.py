"""Build small .docx test files in memory."""
import helpers  # noqa: F401  (sets sys.path)
from dclint.sampledata import NS, docx_bytes

INS = '<w:ins w:id="1" w:author="Demo"><w:r><w:t>new</w:t></w:r></w:ins>'
DEL = '<w:del w:id="2" w:author="Demo"><w:r><w:delText>old</w:delText></w:r></w:del>'


def para(inner):
    return ("x", f"<w:p>{inner}</w:p>")


def run(text, bold=None):
    """bold: None for plain, True for <w:b/>, or a string for the w:val attribute."""
    if bold is None:
        props = ""
    elif bold is True:
        props = "<w:rPr><w:b/></w:rPr>"
    else:
        props = f'<w:rPr><w:b w:val="{bold}"/></w:rPr>'
    return f"<w:r>{props}<w:t>{text}</w:t></w:r>"


def comments_part(n):
    items = "".join(f'<w:comment w:id="{i}" w:author="Demo"><w:p><w:r><w:t>c</w:t></w:r></w:p></w:comment>'
                    for i in range(n))
    return {"word/comments.xml": f'<w:comments xmlns:w="{NS}">{items}</w:comments>'}


def build(blocks, parts=None):
    return docx_bytes(blocks, parts)
