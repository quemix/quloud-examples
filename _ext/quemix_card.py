"""Put the Quloud card at the end of the top page's list of articles (identical in the calculation examples and the technical notes).

The top page lists its articles in a ``.. container:: case-list`` (calculation examples) or
``.. container:: book-list`` (technical notes), a bullet list drawn as a grid of cards.
After the page body is rendered, this extension appends one more item, the "About Quloud" card
(a link to the Quloud product page and a sentence, ``quemix_card_text`` in ``html_context``),
as the last ``<li>`` of that list. The item has the same structure as the others (a ``<p>`` with
the link, then a ``<p>`` with the text), so each site's list styles in ``_static/custom.css``
apply to it unchanged.

The item is rendered by the ``quloud_card`` macro of ``_templates/quemix-macros.html``, which also
builds the product page URL, so the URL is made in one place.
If the top page has no such list, the card is not added and the build warns.
"""
import re

from sphinx.util import logging

logger = logging.getLogger(__name__)

# The first ``<ul>`` of the first ``case-list`` / ``book-list`` container, up to its closing ``</ul>``.
LIST = re.compile(
    r'(<div class="(?:[^"]*\s)?(?:case-list|book-list)(?:\s[^"]*)?">\s*<ul[^>]*>)(.*?)(</ul>)',
    re.DOTALL,
)
RENDER = '{% from "quemix-macros.html" import quloud_card with context %}{{ quloud_card("top-card") }}'


def add_card(app, pagename, _templatename, context, _doctree):
    if pagename != app.config.root_doc or 'body' not in context:
        return
    found = LIST.search(context['body'])
    if found is None or '<ul' in found.group(2):
        logger.warning('the top page has no flat case-list/book-list; the Quloud card is not added',
                       type='quloud', subtype='quemix_card')
        return
    card = app.builder.templates.render_string(RENDER, context)
    items = found.group(2).rstrip() + '\n' + card + '\n'
    context['body'] = context['body'][:found.start(2)] + items + context['body'][found.end(2):]


def setup(app):
    app.connect('html-page-context', add_card)
    return {'parallel_read_safe': True, 'parallel_write_safe': True}
