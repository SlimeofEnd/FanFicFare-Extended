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


class BaseNovelXOAdapter(BaseSiteAdapter):
    """Shared adapter for NovelPhoenix / NovelXO style sites."""

    STORY_PATH_PREFIX = "novel"

    @classmethod
    def getAcceptDomains(cls):
        domain = cls.getSiteDomain().removeprefix("www.")
        return [domain, "www." + domain]

    @classmethod
    def getSiteExampleURLs(cls):
        return f"https://{cls.getSiteDomain()}/{cls.STORY_PATH_PREFIX}/example-novel"

    def getSiteURLPattern(self):
        domain = self.getSiteDomain().removeprefix("www.")
        return r"https?://(?:www\.)?%s/%s/(?P<story_id>[^/?#]+)/?" % (
            re.escape(domain),
            re.escape(self.STORY_PATH_PREFIX),
        )

    def __init__(self, configuration, url):
        super(BaseNovelXOAdapter, self).__init__(configuration, url)
        story_id = re.match(self.getSiteURLPattern(), url).group("story_id")
        self._slug = story_id
        self.story.setMetadata("storyId", story_id)
        self._setURL(
            f"https://{self.getSiteDomain()}/{self.STORY_PATH_PREFIX}/{story_id}"
        )

    def extractChapterUrlsAndMetadata(self):
        data = self.get_request(self.url)
        soup = self.make_soup(data)

        title_el = soup.select_one("h1.novel-title") or soup.select_one("h1")
        if title_el:
            self.story.setMetadata("title", stripHTML(title_el))

        author_el = soup.select_one(".author [itemprop='author']") or soup.select_one(".author a")
        if author_el:
            name = stripHTML(author_el).strip()
            if name:
                self.story.addToList("author", name)
                self.story.addToList("authorId", name)
                link = author_el if author_el.name == "a" else author_el.find_parent("a")
                self.story.addToList(
                    "authorUrl",
                    urljoin(self.url, link["href"]) if link and link.get("href") else self.url,
                )
        if not self.story.getList("author"):
            self.story.addToList("author", "Unknown")
            self.story.addToList("authorId", "unknown")
            self.story.addToList("authorUrl", self.url)

        for a in soup.select(".categories a, .tags a"):
            label = stripHTML(a).strip()
            if label:
                self.story.addToList("genre", label)

        stats_el = soup.select_one(".header-stats")
        if stats_el:
            st = stripHTML(stats_el).lower()
            if "completed" in st:
                self.story.setMetadata("status", "Completed")
            elif "ongoing" in st:
                self.story.setMetadata("status", "In-Progress")

        cover_el = soup.select_one("meta[property='og:image']") or soup.select_one(".cover img")
        if cover_el:
            src = cover_el.get("content") if cover_el.name == "meta" else (
                cover_el.get("data-src") or cover_el.get("src")
            )
            if src:
                self.setCoverImage(self.url, urljoin(self.url, src))

        desc_el = soup.select_one(".summary .content") or soup.select_one(".summary")
        if desc_el:
            self.setDescription(self.url, desc_el)

        first_page_url = f"{self.url}/chapters?page=1"
        first_html = self.get_request(first_page_url, referer=self.url)
        first_soup = self.make_soup(first_html)

        max_page = 1
        for a in first_soup.select(".pagination a[href], a[href*='page=']"):
            m = re.search(r"[?&]page=(\d+)", a["href"])
            if m:
                max_page = max(max_page, int(m.group(1)))

        chapters = []
        seen = set()
        self._collect_chapters(first_soup, chapters, seen)

        for page in range(2, max_page + 1):
            page_url = f"{self.url}/chapters?page={page}"
            page_html = self.get_request(page_url, referer=first_page_url)
            page_soup = self.make_soup(page_html)
            before = len(chapters)
            self._collect_chapters(page_soup, chapters, seen)
            if len(chapters) == before:
                break

        # Sort ascending by chapter number parsed from URL (pages are newest-first)
        def _chap_key(entry):
            m = re.search(r"/chapter-(\d+(?:\.\d+)?)", entry[1])
            return (float(m.group(1)), entry[1]) if m else (float("inf"), entry[1])

        chapters.sort(key=_chap_key)
        for title, chap_url in chapters:
            self.add_chapter(title, chap_url)

    def _collect_chapters(self, soup, chapters, seen):
        for a in soup.select(".chapter-list a[href], a[href*='/chapter-']"):
            href = a["href"].strip()
            chap_url = urljoin(self.url, href)
            if f"/{self.STORY_PATH_PREFIX}/{self._slug}/chapter-" not in chap_url:
                continue
            if chap_url in seen:
                continue
            seen.add(chap_url)
            title_el = a.select_one(".chapter-title")
            title = (stripHTML(title_el) if title_el else stripHTML(a)).strip()
            chapters.append((title or chap_url.rsplit("/", 1)[-1], chap_url))

    def getChapterText(self, url):
        data = self.get_request(url)
        soup = self.make_soup(data)

        content = soup.select_one("#chapter-container") or soup.select_one(".d-chapter-content")
        if not content:
            return ""

        for tag in content.select(
            "script, style, ins, .ads, .nf-ads, .restore-scroll, .chapter-nav, button"
        ):
            tag.decompose()

        return self.utf8FromSoup(url, content)
