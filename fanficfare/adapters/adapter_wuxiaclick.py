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
import json
import logging
import re

from .base_adapter import BaseSiteAdapter

logger = logging.getLogger(__name__)


def getClass():
    return WuxiaClickAdapter


class WuxiaClickAdapter(BaseSiteAdapter):
    @staticmethod
    def getSiteDomain():
        return "wuxia.click"

    @classmethod
    def getAcceptDomains(cls):
        return ["wuxia.click", "www.wuxia.click"]

    @classmethod
    def getSiteExampleURLs(cls):
        return "https://wuxia.click/novel/my-vampire-system"

    def getSiteURLPattern(self):
        return r"https?://(?:www\.)?wuxia\.click/novel/(?P<story_id>[^/?#]+)/?"

    def __init__(self, configuration, url):
        super(WuxiaClickAdapter, self).__init__(configuration, url)
        story_id = re.match(self.getSiteURLPattern(), url).group("story_id")
        self._slug = story_id
        self.story.setMetadata("storyId", story_id)
        self._setURL(f"https://{self.getSiteDomain()}/novel/{story_id}")
        self.story.setMetadata("siteabbrev", "wxclk")

    def extractChapterUrlsAndMetadata(self):
        raw_html = self.get_request(self.url)
        soup = self.make_soup(raw_html)

        nd = soup.select_one("script#__NEXT_DATA__")
        if not nd or not nd.string:
            raise ValueError("Missing __NEXT_DATA__ payload on wuxia.click")

        pp = json.loads(nd.string).get("props", {}).get("pageProps", {})
        novel = pp.get("novel") or {}

        title = (novel.get("title") or self._slug).strip()
        self.story.setMetadata("title", title)

        author_obj = novel.get("author") or {}
        if isinstance(author_obj, dict):
            author_name = (author_obj.get("name") or author_obj.get("slug") or "Unknown").strip()
            author_id = (author_obj.get("slug") or author_name).strip()
        else:
            author_name = str(author_obj).strip() or "Unknown"
            author_id = author_name
        self.story.addToList("author", author_name)
        self.story.addToList("authorId", author_id)
        self.story.addToList("authorUrl", self.url)

        status = (novel.get("status") or "").strip().upper()
        if status == "COMPLETED":
            self.story.setMetadata("status", "Completed")
        elif status:
            self.story.setMetadata("status", "In-Progress")

        for g in novel.get("genres") or []:
            if isinstance(g, dict) and g.get("name"):
                self.story.addToList("genre", g["name"].strip())

        cover = soup.select_one("meta[property='og:image']")
        if cover and cover.get("content"):
            self.setCoverImage(self.url, cover["content"])

        desc = (novel.get("description") or "").strip()
        if desc:
            paragraphs = "".join(
                f"<p>{html_lib.escape(line.strip())}</p>"
                for line in desc.splitlines()
                if line.strip()
            )
            self.setDescription(self.url, paragraphs)

        toc = pp.get("toc") or {}
        seen = set()
        self._add_toc_items(toc.get("items") or [], seen)

        ranges = toc.get("ranges") or []
        for r in ranges:
            page_num = r.get("page") if isinstance(r, dict) else None
            if not page_num or page_num == 1:
                continue
            page_url = f"{self.url}?page={page_num}"
            page_html = self.get_request(page_url, referer=self.url)
            page_soup = self.make_soup(page_html)
            page_nd = page_soup.select_one("script#__NEXT_DATA__")
            if not page_nd or not page_nd.string:
                continue
            page_toc = (
                json.loads(page_nd.string)
                .get("props", {})
                .get("pageProps", {})
                .get("toc", {})
            )
            self._add_toc_items(page_toc.get("items") or [], seen)

    def _add_toc_items(self, items, seen):
        for item in items:
            num = item.get("number")
            if num is None:
                continue
            chap_url = f"https://{self.getSiteDomain()}/chapter/{self._slug}-{num}"
            if chap_url in seen:
                continue
            seen.add(chap_url)
            title = (item.get("title") or f"Chapter {num}").strip()
            self.add_chapter(title, chap_url)

    def getChapterText(self, url):
        data = self.get_request(url, referer=self.url)
        soup = self.make_soup(data)

        content = soup.select_one("#chapter-content")
        if not content:
            return ""

        for tag in content.select("script, style, ins, .ads"):
            tag.decompose()

        return self.utf8FromSoup(url, content)
