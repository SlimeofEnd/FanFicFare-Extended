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
    return LightNovelsTranslationsComAdapter


class LightNovelsTranslationsComAdapter(BaseSiteAdapter):
    @staticmethod
    def getSiteDomain():
        return "lightnovelstranslations.com"

    @classmethod
    def getAcceptDomains(cls):
        return ["lightnovelstranslations.com", "www.lightnovelstranslations.com"]

    @classmethod
    def getSiteExampleURLs(cls):
        return "https://lightnovelstranslations.com/novel/the-summoner-is-going-2/"

    def getSiteURLPattern(self):
        return r"https?://(?:www\.)?lightnovelstranslations\.com/novel/(?P<story_id>[^/?#]+)/?"

    def __init__(self, configuration, url):
        super(LightNovelsTranslationsComAdapter, self).__init__(configuration, url)
        story_id = re.match(self.getSiteURLPattern(), url).group("story_id")
        self.story.setMetadata("storyId", story_id)
        self._setURL(f"https://{self.getSiteDomain()}/novel/{story_id}/")
        self.story.setMetadata("siteabbrev", "lntr")

    def extractChapterUrlsAndMetadata(self):
        data = self.get_request(self.url)
        soup = self.make_soup(data)

        title_el = soup.select_one(".novel_title")
        if title_el:
            self.story.setMetadata("title", stripHTML(title_el))

        detail_el = soup.select_one(".novel_detail_info")
        if detail_el:
            for li in detail_el.select("li"):
                text = stripHTML(li).strip()
                if text.lower().startswith("author:"):
                    name = re.sub(r"^author:\s*", "", text, flags=re.I).strip()
                    if name:
                        self.story.addToList("author", name)
                        self.story.addToList("authorId", name)
                        self.story.addToList("authorUrl", self.url)
                    break
        if not self.story.getList("author"):
            self.story.addToList("author", "Unknown")
            self.story.addToList("authorId", "unknown")
            self.story.addToList("authorUrl", self.url)

        status_el = soup.select_one(".novel_status")
        if status_el:
            st = stripHTML(status_el).strip().lower()
            if "completed" in st:
                self.story.setMetadata("status", "Completed")
            else:
                self.story.setMetadata("status", "In-Progress")

        cover_el = soup.select_one("meta[property='og:image'], .novel-image img")
        if cover_el:
            src = cover_el.get("content") if cover_el.name == "meta" else (
                cover_el.get("src") or cover_el.get("data-src")
            )
            if src:
                self.setCoverImage(self.url, urljoin(self.url, src))

        desc_el = soup.select_one(".novel_text")
        if desc_el:
            self.setDescription(self.url, desc_el)

        toc_url = f"{self.url}?tab=table_contents"
        toc_html = self.get_request(toc_url, referer=self.url)
        toc_soup = self.make_soup(toc_html)

        seen = set()
        self._extract_chapters_from_toc(toc_soup, seen)

        volume_urls = []
        seen_volumes = set()
        for a in toc_soup.select("a[href*='lnt_volume=']"):
            vol_url = urljoin(self.url, a["href"].strip())
            if vol_url not in seen_volumes:
                seen_volumes.add(vol_url)
                volume_urls.append(vol_url)

        seen_pages = {toc_url}
        for vol_url in volume_urls:
            current_url = vol_url
            while current_url and current_url not in seen_pages:
                seen_pages.add(current_url)
                vol_html = self.get_request(current_url, referer=toc_url)
                vol_soup = self.make_soup(vol_html)
                self._extract_chapters_from_toc(vol_soup, seen)
                next_link = None
                for a in vol_soup.select("a[href*='lnt_page=']"):
                    if "next" in stripHTML(a).strip().lower():
                        next_link = urljoin(self.url, a["href"].strip())
                        break
                current_url = next_link

    def _extract_chapters_from_toc(self, soup, seen):
        for a in soup.select(".chapter-item a[href]"):
            chap_url = urljoin(self.url, a["href"].strip())
            if chap_url in seen or "tab=table_contents" in chap_url:
                continue
            seen.add(chap_url)
            title = stripHTML(a).strip()
            self.add_chapter(title, chap_url)

    def getChapterText(self, url):
        data = self.get_request(url)
        soup = self.make_soup(data)

        content = soup.select_one(".text_story") or soup.select_one(".entry-content")
        if not content:
            return ""

        for tag in content.select("script, style, ins, .ads, .code-block, .sharedaddy"):
            tag.decompose()

        return self.utf8FromSoup(url, content)
