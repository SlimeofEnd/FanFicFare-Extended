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
    return MTLVerseComAdapter


class MTLVerseComAdapter(BaseSiteAdapter):
    @staticmethod
    def getSiteDomain():
        return "mtlverse.com"

    @classmethod
    def getAcceptDomains(cls):
        return ["mtlverse.com", "www.mtlverse.com"]

    @classmethod
    def getSiteExampleURLs(cls):
        return "https://mtlverse.com/story/douluo-wuhun-ten-halls-of-hell-i-am-the-yin-emperor/"

    def getSiteURLPattern(self):
        return r"https?://(?:www\.)?mtlverse\.com/story/(?P<story_id>[^/?#]+)/?"

    def __init__(self, configuration, url):
        super(MTLVerseComAdapter, self).__init__(configuration, url)
        story_id = re.match(self.getSiteURLPattern(), url).group("story_id")
        self.story.setMetadata("storyId", story_id)
        self._setURL(f"https://{self.getSiteDomain()}/story/{story_id}/")
        self.story.setMetadata("siteabbrev", "mtlvs")

    def extractChapterUrlsAndMetadata(self):
        data = self.get_request(self.url)
        soup = self.make_soup(data)

        title_el = soup.select_one("h1.story__identity-title, h1")
        if title_el:
            self.story.setMetadata("title", stripHTML(title_el))

        author_el = soup.select_one(".story__identity-meta a.author, a[rel='author']")
        if author_el:
            name = stripHTML(author_el).strip()
            self.story.addToList("author", name)
            self.story.addToList("authorId", name)
            self.story.addToList("authorUrl", urljoin(self.url, author_el.get("href", "")))
        else:
            self.story.addToList("author", "Unknown")
            self.story.addToList("authorId", "unknown")
            self.story.addToList("authorUrl", self.url)

        status_el = soup.select_one(".story__status")
        if status_el:
            status_text = stripHTML(status_el).strip().lower()
            if "completed" in status_text:
                self.story.setMetadata("status", "Completed")
            else:
                self.story.setMetadata("status", "In-Progress")

        cover_el = soup.select_one(".story__thumbnail img, meta[property='og:image']")
        if cover_el:
            src = cover_el.get("content") if cover_el.name == "meta" else (
                cover_el.get("src") or cover_el.get("data-src")
            )
            if src:
                self.setCoverImage(self.url, urljoin(self.url, src))

        for tag_el in soup.select(".story__taxonomies a"):
            label = stripHTML(tag_el).strip()
            if label:
                self.story.addToList("genre", label)

        desc_el = soup.select_one(".story__summary")
        if desc_el:
            self.setDescription(self.url, desc_el)

        seen = set()
        for a in soup.select(".chapter-group__list-item a[href]"):
            chap_url = urljoin(self.url, a["href"].strip())
            if chap_url in seen:
                continue
            seen.add(chap_url)
            title = stripHTML(a).strip()
            self.add_chapter(title, chap_url)

    def getChapterText(self, url):
        data = self.get_request(url)
        soup = self.make_soup(data)

        content = soup.select_one("#chapter-content, .chapter__content")
        if not content:
            return ""

        for tag in content.select("script, style, ins, .ezoic-ad, .code-block"):
            tag.decompose()

        return self.utf8FromSoup(url, content)
