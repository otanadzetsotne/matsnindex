import pytest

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


@pytest.fixture
def html() -> str:
    return HTML
