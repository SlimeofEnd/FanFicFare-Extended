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
    return ReadNovelFullComAdapter


class ReadNovelFullComAdapter(BaseSiteAdapter):
    @staticmethod
    def getSiteDomain():
        return "readnovelfull.com"

    @classmethod
    def getAcceptDomains(cls):
        return ["readnovelfull.com", "www.readnovelfull.com"]

    @classmethod
    def getSiteExampleURLs(cls):
        return "https://readnovelfull.com/world-defying-dan-god-v1.html"

    def getSiteURLPattern(self):
        return r"https?://(?:www\.)?readnovelfull\.com/(?P<story_id>[^/?#]+)\.html"

    def __init__(self, configuration, url):
        super(ReadNovelFullComAdapter, self).__init__(configuration, url)
        story_id = re.match(self.getSiteURLPattern(), url).group("story_id")
        self.story.setMetadata("storyId", story_id)
        self._setURL(f"https://{self.getSiteDomain()}/{story_id}.html")
        self.story.setMetadata("siteabbrev", "rnvlfl")

    def extractChapterUrlsAndMetadata(self):
        data = self.get_request(self.url)
        soup = self.make_soup(data)

        title_el = soup.select_one("h3.title")
        if title_el:
            self.story.setMetadata("title", stripHTML(title_el))

        for item in soup.select(".info li, .info > div"):
            header = item.find("h3")
            if not header:
                continue
            label = stripHTML(header).strip().lower()
            if label.startswith("author"):
                for a in item.select("a"):
                    name = stripHTML(a).strip()
                    if name:
                        self.story.addToList("author", name)
                        self.story.addToList("authorId", name)
                        self.story.addToList("authorUrl", urljoin(self.url, a.get("href", "")))
            elif label.startswith("genre"):
                for a in item.select("a"):
                    name = stripHTML(a).strip()
                    if name:
                        self.story.addToList("genre", name)
            elif label.startswith("status"):
                val = stripHTML(item).lower()
                if "completed" in val:
                    self.story.setMetadata("status", "Completed")
                else:
                    self.story.setMetadata("status", "In-Progress")

        if not self.story.getList("author"):
            self.story.addToList("author", "Unknown")
            self.story.addToList("authorId", "unknown")
            self.story.addToList("authorUrl", self.url)

        rating = soup.select_one("input#rateVal")
        if rating and rating.get("value"):
            self.story.setMetadata("averrating", rating["value"])

        cover_el = soup.select_one(".book img")
        if cover_el:
            src = cover_el.get("src") or cover_el.get("data-src")
            if src:
                self.setCoverImage(self.url, urljoin(self.url, src))

        desc_el = soup.select_one("div.desc-text")
        if desc_el:
            self.setDescription(self.url, desc_el)

        rating_holder = soup.select_one("#rating[data-novel-id]")
        if rating_holder and rating_holder.get("data-novel-id"):
            novel_id = rating_holder["data-novel-id"]
            ajax_url = f"https://{self.getSiteDomain()}/ajax/chapter-archive?novelId={novel_id}"
            ajax_html = self.get_request(ajax_url, referer=self.url)
            chap_soup = self.make_soup(ajax_html)
            chapter_links = chap_soup.select("ul.list-chapter li a[href], a[href]")
        else:
            chapter_links = soup.select("ul.list-chapter li a[href]")

        seen = set()
        for a in chapter_links:
            chap_url = urljoin(self.url, a["href"].strip())
            if chap_url in seen:
                continue
            seen.add(chap_url)
            title = (a.get("title") or stripHTML(a)).strip()
            self.add_chapter(title, chap_url)

    def getChapterText(self, url):
        data = self.get_request(url)
        soup = self.make_soup(data)

        content = soup.select_one("#chr-content, #chapter-content")
        if not content:
            return ""

        for tag in content.select("script, style, ins, .ads, div[align='left'], div[align='center']"):
            tag.decompose()

        return self.utf8FromSoup(url, content)
