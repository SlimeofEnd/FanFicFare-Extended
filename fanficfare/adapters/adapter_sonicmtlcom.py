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
    return SonicMTLComAdapter


class SonicMTLComAdapter(BaseSiteAdapter):
    @staticmethod
    def getSiteDomain():
        return "www.sonicmtl.com"

    @classmethod
    def getAcceptDomains(cls):
        return ["sonicmtl.com", "www.sonicmtl.com"]

    @classmethod
    def getSiteExampleURLs(cls):
        return "https://www.sonicmtl.com/novel/complete-martial-arts-attributes/"

    def getSiteURLPattern(self):
        return r"https?://(?:www\.)?sonicmtl\.com/novel/(?P<story_id>[^/?#]+)/?"

    def __init__(self, configuration, url):
        super(SonicMTLComAdapter, self).__init__(configuration, url)
        story_id = re.match(self.getSiteURLPattern(), url).group("story_id")
        self.story.setMetadata("storyId", story_id)
        self._setURL(f"https://{self.getSiteDomain()}/novel/{story_id}/")
        self.story.setMetadata("siteabbrev", "sncmtl")

    def extractChapterUrlsAndMetadata(self):
        data = self.get_request(self.url)
        soup = self.make_soup(data)

        title_el = soup.select_one("h1.novel-title, .post-title h1, h1")
        if title_el:
            self.story.setMetadata("title", stripHTML(title_el))

        for a in soup.select("a[href*='/novel-author/']"):
            name = stripHTML(a).strip()
            if name:
                self.story.addToList("author", name)
                self.story.addToList("authorId", name)
                self.story.addToList("authorUrl", urljoin(self.url, a["href"]))
        if not self.story.getList("author"):
            self.story.addToList("author", "Unknown")
            self.story.addToList("authorId", "unknown")
            self.story.addToList("authorUrl", self.url)

        for a in soup.select("a[href*='/novel-genre/']"):
            name = stripHTML(a).strip()
            if name:
                self.story.addToList("genre", name)

        meta_el = soup.select_one(".novel-meta")
        if meta_el:
            meta_text = stripHTML(meta_el).lower()
            if "completed" in meta_text:
                self.story.setMetadata("status", "Completed")
            elif "ongoing" in meta_text:
                self.story.setMetadata("status", "In-Progress")

        cover_el = soup.select_one("meta[property='og:image'], .summary_image img")
        if cover_el:
            src = cover_el.get("content") if cover_el.name == "meta" else (
                cover_el.get("src") or cover_el.get("data-src")
            )
            if src:
                self.setCoverImage(self.url, urljoin(self.url, src))

        desc_el = soup.select_one(".novel-summary__body, .summary__content")
        if desc_el:
            self.setDescription(self.url, desc_el)

        # Madara-style POST endpoint returns full chapter list newest-first
        chap_soup = None
        try:
            ajax_html = self.post_request(
                urljoin(self.url, "ajax/chapters/"),
                parameters={},
                referer=self.url,
            )
            if ajax_html:
                chap_soup = self.make_soup(ajax_html)
        except Exception as exc:
            logger.debug("SonicMTL ajax/chapters/ failed (%s), falling back to page", exc)

        if chap_soup is None:
            chap_soup = soup

        links = chap_soup.select("li.wp-manga-chapter a[href], a[href*='/chapter-']")
        seen = set()
        chapters = []
        for a in links:
            chap_url = urljoin(self.url, a["href"].strip())
            if "/novel/" not in chap_url or chap_url in seen:
                continue
            seen.add(chap_url)
            title = stripHTML(a).strip()
            chapters.append((title, chap_url))

        chapters.reverse()
        for title, chap_url in chapters:
            self.add_chapter(title, chap_url)

    def getChapterText(self, url):
        data = self.get_request(url)
        soup = self.make_soup(data)

        content = soup.select_one(".reader-body, .reading-content .text-left, .text-left")
        if not content:
            return ""

        for tag in content.select("script, style, ins, .ads, .code-block, .ai-viewport-1, .ai-viewport-2"):
            tag.decompose()

        return self.utf8FromSoup(url, content)
