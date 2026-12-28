# -*- coding: utf-8 -*-

# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import logging
import re
from urllib.parse import urljoin

from .base_adapter import BaseSiteAdapter
from ..htmlcleanup import stripHTML

logger = logging.getLogger(__name__)


def getClass():
    return KolNovelComAdapter


class KolNovelComAdapter(BaseSiteAdapter):
    @staticmethod
    def getSiteDomain():
        return "kolnovel.com"

    @classmethod
    def getAcceptDomains(cls):
        return ["kolnovel.com", "www.kolnovel.com"]

    @classmethod
    def getSiteExampleURLs(cls):
        return "https://kolnovel.com/series/bastard/"

    def getSiteURLPattern(self):
        return r"https?://(?:www\.)?kolnovel\.com/series/(?P<story_id>[^/?#]+)/?"

    def __init__(self, configuration, url):
        super(KolNovelComAdapter, self).__init__(configuration, url)
        story_id = re.match(self.getSiteURLPattern(), url).group("story_id")
        self.story.setMetadata("storyId", story_id)
        self._setURL(f"https://{self.getSiteDomain()}/series/{story_id}/")
        self.story.setMetadata("siteabbrev", "kolnv")
        self.story.setMetadata("language", "Arabic")

    def extractChapterUrlsAndMetadata(self):
        data = self.get_request(self.url)
        soup = self.make_soup(data)

        title_el = soup.select_one("h1.kol-series-dossier__title, h1")
        if title_el:
            self.story.setMetadata("title", stripHTML(title_el))

        byline = soup.select_one(".kol-series-dossier__byline")
        if byline:
            author_name = re.sub(r"^\s*بقلم\s*", "", stripHTML(byline)).strip()
            if author_name:
                self.story.addToList("author", author_name)
                self.story.addToList("authorId", author_name)
                self.story.addToList("authorUrl", self.url)
        if not self.story.getList("author"):
            self.story.addToList("author", "Unknown")
            self.story.addToList("authorId", "unknown")
            self.story.addToList("authorUrl", self.url)

        for a in soup.select("a[href*='/genres/'], a[href*='/genre/']"):
            label = stripHTML(a).strip()
            if label:
                self.story.addToList("genre", label)

        cover_el = soup.select_one("meta[property='og:image'], .kol-series-dossier__cover img")
        if cover_el:
            src = cover_el.get("content") if cover_el.name == "meta" else (
                cover_el.get("src") or cover_el.get("data-src")
            )
            if src:
                self.setCoverImage(self.url, urljoin(self.url, src))

        desc_el = soup.select_one(".kol-series-dossier__prose, .kol-series-dossier__synopsis")
        if desc_el:
            self.setDescription(self.url, desc_el)

        chap_url_re = re.compile(r"^https?://(?:www\.)?kolnovel\.com/[^/?#]+-\d+/?$")
        seen = set()
        page = 1
        max_pages = 200
        while page <= max_pages:
            list_url = (
                f"{self.url}?chapter_volume=__kol_all__&chapter_search"
                f"&chapter_order=oldest&chapter_page={page}"
            )
            page_html = self.get_request(list_url, referer=self.url)
            page_soup = self.make_soup(page_html)
            added = 0
            container = page_soup.select(
                ".kol-series-editorial__chapter-table a[href], "
                ".kol-series-editorial__chapter-groups a[href]"
            )
            for a in container:
                href = urljoin(self.url, a["href"].strip())
                if not chap_url_re.match(href) or href in seen:
                    continue
                seen.add(href)
                num_el = a.select_one(".kol-series-chapter__numeral")
                copy_el = a.select_one(".kol-series-chapter__title-copy")
                if num_el and copy_el:
                    title = f"{stripHTML(num_el).strip()} - {stripHTML(copy_el).strip()}"
                elif copy_el:
                    title = stripHTML(copy_el).strip()
                else:
                    title = stripHTML(a).strip()
                self.add_chapter(title, href)
                added += 1
            if not added:
                break
            next_page_re = re.compile(rf"chapter_page={page + 1}\b")
            if not page_soup.find("a", href=next_page_re):
                break
            page += 1

    def getChapterText(self, url):
        data = self.get_request(url)
        soup = self.make_soup(data)

        content = soup.select_one("#kol_content, .epcontent.entry-content, .entry-content")
        if not content:
            return ""

        for tag in content.select("script, style, ins, .ads, .code-block, .kol-reader-ad"):
            tag.decompose()

        return self.utf8FromSoup(url, content)
