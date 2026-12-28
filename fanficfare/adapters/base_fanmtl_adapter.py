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


class BaseFanMTLAdapter(BaseSiteAdapter):
    """Shared adapter for sites using the FanMTL / EmpireCMS novel template."""

    @classmethod
    def getAcceptDomains(cls):
        domain = cls.getSiteDomain().removeprefix("www.")
        return [domain, "www." + domain]

    @classmethod
    def getSiteExampleURLs(cls):
        return f"https://{cls.getSiteDomain()}/novel/example-novel.html"

    def getSiteURLPattern(self):
        domain = self.getSiteDomain().removeprefix("www.")
        return r"https?://(?:www\.)?%s/novel/(?P<story_id>[^/_?#]+)\.html" % re.escape(domain)

    def __init__(self, configuration, url):
        super(BaseFanMTLAdapter, self).__init__(configuration, url)
        match = re.match(self.getSiteURLPattern(), url)
        story_id = match.group("story_id")
        self.story.setMetadata("storyId", story_id)
        self._story_slug = story_id
        self._setURL(f"https://{self.getSiteDomain()}/novel/{story_id}.html")

    def extractChapterUrlsAndMetadata(self):
        data = self.get_request(self.url)
        soup = self.make_soup(data)

        title_el = soup.select_one("h1.novel-title")
        if title_el:
            self.story.setMetadata("title", stripHTML(title_el))

        author_el = soup.select_one(".author [itemprop='author'], .author a")
        if author_el:
            author_name = stripHTML(author_el).strip()
            if author_name:
                self.story.addToList("author", author_name)
                if author_el.name == "a" and author_el.get("href"):
                    self.story.addToList(
                        "authorUrl", urljoin(self.url, author_el["href"])
                    )
                else:
                    self.story.addToList("authorUrl", self.url)
                self.story.addToList("authorId", author_name)

        if not self.story.getList("author"):
            self.story.addToList("author", "Unknown")
            self.story.addToList("authorUrl", self.url)
            self.story.addToList("authorId", "unknown")

        cover_el = soup.select_one(".cover img")
        if cover_el:
            cover_src = cover_el.get("data-src") or cover_el.get("src")
            if cover_src and "placeholder" not in cover_src.lower():
                self.setCoverImage(self.url, urljoin(self.url, cover_src))

        for cat in soup.select(".categories a"):
            label = stripHTML(cat).strip()
            if label:
                self.story.addToList("genre", label)

        for span in soup.select(".header-stats span"):
            text = stripHTML(span).lower()
            if "completed" in text:
                self.story.setMetadata("status", "Completed")
            elif "ongoing" in text:
                self.story.setMetadata("status", "In-Progress")

        desc_el = soup.select_one(".summary .content")
        if desc_el:
            self.setDescription(self.url, desc_el)

        self._extract_chapters_from_soup(soup, self.url, seen := set())

        max_page = self._find_max_chapter_page(soup)
        for page in range(1, max_page + 1):
            page_url = f"https://{self.getSiteDomain()}/e/extend/fy.php?page={page}&wjm={self._story_slug}"
            page_data = self.get_request(page_url, referer=self.url)
            page_soup = self.make_soup(page_data)
            added = self._extract_chapters_from_soup(page_soup, self.url, seen)
            if not added:
                break

    def _extract_chapters_from_soup(self, soup, base_url, seen):
        added = 0
        for a in soup.select(".chapter-list a[href]"):
            chap_url = urljoin(base_url, a["href"].strip())
            if chap_url in seen:
                continue
            seen.add(chap_url)
            title_el = a.select_one(".chapter-title")
            title = stripHTML(title_el) if title_el else stripHTML(a)
            title = title.strip() or f"Chapter {len(seen)}"
            self.add_chapter(title, chap_url)
            added += 1
        return added

    def _find_max_chapter_page(self, soup):
        max_page = 0
        for a in soup.select(".pagination a[href]"):
            match = re.search(r"[?&]page=(\d+)", a["href"])
            if match:
                max_page = max(max_page, int(match.group(1)))
        return max_page

    def getChapterText(self, url):
        data = self.get_request(url)
        soup = self.make_soup(data)

        content = soup.select_one(".chapter-content, #chapter-content")
        if not content:
            return ""

        for tag in content.select("script, style, ins, .ads, .ad-wrapper, div[align='center']"):
            tag.decompose()

        return self.utf8FromSoup(url, content)
