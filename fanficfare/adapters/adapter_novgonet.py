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
    return NovGoNetAdapter


class NovGoNetAdapter(BaseSiteAdapter):
    @staticmethod
    def getSiteDomain():
        return "novgo.net"

    @classmethod
    def getAcceptDomains(cls):
        return ["novgo.net", "www.novgo.net"]

    @classmethod
    def getSiteExampleURLs(cls):
        return "https://novgo.net/true-martial-world.html"

    def getSiteURLPattern(self):
        return r"https?://(?:www\.)?novgo\.net/(?P<story_id>[^/?#]+)\.html"

    def __init__(self, configuration, url):
        super(NovGoNetAdapter, self).__init__(configuration, url)
        story_id = re.match(self.getSiteURLPattern(), url).group("story_id")
        self.story.setMetadata("storyId", story_id)
        self._story_slug = story_id
        self._setURL(f"https://{self.getSiteDomain()}/{story_id}.html")
        self.story.setMetadata("siteabbrev", "novgo")

    def extractChapterUrlsAndMetadata(self):
        data = self.get_request(self.url)
        soup = self.make_soup(data)

        title_el = soup.select_one("h1.tit")
        if title_el:
            self.story.setMetadata("title", stripHTML(title_el))

        for item in soup.select(".m-imgtxt .item"):
            author_links = item.select("a[href*='/author']")
            if author_links:
                for a in author_links:
                    name = stripHTML(a).strip()
                    if name:
                        self.story.addToList("author", name)
                        self.story.addToList("authorId", name)
                        self.story.addToList("authorUrl", urljoin(self.url, a["href"]))
                continue
            genre_links = item.select("a[href*='/genre']")
            if genre_links:
                for a in genre_links:
                    name = stripHTML(a).strip()
                    if name:
                        self.story.addToList("genre", name)
                continue
            text = stripHTML(item).strip().lower()
            if text == "completed":
                self.story.setMetadata("status", "Completed")
            elif text in ("ongoing", "on going"):
                self.story.setMetadata("status", "In-Progress")

        if not self.story.getList("author"):
            self.story.addToList("author", "Unknown")
            self.story.addToList("authorId", "unknown")
            self.story.addToList("authorUrl", self.url)

        cover_el = soup.select_one(".pic img")
        if cover_el:
            src = cover_el.get("src") or cover_el.get("data-src")
            if src:
                self.setCoverImage(self.url, urljoin(self.url, src))

        desc_el = soup.select_one("#novel-summary-inner, .txt .inner")
        if desc_el:
            self.setDescription(self.url, desc_el)

        seen = set()
        self._extract_chapters_from_soup(soup, seen)

        options = soup.select("select#indexselect option")
        if len(options) > 1:
            for opt in options[1:]:
                data_url = (opt.get("data-url") or "").strip()
                val = (opt.get("value") or "").strip()
                if data_url:
                    page_url = urljoin(self.url, data_url)
                elif val.isdigit():
                    page_url = f"{self.url}?page={val}"
                elif val:
                    page_url = urljoin(self.url, val)
                else:
                    continue
                page_data = self.get_request(page_url, referer=self.url)
                page_soup = self.make_soup(page_data)
                self._extract_chapters_from_soup(page_soup, seen)

    def _extract_chapters_from_soup(self, soup, seen):
        links = soup.select("#idData li a[href]") or soup.select("ul.ul-list5 li a[href]")
        for a in links:
            chap_url = urljoin(self.url, a["href"].strip())
            if chap_url in seen:
                continue
            seen.add(chap_url)
            title = (a.get("title") or stripHTML(a)).strip()
            self.add_chapter(title, chap_url)

    def getChapterText(self, url):
        data = self.get_request(url)
        soup = self.make_soup(data)

        content = soup.select_one(".txt.fwn-reader-txt, #article, div.txt")
        if not content:
            return ""

        for tag in content.select("script, style, ins, .ads, div[align='center']"):
            tag.decompose()

        return self.utf8FromSoup(url, content)
