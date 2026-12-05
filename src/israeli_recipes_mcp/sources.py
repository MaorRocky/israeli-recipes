"""Israeli food blogs to index. Add a Source to extend coverage.

`sitemap` is the sitemap (or sitemap index) to start from.
`sitemap_filter` selects which child sitemaps to follow (regex on the URL).
`url_filter` selects which page URLs are recipes (regex on the URL).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Source:
    id: str
    name: str
    homepage: str
    sitemap: str
    sitemap_filter: str = r"recipe"
    url_filter: str = r"/recipe/"


SOURCES: dict[str, Source] = {
    s.id: s
    for s in [
        Source(
            id="10dakot",
            name="10 דקות",
            homepage="https://www.10dakot.co.il",
            sitemap="https://www.10dakot.co.il/sitemap_index.xml",
        ),
        Source(
            id="foody",
            name="Foody",
            homepage="https://foody.co.il",
            sitemap="https://foody.co.il/sitemap_index.xml",
            sitemap_filter=r"foody_recipe-sitemap",
            url_filter=r"/foody_recipe/",
        ),
    ]
}


def source_for_url(url: str) -> Source | None:
    for s in SOURCES.values():
        host = s.homepage.split("//", 1)[1].removeprefix("www.")
        if host in url:
            return s
    return None
