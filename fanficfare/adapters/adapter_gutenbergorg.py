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
from ..dateutils import makeDate
from ..htmlcleanup import stripHTML

logger = logging.getLogger(__name__)


def getClass():
    return GutenbergOrgAdapter


class GutenbergOrgAdapter(BaseSiteAdapter):
    @staticmethod
    def getSiteDomain():
        return "www.gutenberg.org"

    @classmethod
    def getAcceptDomains(cls):
        return ["gutenberg.org", "www.gutenberg.org"]

    @classmethod
    def getSiteExampleURLs(cls):
        return "https://www.gutenberg.org/ebooks/1342"

    def getSiteURLPattern(self):
        return r"https?://(?:www\.)?gutenberg\.org/ebooks/(?P<story_id>\d+)/?"

    def __init__(self, configuration, url):
        super(GutenbergOrgAdapter, self).__init__(configuration, url)
        story_id = re.match(self.getSiteURLPattern(), url).group("story_id")
        self.story.setMetadata("storyId", story_id)
        self._ebook_id = story_id
        self._setURL(f"https://{self.getSiteDomain()}/ebooks/{story_id}")
        self.story.setMetadata("siteabbrev", "gbg")

    def extractChapterUrlsAndMetadata(self):
        data = self.get_request(self.url)
        soup = self.make_soup(data)

        title = None
        for row in soup.select("table.bibrec tr"):
            th = row.select_one("th")
            td = row.select_one("td")
            if not th or not td:
                continue
            label = stripHTML(th).strip().lower()
            if label == "title" and not title:
                title = stripHTML(td).strip()
            elif label == "author":
                a = td.select_one("a")
                author_name = stripHTML(a if a else td).strip()
                if author_name:
                    self.story.addToList("author", author_name)
                    self.story.addToList("authorId", author_name)
                    self.story.addToList(
                        "authorUrl",
                        urljoin(self.url, a["href"]) if a and a.get("href") else self.url,
                    )
            elif label == "language":
                self.story.setMetadata("language", stripHTML(td).strip())
            elif label == "subject":
                subj = stripHTML(td).strip()
                if subj:
                    self.story.addToList("genre", subj)
            elif label == "summary":
                self.setDescription(self.url, td)
            elif label == "release date":
                raw_date = stripHTML(td).strip()
                try:
                    dt = makeDate(raw_date, "%b %d, %Y")
                    self.story.setMetadata("datePublished", dt)
                except Exception:
                    pass

        if not title:
            h1 = soup.select_one("h1#book_title, h1")
            title = stripHTML(h1).strip() if h1 else f"Project Gutenberg #{self._ebook_id}"
        self.story.setMetadata("title", title)

        if not self.story.getList("author"):
            self.story.addToList("author", "Unknown")
            self.story.addToList("authorId", "unknown")
            self.story.addToList("authorUrl", self.url)

        self.story.setMetadata("status", "Completed")

        cover_el = soup.select_one("img.cover-art, meta[property='og:image']")
        if cover_el:
            src = cover_el.get("content") if cover_el.name == "meta" else cover_el.get("src")
            if src:
                self.setCoverImage(self.url, urljoin(self.url, src))

        html_link = soup.select_one("a[href*='-images.html'], a[href*='-h.htm']")
        if html_link and html_link.get("href"):
            book_url = urljoin(self.url, html_link["href"])
        else:
            book_url = f"https://{self.getSiteDomain()}/cache/epub/{self._ebook_id}/pg{self._ebook_id}-images.html"

        self.add_chapter(title, book_url)

    def getChapterText(self, url):
        data = self.get_request(url)
        soup = self.make_soup(data)

        body = soup.body or soup
        for tag in body.select("#pg-header, #pg-footer, script, style"):
            tag.decompose()

        return self.utf8FromSoup(url, body)
