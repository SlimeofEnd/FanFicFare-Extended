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
    return NovelRareComAdapter


class NovelRareComAdapter(BaseSiteAdapter):
    @staticmethod
    def getSiteDomain():
        return "novelrare.com"

    @classmethod
    def getAcceptDomains(cls):
        return ["novelrare.com", "www.novelrare.com"]

    @classmethod
    def getSiteExampleURLs(cls):
        return "https://novelrare.com/novel/holistic-fantasy/"

    def getSiteURLPattern(self):
        return r"https?://(?:www\.)?novelrare\.com/novel/(?P<story_id>[^/?#]+)/?"

    def __init__(self, configuration, url):
        super(NovelRareComAdapter, self).__init__(configuration, url)
        story_id = re.match(self.getSiteURLPattern(), url).group("story_id")
        self.story.setMetadata("storyId", story_id)
        self._setURL(f"https://{self.getSiteDomain()}/novel/{story_id}/")
        self.story.setMetadata("siteabbrev", "nvlrr")

    def extractChapterUrlsAndMetadata(self):
        data = self.get_request(self.url)
        soup = self.make_soup(data)

        title_el = soup.select_one("h1.ne-novel-title, h1")
        if title_el:
            self.story.setMetadata("title", stripHTML(title_el))

        details_el = soup.select_one(".ne-novel-details")
        if details_el:
            for span in details_el.select("span"):
                text = stripHTML(span).strip()
                if text.lower().startswith("author:"):
                    for a in span.select("a"):
                        name = stripHTML(a).strip()
                        if name:
                            self.story.addToList("author", name)
                            self.story.addToList("authorId", name)
                            self.story.addToList("authorUrl", urljoin(self.url, a.get("href", "")))
                elif text.lower().startswith("status:"):
                    if "completed" in text.lower():
                        self.story.setMetadata("status", "Completed")
                    elif "ongoing" in text.lower():
                        self.story.setMetadata("status", "In-Progress")

        if not self.story.getList("author"):
            self.story.addToList("author", "Unknown")
            self.story.addToList("authorId", "unknown")
            self.story.addToList("authorUrl", self.url)

        for a in soup.select("a[href*='/genre/'], a[href*='/genres/']"):
            name = stripHTML(a).strip()
            if name:
                self.story.addToList("genre", name)

        cover_el = soup.select_one(".ne-novel-cover img") or soup.select_one("meta[property='og:image']")
        if cover_el:
            src = cover_el.get("content") if cover_el.name == "meta" else (
                cover_el.get("src") or cover_el.get("data-src")
            )
            if src:
                self.setCoverImage(self.url, urljoin(self.url, src))

        desc_meta = soup.select_one("meta[property='og:description']") or soup.select_one("meta[name='description']")
        if desc_meta and desc_meta.get("content"):
            self.setDescription(self.url, desc_meta["content"].strip())

        first_chap_page = urljoin(self.url, "chapter/?range=1&order=asc")
        cl_html = self.get_request(first_chap_page, referer=self.url)
        cl_soup = self.make_soup(cl_html)

        seen = set()
        self._extract_chapters(cl_soup, seen)

        range_nums = []
        for a in cl_soup.select("a[href*='range='][href*='order=asc']"):
            m = re.search(r"range=(\d+)", a["href"])
            if m:
                n = int(m.group(1))
                if n > 1 and n not in range_nums:
                    range_nums.append(n)
        range_nums.sort()

        for n in range_nums:
            page_url = urljoin(self.url, f"chapter/?range={n}&order=asc")
            page_html = self.get_request(page_url, referer=first_chap_page)
            page_soup = self.make_soup(page_html)
            self._extract_chapters(page_soup, seen)

    def _extract_chapters(self, soup, seen):
        for a in soup.select("a[href*='/chapter-']"):
            chap_url = urljoin(self.url, a["href"].strip())
            if self.story.getMetadataRaw("storyId") not in chap_url:
                continue
            if chap_url in seen:
                continue
            seen.add(chap_url)
            title = stripHTML(a).strip()
            self.add_chapter(title, chap_url)

    def getChapterText(self, url):
        data = self.get_request(url)
        soup = self.make_soup(data)

        content = soup.select_one(".ne-reader-content") or soup.select_one("article")
        if not content:
            return ""

        for tag in content.select("script, style, ins, .ads, .ne-reader-nav, .ne-reader-controls"):
            tag.decompose()

        return self.utf8FromSoup(url, content)
