from shrike import mark_markdown


def test_strike_and_underline():
    md = "The fee is five dollars and is due monthly."
    out = mark_markdown(md, [("strike", "five dollars"), ("underline", "due monthly")])
    assert out == "The fee is ~~five dollars~~ and is <u>due monthly</u>."


def test_html_table_uses_s_tag():
    md = "<table><tr><td>old value</td><td>new value</td></tr></table>"
    assert "<td><s>old value</s></td>" in mark_markdown(md, [("strike", "old value")])


def test_context_picks_the_right_occurrence():
    md = "the term ends in May. Later, the term ends in June."
    out = mark_markdown(md, [("strike", "the term ends", "Later,", "in June.")])
    assert out == "the term ends in May. Later, ~~the term ends~~ in June."


def test_existing_marks_are_left_alone_with_replace_off():
    md = "already ~~struck text~~ here"
    assert mark_markdown(md, [("strike", "struck text")], replace=False) == md
    assert mark_markdown("a <u>wrong</u> mark", [], replace=False) == "a <u>wrong</u> mark"


def test_parser_marks_are_replaced_by_default_except_link_underlines():
    md = "a <u>wrong</u> mark, ~~also <u>wrong</u>~~, see <u>https://example.org/x</u> and <u>[site](http://a.b)</u>"
    out = mark_markdown(md, [("underline", "mark")])
    assert out == "a wrong <u>mark</u>, also wrong, see <u>https://example.org/x</u> and <u>[site](http://a.b)</u>"


def test_matching_ignores_markup_and_hyphenation():
    md = "a **bold** state-\nment follows"
    assert mark_markdown(md, [("underline", "bold statement")]) == "a <u>**bold** state-\nment</u> follows"


def test_ocr_text_matches_fuzzily_only_for_image_spans():
    md = "In very rare cases, haematemesis was reported."
    ocr = {"kind": "strike", "text": "In very rare eases, haematemesis", "source": "image"}
    assert mark_markdown(md, [ocr]).startswith("~~In very rare cases, haematemesis~~")
    assert mark_markdown(md, [dict(ocr, source="text")]) == md


def test_html_mode_and_nesting_across_inline_tags():
    from shrike import mark_html
    assert mark_html("<p>The fee is <b>five</b> dollars.</p>", [("strike", "five dollars")]) == \
        "<p>The fee is <b><s>five</s></b> <s>dollars</s>.</p>"


def test_struck_and_underlined_text_gets_both_marks():
    md = "the new fee is paid monthly by the tenant"
    out = mark_markdown(md, [("underline", "new fee is paid monthly"), ("strike", "paid monthly by the")])
    assert out == "the <u>new fee is ~~paid monthly~~</u> ~~by the~~ tenant"
    out = mark_markdown(md, [("underline", "fee is paid"), ("strike", "fee is paid")])
    assert out in ("the new ~~<u>fee is paid</u>~~ monthly by the tenant",
                   "the new <u>~~fee is paid~~</u> monthly by the tenant")


def test_tags_do_not_block_matching_across_cells():
    md = "<table><tr><td>Total</td><td>old value</td></tr></table>"
    assert "<td><s>old value</s></td>" in mark_markdown(md, [("strike", "old value", "Total", "")])


def test_elements_are_marked_by_position():
    from shrike import mark_elements
    row = {"page": 0, "kind": "strike", "text": "10 20", "bbox": [0, 0, 100, 10],
           "words": [{"text": "10", "bbox": [5, 0, 15, 10]}, {"text": "20", "bbox": [65, 0, 75, 10]}]}
    cells = [{"page": 0, "bbox": [0, 0, 50, 10], "text": "10"}, {"page": 0, "bbox": [50, 0, 100, 10], "text": "20"},
             {"page": 0, "bbox": [0, 20, 100, 30], "text": "10 20"}]
    out = mark_elements(cells, [row], html=True)
    assert [c["text"] for c in out] == ["<s>10</s>", "<s>20</s>", "10 20"]


def test_short_spans_never_claim_part_of_an_unrelated_word():
    assert mark_markdown("plain text", [("strike", "L", "ly Sufficing", "OWLANDS")]) == "plain text"
    assert mark_markdown("plain text", [("strike", "inte", "x", "y")]) == "plain text"
    assert mark_markdown("see L and plain", [("strike", "L", "see", "and")]) == "see ~~L~~ and plain"
