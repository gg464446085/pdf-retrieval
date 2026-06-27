from __future__ import annotations

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas


def create_sample_pdf(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    c.setFont("STSong-Light", 18)
    c.drawString(72, height - 72, "中华人民共和国示例法")
    c.setFont("STSong-Light", 14)
    y = height - 120
    lines = [
        "第一章 合同履行",
        "第一条 押金返还",
        "租赁合同终止后，出租人应当按照约定返还押金；无正当理由拒不返还的，应当承担违约责任。",
        "第二条 修缮义务",
        "出租物需要维修时，出租人应当在合理期限内履行维修义务；承租人也可以按照约定自行维修。",
        "第二章 消费者权益",
        "第三条 退款处理",
        "经营者提供商品或者服务不符合约定的，应当按照约定或者法律规定承担退货、退款、修理等责任。",
    ]
    def draw_wrapped(text: str, max_chars: int = 31) -> None:
        nonlocal y
        chunks = [text[i : i + max_chars] for i in range(0, len(text), max_chars)] or [text]
        for chunk in chunks:
            if y < 80:
                c.showPage()
                c.setFont("STSong-Light", 14)
                y = height - 72
            c.drawString(72, y, chunk)
            y -= 28

    for line in lines:
        if y < 80:
            c.showPage()
            c.setFont("STSong-Light", 14)
            y = height - 72
        draw_wrapped(line, max_chars=31)
    c.save()


if __name__ == "__main__":
    create_sample_pdf(Path("samples/sample_law.pdf"))
    print("created samples/sample_law.pdf")
