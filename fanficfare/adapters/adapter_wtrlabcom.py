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

_INLINE_TERM_RE = re.compile(r"%\{([^|{}]+)\|[^|{}]+\}")
_GLOSSARY_REF_RE = re.compile(r"※(\d+)⛬")


def _clean_inline_tokens(text):
    if not text:
        return ""
    return _INLINE_TERM_RE.sub(lambda m: m.group(1), text)


def _apply_glossary(text, terms):
    if not text or not terms:
        return text

    def _replace(match):
        idx = int(match.group(1))
        if 0 <= idx < len(terms):
            entry = terms[idx]
            if isinstance(entry, list) and entry:
                return str(entry[0])
            if isinstance(entry, str):
                return entry
        return match.group(0)

    return _GLOSSARY_REF_RE.sub(_replace, text)


def getClass():
    return WTRLabComAdapter


class WTRLabComAdapter(BaseSiteAdapter):
    @staticmethod
    def getSiteDomain():
        return "wtr-lab.com"

    @classmethod
    def getAcceptDomains(cls):
        return ["wtr-lab.com", "www.wtr-lab.com"]

    @classmethod
    def getSiteExampleURLs(cls):
        return "https://wtr-lab.com/en/novel/129863/soul-land-continent-transmigration-wang-sheng-becomes-a-god-starting-from-zhan-hu"

    def getSiteURLPattern(self):
        return r"https?://(?:www\.)?wtr-lab\.com/(?P<lang>[a-z]{2})/novel/(?P<raw_id>\d+)/(?P<slug>[^/?#]+)/?"

    def __init__(self, configuration, url):
        super(WTRLabComAdapter, self).__init__(configuration, url)
        m = re.match(self.getSiteURLPattern(), url)
        self._lang = m.group("lang")
        self._raw_id = m.group("raw_id")
        self._slug = m.group("slug")
        self.story.setMetadata("storyId", self._raw_id)
        self._setURL(f"https://{self.getSiteDomain()}/{self._lang}/novel/{self._raw_id}/{self._slug}")
        self.story.setMetadata("siteabbrev", "wtrlb")

    def extractChapterUrlsAndMetadata(self):
        page_html = self.get_request(self.url)
        soup = self.make_soup(page_html)

        nd = soup.select_one("script#__NEXT_DATA__")
        if not nd or not nd.string:
            raise ValueError("Missing __NEXT_DATA__ payload on WTR-Lab novel page")

        payload = json.loads(nd.string)
        serie = payload.get("props", {}).get("pageProps", {}).get("serie", {})
        sd = serie.get("serie_data") or {}
        meta = sd.get("data") or {}

        title = _clean_inline_tokens(meta.get("title") or self._slug).strip()
        self.story.setMetadata("title", title)

        author_name = (meta.get("author") or sd.get("author") or "Unknown").strip()
        self.story.addToList("author", author_name)
        self.story.addToList("authorId", author_name)
        self.story.addToList("authorUrl", self.url)

        status_code = sd.get("status")
        if status_code == 1:
            self.story.setMetadata("status", "Completed")
        elif status_code == 0:
            self.story.setMetadata("status", "In-Progress")

        cover = soup.select_one("meta[property='og:image']")
        if cover and cover.get("content"):
            self.setCoverImage(self.url, cover["content"])

        desc = _clean_inline_tokens(meta.get("description") or "").strip()
        if desc:
            paragraphs = "".join(
                f"<p>{html_lib.escape(line.strip())}</p>"
                for line in desc.splitlines()
                if line.strip()
            )
            self.setDescription(self.url, paragraphs)

        raw_id = sd.get("raw_id") or self._raw_id
        self._raw_id = str(raw_id)

        chap_api = f"https://{self.getSiteDomain()}/api/chapters/{self._raw_id}"
        chap_data = json.loads(self.get_request(chap_api, referer=self.url))
        chapters = sorted(
            chap_data.get("chapters") or [],
            key=lambda c: c.get("order", 0),
        )
        for ch in chapters:
            order = ch.get("order")
            if order is None:
                continue
            chap_title = _clean_inline_tokens(ch.get("title") or f"Chapter {order}").strip()
            chap_url = f"{self.url}/chapter-{order}"
            self.add_chapter(chap_title, chap_url)

    def getChapterText(self, url):
        m = re.search(r"/chapter-(\d+)(?:[/?#]|$)", url)
        if not m:
            return ""
        chapter_no = int(m.group(1))

        api_url = f"https://{self.getSiteDomain()}/api/reader/get"
        fetcher = self.configuration.get_fetcher(api_url)
        headers = {
            "User-Agent": self.getConfig("user_agent"),
            "Content-Type": "application/json",
            "Referer": url,
        }
        req_body = {
            "translate": "ai",
            "language": self._lang,
            "raw_id": int(self._raw_id),
            "chapter_no": chapter_no,
            "retry": False,
            "force_retry": False,
        }
        resp = fetcher.request("POST", api_url, headers=headers, json=req_body)
        reader_data = json.loads(resp.content.decode("utf-8", "ignore"))

        content_url = reader_data.get("content_url")
        if not content_url:
            return ""
        if content_url.startswith("/"):
            content_url = f"https://{self.getSiteDomain()}{content_url}"

        content_raw = self.get_request(content_url, referer=url)
        content_json = json.loads(content_raw)
        inner = (content_json.get("data") or {}).get("data") or {}

        terms = (inner.get("glossary_data") or {}).get("terms") or []
        paragraphs = []
        for line in inner.get("body") or []:
            text = _apply_glossary(str(line), terms).strip()
            if text:
                paragraphs.append(f"<p>{html_lib.escape(text)}</p>")

        html = f"<div>{''.join(paragraphs)}</div>"
        soup = self.make_soup(html)
        return self.utf8FromSoup(url, soup)
