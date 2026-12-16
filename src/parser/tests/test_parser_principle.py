import json

from matsn_parser.parser_principle import ParserPrincipleLocal

HTML = """<html><body>
<div class="document-header"><table>
<tr><td>დოკუმენტის ნომერი</td><td>123</td></tr>
<tr><td>დოკუმენტის დასახელება</td><td>კოდექსი</td></tr>
<tr><td>უცნობი</td><td>skip</td></tr>
<tr><td>დოკუმენტის ნომერი</td><td>dup</td></tr>
</table></div>
<div id="maindoc">
<style>p{}</style>
<p class="sataurixml">თავი I</p>
<p class="zogadinacilixml">მუხლი 1.</p>
<p class="zogadinacilixml">სათაური</p>
<p class="abzacixml">ა) ერთი</p>
<p class="abzacixml">ბ) ორი<button>x</button></p>
<p class="zogadinacilixml">მუხლი 2.</p>
<p class="muxlixml">1. პუნქტი</p>
<p class="other">ignored</p>
<p class="sataurixml">თავი II</p>
</div></body></html>"""


def test_parse_builds_tree_meta_and_outputs(tmp_path):
    path = tmp_path / 'doc.html'
    path.write_text(HTML, encoding='utf-8')
    doc = ParserPrincipleLocal('0.0.0').parse(path)

    assert doc.meta == {'document_number': '123', 'title': 'კოდექსი'}
    assert [n.text for n in doc.nodes] == ['თავი I', 'თავი II']
    ch1 = doc.nodes[0]
    assert [a.text for a in ch1.children] == ['მუხლი 1. სათაური', 'მუხლი 2.']
    art1, art2 = ch1.children
    assert art1.parent is ch1
    assert art1.children[0].kind == 'subpoint'
    assert art1.children[0].text == 'ა) ერთი\nბ) ორი'
    assert art2.children[0].parent is art2

    data = json.loads(doc.to_json())
    assert data['nodes'][0]['children'][0]['text'] == 'მუხლი 1. სათაური'
    assert 'parent' not in data['nodes'][0]

    md = doc.to_markdown()
    assert md.startswith('# Meta\ndocument_number: 123\ntitle: კოდექსი\n# Content\n## თავი I\n### მუხლი 1. სათაური\nა) ერთი')


def test_html_cache_depends_on_version(tmp_path):
    path = tmp_path / 'doc.html'
    path.write_text(HTML, encoding='utf-8')
    assert ParserPrincipleLocal('a').parse(path).html_cache != ParserPrincipleLocal('b').parse(path).html_cache
