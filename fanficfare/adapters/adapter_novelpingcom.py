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

import html as html_lib
import logging
import re
from urllib.parse import urljoin

from .base_adapter import BaseSiteAdapter
from ..htmlcleanup import stripHTML

logger = logging.getLogger(__name__)


def getClass():
    return NovelPingComAdapter


class NovelPingComAdapter(BaseSiteAdapter):
    @staticmethod
    def getSiteDomain():
        return "novelping.com"

    @classmethod
    def getAcceptDomains(cls):
        return ["novelping.com", "www.novelping.com"]

    @classmethod
    def getSiteExampleURLs(cls):
        return "https://novelping.com/book/severing-ties-the-sect-regrets-my-departure"

    def getSiteURLPattern(self):
        return r"https?://(?:www\.)?novelping\.com/book/(?P<story_id>[^/?#]+)/?"

    def __init__(self, configuration, url):
        super(NovelPingComAdapter, self).__init__(configuration, url)
        story_id = re.match(self.getSiteURLPattern(), url).group("story_id")
        self._slug = story_id
        self.story.setMetadata("storyId", story_id)
        self._setURL(f"https://{self.getSiteDomain()}/book/{story_id}")
        self.story.setMetadata("siteabbrev", "nvpng")

    def extractChapterUrlsAndMetadata(self):
        data = self.get_request(self.url)
        soup = self.make_soup(data)

        title_el = soup.select_one("h1")
        if title_el:
            self.story.setMetadata("title", stripHTML(title_el))

        for item in soup.select(".info li, .info > div"):
            text = stripHTML(item).strip()
            low = text.lower()
            if low.startswith("author:"):
                links = item.select("a")
                if links:
                    for a in links:
                        name = stripHTML(a).strip()
                        if name:
                            self.story.addToList("author", name)
                            self.story.addToList("authorId", name)
                            self.story.addToList("authorUrl", urljoin(self.url, a.get("href", "")))
                else:
                    name = re.sub(r"^author:\s*", "", text, flags=re.I).strip()
                    if name:
                        self.story.addToList("author", name)
                        self.story.addToList("authorId", name)
                        self.story.addToList("authorUrl", self.url)
            elif low.startswith("genre:"):
                for a in item.select("a"):
                    name = stripHTML(a).strip()
                    if name:
                        self.story.addToList("genre", name)
            elif low.startswith("status:"):
                if "completed" in low:
                    self.story.setMetadata("status", "Completed")
                elif "ongoing" in low:
                    self.story.setMetadata("status", "In-Progress")

        if not self.story.getList("author"):
            self.story.addToList("author", "Unknown")
            self.story.addToList("authorId", "unknown")
            self.story.addToList("authorUrl", self.url)

        cover_el = soup.select_one("meta[property='og:image']") or soup.select_one(".book img")
        if cover_el:
            src = cover_el.get("content") if cover_el.name == "meta" else (
                cover_el.get("src") or cover_el.get("data-src")
            )
            if src:
                self.setCoverImage(self.url, urljoin(self.url, src))

        desc_el = soup.select_one(".desc-text") or soup.select_one(".summary")
        if desc_el:
            self.setDescription(self.url, desc_el)

        rating_el = soup.select_one("#rating[data-novel-id]")
        novel_id = rating_el.get("data-novel-id") if rating_el else self._slug
        archive_url = f"https://{self.getSiteDomain()}/ajax/chapter-archive?novelId={novel_id}"
        archive_html = self.get_request(archive_url, referer=self.url)

        # NovelPing stores archive chapter items inside <template> elements
        seen = set()
        for match in re.finditer(
            r'<a\s+[^>]*href="([^"]+)"[^>]*title="([^"]*)"', archive_html
        ):
            href = html_lib.unescape(match.group(1)).strip()
            chap_title = html_lib.unescape(match.group(2)).strip()
            chap_url = urljoin(self.url, href)
            if f"/book/{self._slug}/" not in chap_url or chap_url in seen:
                continue
            seen.add(chap_url)
            self.add_chapter(chap_title or chap_url.rsplit("/", 1)[-1], chap_url)

    def getChapterText(self, url):
        data = self.get_request(url)
        soup = self.make_soup(data)

        content = soup.select_one("#chr-content") or soup.select_one("#chapter-content")
        if not content:
            return ""

        for tag in content.select("script, style, ins, .ads, div[align='left'], div[align='center']"):
            tag.decompose()

        return self.utf8FromSoup(url, content)
