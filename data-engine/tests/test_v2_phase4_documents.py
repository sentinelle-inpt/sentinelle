import io

import pytest

from data_engine.documents import DocumentError, Page, parse, redact, split, words


def pdf(*pages):
    """A minimal text PDF, written by hand: no extra dependency for tests."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>", f"<< /Type /Pages /Count {len(pages)} /Kids [{' '.join(f'{4 + 2 * i} 0 R' for i in range(len(pages)))}] >>",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET"
        objects += [f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {5 + 2 * i} 0 R /Resources << /Font << /F1 3 0 R >> >> >>",
                    f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream"]
    out, offsets = b"%PDF-1.4\n", []
    for n, o in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n{o}\nendobj\n".encode()
    table = "".join(f"{o:010} 00000 n \n" for o in offsets)
    return out + f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{table}trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{len(out)}\n%%EOF".encode()


def office(kind):
    out = io.BytesIO()
    if kind == "docx":
        import docx
        d = docx.Document()
        d.add_paragraph("Budget note")
        t = d.add_table(2, 2)
        for i, v in enumerate(("Year", "Budget", "2027", "5000")):
            t.cell(i // 2, i % 2).text = v
        d.save(out)
    elif kind == "pptx":
        import pptx
        p = pptx.Presentation()
        for title in ("First", "Second slide"):
            p.slides.add_slide(p.slide_layouts[5]).shapes.title.text = title
        p.save(out)
    else:
        import openpyxl
        b = openpyxl.Workbook()
        b.active.title = "Prices"
        for r in (["Product", "Price"], ["A", 10]):
            b.active.append(r)
        b.save(out)
    return out.getvalue()


def test_every_format_keeps_its_page_numbers():
    got = parse(pdf("Alpha page about prices", "Beta page about stock"), "x.PDF")
    assert [(p.number, p.text.strip()) for p in got.pages] == [(1, "Alpha page about prices"), (2, "Beta page about stock")]
    assert parse(pdf("Title", "Beta"), "x.pdf").warnings == []          # short pages are not scans
    assert "1 of 3" not in "".join(parse(pdf("A", "", "B"), "x.pdf").warnings)
    assert "2 of 3" in parse(pdf("A", "", ""), "x.pdf").warnings[0]
    assert "Year: 2027; Budget: 5000" in parse(office("docx"), "a.docx").pages[0].text
    slides = parse(office("pptx"), "a.pptx")
    assert slides.unit == "slide" and slides.pages[1] == Page(2, "Second slide")
    sheet = parse(office("xlsx"), "a.xlsx")
    assert (sheet.unit, sheet.pages[0].label, sheet.pages[0].text) == ("sheet", "Prices", "Product: A; Price: 10")
    assert parse("Nom;Prix\nThé;5".encode("cp1252"), "a.csv").pages[0].text == "Nom: Thé; Prix: 5"
    assert parse(b"<p>Hi</p><script>bad()</script>", "a.html").pages[0].text == "Hi"


@pytest.mark.parametrize("data, name, why", [(b"x", "a.exe", "not supported"), (b"no", "a.pdf", "damaged"), (b"no", "a.docx", "cannot be read"),
                                             (b"  ", "a.txt", "no text"), (pdf("", ""), "scan.pdf", "OCR")])
def test_unreadable_files_are_explained(data, name, why):
    with pytest.raises(DocumentError, match=why):
        parse(data, name)


def test_passages_stay_on_their_page_and_lose_nothing():
    long = "\n\n".join(f"Paragraph {i}. " + "word " * 60 for i in range(20))
    chunks = split([Page(1, long), Page(2, "short"), Page(3, "x" * 5000)])
    assert all(len(c.text) <= 1200 for c in chunks) and {c.page for c in chunks} == {1, 2, 3}
    assert all(any(f"Paragraph {i}." in c.text for c in chunks if c.page == 1) for i in range(20))
    assert sum(len(c.text) for c in chunks if c.page == 3) >= 5000                 # passages overlap a little


def test_search_terms_ignore_accents_case_and_arabic_articles():
    assert words("Les Téléphones") == words("telephone") and words("الأسعار") == words("اسعار")
    assert words("the price of 5") == ["price", "5"]


def test_personal_data_is_found_and_hidden():
    text = "Write to a.b@corp.ma or 06 12 34 56 78, CIN AB123456, card 4111 1111 1111 1111, IBAN FR76 3000 6000 0112 3456 7890 189."
    clean, found = redact(text)
    assert found == {"email": 1, "phone": 1, "national_id": 1, "card": 1, "iban": 1}
    assert not any(x in clean for x in ("corp", "4111", "AB123456", "3000 6000", "56 78"))
    assert redact("Order 4111111111111112, price 1 299,00 MAD in 2026-12-23, model AB12345")[1] == {}
