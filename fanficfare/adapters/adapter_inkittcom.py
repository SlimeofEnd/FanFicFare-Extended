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

import json
import logging
import re
from urllib.parse import urljoin

from .base_adapter import BaseSiteAdapter
from ..htmlcleanup import stripHTML

logger = logging.getLogger(__name__)


def getClass():
    return InkittComAdapter


class InkittComAdapter(BaseSiteAdapter):
    @staticmethod
    def getSiteDomain():
        return "www.inkitt.com"

    @classmethod
    def getAcceptDomains(cls):
        return ["inkitt.com", "www.inkitt.com"]

    @classmethod
    def getSiteExampleURLs(cls):
        return "https://www.inkitt.com/stories/1700726"

    def getSiteURLPattern(self):
        return r"https?://(?:www\.)?inkitt\.com/stories/(?:[a-zA-Z0-9_-]+/)?(?P<story_id>\d+)"

    def __init__(self, configuration, url):
        super(InkittComAdapter, self).__init__(configuration, url)
        story_id = re.match(self.getSiteURLPattern(), url).group("story_id")
        self._story_id = story_id
        self.story.setMetadata("storyId", story_id)
        self._setURL(f"https://{self.getSiteDomain()}/stories/{story_id}")
        self.story.setMetadata("siteabbrev", "inktt")

    def extractChapterUrlsAndMetadata(self):
        api_url = f"https://{self.getSiteDomain()}/api/stories/{self._story_id}"
        raw = self.get_request(api_url, referer=self.url)
        data = json.loads(raw)

        title = (data.get("title") or "").strip()
        if title:
            self.story.setMetadata("title", title)

        user = data.get("user") or {}
        author_name = (user.get("name") or user.get("username") or "Unknown").strip()
        author_id = str(user.get("id") or user.get("username") or author_name)
        username = user.get("username")
        author_url = f"https://{self.getSiteDomain()}/{username}" if username else self.url
        self.story.addToList("author", author_name)
        self.story.addToList("authorId", author_id)
        self.story.addToList("authorUrl", author_url)

        lang = (data.get("content_language") or data.get("language") or "").strip()
        if lang:
            self.story.setMetadata("language", lang)

        seen_genres = set()
        for g in data.get("story_genres") or []:
            for key in ("main_genre", "sub_genre"):
                obj = g.get(key)
                if isinstance(obj, dict) and obj.get("name"):
                    name = obj["name"].strip()
                    if name and name not in seen_genres:
                        seen_genres.add(name)
                        self.story.addToList("genre", name)
        if not seen_genres:
            for key in ("category_one", "category_two"):
                val = (data.get(key) or "").strip()
                if val:
                    self.story.addToList("genre", val.title())

        cover = data.get("vertical_cover")
        cover_url = None
        if isinstance(cover, dict):
            cover_url = cover.get("url")
        if not cover_url:
            cover_url = data.get("cover_url")
        if cover_url:
            self.setCoverImage(self.url, urljoin(self.url, cover_url))

        # Fetch HTML page for description / synopsis
        try:
            page_html = self.get_request(self.url)
            soup = self.make_soup(page_html)
            if not title:
                h1 = soup.select_one("h1")
                if h1:
                    self.story.setMetadata("title", stripHTML(h1))
            desc_meta = soup.select_one("meta[name='description']") or soup.select_one("meta[property='og:description']")
            if desc_meta and desc_meta.get("content"):
                self.setDescription(self.url, desc_meta["content"].strip())
        except Exception as exc:
            logger.debug("Inkitt HTML description fetch skipped: %s", exc)

        chapters = sorted(
            data.get("chapters") or [],
            key=lambda c: c.get("chapter_number", 0),
        )
        for ch in chapters:
            num = ch.get("chapter_number")
            if num is None:
                continue
            chap_title = (ch.get("name") or f"Chapter {num}").strip()
            chap_url = f"https://{self.getSiteDomain()}/stories/{self._story_id}/chapters/{num}"
            self.add_chapter(chap_title, chap_url)

    def getChapterText(self, url):
        data = self.get_request(url, referer=self.url)
        soup = self.make_soup(data)

        content = soup.select_one("#story-text-container") or soup.select_one(".story-page-text")
        if not content:
            return ""

        for tag in content.select("script, style, ins, .ads, .ad-unit"):
            tag.decompose()

        return self.utf8FromSoup(url, content)
