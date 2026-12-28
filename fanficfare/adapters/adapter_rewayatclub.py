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

from .base_adapter import BaseSiteAdapter

logger = logging.getLogger(__name__)


def getClass():
    return RewayatClubAdapter


class RewayatClubAdapter(BaseSiteAdapter):
    @staticmethod
    def getSiteDomain():
        return "rewayat.club"

    @classmethod
    def getAcceptDomains(cls):
        return ["rewayat.club", "www.rewayat.club"]

    @classmethod
    def getSiteExampleURLs(cls):
        return "https://rewayat.club/novel/extras-path-to-demon-king"

    def getSiteURLPattern(self):
        return r"https?://(?:www\.)?rewayat\.club/novel/(?P<story_id>[^/?#]+)/?"

    def __init__(self, configuration, url):
        super(RewayatClubAdapter, self).__init__(configuration, url)
        story_id = re.match(self.getSiteURLPattern(), url).group("story_id")
        self._slug = story_id
        self.story.setMetadata("storyId", story_id)
        self._setURL(f"https://{self.getSiteDomain()}/novel/{story_id}")
        self.story.setMetadata("siteabbrev", "rwyt")
        self.story.setMetadata("language", "Arabic")

    def extractChapterUrlsAndMetadata(self):
        novel_url = f"https://{self.getSiteDomain()}/api/novels/{self._slug}/"
        raw = self.get_request(novel_url, referer=self.url)
        data = json.loads(raw)

        title = (data.get("arabic") or data.get("english") or self._slug).strip()
        self.story.setMetadata("title", title)

        profiles = data.get("profiles") or []
        for p in profiles:
            name = (p.get("name") or p.get("username") or "").strip()
            if name:
                self.story.addToList("author", name)
                self.story.addToList("authorId", name)
                self.story.addToList("authorUrl", self.url)
        if not self.story.getList("author"):
            self.story.addToList("author", "Unknown")
            self.story.addToList("authorId", "unknown")
            self.story.addToList("authorUrl", self.url)

        for g in data.get("genre") or []:
            label = (g.get("arabic") or g.get("english") or "").strip()
            if label:
                self.story.addToList("genre", label)

        status = (data.get("get_novel_status") or "").strip().lower()
        if "مكتمل" in status or "completed" in status:
            self.story.setMetadata("status", "Completed")
        elif "مستمر" in status or "ongoing" in status:
            self.story.setMetadata("status", "In-Progress")

        poster = data.get("poster_url")
        if poster:
            self.setCoverImage(self.url, poster)

        about = (data.get("about") or "").strip()
        if about:
            paragraphs = "".join(
                f"<p>{line.strip()}</p>"
                for line in about.splitlines()
                if line.strip()
            )
            self.setDescription(self.url, paragraphs)

        chapters = []
        next_url = f"https://{self.getSiteDomain()}/api/chapters/{self._slug}/?page=1"
        seen_pages = set()
        while next_url and next_url not in seen_pages:
            seen_pages.add(next_url)
            chap_raw = self.get_request(next_url, referer=self.url)
            chap_data = json.loads(chap_raw)
            for item in chap_data.get("results") or []:
                num = item.get("number")
                if num is None:
                    continue
                chap_title = (item.get("title") or f"الفصل {num}").strip()
                chap_url = f"https://{self.getSiteDomain()}/novel/{self._slug}/{num}"
                chapters.append((float(num), chap_title, chap_url))
            nxt = chap_data.get("next")
            if nxt:
                # API returns http://api.rewayat.club/...; normalize to https://rewayat.club/...
                nxt = re.sub(
                    r"^https?://(?:api\.)?rewayat\.club/",
                    f"https://{self.getSiteDomain()}/",
                    nxt,
                )
            next_url = nxt

        chapters.sort(key=lambda x: x[0])
        seen_urls = set()
        for _, chap_title, chap_url in chapters:
            if chap_url in seen_urls:
                continue
            seen_urls.add(chap_url)
            self.add_chapter(chap_title, chap_url)

    def getChapterText(self, url):
        m = re.search(r"/novel/[^/?#]+/([^/?#]+)$", url)
        if not m:
            return ""
        num = m.group(1)
        api_url = f"https://{self.getSiteDomain()}/api/chapters/{self._slug}/{num}/"
        raw = self.get_request(api_url, referer=self.url)
        data = json.loads(raw)

        content = data.get("content") or []
        parts = []
        for block in content:
            if isinstance(block, list):
                parts.extend(str(p) for p in block if p)
            elif block:
                parts.append(str(block))

        html = f"<div>{''.join(parts)}</div>"
        soup = self.make_soup(html)
        return self.utf8FromSoup(url, soup)
